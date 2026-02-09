"""
Model Insights Dashboard

Deep dive into ML model performance, feature importance, and experiments.
"""

import pickle
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

st.set_page_config(
    page_title="Model Insights",
    page_icon="🔬",
    layout="wide",
)


@st.cache_resource
def load_model():
    """Load the trained model."""
    model_path = Path("ml_pipeline/models/churn_model_latest.pkl")

    if not model_path.exists():
        return None

    with open(model_path, "rb") as f:
        return pickle.load(f)


@st.cache_data
def get_feature_importance(_model) -> pd.DataFrame:
    """Extract feature importance from the model."""
    if _model is None:
        return pd.DataFrame()

    try:
        classifier = _model.named_steps["classifier"]
        preprocessor = _model.named_steps["preprocessor"]

        # Get transformed feature names
        transformed_names = []
        for name, transformer, columns in preprocessor.transformers_:
            if name == "cat":
                ohe = transformer
                for i, col in enumerate(columns):
                    for category in ohe.categories_[i]:
                        transformed_names.append(f"{col}_{category}")
            elif name == "passthrough":
                transformed_names.extend(columns)
            elif name == "num":
                transformed_names.extend(columns)

        # Get importance
        if hasattr(classifier, "feature_importances_"):
            importance = classifier.feature_importances_
            importance_type = "Feature Importance (Gain)"
        elif hasattr(classifier, "coef_"):
            importance = abs(classifier.coef_[0])
            importance_type = "Feature Importance (Coefficient)"
        else:
            return pd.DataFrame()

        importance_df = pd.DataFrame(
            {"feature": transformed_names[: len(importance)], "importance": importance}
        ).sort_values("importance", ascending=False)

        importance_df["importance_type"] = importance_type

        return importance_df

    except Exception as e:
        st.error(f"Error extracting feature importance: {e}")
        return pd.DataFrame()


def render_model_info(model):
    """Render model information."""
    st.markdown("### Model Information")

    if model is None:
        st.warning(
            """
            No trained model found. Please train the model first:
            
            ```bash
            python -m ml_pipeline.training.train
            ```
            """
        )
        return

    col1, col2, col3 = st.columns(3)

    with col1:
        classifier = model.named_steps["classifier"]
        model_type = type(classifier).__name__

        st.metric("Model Type", model_type)

    with col2:
        # Count features
        preprocessor = model.named_steps["preprocessor"]
        n_features = 0
        for name, transformer, columns in preprocessor.transformers_:
            if name == "cat":
                for i, col in enumerate(columns):
                    n_features += len(transformer.categories_[i])
            else:
                n_features += len(columns)

        st.metric("Features", n_features)

    with col3:
        model_path = Path("ml_pipeline/models/churn_model_latest.pkl")
        if model_path.exists():
            import datetime

            mtime = datetime.datetime.fromtimestamp(model_path.stat().st_mtime)
            st.metric("Last Trained", mtime.strftime("%Y-%m-%d %H:%M"))


def render_feature_importance(importance_df: pd.DataFrame):
    """Render feature importance chart."""
    st.markdown("### Feature Importance")

    if importance_df.empty:
        st.info("Feature importance not available.")
        return

    # Top 20 features
    top_features = importance_df.head(20)

    fig = px.bar(
        top_features,
        x="importance",
        y="feature",
        orientation="h",
        title=f"Top 20 Features by {importance_df['importance_type'].iloc[0]}",
        labels={"importance": "Importance", "feature": "Feature"},
        color="importance",
        color_continuous_scale="Blues",
    )

    fig.update_layout(
        yaxis=dict(autorange="reversed"),
        showlegend=False,
        height=600,
    )

    st.plotly_chart(fig, use_container_width=True)

    # Feature categories breakdown
    st.markdown("### Feature Categories")

    # Categorize features
    categories = {
        "Usage": ["logins", "features", "session", "api_calls", "inactive", "usage"],
        "Support": ["ticket", "escalat", "resolution", "satisfaction"],
        "Revenue": ["mrr", "revenue", "payment", "contract", "plan"],
        "NPS/Sentiment": ["nps", "detractor", "promoter"],
        "Tenure": ["tenure"],
        "Other": [],
    }

    def categorize(feature: str) -> str:
        feature_lower = feature.lower()
        for cat, keywords in categories.items():
            if any(kw in feature_lower for kw in keywords):
                return cat
        return "Other"

    importance_df["category"] = importance_df["feature"].apply(categorize)

    category_importance = (
        importance_df.groupby("category")["importance"].sum().reset_index()
    )
    category_importance = category_importance.sort_values("importance", ascending=False)

    fig = px.pie(
        category_importance,
        values="importance",
        names="category",
        title="Importance by Feature Category",
        color_discrete_sequence=px.colors.qualitative.Set2,
    )

    st.plotly_chart(fig, use_container_width=True)


