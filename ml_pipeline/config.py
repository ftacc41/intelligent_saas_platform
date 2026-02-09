"""
ML Pipeline Configuration.
"""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MLConfig:
    """Configuration for the ML pipeline."""

    # Paths
    database_path: Path = field(
        default_factory=lambda: Path("data/warehouse/analytics.duckdb")
    )
    models_dir: Path = field(default_factory=lambda: Path("ml_pipeline/models"))
    mlflow_tracking_uri: str = "mlflow/mlruns"

    # Experiment settings
    experiment_name: str = "churn_prediction"
    random_seed: int = 42

    # Training settings
    test_size: float = 0.2
    cv_folds: int = 5

    # Feature columns (exclude identifiers and target)
    id_columns: list = field(
        default_factory=lambda: ["customer_id", "signup_date", "churn_date"]
    )
    target_column: str = "churn_label"
    
    # Categorical columns (need encoding)
    categorical_columns: list = field(
        default_factory=lambda: [
            "industry",
            "company_size",
            "acquisition_channel",
            "customer_success_tier",
        ]
    )

    # Numeric columns for scaling
    numeric_columns: list = field(
        default_factory=lambda: [
            "tenure_days",
            "tenure_months",
            "logins_l30d",
            "logins_l90d",
            "unique_users_l30d",
            "avg_features_used_l30d",
            "api_calls_l30d",
            "avg_session_duration_l30d",
            "login_trend_l30d",
            "feature_usage_trend_l30d",
            "days_since_last_usage",
            "logins_per_week_l30d",
            "total_tickets_lifetime",
            "tickets_l90d",
            "tickets_l30d",
            "tickets_per_month",
            "escalation_rate",
            "escalated_tickets_l90d",
            "avg_resolution_hours_l90d",
            "severe_tickets_l90d",
            "avg_satisfaction_l90d",
            "latest_nps_score",
            "nps_score_change",
            "nps_trend_numeric",
            "avg_nps_score",
            "detractor_rate",
            "current_mrr",
            "current_seats",
            "total_revenue_lifetime",
            "net_expansion_mrr",
            "mrr_change_l90d",
            "late_payment_rate",
            "late_payments_l90d",
            "engagement_score",
            "risk_score",
        ]
    )

    # Binary columns (already 0/1)
    binary_columns: list = field(
        default_factory=lambda: [
            "is_inactive_30d",
            "is_inactive_14d",
            "has_been_detractor",
            "is_current_detractor",
            "is_annual_contract",
            "has_recent_contraction",
            "has_recent_payment_issues",
        ]
    )

    # Ordinal columns (already numeric)
    ordinal_columns: list = field(
        default_factory=lambda: [
            "tenure_bucket",
            "recency_bucket",
            "plan_tier_numeric",
            "latest_nps_category_numeric",
        ]
    )

    # XGBoost hyperparameter search space
    xgb_param_grid: dict = field(
        default_factory=lambda: {
            "n_estimators": [100, 200],
            "max_depth": [3, 5, 7],
            "learning_rate": [0.01, 0.1],
            "min_child_weight": [1, 3],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.8, 1.0],
        }
    )

    # Logistic Regression hyperparameters
    lr_param_grid: dict = field(
        default_factory=lambda: {
            "C": [0.01, 0.1, 1.0, 10.0],
            "penalty": ["l1", "l2"],
            "solver": ["saga"],
            "max_iter": [1000],
        }
    )

    def __post_init__(self):
        """Ensure directories exist."""
        self.models_dir.mkdir(parents=True, exist_ok=True)
        Path(self.mlflow_tracking_uri).mkdir(parents=True, exist_ok=True)
