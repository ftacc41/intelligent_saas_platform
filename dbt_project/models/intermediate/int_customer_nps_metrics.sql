{{
    config(
        materialized='view'
    )
}}

/*
    Aggregates NPS survey data at the customer level.
    Tracks sentiment trends which are strong predictors of churn.
*/

with nps as (
    select * from {{ ref('stg_saas__nps_surveys') }}
),

customers as (
    select * from {{ ref('stg_saas__customers') }}
),

-- Reference dates
customer_reference_dates as (
    select
        customer_id,
        coalesce(churn_date, cast('{{ var("as_of_date", "2024-12-31") }}' as date)) as reference_date
    from customers
),

-- Latest NPS score for each customer
latest_nps as (
    select distinct on (n.customer_id)
        n.customer_id,
        n.survey_date as latest_nps_date,
        n.nps_score as latest_nps_score,
        n.nps_category as latest_nps_category,
        n.is_promoter as latest_is_promoter,
        n.is_detractor as latest_is_detractor,
        datediff('day', n.survey_date, c.reference_date) as days_since_last_nps
    from nps n
    inner join customer_reference_dates c on n.customer_id = c.customer_id
    where n.survey_date < c.reference_date
    order by n.customer_id, n.survey_date desc
),

-- Second-to-last NPS (for trend calculation)
previous_nps as (
    select distinct on (n.customer_id)
        n.customer_id,
        n.nps_score as previous_nps_score
    from nps n
    inner join customer_reference_dates c on n.customer_id = c.customer_id
    inner join latest_nps ln on n.customer_id = ln.customer_id
    where n.survey_date < ln.latest_nps_date
        and n.survey_date < c.reference_date
    order by n.customer_id, n.survey_date desc
),

-- Lifetime NPS metrics
lifetime_nps as (
    select
        n.customer_id,
        count(*) as total_nps_responses,
        avg(n.nps_score) as avg_nps_score,
        min(n.nps_score) as min_nps_score,
        max(n.nps_score) as max_nps_score,
        stddev(n.nps_score) as nps_std_dev,
        sum(n.is_promoter) as promoter_count,
        sum(n.is_detractor) as detractor_count,
        -- NPS = % Promoters - % Detractors (scaled to -100 to 100)
        (sum(n.is_promoter)::decimal / count(*) - sum(n.is_detractor)::decimal / count(*)) * 100 as calculated_nps
    from nps n
    inner join customer_reference_dates c on n.customer_id = c.customer_id
    where n.survey_date < c.reference_date
    group by n.customer_id
),

-- Combine all metrics
combined as (
    select
        c.customer_id,
        
        -- Latest NPS
        ln.latest_nps_date,
        ln.latest_nps_score,
        ln.latest_nps_category,
        coalesce(ln.latest_is_promoter, 0) as latest_is_promoter,
        coalesce(ln.latest_is_detractor, 0) as latest_is_detractor,
        coalesce(ln.days_since_last_nps, 999) as days_since_last_nps,
        
        -- NPS trend (latest vs previous)
        ln.latest_nps_score - pn.previous_nps_score as nps_score_change,
        case
            when pn.previous_nps_score is not null
            then case
                when ln.latest_nps_score > pn.previous_nps_score then 'Improving'
                when ln.latest_nps_score < pn.previous_nps_score then 'Declining'
                else 'Stable'
            end
            else 'No Trend'
        end as nps_trend,
        
        -- Lifetime metrics
        coalesce(lt.total_nps_responses, 0) as total_nps_responses,
        lt.avg_nps_score,
        lt.min_nps_score,
        lt.max_nps_score,
        lt.nps_std_dev,
        coalesce(lt.promoter_count, 0) as promoter_count,
        coalesce(lt.detractor_count, 0) as detractor_count,
        lt.calculated_nps,
        
        -- Derived metrics
        case
            when lt.total_nps_responses > 0
            then lt.detractor_count::decimal / lt.total_nps_responses
            else 0
        end as detractor_rate,
        
        -- Has customer ever been a detractor?
        case when coalesce(lt.detractor_count, 0) > 0 then 1 else 0 end as has_been_detractor,
        
        -- Has customer ever been a promoter?
        case when coalesce(lt.promoter_count, 0) > 0 then 1 else 0 end as has_been_promoter

    from customer_reference_dates c
    left join latest_nps ln on c.customer_id = ln.customer_id
    left join previous_nps pn on c.customer_id = pn.customer_id
    left join lifetime_nps lt on c.customer_id = lt.customer_id
)

select * from combined
