{{
    config(
        materialized='table'
    )
}}

/*
    Monthly aggregated SaaS metrics.
    Single source of truth for MRR, customer counts, and key ratios.
*/

with mrr_movements as (
    select * from {{ ref('fct_mrr_movements') }}
),

-- Generate month spine
months as (
    select distinct event_month_start as month_start
    from mrr_movements
    order by month_start
),

-- Monthly MRR movements
monthly_mrr as (
    select
        event_month_start as month_start,
        sum(new_mrr) as new_mrr,
        sum(expansion_mrr) as expansion_mrr,
        sum(contraction_mrr) as contraction_mrr,
        sum(churned_mrr) as churned_mrr,
        count(distinct case when event_type = 'new' then customer_id end) as new_customers,
        count(distinct case when event_type = 'churn' then customer_id end) as churned_customers
    from mrr_movements
    group by event_month_start
),

-- Running totals for ending MRR
mrr_running as (
    select
        m.month_start,
        mm.new_mrr,
        mm.expansion_mrr,
        mm.contraction_mrr,
        mm.churned_mrr,
        mm.new_customers,
        mm.churned_customers,
        -- Net change
        coalesce(mm.new_mrr, 0) + coalesce(mm.expansion_mrr, 0) 
            - coalesce(mm.contraction_mrr, 0) - coalesce(mm.churned_mrr, 0) as net_mrr_change,
        -- Running total MRR
        sum(coalesce(mm.new_mrr, 0) + coalesce(mm.expansion_mrr, 0) 
            - coalesce(mm.contraction_mrr, 0) - coalesce(mm.churned_mrr, 0)) 
            over (order by m.month_start) as ending_mrr,
        -- Running customer count
        sum(coalesce(mm.new_customers, 0) - coalesce(mm.churned_customers, 0)) 
            over (order by m.month_start) as ending_customers
    from months m
    left join monthly_mrr mm on m.month_start = mm.month_start
),

final as (
    select
        month_start,
        extract(year from month_start) as year,
        extract(month from month_start) as month,
        
        -- MRR metrics
        coalesce(new_mrr, 0) as new_mrr,
        coalesce(expansion_mrr, 0) as expansion_mrr,
        coalesce(contraction_mrr, 0) as contraction_mrr,
        coalesce(churned_mrr, 0) as churned_mrr,
        net_mrr_change,
        ending_mrr,
        
        -- ARR
        ending_mrr * 12 as ending_arr,
        
        -- Starting MRR (previous month's ending)
        lag(ending_mrr, 1) over (order by month_start) as starting_mrr,
        
        -- Customer metrics
        coalesce(new_customers, 0) as new_customers,
        coalesce(churned_customers, 0) as churned_customers,
        ending_customers,
        
        -- Previous month customers
        lag(ending_customers, 1) over (order by month_start) as starting_customers,
        
        -- Churn rates (calculated in next CTE)
        coalesce(churned_mrr, 0) as gross_mrr_churn,
        
        -- ARPU
        case 
            when ending_customers > 0 
            then ending_mrr / ending_customers
            else 0
        end as arpu,
        
        -- Quick Ratio = (New + Expansion) / (Contraction + Churn)
        case
            when (coalesce(contraction_mrr, 0) + coalesce(churned_mrr, 0)) > 0
            then (coalesce(new_mrr, 0) + coalesce(expansion_mrr, 0)) / 
                 (coalesce(contraction_mrr, 0) + coalesce(churned_mrr, 0))
            else null
        end as quick_ratio

    from mrr_running
),

with_rates as (
    select
        *,
        -- Gross Revenue Churn Rate
        case
            when starting_mrr > 0
            then (contraction_mrr + churned_mrr) / starting_mrr
            else 0
        end as gross_revenue_churn_rate,
        
        -- Net Revenue Retention (NRR)
        case
            when starting_mrr > 0
            then (starting_mrr + expansion_mrr - contraction_mrr - churned_mrr) / starting_mrr
            else 1
        end as net_revenue_retention,
        
        -- Customer Churn Rate
        case
            when starting_customers > 0
            then churned_customers::decimal / starting_customers
            else 0
        end as customer_churn_rate,
        
        -- MoM Growth Rate
        case
            when starting_mrr > 0
            then (ending_mrr - starting_mrr) / starting_mrr
            else 0
        end as mrr_growth_rate
        
    from final
)

select * from with_rates
