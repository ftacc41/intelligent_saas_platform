{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'subscriptions') }}
),

renamed as (
    select
        -- Primary key
        subscription_id,
        
        -- Foreign key
        customer_id,
        
        -- Subscription details
        plan_name,
        contract_type,
        cast(mrr as decimal(10, 2)) as mrr,
        seats,
        cast(discount_percent as decimal(5, 2)) as discount_percent,
        
        -- Dates
        cast(start_date as date) as start_date,
        cast(end_date as date) as end_date,
        
        -- Status
        status as subscription_status,
        
        -- Derived fields
        case 
            when status = 'active' then true
            else false
        end as is_active,
        
        -- Calculate ARR
        cast(mrr * 12 as decimal(12, 2)) as arr,
        
        -- Subscription duration
        datediff(
            'day',
            cast(start_date as date),
            coalesce(cast(end_date as date), current_date)
        ) as subscription_days

    from source
)

select * from renamed
