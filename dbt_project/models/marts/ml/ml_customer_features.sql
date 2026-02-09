{{
    config(
        materialized='table',
        tags=['ml', 'feature_store']
    )
}}

/*
    ML Feature Store: Customer-level features for churn prediction.
    
    This model combines all intermediate metrics into a single feature table
    optimized for machine learning. Features are designed to be:
    - Point-in-time correct (no data leakage)
    - Normalized where appropriate
    - Well-documented for model interpretability
*/

with customers as (
    select * from {{ ref('stg_saas__customers') }}
),

usage as (
    select * from {{ ref('int_customer_usage_metrics') }}
),

support as (
    select * from {{ ref('int_customer_support_metrics') }}
),

nps as (
    select * from {{ ref('int_customer_nps_metrics') }}
),

revenue as (
    select * from {{ ref('int_customer_revenue_metrics') }}
),

features as (
    select
        -- =================================================================
        -- IDENTIFIERS & TARGET
        -- =================================================================
        c.customer_id,
        c.is_churned as churn_label,  -- Target variable for ML
        c.churn_date,
        c.signup_date,
        
        -- =================================================================
        -- DEMOGRAPHIC FEATURES (Categorical)
        -- =================================================================
        c.industry,
        c.company_size,
        c.country,
        c.acquisition_channel,
        c.customer_success_tier,
        
        -- =================================================================
        -- TENURE FEATURES
        -- =================================================================
        c.tenure_days,
        c.tenure_days / 30.0 as tenure_months,
        c.tenure_days / 365.0 as tenure_years,
        
        -- Tenure buckets (for tree-based models)
        case
            when c.tenure_days < 30 then 1
            when c.tenure_days < 90 then 2
            when c.tenure_days < 180 then 3
            when c.tenure_days < 365 then 4
            else 5
        end as tenure_bucket,
        
        -- =================================================================
        -- USAGE FEATURES
        -- =================================================================
        -- Raw usage metrics
        u.logins_l30d,
        u.logins_l90d,
        u.unique_users_l30d,
        u.avg_features_used_l30d,
        u.avg_features_used_l90d,
        u.api_calls_l30d,
        u.api_calls_l90d,
        u.avg_session_duration_l30d,
        
        -- Usage intensity
        case
            when u.usage_weeks_l30d > 0
            then u.logins_l30d / u.usage_weeks_l30d
            else 0
        end as logins_per_week_l30d,
        
        -- Usage trends (critical for churn prediction)
        u.login_trend_l30d,
        u.feature_usage_trend_l30d,
        
        -- Activity recency
        u.days_since_last_usage,
        case
            when u.days_since_last_usage <= 7 then 1
            when u.days_since_last_usage <= 14 then 2
            when u.days_since_last_usage <= 30 then 3
            when u.days_since_last_usage <= 60 then 4
            else 5
        end as recency_bucket,
        
        -- Is customer inactive?
        case when u.days_since_last_usage > 30 then 1 else 0 end as is_inactive_30d,
        case when u.days_since_last_usage > 14 then 1 else 0 end as is_inactive_14d,
        
        -- =================================================================
        -- SUPPORT FEATURES
        -- =================================================================
        -- Ticket counts
        s.total_tickets_lifetime,
        s.tickets_l90d,
        s.tickets_l30d,
        s.tickets_per_month,
        
        -- Escalations (strong churn signal)
        s.escalated_tickets_lifetime,
        s.escalated_tickets_l90d,
        s.escalation_rate,
        
        -- Resolution quality
        s.avg_resolution_hours_lifetime,
        s.avg_resolution_hours_l90d,
        
        -- Ticket severity
        s.critical_tickets_l90d,
        s.high_priority_tickets_l90d,
        s.critical_tickets_l90d + s.high_priority_tickets_l90d as severe_tickets_l90d,
        
        -- Satisfaction
        s.avg_satisfaction_l90d,
        s.last_ticket_satisfaction,
        
        -- Days since last ticket
        s.days_since_last_ticket,
        
        -- =================================================================
        -- NPS / SENTIMENT FEATURES
        -- =================================================================
        -- Latest NPS
        n.latest_nps_score,
        n.days_since_last_nps,
        
        -- NPS category as numeric
        case
            when n.latest_nps_category = 'Promoter' then 2
            when n.latest_nps_category = 'Passive' then 1
            when n.latest_nps_category = 'Detractor' then 0
            else -1  -- No NPS data
        end as latest_nps_category_numeric,
        
        -- NPS trend
        n.nps_score_change,
        case
            when n.nps_trend = 'Improving' then 1
            when n.nps_trend = 'Stable' then 0
            when n.nps_trend = 'Declining' then -1
            else 0
        end as nps_trend_numeric,
        
        -- Historical NPS
        n.avg_nps_score,
        n.total_nps_responses,
        n.detractor_rate,
        n.has_been_detractor,
        
        -- Is currently a detractor? (strong churn signal)
        coalesce(n.latest_is_detractor, 0) as is_current_detractor,
        
        -- =================================================================
        -- REVENUE / FINANCIAL FEATURES
        -- =================================================================
        -- Current subscription
        r.current_mrr,
        r.current_arr,
        r.current_seats,
        
        -- Plan tier as numeric
        case
            when r.current_plan = 'Enterprise' then 4
            when r.current_plan = 'Business' then 3
            when r.current_plan = 'Professional' then 2
            when r.current_plan = 'Starter' then 1
            else 0
        end as plan_tier_numeric,
        
        -- Contract type
        case when r.contract_type = 'Annual' then 1 else 0 end as is_annual_contract,
        
        -- Revenue history
        r.total_revenue_lifetime,
        r.net_expansion_mrr,
        r.expansion_count,
        r.contraction_count,
        
        -- Recent MRR changes
        r.mrr_change_l90d,
        r.expansions_l90d,
        r.contractions_l90d,
        
        -- Has customer contracted recently? (churn signal)
        case when r.contractions_l90d > 0 then 1 else 0 end as has_recent_contraction,
        
        -- Payment behavior
        r.late_payment_rate,
        r.late_payments_l90d,
        r.avg_days_overdue,
        r.has_recent_payment_issues,
        
        -- =================================================================
        -- COMPOSITE / DERIVED FEATURES
        -- =================================================================
        -- Engagement score (weighted combination)
        (
            -- Usage component (40%)
            0.4 * (
                case 
                    when u.logins_l30d >= 50 then 1.0
                    when u.logins_l30d >= 20 then 0.7
                    when u.logins_l30d >= 5 then 0.4
                    else 0.1
                end
            )
            -- Feature adoption (30%)
            + 0.3 * (u.avg_features_used_l30d / 15.0)
            -- NPS component (30%)
            + 0.3 * (coalesce(n.latest_nps_score, 5) / 10.0)
        ) as engagement_score,
        
        -- Risk score (higher = more likely to churn)
        (
            -- Inactivity risk
            case when u.days_since_last_usage > 30 then 0.3 else 0 end
            -- Usage decline risk
            + case when u.login_trend_l30d < -0.3 then 0.2 else 0 end
            -- NPS risk
            + case when coalesce(n.latest_nps_score, 5) <= 6 then 0.2 else 0 end
            -- Support friction risk
            + case when s.escalated_tickets_l90d > 0 then 0.15 else 0 end
            -- Payment risk
            + case when r.has_recent_payment_issues = 1 then 0.1 else 0 end
            -- Contraction risk
            + case when r.contractions_l90d > 0 then 0.05 else 0 end
        ) as risk_score,
        
        -- =================================================================
        -- METADATA
        -- =================================================================
        current_timestamp as feature_created_at
        
    from customers c
    left join usage u on c.customer_id = u.customer_id
    left join support s on c.customer_id = s.customer_id
    left join nps n on c.customer_id = n.customer_id
    left join revenue r on c.customer_id = r.customer_id
)

select * from features
