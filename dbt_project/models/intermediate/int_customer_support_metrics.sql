{{
    config(
        materialized='view'
    )
}}

/*
    Aggregates support ticket data at the customer level.
    High ticket volume and low satisfaction often correlate with churn risk.
*/

with tickets as (
    select * from {{ ref('stg_saas__support_tickets') }}
),

customers as (
    select * from {{ ref('stg_saas__customers') }}
),

-- Reference dates
customer_reference_dates as (
    select
        customer_id,
        signup_date,
        coalesce(churn_date, cast('{{ var("as_of_date", "2024-12-31") }}' as date)) as reference_date
    from customers
),

-- Lifetime ticket metrics
lifetime_tickets as (
    select
        t.customer_id,
        count(*) as total_tickets_lifetime,
        sum(case when t.is_escalated then 1 else 0 end) as escalated_tickets_lifetime,
        avg(t.resolution_hours) as avg_resolution_hours_lifetime,
        avg(t.satisfaction_score) as avg_satisfaction_lifetime,
        sum(t.priority_score) as total_priority_score_lifetime
    from tickets t
    inner join customer_reference_dates c on t.customer_id = c.customer_id
    where t.created_date < c.reference_date
    group by t.customer_id
),

-- Last 90 days ticket metrics
tickets_l90d as (
    select
        t.customer_id,
        count(*) as tickets_l90d,
        sum(case when t.is_escalated then 1 else 0 end) as escalated_tickets_l90d,
        avg(t.resolution_hours) as avg_resolution_hours_l90d,
        avg(t.satisfaction_score) as avg_satisfaction_l90d,
        sum(case when t.ticket_priority = 'Critical' then 1 else 0 end) as critical_tickets_l90d,
        sum(case when t.ticket_priority = 'High' then 1 else 0 end) as high_priority_tickets_l90d
    from tickets t
    inner join customer_reference_dates c on t.customer_id = c.customer_id
    where t.created_date >= c.reference_date - interval '90 days'
        and t.created_date < c.reference_date
    group by t.customer_id
),

-- Last 30 days ticket metrics
tickets_l30d as (
    select
        t.customer_id,
        count(*) as tickets_l30d,
        sum(case when t.is_escalated then 1 else 0 end) as escalated_tickets_l30d
    from tickets t
    inner join customer_reference_dates c on t.customer_id = c.customer_id
    where t.created_date >= c.reference_date - interval '30 days'
        and t.created_date < c.reference_date
    group by t.customer_id
),

-- Last ticket info
last_ticket as (
    select distinct on (t.customer_id)
        t.customer_id,
        t.created_date as last_ticket_date,
        t.ticket_category as last_ticket_category,
        t.ticket_priority as last_ticket_priority,
        t.satisfaction_score as last_ticket_satisfaction,
        datediff('day', t.created_date, c.reference_date) as days_since_last_ticket
    from tickets t
    inner join customer_reference_dates c on t.customer_id = c.customer_id
    where t.created_date < c.reference_date
    order by t.customer_id, t.created_date desc
),

-- Combine all metrics
combined as (
    select
        c.customer_id,
        
        -- Lifetime metrics
        coalesce(lt.total_tickets_lifetime, 0) as total_tickets_lifetime,
        coalesce(lt.escalated_tickets_lifetime, 0) as escalated_tickets_lifetime,
        coalesce(lt.avg_resolution_hours_lifetime, 0) as avg_resolution_hours_lifetime,
        lt.avg_satisfaction_lifetime,
        
        -- L90D metrics
        coalesce(t90.tickets_l90d, 0) as tickets_l90d,
        coalesce(t90.escalated_tickets_l90d, 0) as escalated_tickets_l90d,
        coalesce(t90.avg_resolution_hours_l90d, 0) as avg_resolution_hours_l90d,
        t90.avg_satisfaction_l90d,
        coalesce(t90.critical_tickets_l90d, 0) as critical_tickets_l90d,
        coalesce(t90.high_priority_tickets_l90d, 0) as high_priority_tickets_l90d,
        
        -- L30D metrics  
        coalesce(t30.tickets_l30d, 0) as tickets_l30d,
        coalesce(t30.escalated_tickets_l30d, 0) as escalated_tickets_l30d,
        
        -- Escalation rate
        case
            when coalesce(lt.total_tickets_lifetime, 0) > 0
            then cast(lt.escalated_tickets_lifetime as decimal) / lt.total_tickets_lifetime
            else 0
        end as escalation_rate,
        
        -- Last ticket info
        lkt.last_ticket_date,
        lkt.last_ticket_category,
        lkt.last_ticket_priority,
        lkt.last_ticket_satisfaction,
        coalesce(lkt.days_since_last_ticket, 999) as days_since_last_ticket,
        
        -- Ticket frequency (tickets per month)
        case
            when datediff('month', c.signup_date, c.reference_date) > 0
            then coalesce(lt.total_tickets_lifetime, 0)::decimal / datediff('month', c.signup_date, c.reference_date)
            else coalesce(lt.total_tickets_lifetime, 0)
        end as tickets_per_month

    from customer_reference_dates c
    left join lifetime_tickets lt on c.customer_id = lt.customer_id
    left join tickets_l90d t90 on c.customer_id = t90.customer_id
    left join tickets_l30d t30 on c.customer_id = t30.customer_id
    left join last_ticket lkt on c.customer_id = lkt.customer_id
)

select * from combined
