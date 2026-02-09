"""
Churn Prediction Model Training Pipeline.

This module handles:
- Loading training data from DuckDB
- Feature preprocessing
- Model training (Logistic Regression and XGBoost)
- Hyperparameter tuning
- MLflow experiment tracking
- Model evaluation and selection
"""

import pickle
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import duckdb
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from loguru import logger
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from xgboost import XGBClassifier
    XGBOOST_AVAILABLE = True
except Exception:
    XGBClassifier = None
    XGBOOST_AVAILABLE = False

from ml_pipeline.config import MLConfig


class ChurnModelTrainer:
    """Trains and evaluates churn prediction models."""

    def __init__(self, config: Optional[MLConfig] = None):
        """Initialize the trainer with configuration."""
        self.config = config or MLConfig()
        self.preprocessor: Optional[ColumnTransformer] = None
        self.best_model: Optional[Pipeline] = None
        self.feature_names: list = []

        # Set up MLflow
        mlflow.set_tracking_uri(self.config.mlflow_tracking_uri)
        mlflow.set_experiment(self.config.experiment_name)

    def load_training_data(self) -> pd.DataFrame:
        """Load training dataset from DuckDB."""
        logger.info(f"Loading data from {self.config.database_path}")

        conn = duckdb.connect(str(self.config.database_path), read_only=True)
        df = conn.execute("SELECT * FROM marts.ml_training_dataset").df()
        conn.close()

        logger.info(f"Loaded {len(df)} samples")
        logger.info(f"Churn rate: {df[self.config.target_column].mean():.2%}")

        return df

    def prepare_features(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.Series, list]:
        """Prepare features and target for training."""
        # Separate features and target
        feature_cols = [
            col
            for col in df.columns
            if col not in self.config.id_columns
            and col != self.config.target_column
            and col != "feature_created_at"
        ]

        X = df[feature_cols].copy()
        y = df[self.config.target_column].astype(int)

        logger.info(f"Features: {len(feature_cols)} columns")
        logger.info(f"Target distribution: {y.value_counts().to_dict()}")

        return X, y, feature_cols

    def create_preprocessor(self, X: pd.DataFrame) -> ColumnTransformer:
        """Create the feature preprocessing pipeline."""
        # Identify column types present in the data
        numeric_cols = [c for c in self.config.numeric_columns if c in X.columns]
        binary_cols = [c for c in self.config.binary_columns if c in X.columns]
        ordinal_cols = [c for c in self.config.ordinal_columns if c in X.columns]
        categorical_cols = [
            c for c in self.config.categorical_columns if c in X.columns
        ]

        logger.info(f"Numeric features: {len(numeric_cols)}")
        logger.info(f"Binary features: {len(binary_cols)}")
        logger.info(f"Ordinal features: {len(ordinal_cols)}")
        logger.info(f"Categorical features: {len(categorical_cols)}")

        # Create transformers
        transformers = []

        if numeric_cols:
            transformers.append(("num", StandardScaler(), numeric_cols))

        if binary_cols + ordinal_cols:
            # Pass through binary and ordinal columns unchanged
            transformers.append(("passthrough", "passthrough", binary_cols + ordinal_cols))

        if categorical_cols:
            transformers.append(
                (
                    "cat",
                    OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                    categorical_cols,
                )
            )

        preprocessor = ColumnTransformer(
            transformers=transformers,
            remainder="drop",
        )

        return preprocessor

    def train_logistic_regression(
        self, X_train: pd.DataFrame, y_train: pd.Series
    ) -> tuple[Pipeline, dict]:
        """Train a logistic regression model with hyperparameter tuning."""
        logger.info("Training Logistic Regression model...")

        with mlflow.start_run(run_name="logistic_regression"):
            # Create pipeline
            pipeline = Pipeline(
                [
                    ("preprocessor", self.preprocessor),
                    ("classifier", LogisticRegression(random_state=self.config.random_seed)),
                ]
            )

            # Grid search
            param_grid = {
                f"classifier__{k}": v for k, v in self.config.lr_param_grid.items()
            }

            grid_search = GridSearchCV(
                pipeline,
                param_grid,
                cv=self.config.cv_folds,
                scoring="roc_auc",
                n_jobs=1,
                verbose=1,
            )

            grid_search.fit(X_train, y_train)

            best_model = grid_search.best_estimator_
            best_params = grid_search.best_params_

            # Log to MLflow
            mlflow.log_params(best_params)
            mlflow.log_metric("cv_best_score", grid_search.best_score_)

            logger.info(f"Best CV AUC: {grid_search.best_score_:.4f}")
            logger.info(f"Best params: {best_params}")

            return best_model, best_params

    def train_xgboost(
        self, X_train: pd.DataFrame, y_train: pd.Series
    ) -> Optional[tuple[Pipeline, dict]]:
        """Train an XGBoost model with hyperparameter tuning."""
        if not XGBOOST_AVAILABLE:
            logger.warning("XGBoost not available (install libomp: brew install libomp). Skipping.")
            return None

        logger.info("Training XGBoost model...")

        with mlflow.start_run(run_name="xgboost"):
            # Create pipeline
            pipeline = Pipeline(
                [
                    ("preprocessor", self.preprocessor),
                    (
                        "classifier",
                        XGBClassifier(
                            random_state=self.config.random_seed,
                            eval_metric="logloss",
                            use_label_encoder=False,
                        ),
                    ),
                ]
            )

            # Simplified grid search for speed
            param_grid = {
                "classifier__n_estimators": [100, 200],
                "classifier__max_depth": [3, 5],
                "classifier__learning_rate": [0.1],
                "classifier__subsample": [0.8],
            }

            grid_search = GridSearchCV(
                pipeline,
                param_grid,
                cv=self.config.cv_folds,
                scoring="roc_auc",
                n_jobs=1,
                verbose=1,
            )

            grid_search.fit(X_train, y_train)

            best_model = grid_search.best_estimator_
            best_params = grid_search.best_params_

            # Log to MLflow
            mlflow.log_params(best_params)
            mlflow.log_metric("cv_best_score", grid_search.best_score_)

            logger.info(f"Best CV AUC: {grid_search.best_score_:.4f}")
            logger.info(f"Best params: {best_params}")

            return best_model, best_params

    def evaluate_model(
        self,
        model: Pipeline,
        X_test: pd.DataFrame,
        y_test: pd.Series,
        model_name: str,
    ) -> dict:
        """Evaluate a trained model on the test set."""
        logger.info(f"Evaluating {model_name}...")

        # Predictions
        y_pred = model.predict(X_test)
        y_pred_proba = model.predict_proba(X_test)[:, 1]

        # Calculate metrics
        metrics = {
            "accuracy": accuracy_score(y_test, y_pred),
            "precision": precision_score(y_test, y_pred),
            "recall": recall_score(y_test, y_pred),
            "f1": f1_score(y_test, y_pred),
            "roc_auc": roc_auc_score(y_test, y_pred_proba),
        }

        # Log metrics
        logger.info(f"Accuracy: {metrics['accuracy']:.4f}")
        logger.info(f"Precision: {metrics['precision']:.4f}")
        logger.info(f"Recall: {metrics['recall']:.4f}")
        logger.info(f"F1 Score: {metrics['f1']:.4f}")
        logger.info(f"ROC AUC: {metrics['roc_auc']:.4f}")

        # Classification report
        logger.info("\nClassification Report:")
        logger.info(classification_report(y_test, y_pred))

        # Confusion matrix
        cm = confusion_matrix(y_test, y_pred)
        logger.info(f"Confusion Matrix:\n{cm}")

        return metrics

    def get_feature_importance(
        self, model: Pipeline, feature_names: list
    ) -> pd.DataFrame:
        """Extract feature importance from the trained model."""
        classifier = model.named_steps["classifier"]
        preprocessor = model.named_steps["preprocessor"]

        # Get transformed feature names
        transformed_names = []
        for name, transformer, columns in preprocessor.transformers_:
            if name == "cat":
                # Get one-hot encoded feature names
                ohe = transformer
                for i, col in enumerate(columns):
                    for category in ohe.categories_[i]:
                        transformed_names.append(f"{col}_{category}")
            elif name == "passthrough":
                transformed_names.extend(columns)
            elif name == "num":
                transformed_names.extend(columns)

        # Get importance based on model type
        if hasattr(classifier, "feature_importances_"):
            importance = classifier.feature_importances_
        elif hasattr(classifier, "coef_"):
            importance = np.abs(classifier.coef_[0])
        else:
            return pd.DataFrame()

        # Create DataFrame
        importance_df = pd.DataFrame(
            {"feature": transformed_names[: len(importance)], "importance": importance}
        ).sort_values("importance", ascending=False)

        return importance_df

    def save_model(self, model: Pipeline, model_name: str) -> Path:
        """Save the trained model to disk."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{model_name}_{timestamp}.pkl"
        filepath = self.config.models_dir / filename

        with open(filepath, "wb") as f:
            pickle.dump(model, f)

        logger.info(f"Model saved to {filepath}")

        # Also save as 'latest' for easy loading
        latest_path = self.config.models_dir / f"{model_name}_latest.pkl"
        with open(latest_path, "wb") as f:
            pickle.dump(model, f)

        return filepath

    def run_training_pipeline(self) -> dict[str, Any]:
        """Run the complete training pipeline."""
        logger.info("=" * 60)
        logger.info("Starting Churn Prediction Training Pipeline")
        logger.info("=" * 60)

        # Load data
        df = self.load_training_data()

        # Prepare features
        X, y, self.feature_names = self.prepare_features(df)

        # Create preprocessor
        self.preprocessor = self.create_preprocessor(X)

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X,
            y,
            test_size=self.config.test_size,
            random_state=self.config.random_seed,
            stratify=y,
        )

        logger.info(f"Training set: {len(X_train)} samples")
        logger.info(f"Test set: {len(X_test)} samples")

        results = {}

        # Train Logistic Regression
        lr_model, lr_params = self.train_logistic_regression(X_train, y_train)
        lr_metrics = self.evaluate_model(lr_model, X_test, y_test, "Logistic Regression")
        results["logistic_regression"] = {
            "model": lr_model,
            "params": lr_params,
            "metrics": lr_metrics,
        }

        # Train XGBoost (if available)
        xgb_result = self.train_xgboost(X_train, y_train)
        if xgb_result is not None:
            xgb_model, xgb_params = xgb_result
            xgb_metrics = self.evaluate_model(xgb_model, X_test, y_test, "XGBoost")
            results["xgboost"] = {
                "model": xgb_model,
                "params": xgb_params,
                "metrics": xgb_metrics,
            }
            # Select best model based on ROC AUC
            if lr_metrics["roc_auc"] > xgb_metrics["roc_auc"]:
                self.best_model = lr_model
                best_model_name = "logistic_regression"
                logger.info("Best model: Logistic Regression")
            else:
                self.best_model = xgb_model
                best_model_name = "xgboost"
                logger.info("Best model: XGBoost")
        else:
            self.best_model = lr_model
            best_model_name = "logistic_regression"
            logger.info("Best model: Logistic Regression (XGBoost skipped)")

        # Get feature importance
        importance_df = self.get_feature_importance(self.best_model, self.feature_names)
        if not importance_df.empty:
            logger.info("\nTop 15 Most Important Features:")
            logger.info(importance_df.head(15).to_string())
            results["feature_importance"] = importance_df

        # Save best model
        model_path = self.save_model(self.best_model, "churn_model")
        results["model_path"] = model_path
        results["best_model_name"] = best_model_name

        # Log final results to MLflow
        with mlflow.start_run(run_name="best_model"):
            mlflow.log_params({"model_type": best_model_name})
            mlflow.log_metrics(results[best_model_name]["metrics"])
            mlflow.sklearn.log_model(self.best_model, "model")

        logger.info("=" * 60)
        logger.info("Training Pipeline Complete!")
        logger.info("=" * 60)

        return results


def main():
    """Main entry point for training."""
    from rich.console import Console

    console = Console()

    console.print("\n[bold blue]Churn Prediction Model Training[/bold blue]\n")

    trainer = ChurnModelTrainer()
    results = trainer.run_training_pipeline()

    console.print("\n[bold green]Training Complete![/bold green]")
    console.print(f"\nBest Model: {results['best_model_name']}")
    console.print(f"Model saved to: {results['model_path']}")

    best_metrics = results[results["best_model_name"]]["metrics"]
    console.print("\n[bold]Final Metrics:[/bold]")
    for metric, value in best_metrics.items():
        console.print(f"  {metric}: {value:.4f}")


if __name__ == "__main__":
    main()
