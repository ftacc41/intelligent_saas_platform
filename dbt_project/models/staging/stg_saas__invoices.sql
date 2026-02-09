{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'invoices') }}
),

renamed as (
    select
        -- Primary key
        invoice_id,
        
        -- Foreign keys
        customer_id,
        subscription_id,
        
        -- Invoice details
        cast(invoice_date as date) as invoice_date,
        cast(due_date as date) as due_date,
        cast(payment_date as date) as payment_date,
        cast(amount as decimal(10, 2)) as invoice_amount,
        status as payment_status,
        payment_method,
        
        -- Derived fields
        datediff('day', cast(due_date as date), cast(payment_date as date)) as days_to_payment,
        
        case
            when payment_date > due_date then true
            else false
        end as is_late_payment,
        
        case
            when datediff('day', cast(due_date as date), cast(payment_date as date)) > 0 
            then datediff('day', cast(due_date as date), cast(payment_date as date))
            else 0
        end as days_overdue,
        
        -- Time dimensions
        extract(year from cast(invoice_date as date)) as invoice_year,
        extract(month from cast(invoice_date as date)) as invoice_month

    from source
)

select * from renamed
