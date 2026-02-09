{{
    config(
        materialized='view'
    )
}}

/*
    Aggregates revenue and billing data at the customer level.
    Includes current MRR, lifetime value, and payment behavior.
*/

with subscriptions as (
    select * from {{ ref('stg_saas__subscriptions') }}
),

subscription_events as (
    select * from {{ ref('stg_saas__subscription_events') }}
),

invoices as (
    select * from {{ ref('stg_saas__invoices') }}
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

-- Current subscription info (most recent state)
current_subscription as (
    select distinct on (s.customer_id)
        s.customer_id,
        s.subscription_id,
        s.plan_name as current_plan,
        s.contract_type,
        s.mrr as current_mrr,
        s.arr as current_arr,
        s.seats as current_seats,
        s.subscription_status,
        s.is_active
    from subscriptions s
    order by s.customer_id, s.start_date desc
),

-- MRR movement summary
mrr_movements as (
    select
        e.customer_id,
        sum(e.new_mrr) as total_new_mrr,
        sum(e.expansion_mrr) as total_expansion_mrr,
        sum(e.contraction_mrr) as total_contraction_mrr,
        count(case when e.event_type = 'expansion' then 1 end) as expansion_count,
        count(case when e.event_type = 'contraction' then 1 end) as contraction_count
    from subscription_events e
    inner join customer_reference_dates c on e.customer_id = c.customer_id
    where e.event_date < c.reference_date
    group by e.customer_id
),

-- Recent MRR changes (last 90 days)
recent_mrr_changes as (
    select
        e.customer_id,
        sum(e.mrr_change) as mrr_change_l90d,
        count(case when e.event_type = 'expansion' then 1 end) as expansions_l90d,
        count(case when e.event_type = 'contraction' then 1 end) as contractions_l90d
    from subscription_events e
    inner join customer_reference_dates c on e.customer_id = c.customer_id
    where e.event_date >= c.reference_date - interval '90 days'
        and e.event_date < c.reference_date
        and e.event_type in ('expansion', 'contraction')
    group by e.customer_id
),

-- Lifetime revenue
lifetime_revenue as (
    select
        i.customer_id,
        sum(i.invoice_amount) as total_revenue_lifetime,
        count(*) as total_invoices,
        avg(i.invoice_amount) as avg_invoice_amount
    from invoices i
    inner join customer_reference_dates c on i.customer_id = c.customer_id
    where i.invoice_date < c.reference_date
    group by i.customer_id
),

-- Payment behavior
payment_behavior as (
    select
        i.customer_id,
        sum(case when i.is_late_payment then 1 else 0 end) as late_payments_count,
        avg(case when i.is_late_payment then i.days_overdue else 0 end) as avg_days_overdue,
        sum(case when i.is_late_payment then 1 else 0 end)::decimal / nullif(count(*), 0) as late_payment_rate
    from invoices i
    inner join customer_reference_dates c on i.customer_id = c.customer_id
    where i.invoice_date < c.reference_date
    group by i.customer_id
),

-- Recent payment behavior (last 90 days)
recent_payments as (
    select
        i.customer_id,
        sum(case when i.is_late_payment then 1 else 0 end) as late_payments_l90d,
        count(*) as invoices_l90d
    from invoices i
    inner join customer_reference_dates c on i.customer_id = c.customer_id
    where i.invoice_date >= c.reference_date - interval '90 days'
        and i.invoice_date < c.reference_date
    group by i.customer_id
),

-- Combine all metrics
combined as (
    select
        c.customer_id,
        
        -- Current subscription
        cs.current_plan,
        cs.contract_type,
        coalesce(cs.current_mrr, 0) as current_mrr,
        coalesce(cs.current_arr, 0) as current_arr,
        coalesce(cs.current_seats, 0) as current_seats,
        cs.subscription_status,
        coalesce(cs.is_active, false) as is_active_subscription,
        
        -- MRR movements
        coalesce(mm.total_new_mrr, 0) as total_new_mrr,
        coalesce(mm.total_expansion_mrr, 0) as total_expansion_mrr,
        coalesce(mm.total_contraction_mrr, 0) as total_contraction_mrr,
        coalesce(mm.expansion_count, 0) as expansion_count,
        coalesce(mm.contraction_count, 0) as contraction_count,
        
        -- Net expansion
        coalesce(mm.total_expansion_mrr, 0) - coalesce(mm.total_contraction_mrr, 0) as net_expansion_mrr,
        
        -- Recent MRR changes
        coalesce(rmc.mrr_change_l90d, 0) as mrr_change_l90d,
        coalesce(rmc.expansions_l90d, 0) as expansions_l90d,
        coalesce(rmc.contractions_l90d, 0) as contractions_l90d,
        
        -- Lifetime revenue
        coalesce(lr.total_revenue_lifetime, 0) as total_revenue_lifetime,
        coalesce(lr.total_invoices, 0) as total_invoices,
        coalesce(lr.avg_invoice_amount, 0) as avg_invoice_amount,
        
        -- Payment behavior
        coalesce(pb.late_payments_count, 0) as late_payments_count,
        coalesce(pb.avg_days_overdue, 0) as avg_days_overdue,
        coalesce(pb.late_payment_rate, 0) as late_payment_rate,
        
        -- Recent payment behavior
        coalesce(rp.late_payments_l90d, 0) as late_payments_l90d,
        case
            when coalesce(rp.invoices_l90d, 0) > 0
            then rp.late_payments_l90d::decimal / rp.invoices_l90d
            else 0
        end as late_payment_rate_l90d,
        
        -- Has customer had payment issues recently?
        case when coalesce(rp.late_payments_l90d, 0) > 0 then 1 else 0 end as has_recent_payment_issues

    from customer_reference_dates c
    left join current_subscription cs on c.customer_id = cs.customer_id
    left join mrr_movements mm on c.customer_id = mm.customer_id
    left join recent_mrr_changes rmc on c.customer_id = rmc.customer_id
    left join lifetime_revenue lr on c.customer_id = lr.customer_id
    left join payment_behavior pb on c.customer_id = pb.customer_id
    left join recent_payments rp on c.customer_id = rp.customer_id
)

select * from combined
