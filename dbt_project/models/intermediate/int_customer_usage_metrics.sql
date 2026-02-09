{{
    config(
        materialized='view'
    )
}}

/*
    Aggregates product usage data at the customer level for different time windows.
    These metrics are used for both analytics dashboards and ML features.
*/

with usage as (
    select * from {{ ref('stg_saas__product_usage') }}
),

customers as (
    select * from {{ ref('stg_saas__customers') }}
),

-- Calculate the reference date for each customer
-- For churned: use churn_date. For active: use as_of_date (data end) not current_date
-- This ensures we have usage data (synthetic data ends at as_of_date)
customer_reference_dates as (
    select
        customer_id,
        coalesce(churn_date, cast('{{ var("as_of_date", "2024-12-31") }}' as date)) as reference_date
    from customers
),

-- Last 30 days usage
usage_l30d as (
    select
        u.customer_id,
        sum(u.total_logins) as logins_l30d,
        sum(u.unique_users) as unique_users_l30d,
        avg(u.features_used) as avg_features_used_l30d,
        sum(u.api_calls) as api_calls_l30d,
        avg(u.session_duration_minutes) as avg_session_duration_l30d,
        count(*) as usage_weeks_l30d
    from usage u
    inner join customer_reference_dates c on u.customer_id = c.customer_id
    where u.week_start_date >= c.reference_date - interval '30 days'
        and u.week_start_date < c.reference_date
    group by u.customer_id
),

-- Last 90 days usage
usage_l90d as (
    select
        u.customer_id,
        sum(u.total_logins) as logins_l90d,
        sum(u.unique_users) as unique_users_l90d,
        avg(u.features_used) as avg_features_used_l90d,
        sum(u.api_calls) as api_calls_l90d,
        avg(u.session_duration_minutes) as avg_session_duration_l90d,
        count(*) as usage_weeks_l90d
    from usage u
    inner join customer_reference_dates c on u.customer_id = c.customer_id
    where u.week_start_date >= c.reference_date - interval '90 days'
        and u.week_start_date < c.reference_date
    group by u.customer_id
),

-- Previous 30 days (30-60 days ago) for trend calculation
usage_prev30d as (
    select
        u.customer_id,
        sum(u.total_logins) as logins_prev30d,
        avg(u.features_used) as avg_features_used_prev30d
    from usage u
    inner join customer_reference_dates c on u.customer_id = c.customer_id
    where u.week_start_date >= c.reference_date - interval '60 days'
        and u.week_start_date < c.reference_date - interval '30 days'
    group by u.customer_id
),

-- Days since last activity
last_activity as (
    select
        u.customer_id,
        max(u.week_start_date) as last_usage_date,
        datediff('day', max(u.week_start_date), c.reference_date) as days_since_last_usage
    from usage u
    inner join customer_reference_dates c on u.customer_id = c.customer_id
    where u.week_start_date < c.reference_date
    group by u.customer_id, c.reference_date
),

-- Combine all metrics
combined as (
    select
        c.customer_id,
        
        -- L30D metrics
        coalesce(l30.logins_l30d, 0) as logins_l30d,
        coalesce(l30.unique_users_l30d, 0) as unique_users_l30d,
        coalesce(l30.avg_features_used_l30d, 0) as avg_features_used_l30d,
        coalesce(l30.api_calls_l30d, 0) as api_calls_l30d,
        coalesce(l30.avg_session_duration_l30d, 0) as avg_session_duration_l30d,
        coalesce(l30.usage_weeks_l30d, 0) as usage_weeks_l30d,
        
        -- L90D metrics
        coalesce(l90.logins_l90d, 0) as logins_l90d,
        coalesce(l90.unique_users_l90d, 0) as unique_users_l90d,
        coalesce(l90.avg_features_used_l90d, 0) as avg_features_used_l90d,
        coalesce(l90.api_calls_l90d, 0) as api_calls_l90d,
        coalesce(l90.avg_session_duration_l90d, 0) as avg_session_duration_l90d,
        
        -- Trend calculations (L30D vs previous 30D)
        case
            when coalesce(p30.logins_prev30d, 0) > 0
            then (coalesce(l30.logins_l30d, 0) - p30.logins_prev30d) / p30.logins_prev30d
            else 0
        end as login_trend_l30d,
        
        case
            when coalesce(p30.avg_features_used_prev30d, 0) > 0
            then (coalesce(l30.avg_features_used_l30d, 0) - p30.avg_features_used_prev30d) / p30.avg_features_used_prev30d
            else 0
        end as feature_usage_trend_l30d,
        
        -- Activity recency
        la.last_usage_date,
        coalesce(la.days_since_last_usage, 999) as days_since_last_usage

    from customers c
    left join usage_l30d l30 on c.customer_id = l30.customer_id
    left join usage_l90d l90 on c.customer_id = l90.customer_id
    left join usage_prev30d p30 on c.customer_id = p30.customer_id
    left join last_activity la on c.customer_id = la.customer_id
)

select * from combined
