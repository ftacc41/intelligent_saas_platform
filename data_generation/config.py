"""
Configuration for synthetic data generation.
"""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


@dataclass
class GenerationConfig:
    """Configuration parameters for SaaS data generation."""

    # Output paths
    output_dir: Path = field(default_factory=lambda: Path("data/raw"))
    database_path: Path = field(
        default_factory=lambda: Path("data/warehouse/analytics.duckdb")
    )

    # Random seed for reproducibility
    random_seed: int = 42

    # Date range
    start_date: date = field(default_factory=lambda: date(2022, 1, 1))
    end_date: date = field(default_factory=lambda: date(2024, 12, 31))

    # Volume settings
    num_customers: int = 1500
    num_plans: int = 4

    # Business parameters
    churn_rate_annual: float = 0.15  # 15% annual churn
    expansion_rate: float = 0.20  # 20% of customers expand
    contraction_rate: float = 0.08  # 8% of customers contract

    # Plan configuration
    plans: list = field(
        default_factory=lambda: [
            {"name": "Starter", "base_mrr": 49, "weight": 0.30},
            {"name": "Professional", "base_mrr": 149, "weight": 0.40},
            {"name": "Business", "base_mrr": 399, "weight": 0.20},
            {"name": "Enterprise", "base_mrr": 999, "weight": 0.10},
        ]
    )

    # Industry distribution
    industries: list = field(
        default_factory=lambda: [
            {"name": "Technology", "weight": 0.25, "churn_modifier": 0.9},
            {"name": "Healthcare", "weight": 0.15, "churn_modifier": 0.8},
            {"name": "Finance", "weight": 0.15, "churn_modifier": 0.85},
            {"name": "Retail", "weight": 0.12, "churn_modifier": 1.2},
            {"name": "Manufacturing", "weight": 0.10, "churn_modifier": 0.95},
            {"name": "Education", "weight": 0.08, "churn_modifier": 1.1},
            {"name": "Media", "weight": 0.08, "churn_modifier": 1.15},
            {"name": "Other", "weight": 0.07, "churn_modifier": 1.0},
        ]
    )

    # Company size distribution
    company_sizes: list = field(
        default_factory=lambda: [
            {"name": "1-10", "weight": 0.25, "churn_modifier": 1.3},
            {"name": "11-50", "weight": 0.30, "churn_modifier": 1.1},
            {"name": "51-200", "weight": 0.25, "churn_modifier": 0.9},
            {"name": "201-500", "weight": 0.12, "churn_modifier": 0.8},
            {"name": "501+", "weight": 0.08, "churn_modifier": 0.7},
        ]
    )

    # Usage patterns
    avg_logins_per_day: float = 3.5
    avg_features_used: int = 8
    max_features: int = 15
    avg_api_calls_per_day: int = 150

    # Support patterns
    avg_tickets_per_year: float = 4.0
    escalation_rate: float = 0.10
    avg_resolution_hours: float = 24.0

    # NPS patterns
    nps_collection_frequency_days: int = 90  # Quarterly surveys
    avg_nps_score: float = 7.5
    nps_std_dev: float = 2.0

    def __post_init__(self):
        """Ensure output directories exist."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
