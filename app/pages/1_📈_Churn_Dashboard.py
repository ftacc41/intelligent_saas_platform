"""
Churn Prediction Dashboard

Displays churn predictions and customer risk analysis.
"""

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

st.set_page_config(
    page_title="Churn Dashboard",
    page_icon="📈",
    layout="wide",
)


@st.cache_resource
def get_db_connection():
    """Get database connection."""
    import duckdb

    db_path = Path("data/warehouse/analytics.duckdb")
    if not db_path.exists():
        return None
    return duckdb.connect(str(db_path), read_only=True)


@st.cache_data(ttl=300)
def load_customer_data():
    """Load customer data with features."""
    conn = get_db_connection()
    if conn is None:
        return None

    try:
        df = conn.execute(
            """
            SELECT * FROM marts.ml_customer_features
            WHERE churn_label = false
        """
        ).df()
        return df
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return None


@st.cache_data(ttl=300)
def load_predictions():
    """Load churn predictions."""
    conn = get_db_connection()
    if conn is None:
        return None

    try:
        df = conn.execute(
            """
            SELECT * FROM predictions.churn_predictions
            ORDER BY churn_probability DESC
        """
        ).df()
        return df
    except Exception:
        # Predictions table may not exist yet
        return None


@st.cache_data(ttl=300)
def load_monthly_metrics():
    """Load monthly metrics."""
    conn = get_db_connection()
    if conn is None:
        return None

    try:
        df = conn.execute(
            """
            SELECT * FROM marts.fct_monthly_metrics
            ORDER BY month_start
        """
        ).df()
        return df
    except Exception as e:
        st.error(f"Error loading metrics: {e}")
        return None


def render_summary_metrics(df: pd.DataFrame, predictions: pd.DataFrame = None):
    """Render summary metric cards."""
    col1, col2, col3, col4 = st.columns(4)

    total_customers = len(df)

    if predictions is not None and not predictions.empty:
        high_risk = (predictions["risk_tier"] == "High").sum()
        medium_risk = (predictions["risk_tier"] == "Medium").sum()
        low_risk = (predictions["risk_tier"] == "Low").sum()
        avg_prob = predictions["churn_probability"].mean()
    else:
        # Estimate from risk_score if no predictions
        high_risk = (df["risk_score"] > 0.5).sum()
        medium_risk = ((df["risk_score"] > 0.2) & (df["risk_score"] <= 0.5)).sum()
        low_risk = (df["risk_score"] <= 0.2).sum()
        avg_prob = df["risk_score"].mean()

    with col1:
        st.metric(
            "Total Active Customers",
            f"{total_customers:,}",
            help="Number of customers who haven't churned",
        )

    with col2:
        st.metric(
            "High Risk Customers",
            f"{high_risk:,}",
            f"{high_risk/total_customers:.1%}",
            delta_color="inverse",
            help="Customers with >60% churn probability",
        )

    with col3:
        st.metric(
            "Medium Risk Customers",
            f"{medium_risk:,}",
            f"{medium_risk/total_customers:.1%}",
            delta_color="off",
            help="Customers with 30-60% churn probability",
        )

    with col4:
        st.metric(
            "Average Risk Score",
            f"{avg_prob:.1%}",
            help="Average churn probability across all customers",
        )


def render_risk_distribution(df: pd.DataFrame, predictions: pd.DataFrame = None):
    """Render risk distribution chart."""
    st.markdown("### Risk Distribution")

    if predictions is not None and not predictions.empty:
        # Use actual predictions
        fig = px.histogram(
            predictions,
            x="churn_probability",
            nbins=20,
            title="Churn Probability Distribution",
            labels={"churn_probability": "Churn Probability", "count": "Customers"},
            color_discrete_sequence=["#3b82f6"],
        )
    else:
        # Use risk_score as fallback
        fig = px.histogram(
            df,
            x="risk_score",
            nbins=20,
            title="Risk Score Distribution",
            labels={"risk_score": "Risk Score", "count": "Customers"},
            color_discrete_sequence=["#3b82f6"],
        )

    fig.update_layout(
        showlegend=False,
        xaxis_tickformat=".0%",
        yaxis_title="Number of Customers",
    )

    st.plotly_chart(fig, use_container_width=True)