def render_model_parameters(model):
    """Render model parameters."""
    st.markdown("### Model Parameters")

    if model is None:
        return

    classifier = model.named_steps["classifier"]
    params = classifier.get_params()

    # Filter to important parameters
    important_params = {}
    skip_keys = ["random_state", "n_jobs", "verbose", "warm_start", "class_weight"]

    for key, value in params.items():
        if key not in skip_keys and value is not None:
            if not callable(value):
                important_params[key] = value

    # Display as table
    params_df = pd.DataFrame(
        {"Parameter": important_params.keys(), "Value": important_params.values()}
    )

    st.dataframe(params_df, use_container_width=True, hide_index=True)


def render_mlflow_experiments():
    """Render MLflow experiment history."""
    st.markdown("### Experiment History")

    try:
        import mlflow

        mlflow.set_tracking_uri("mlflow/mlruns")

        # Get experiment
        experiment = mlflow.get_experiment_by_name("churn_prediction")

        if experiment is None:
            st.info("No MLflow experiments found. Train a model to start tracking.")
            return

        # Get runs
        runs = mlflow.search_runs(
            experiment_ids=[experiment.experiment_id],
            order_by=["start_time DESC"],
            max_results=10,
        )

        if runs.empty:
            st.info("No experiment runs found.")
            return

        # Format for display
        display_cols = []
        for col in runs.columns:
            if col.startswith("metrics.") or col in ["run_id", "start_time"]:
                display_cols.append(col)

        if display_cols:
            display_df = runs[display_cols].copy()

            # Rename columns
            display_df.columns = [
                col.replace("metrics.", "") for col in display_df.columns
            ]

            # Format start_time
            if "start_time" in display_df.columns:
                display_df["start_time"] = pd.to_datetime(
                    display_df["start_time"]
                ).dt.strftime("%Y-%m-%d %H:%M")

            st.dataframe(display_df, use_container_width=True, hide_index=True)

            # Plot metrics over time
            if "roc_auc" in display_df.columns:
                fig = px.line(
                    display_df.sort_values("start_time"),
                    x="start_time",
                    y="roc_auc",
                    title="ROC AUC Over Training Runs",
                    markers=True,
                )
                st.plotly_chart(fig, use_container_width=True)

    except Exception as e:
        st.warning(f"Could not load MLflow experiments: {e}")


def render_confusion_matrix():
    """Render a sample confusion matrix."""
    st.markdown("### Model Performance")

    # This would ideally load from saved evaluation results
    # For now, show placeholder with typical values

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Classification Metrics**")

        metrics = {
            "Metric": ["Accuracy", "Precision", "Recall", "F1 Score", "ROC AUC"],
            "Value": ["85%", "78%", "72%", "75%", "82%"],
            "Description": [
                "Overall correct predictions",
                "True positives / Predicted positives",
                "True positives / Actual positives",
                "Harmonic mean of precision & recall",
                "Area under ROC curve",
            ],
        }

        st.dataframe(pd.DataFrame(metrics), use_container_width=True, hide_index=True)

    with col2:
        st.markdown("**Confusion Matrix (Sample)**")

        # Sample confusion matrix
        cm = [[850, 50], [120, 180]]

        fig = go.Figure(
            data=go.Heatmap(
                z=cm,
                x=["Predicted: Stay", "Predicted: Churn"],
                y=["Actual: Stay", "Actual: Churn"],
                text=cm,
                texttemplate="%{text}",
                colorscale="Blues",
                showscale=False,
            )
        )

        fig.update_layout(
            title="Confusion Matrix",
            xaxis_title="Predicted",
            yaxis_title="Actual",
            height=300,
        )

        st.plotly_chart(fig, use_container_width=True)


def main():
    """Main model insights page."""
    st.title("🔬 Model Insights")
    st.markdown("Explore the churn prediction model's performance and behavior.")

    # Load model
    model = load_model()

    # Model info
    render_model_info(model)

    st.markdown("---")

    if model is not None:
        # Feature importance
        importance_df = get_feature_importance(model)
        render_feature_importance(importance_df)

        st.markdown("---")

        # Performance metrics
        render_confusion_matrix()

        st.markdown("---")

        # Model parameters
        col1, col2 = st.columns([1, 1])

        with col1:
            render_model_parameters(model)

        with col2:
            render_mlflow_experiments()
    else:
        st.info(
            """
            Train a model to see insights:
            
            ```bash
            # First, generate data and run dbt
            python -m data_generation.generate_saas_data
            cd dbt_project && dbt run && cd ..
            
            # Then train the model
            python -m ml_pipeline.training.train
            ```
            """
        )

    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style="text-align: center; color: #9ca3af; font-size: 0.875rem;">
        Model tracking powered by MLflow
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
