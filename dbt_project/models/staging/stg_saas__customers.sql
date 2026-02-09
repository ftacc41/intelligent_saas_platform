{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'customers') }}
),

renamed as (
    select
        -- Primary key
        customer_id,
        
        -- Company attributes
        company_name,
        industry,
        company_size,
        country,
        
        -- Acquisition
        acquisition_channel,
        customer_success_tier,
        
        -- Dates
        cast(signup_date as date) as signup_date,
        cast(churn_date as date) as churn_date,
        
        -- Status
        cast(is_churned as boolean) as is_churned,
        
        -- Derived fields
        case
            when is_churned then 'Churned'
            else 'Active'
        end as customer_status,
        
        -- Tenure calculation (as of current date or churn date)
        datediff(
            'day',
            cast(signup_date as date),
            coalesce(cast(churn_date as date), current_date)
        ) as tenure_days

    from source
)

select * from renamed
