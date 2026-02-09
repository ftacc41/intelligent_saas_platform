{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'support_tickets') }}
),

renamed as (
    select
        -- Primary key
        ticket_id,
        
        -- Foreign key
        customer_id,
        
        -- Ticket details
        cast(created_date as date) as created_date,
        category as ticket_category,
        priority as ticket_priority,
        status as ticket_status,
        
        -- Resolution metrics
        cast(resolution_hours as decimal(10, 2)) as resolution_hours,
        cast(is_escalated as boolean) as is_escalated,
        cast(satisfaction_score as integer) as satisfaction_score,
        
        -- Derived fields
        case
            when priority = 'Critical' then 4
            when priority = 'High' then 3
            when priority = 'Medium' then 2
            when priority = 'Low' then 1
            else 0
        end as priority_score,
        
        case
            when resolution_hours <= 4 then 'Within 4 hours'
            when resolution_hours <= 24 then 'Within 24 hours'
            when resolution_hours <= 72 then 'Within 3 days'
            else 'Over 3 days'
        end as resolution_bucket,
        
        -- Time dimensions
        extract(year from cast(created_date as date)) as ticket_year,
        extract(month from cast(created_date as date)) as ticket_month

    from source
)

select * from renamed