def render_high_risk_table(df: pd.DataFrame, predictions: pd.DataFrame = None):
    """Render table of high risk customers."""
    st.markdown("### High Risk Customers")

    if predictions is not None and not predictions.empty:
        # Join predictions with features
        high_risk = predictions[predictions["risk_tier"] == "High"].head(20)

        if high_risk.empty:
            st.info("No high risk customers identified.")
            return

        # Get additional details
        conn = get_db_connection()
        details = conn.execute(
            """
            SELECT
                customer_id,
                industry,
                company_size,
                current_mrr,
                days_since_last_usage,
                latest_nps_score,
                tickets_l90d
            FROM marts.ml_customer_features
            WHERE customer_id IN (SELECT UNNEST($1::VARCHAR[]))
        """,
            [high_risk["customer_id"].tolist()],
        ).df()

        merged = high_risk.merge(details, on="customer_id", how="left")

        display_df = merged[
            [
                "customer_id",
                "churn_probability",
                "industry",
                "current_mrr",
                "days_since_last_usage",
                "latest_nps_score",
                "tickets_l90d",
            ]
        ].rename(
            columns={
                "customer_id": "Customer ID",
                "churn_probability": "Churn Probability",
                "industry": "Industry",
                "current_mrr": "MRR",
                "days_since_last_usage": "Days Inactive",
                "latest_nps_score": "NPS Score",
                "tickets_l90d": "Tickets (90d)",
            }
        )

        display_df["Churn Probability"] = display_df["Churn Probability"].apply(
            lambda x: f"{x:.1%}"
        )
        display_df["MRR"] = display_df["MRR"].apply(lambda x: f"${x:,.0f}")

        st.dataframe(display_df, use_container_width=True, hide_index=True)
    else:
        # Use risk_score as fallback
        high_risk = df[df["risk_score"] > 0.5].nlargest(20, "risk_score")

        if high_risk.empty:
            st.info("No high risk customers identified.")
            return

        display_df = high_risk[
            [
                "customer_id",
                "risk_score",
                "industry",
                "current_mrr",
                "days_since_last_usage",
                "latest_nps_score",
                "tickets_l90d",
            ]
        ].rename(
            columns={
                "customer_id": "Customer ID",
                "risk_score": "Risk Score",
                "industry": "Industry",
                "current_mrr": "MRR",
                "days_since_last_usage": "Days Inactive",
                "latest_nps_score": "NPS Score",
                "tickets_l90d": "Tickets (90d)",
            }
        )

        display_df["Risk Score"] = display_df["Risk Score"].apply(lambda x: f"{x:.1%}")
        display_df["MRR"] = display_df["MRR"].apply(lambda x: f"${x:,.0f}")

        st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_risk_factors(df: pd.DataFrame):
    """Render common risk factors chart."""
    st.markdown("### Key Risk Factors")

    col1, col2 = st.columns(2)

    with col1:
        # Inactivity distribution
        fig = px.pie(
            df,
            names=df["is_inactive_30d"].map({1: "Inactive >30d", 0: "Active"}),
            title="Customer Activity Status",
            color_discrete_sequence=["#ef4444", "#22c55e"],
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # NPS distribution
        nps_categories = df["latest_nps_category_numeric"].map(
            {2: "Promoter", 1: "Passive", 0: "Detractor", -1: "No Response"}
        )
        fig = px.pie(
            df,
            names=nps_categories,
            title="NPS Category Distribution",
            color_discrete_sequence=["#22c55e", "#eab308", "#ef4444", "#9ca3af"],
        )
        st.plotly_chart(fig, use_container_width=True)


def render_trends(metrics: pd.DataFrame):
    """Render trend charts."""
    st.markdown("### Historical Trends")

    col1, col2 = st.columns(2)

    with col1:
        fig = px.line(
            metrics,
            x="month_start",
            y="ending_mrr",
            title="MRR Trend",
            labels={"month_start": "Month", "ending_mrr": "MRR ($)"},
        )
        fig.update_traces(line_color="#3b82f6")
        fig.update_layout(yaxis_tickformat="$,.0f")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.line(
            metrics,
            x="month_start",
            y="customer_churn_rate",
            title="Customer Churn Rate",
            labels={"month_start": "Month", "customer_churn_rate": "Churn Rate"},
        )
        fig.update_traces(line_color="#ef4444")
        fig.update_layout(yaxis_tickformat=".1%")
        st.plotly_chart(fig, use_container_width=True)


def main():
    """Main dashboard."""
    st.title("📈 Churn Prediction Dashboard")
    st.markdown("Identify and analyze customers at risk of churning.")

    # Load data
    df = load_customer_data()
    predictions = load_predictions()
    metrics = load_monthly_metrics()

    if df is None or df.empty:
        st.warning(
            """
            No data available. Please run the data pipeline first:
            
            ```bash
            python -m data_generation.generate_saas_data
            cd dbt_project && dbt run
            ```
            """
        )
        return

    # Summary metrics
    render_summary_metrics(df, predictions)

    st.markdown("---")

    # Main charts
    col1, col2 = st.columns([1, 1])

    with col1:
        render_risk_distribution(df, predictions)

    with col2:
        render_risk_factors(df)

    st.markdown("---")

    # High risk table
    render_high_risk_table(df, predictions)

    st.markdown("---")

    # Trends
    if metrics is not None and not metrics.empty:
        render_trends(metrics)

    # Customer lookup
    st.markdown("---")
    st.markdown("### Customer Lookup")

    customer_id = st.text_input("Enter Customer ID", placeholder="CUST-00001")

    if customer_id:
        customer = df[df["customer_id"] == customer_id]

        if customer.empty:
            st.warning(f"Customer {customer_id} not found.")
        else:
            customer = customer.iloc[0]

            col1, col2, col3 = st.columns(3)

            with col1:
                st.markdown("**Customer Details**")
                st.write(f"Industry: {customer['industry']}")
                st.write(f"Company Size: {customer['company_size']}")
                st.write(f"Tenure: {customer['tenure_days']} days")

            with col2:
                st.markdown("**Revenue**")
                st.write(f"MRR: ${customer['current_mrr']:,.2f}")
                st.write(f"Plan Tier: {customer['plan_tier_numeric']}")
                st.write(f"Contract: {'Annual' if customer['is_annual_contract'] else 'Monthly'}")

            with col3:
                st.markdown("**Health Signals**")
                st.write(f"Days Inactive: {customer['days_since_last_usage']}")
                st.write(f"NPS Score: {customer['latest_nps_score']}")
                st.write(f"Risk Score: {customer['risk_score']:.1%}")


if __name__ == "__main__":
    main()
