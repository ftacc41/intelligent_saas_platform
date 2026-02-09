"""
Intelligent SaaS Analytics Platform - Main Streamlit App

This is the main entry point for the Streamlit application.
"""

import streamlit as st

st.set_page_config(
    page_title="Intelligent SaaS Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #6b7280;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f9fafb;
        border-radius: 0.5rem;
        padding: 1rem;
        border: 1px solid #e5e7eb;
    }
    .stMetric {
        background-color: #f9fafb;
        border-radius: 0.5rem;
        padding: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def main():
    """Main application."""
    # Sidebar
    with st.sidebar:
        st.image("https://img.icons8.com/fluency/96/combo-chart.png", width=60)
        st.title("SaaS Analytics")
        st.markdown("---")

        st.markdown("### Navigation")
        st.markdown(
            """
        Use the sidebar to navigate between:
        - **Churn Dashboard**: View churn predictions
        - **Ask Your Data**: Natural language Q&A
        - **Model Insights**: ML model details
        """
        )

        st.markdown("---")
        st.markdown("### Quick Stats")

        # Try to load quick stats
        try:
            import duckdb
            from pathlib import Path

            db_path = Path("data/warehouse/analytics.duckdb")
            if db_path.exists():
                conn = duckdb.connect(str(db_path), read_only=True)

                # Get counts
                stats = conn.execute(
                    """
                    SELECT
                        COUNT(*) as total,
                        SUM(CASE WHEN is_churned THEN 1 ELSE 0 END) as churned
                    FROM staging.stg_saas__customers
                """
                ).df()

                if not stats.empty:
                    st.metric("Total Customers", f"{stats['total'].iloc[0]:,}")
                    st.metric(
                        "Churn Rate",
                        f"{stats['churned'].iloc[0] / stats['total'].iloc[0]:.1%}",
                    )
                conn.close()
        except Exception:
            st.info("Run the data pipeline to see stats")

    # Main content
    st.markdown('<p class="main-header">Intelligent SaaS Analytics Platform</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">AI-powered analytics combining ML churn prediction and natural language Q&A</p>',
        unsafe_allow_html=True,
    )

    # Feature cards
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("### 📈 Churn Prediction")
        st.markdown(
            """
            ML-powered predictions identify customers at risk of churning.
            
            - **XGBoost & Logistic Regression** models
            - **50+ features** from usage, support, and revenue
            - **MLflow** experiment tracking
            
            👉 Go to **Churn Dashboard** →
            """
        )

    with col2:
        st.markdown("### 💬 Ask Your Data")
        st.markdown(
            """
            Natural language interface powered by RAG and LLMs.
            
            - Ask questions in **plain English**
            - Get answers with **metric definitions**
            - Powered by **Ollama + Llama 3**
            
            👉 Go to **Ask Your Data** →
            """
        )

    with col3:
        st.markdown("### 🔬 Model Insights")
        st.markdown(
            """
            Deep dive into model performance and features.
            
            - **Feature importance** analysis
            - **Model comparison** metrics
            - **Experiment history** from MLflow
            
            👉 Go to **Model Insights** →
            """
        )

    st.markdown("---")

    # Getting started
    st.markdown("## 🚀 Getting Started")

    st.markdown(
        """
    To use this platform, follow these steps:
    
    1. **Generate Data**: Run the data generation script
       ```bash
       python -m data_generation.generate_saas_data
       ```
    
    2. **Run dbt Models**: Build the data transformations
       ```bash
       cd dbt_project && dbt run
       ```
    
    3. **Train ML Model**: Train the churn prediction model
       ```bash
       python -m ml_pipeline.training.train
       ```
    
    4. **Index Knowledge Base**: Build the RAG index
       ```bash
       python -m rag_system.indexing.index_builder
       ```
    
    5. **(Optional) Install Ollama**: For full Q&A capabilities
       ```bash
       # Install Ollama from https://ollama.ai
       ollama pull llama3.1:8b
       ```
    """
    )

    st.markdown("---")

    # Architecture
    st.markdown("## 🏗️ Architecture")

    st.markdown(
        """
    ```
    ┌─────────────────────────────────────────────────────────────────┐
    │                    Data Generation (Python)                      │
    │                         Faker + NumPy                            │
    └────────────────────────────┬────────────────────────────────────┘
                                 │
                                 ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                      DuckDB Warehouse                            │
    │                   staging → intermediate → marts                 │
    └────────────────────────────┬────────────────────────────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
                    ▼                         ▼
    ┌───────────────────────────┐ ┌───────────────────────────┐
    │      ML Pipeline          │ │      RAG System           │
    │  scikit-learn + XGBoost   │ │  ChromaDB + Ollama        │
    │       MLflow              │ │  LangChain                │
    └─────────────┬─────────────┘ └─────────────┬─────────────┘
                  │                             │
                  └──────────────┬──────────────┘
                                 │
                                 ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                     Streamlit App                                │
    │          Churn Dashboard │ Q&A Chat │ Model Insights            │
    └─────────────────────────────────────────────────────────────────┘
    ```
    """
    )

    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style="text-align: center; color: #9ca3af; font-size: 0.875rem;">
        Built with dbt, DuckDB, scikit-learn, ChromaDB, Ollama, and Streamlit<br>
        Analytics Engineering Portfolio Project
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
