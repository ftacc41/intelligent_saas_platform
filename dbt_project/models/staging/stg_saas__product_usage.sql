{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'product_usage') }}
),

renamed as (
    select
        -- Composite key (customer + week)
        customer_id,
        cast(week_start_date as date) as week_start_date,
        
        -- Usage metrics
        cast(total_logins as integer) as total_logins,
        cast(unique_users as integer) as unique_users,
        cast(features_used as integer) as features_used,
        cast(api_calls as integer) as api_calls,
        cast(session_duration_minutes as integer) as session_duration_minutes,
        cast(pages_viewed as integer) as pages_viewed,
        
        -- Derived metrics
        case 
            when unique_users > 0 
            then cast(total_logins as decimal(10, 2)) / unique_users
            else 0
        end as logins_per_user,
        
        case
            when total_logins > 0
            then cast(session_duration_minutes as decimal(10, 2)) / total_logins
            else 0
        end as avg_session_per_login,
        
        -- Week number for time series
        extract(year from cast(week_start_date as date)) as usage_year,
        extract(week from cast(week_start_date as date)) as usage_week

    from source
)

select * from renamed
