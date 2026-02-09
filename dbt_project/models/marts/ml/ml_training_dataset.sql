{{
    config(
        materialized='table',
        tags=['ml', 'training']
    )
}}

/*
    ML Training Dataset for Churn Prediction.
    
    This model prepares the final dataset for model training by:
    - Selecting only the columns needed for ML
    - Handling missing values
    - Filtering to valid training samples
    - Ensuring no data leakage
*/

with features as (
    select * from {{ ref('ml_customer_features') }}
),

-- Only include customers with sufficient history for training
valid_samples as (
    select *
    from features
    where 
        -- Customer must have at least 30 days of history
        tenure_days >= 30
        -- Must have some usage data
        and logins_l90d > 0
),

-- Handle missing values and prepare final features
prepared as (
    select
        -- =================================================================
        -- IDENTIFIERS (not used in model, but kept for tracking)
        -- =================================================================
        customer_id,
        signup_date,
        churn_date,
        
        -- =================================================================
        -- TARGET VARIABLE
        -- =================================================================
        churn_label,
        
        -- =================================================================
        -- NUMERIC FEATURES (with null handling)
        -- =================================================================
        -- Tenure
        tenure_days,
        tenure_months,
        
        -- Usage
        coalesce(logins_l30d, 0) as logins_l30d,
        coalesce(logins_l90d, 0) as logins_l90d,
        coalesce(unique_users_l30d, 0) as unique_users_l30d,
        coalesce(avg_features_used_l30d, 0) as avg_features_used_l30d,
        coalesce(api_calls_l30d, 0) as api_calls_l30d,
        coalesce(avg_session_duration_l30d, 0) as avg_session_duration_l30d,
        coalesce(login_trend_l30d, 0) as login_trend_l30d,
        coalesce(feature_usage_trend_l30d, 0) as feature_usage_trend_l30d,
        coalesce(days_since_last_usage, 999) as days_since_last_usage,
        coalesce(logins_per_week_l30d, 0) as logins_per_week_l30d,
        
        -- Support
        coalesce(total_tickets_lifetime, 0) as total_tickets_lifetime,
        coalesce(tickets_l90d, 0) as tickets_l90d,
        coalesce(tickets_l30d, 0) as tickets_l30d,
        coalesce(tickets_per_month, 0) as tickets_per_month,
        coalesce(escalation_rate, 0) as escalation_rate,
        coalesce(escalated_tickets_l90d, 0) as escalated_tickets_l90d,
        coalesce(avg_resolution_hours_l90d, 0) as avg_resolution_hours_l90d,
        coalesce(severe_tickets_l90d, 0) as severe_tickets_l90d,
        coalesce(avg_satisfaction_l90d, 3) as avg_satisfaction_l90d,  -- Default to neutral
        
        -- NPS
        coalesce(latest_nps_score, 5) as latest_nps_score,  -- Default to neutral
        coalesce(nps_score_change, 0) as nps_score_change,
        coalesce(nps_trend_numeric, 0) as nps_trend_numeric,
        coalesce(avg_nps_score, 5) as avg_nps_score,
        coalesce(detractor_rate, 0) as detractor_rate,
        
        -- Revenue
        coalesce(current_mrr, 0) as current_mrr,
        coalesce(current_seats, 1) as current_seats,
        coalesce(total_revenue_lifetime, 0) as total_revenue_lifetime,
        coalesce(net_expansion_mrr, 0) as net_expansion_mrr,
        coalesce(mrr_change_l90d, 0) as mrr_change_l90d,
        coalesce(late_payment_rate, 0) as late_payment_rate,
        coalesce(late_payments_l90d, 0) as late_payments_l90d,
        
        -- Composite scores
        coalesce(engagement_score, 0.5) as engagement_score,
        coalesce(risk_score, 0) as risk_score,
        
        -- =================================================================
        -- BINARY FEATURES
        -- =================================================================
        coalesce(is_inactive_30d, 0) as is_inactive_30d,
        coalesce(is_inactive_14d, 0) as is_inactive_14d,
        coalesce(has_been_detractor, 0) as has_been_detractor,
        coalesce(is_current_detractor, 0) as is_current_detractor,
        coalesce(is_annual_contract, 0) as is_annual_contract,
        coalesce(has_recent_contraction, 0) as has_recent_contraction,
        coalesce(has_recent_payment_issues, 0) as has_recent_payment_issues,
        
        -- =================================================================
        -- CATEGORICAL FEATURES (will be encoded in Python)
        -- =================================================================
        coalesce(industry, 'Unknown') as industry,
        coalesce(company_size, 'Unknown') as company_size,
        coalesce(acquisition_channel, 'Unknown') as acquisition_channel,
        coalesce(customer_success_tier, 'Unknown') as customer_success_tier,
        
        -- Ordinal categories (already numeric)
        coalesce(tenure_bucket, 1) as tenure_bucket,
        coalesce(recency_bucket, 5) as recency_bucket,
        coalesce(plan_tier_numeric, 1) as plan_tier_numeric,
        coalesce(latest_nps_category_numeric, -1) as latest_nps_category_numeric,
        
        -- =================================================================
        -- METADATA
        -- =================================================================
        feature_created_at
        
    from valid_samples
)

select * from prepared
