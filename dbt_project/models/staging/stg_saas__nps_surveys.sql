{{
    config(
        materialized='view'
    )
}}

with source as (
    select * from {{ source('raw', 'nps_surveys') }}
),

renamed as (
    select
        -- Primary key
        survey_id,
        
        -- Foreign key
        customer_id,
        
        -- Survey details
        cast(survey_date as date) as survey_date,
        cast(score as integer) as nps_score,
        category as nps_category,
        
        -- Comments
        cast(has_comment as boolean) as has_comment,
        comment as nps_comment,
        
        -- Derived NPS scoring
        case
            when score >= 9 then 1
            else 0
        end as is_promoter,
        
        case
            when score >= 7 and score <= 8 then 1
            else 0
        end as is_passive,
        
        case
            when score <= 6 then 1
            else 0
        end as is_detractor,
        
        -- For NPS calculation: promoters count +1, detractors count -1
        case
            when score >= 9 then 1
            when score <= 6 then -1
            else 0
        end as nps_weight,
        
        -- Time dimensions
        extract(year from cast(survey_date as date)) as survey_year,
        extract(quarter from cast(survey_date as date)) as survey_quarter

    from source
)

select * from renamed
