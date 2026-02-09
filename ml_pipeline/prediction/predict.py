"""
Churn Prediction Inference.

This module handles:
- Loading trained models
- Making predictions on new data
- Batch scoring of all customers
- Writing predictions back to DuckDB
"""

import pickle
from datetime import datetime
from pathlib import Path
from typing import Optional

import duckdb
import pandas as pd
from loguru import logger

from ml_pipeline.config import MLConfig


class ChurnPredictor:
    """Makes churn predictions using trained models."""

    def __init__(self, config: Optional[MLConfig] = None):
        """Initialize the predictor."""
        self.config = config or MLConfig()
        self.model = None

    def load_model(self, model_path: Optional[Path] = None) -> None:
        """Load a trained model from disk."""
        if model_path is None:
            model_path = self.config.models_dir / "churn_model_latest.pkl"

        if not model_path.exists():
            raise FileNotFoundError(f"Model not found at {model_path}")

        with open(model_path, "rb") as f:
            self.model = pickle.load(f)

        logger.info(f"Loaded model from {model_path}")

    def load_features(self) -> pd.DataFrame:
        """Load feature data for all customers from DuckDB."""
        logger.info(f"Loading features from {self.config.database_path}")

        conn = duckdb.connect(str(self.config.database_path), read_only=True)
        df = conn.execute("SELECT * FROM ml.ml_customer_features").df()
        conn.close()

        logger.info(f"Loaded features for {len(df)} customers")
        return df

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """Make predictions for a dataframe of customers."""
        if self.model is None:
            self.load_model()

        # Prepare features (same as training)
        feature_cols = [
            col
            for col in df.columns
            if col not in self.config.id_columns
            and col != self.config.target_column
            and col != "feature_created_at"
            and col != "churn_label"
            and col != "churn_date"
        ]

        X = df[feature_cols].copy()

        # Make predictions
        churn_probability = self.model.predict_proba(X)[:, 1]
        churn_prediction = self.model.predict(X)

        # Create results dataframe
        results = pd.DataFrame(
            {
                "customer_id": df["customer_id"],
                "churn_probability": churn_probability,
                "churn_prediction": churn_prediction,
                "risk_tier": pd.cut(
                    churn_probability,
                    bins=[0, 0.3, 0.6, 1.0],
                    labels=["Low", "Medium", "High"],
                ),
                "prediction_date": datetime.now(),
            }
        )

        logger.info(f"Generated predictions for {len(results)} customers")
        logger.info(f"Risk distribution:\n{results['risk_tier'].value_counts()}")

        return results

    def predict_single(self, customer_id: str) -> dict:
        """Make prediction for a single customer."""
        df = self.load_features()
        customer_df = df[df["customer_id"] == customer_id]

        if customer_df.empty:
            raise ValueError(f"Customer {customer_id} not found")

        prediction = self.predict(customer_df)

        return {
            "customer_id": customer_id,
            "churn_probability": prediction["churn_probability"].iloc[0],
            "churn_prediction": bool(prediction["churn_prediction"].iloc[0]),
            "risk_tier": prediction["risk_tier"].iloc[0],
        }

    def batch_score_all_customers(self) -> pd.DataFrame:
        """Score all customers and return predictions."""
        df = self.load_features()

        # Only score active customers (not already churned)
        active_customers = df[df["churn_label"] == False].copy()
        logger.info(f"Scoring {len(active_customers)} active customers")

        predictions = self.predict(active_customers)

        return predictions

    def save_predictions_to_db(self, predictions: pd.DataFrame) -> None:
        """Save predictions to DuckDB."""
        logger.info("Saving predictions to database...")

        conn = duckdb.connect(str(self.config.database_path))

        # Create predictions schema if not exists
        conn.execute("CREATE SCHEMA IF NOT EXISTS predictions")

        # Drop and recreate the predictions table
        conn.execute("DROP TABLE IF EXISTS predictions.churn_predictions")
        conn.execute(
            """
            CREATE TABLE predictions.churn_predictions AS
            SELECT * FROM predictions
        """
        )

        conn.close()
        logger.info(f"Saved {len(predictions)} predictions to predictions.churn_predictions")

    def run_batch_prediction(self) -> pd.DataFrame:
        """Run the complete batch prediction pipeline."""
        logger.info("=" * 60)
        logger.info("Starting Batch Prediction Pipeline")
        logger.info("=" * 60)

        # Load model
        self.load_model()

        # Score all customers
        predictions = self.batch_score_all_customers()

        # Save to database
        self.save_predictions_to_db(predictions)

        # Summary
        logger.info("\nPrediction Summary:")
        logger.info(f"Total customers scored: {len(predictions)}")
        logger.info(f"High risk: {(predictions['risk_tier'] == 'High').sum()}")
        logger.info(f"Medium risk: {(predictions['risk_tier'] == 'Medium').sum()}")
        logger.info(f"Low risk: {(predictions['risk_tier'] == 'Low').sum()}")

        logger.info("=" * 60)
        logger.info("Batch Prediction Complete!")
        logger.info("=" * 60)

        return predictions


def main():
    """Main entry point for batch prediction."""
    from rich.console import Console

    console = Console()

    console.print("\n[bold blue]Churn Prediction - Batch Scoring[/bold blue]\n")

    predictor = ChurnPredictor()
    predictions = predictor.run_batch_prediction()

    console.print("\n[bold green]Prediction Complete![/bold green]")
    console.print(f"\nTotal predictions: {len(predictions)}")

    # Show top 10 highest risk
    console.print("\n[bold]Top 10 Highest Risk Customers:[/bold]")
    top_risk = predictions.nlargest(10, "churn_probability")[
        ["customer_id", "churn_probability", "risk_tier"]
    ]
    console.print(top_risk.to_string())


if __name__ == "__main__":
    main()
