{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'subscription_events') }}
),

renamed as (
    select
        -- Primary key
        event_id,
        
        -- Foreign keys
        subscription_id,
        customer_id,
        
        -- Event details
        cast(event_date as date) as event_date,
        event_type,
        
        -- MRR values
        cast(mrr_change as decimal(10, 2)) as mrr_change,
        cast(mrr_before as decimal(10, 2)) as mrr_before,
        cast(mrr_after as decimal(10, 2)) as mrr_after,
        
        -- Derived fields
        case
            when event_type = 'new' then mrr_change
            else 0
        end as new_mrr,
        
        case
            when event_type = 'expansion' then mrr_change
            else 0
        end as expansion_mrr,
        
        case
            when event_type = 'contraction' then abs(mrr_change)
            else 0
        end as contraction_mrr,
        
        case
            when event_type = 'churn' then abs(mrr_change)
            else 0
        end as churned_mrr

    from source
)

select * from renamed
