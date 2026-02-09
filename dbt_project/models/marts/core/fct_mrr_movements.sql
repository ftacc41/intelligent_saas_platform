{{
    config(
        materialized='table'
    )
}}

/*
    Fact table for MRR movements.
    Each row represents a change in MRR (new, expansion, contraction, churn).
    Used for revenue analytics and cohort analysis.
*/

with events as (
    select * from {{ ref('stg_saas__subscription_events') }}
),

customers as (
    select * from {{ ref('stg_saas__customers') }}
),

subscriptions as (
    select * from {{ ref('stg_saas__subscriptions') }}
),

final as (
    select
        -- Primary key
        e.event_id,
        
        -- Foreign keys
        e.subscription_id,
        e.customer_id,
        
        -- Event details
        e.event_date,
        e.event_type,
        
        -- MRR values
        e.mrr_change,
        e.mrr_before,
        e.mrr_after,
        
        -- Pre-calculated MRR by type (for easy aggregation)
        e.new_mrr,
        e.expansion_mrr,
        e.contraction_mrr,
        e.churned_mrr,
        
        -- Customer context
        c.industry,
        c.company_size,
        c.acquisition_channel,
        
        -- Subscription context
        s.plan_name,
        s.contract_type,
        
        -- Time dimensions
        extract(year from e.event_date) as event_year,
        extract(month from e.event_date) as event_month,
        extract(quarter from e.event_date) as event_quarter,
        date_trunc('month', e.event_date) as event_month_start,
        
        -- Cohort (signup month)
        date_trunc('month', c.signup_date) as signup_cohort,
        
        -- Months since signup at time of event
        datediff('month', c.signup_date, e.event_date) as months_since_signup

    from events e
    left join customers c on e.customer_id = c.customer_id
    left join subscriptions s on e.subscription_id = s.subscription_id
)

select * from final
