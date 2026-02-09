{{
    config(
        materialized='table'
    )
}}

/*
    Customer dimension table combining customer attributes with aggregated metrics.
    This is the primary customer table for analytics and BI.
*/

with customers as (
    select * from {{ ref('stg_saas__customers') }}
),

usage_metrics as (
    select * from {{ ref('int_customer_usage_metrics') }}
),

support_metrics as (
    select * from {{ ref('int_customer_support_metrics') }}
),

nps_metrics as (
    select * from {{ ref('int_customer_nps_metrics') }}
),

revenue_metrics as (
    select * from {{ ref('int_customer_revenue_metrics') }}
),

final as (
    select
        -- Primary key
        c.customer_id,
        
        -- Customer attributes
        c.company_name,
        c.industry,
        c.company_size,
        c.country,
        c.acquisition_channel,
        c.customer_success_tier,
        
        -- Dates
        c.signup_date,
        c.churn_date,
        
        -- Status
        c.is_churned,
        c.customer_status,
        c.tenure_days,
        
        -- Tenure buckets for analysis
        case
            when c.tenure_days < 90 then '0-3 months'
            when c.tenure_days < 180 then '3-6 months'
            when c.tenure_days < 365 then '6-12 months'
            when c.tenure_days < 730 then '1-2 years'
            else '2+ years'
        end as tenure_bucket,
        
        -- Revenue metrics
        r.current_plan,
        r.contract_type,
        r.current_mrr,
        r.current_arr,
        r.current_seats,
        r.total_revenue_lifetime,
        r.net_expansion_mrr,
        r.late_payment_rate,
        
        -- Usage metrics
        u.logins_l30d,
        u.avg_features_used_l30d,
        u.days_since_last_usage,
        u.login_trend_l30d,
        
        -- Support metrics
        s.tickets_l90d,
        s.escalation_rate,
        s.avg_satisfaction_l90d,
        
        -- NPS metrics
        n.latest_nps_score,
        n.latest_nps_category,
        n.nps_trend,
        n.avg_nps_score,
        
        -- Health indicators (for quick filtering)
        case
            when u.days_since_last_usage > 30 then 'At Risk'
            when u.login_trend_l30d < -0.3 then 'At Risk'
            when n.latest_nps_score <= 6 then 'At Risk'
            when s.tickets_l90d >= 5 then 'At Risk'
            when r.late_payment_rate > 0.3 then 'At Risk'
            when u.login_trend_l30d > 0.1 and n.latest_nps_score >= 8 then 'Healthy'
            else 'Stable'
        end as health_status,
        
        -- Metadata
        current_timestamp as updated_at

    from customers c
    left join usage_metrics u on c.customer_id = u.customer_id
    left join support_metrics s on c.customer_id = s.customer_id
    left join nps_metrics n on c.customer_id = n.customer_id
    left join revenue_metrics r on c.customer_id = r.customer_id
)

select * from final
