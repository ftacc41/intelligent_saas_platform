# Intelligent SaaS Analytics Platform

An end-to-end analytics platform combining traditional analytics engineering with machine learning and LLM capabilities. This project demonstrates the modern "AI-augmented analytics engineer" skillset.

**[Repository](https://github.com/ftacc41/intelligent_saas_platform)** · ftacc41/intelligent_saas_platform

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![dbt](https://img.shields.io/badge/dbt-1.7+-orange)
![License](https://img.shields.io/badge/License-MIT-green)

## 🎯 What This Project Demonstrates

| Capability | Technologies | What It Shows |
|------------|--------------|---------------|
| **Analytics Engineering** | dbt, DuckDB, SQL | 4-layer data modeling, testing, documentation |
| **Machine Learning** | scikit-learn, XGBoost, MLflow | Churn prediction with experiment tracking |
| **LLM/RAG** | ChromaDB, Ollama, LangChain | Natural language Q&A over metrics |
| **Data Apps** | Streamlit | Interactive dashboards and chat interface |

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           INTELLIGENT SAAS PLATFORM                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                   │
│  │   Raw Data   │    │   Feature    │    │     ML       │                   │
│  │  Generation  │───▶│    Store     │───▶│   Pipeline   │                   │
│  │   (Python)   │    │    (dbt)     │    │ (scikit-learn)│                  │
│  └──────────────┘    └──────────────┘    └──────────────┘                   │
│         │                   │                   │                            │
│         ▼                   ▼                   ▼                            │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                   │
│  │   DuckDB     │    │   MLflow     │    │   Churn      │                   │
│  │  Warehouse   │    │  Tracking    │    │ Predictions  │                   │
│  └──────────────┘    └──────────────┘    └──────────────┘                   │
│         │                                       │                            │
│         ▼                                       ▼                            │
│  ┌──────────────────────────────────────────────────────┐                   │
│  │                    RAG System                         │                   │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐      │                   │
│  │  │  Metrics   │  │  ChromaDB  │  │   Ollama   │      │                   │
│  │  │   Docs     │─▶│  Vectors   │─▶│   LLM      │      │                   │
│  │  └────────────┘  └────────────┘  └────────────┘      │                   │
│  └──────────────────────────────────────────────────────┘                   │
│                              │                                               │
│                              ▼                                               │
│  ┌──────────────────────────────────────────────────────┐                   │
│  │                  Streamlit App                        │                   │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐      │                   │
│  │  │   Churn    │  │    Q&A     │  │   Model    │      │                   │
│  │  │ Dashboard  │  │    Chat    │  │  Insights  │      │                   │
│  │  └────────────┘  └────────────┘  └────────────┘      │                   │
│  └──────────────────────────────────────────────────────┘                   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- (Optional) [Ollama](https://ollama.ai) for full LLM capabilities

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd analytics_project_3

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Run the Pipeline

```bash
# 1. Generate synthetic SaaS data
python -m data_generation.generate_saas_data

# 2. Install dbt packages and run models
cd dbt_project
dbt deps
dbt run
dbt test
cd ..

# 3. Train the churn prediction model
python -m ml_pipeline.training.train

# 4. Index the knowledge base for RAG
python -m rag_system.indexing.index_builder

# 5. (Optional) Install Ollama for full LLM Q&A
# Visit https://ollama.ai to install, then:
ollama pull llama3.1:8b

# 6. Launch the Streamlit app
streamlit run app/streamlit_app.py
```

## 📊 Features

### 1. Churn Prediction Dashboard

![Churn Dashboard](screenshots/churn.png)

ML-powered predictions identify customers at risk of churning:

- **Risk scoring** for all active customers
- **High-risk customer identification** with actionable details
- **Trend analysis** of churn rates over time
- **Customer lookup** for individual risk assessment

### 2. Ask Your Data (RAG Q&A)

![Ask Your Data](screenshots/ask_data.png)

Natural language interface for analytics questions:

- Ask questions like "What is MRR?" or "Explain Net Revenue Retention"
- Get answers with **metric definitions** and context
- Powered by **ChromaDB** for retrieval and **Ollama** for generation
- Falls back to knowledge base excerpts if LLM unavailable

### 3. Model Insights

![Model Performance](screenshots/model_performance.png)

Deep dive into ML model performance:

- **Feature importance** analysis
- **Model parameters** and configuration
- **Experiment history** from MLflow
- **Performance metrics** (AUC, Precision, Recall)

## 📁 Project Structure

```
analytics_project_3/
├── data_generation/           # Synthetic data generation
│   ├── generate_saas_data.py  # Main generator
│   └── config.py              # Generation parameters
│
├── dbt_project/               # dbt transformation layer
│   ├── models/
│   │   ├── staging/           # Source cleaning (stg_*)
│   │   ├── intermediate/      # Business logic (int_*)
│   │   └── marts/
│   │       ├── core/          # Analytics tables (dim_*, fct_*)
│   │       └── ml/            # Feature store (ml_*)
│   └── tests/
│
├── ml_pipeline/               # Machine learning
│   ├── training/
│   │   └── train.py           # Model training with MLflow
│   ├── prediction/
│   │   └── predict.py         # Batch scoring
│   └── config.py
│
├── rag_system/                # RAG for Q&A
│   ├── knowledge_base/
│   │   ├── metrics/           # Metric definitions
│   │   └── glossary/          # Business terms
│   ├── indexing/
│   │   └── index_builder.py   # Vector index creation
│   └── generation/
│       └── qa_chain.py        # LLM response generation
│
├── app/                       # Streamlit application
│   ├── streamlit_app.py       # Main app
│   └── pages/
│       ├── 1_📈_Churn_Dashboard.py
│       ├── 2_💬_Ask_Your_Data.py
│       └── 3_🔬_Model_Insights.py
│
├── data/
│   ├── raw/                   # Generated CSVs
│   └── warehouse/             # DuckDB database
│
├── mlflow/                    # MLflow artifacts
└── requirements.txt
```

## 🧮 Data Model

### Synthetic Data

| Table | Description | Rows |
|-------|-------------|------|
| `customers` | Customer master data | ~1,500 |
| `subscriptions` | Subscription lifecycle | ~1,500 |
| `subscription_events` | MRR movements | ~5,000 |
| `product_usage` | Weekly usage metrics | ~50,000 |
| `support_tickets` | Support interactions | ~6,000 |
| `nps_surveys` | Customer feedback | ~3,000 |
| `invoices` | Billing data | ~25,000 |

### dbt Models

| Layer | Models | Purpose |
|-------|--------|---------|
| Staging | 7 models | Source cleaning, type casting |
| Intermediate | 4 models | Metric aggregation per customer |
| Marts/Core | 3 models | Dimensional models for analytics |
| Marts/ML | 2 models | Feature store for ML |

## 🤖 ML Pipeline

### Features (50+)

- **Usage**: logins, features used, session duration, API calls
- **Support**: ticket counts, escalations, resolution time
- **Sentiment**: NPS scores, detractor status
- **Revenue**: MRR, payment behavior, contract type
- **Derived**: engagement score, risk score

### Models

- **Logistic Regression**: Interpretable baseline
- **XGBoost**: Gradient boosting for performance

### Experiment Tracking

All experiments logged to MLflow with:
- Hyperparameters
- Evaluation metrics (AUC, Precision, Recall, F1)
- Feature importance
- Model artifacts

## 💬 RAG System

### Knowledge Base

- **Metric definitions**: 15+ SaaS metrics with formulas
- **Business glossary**: 30+ terms with context
- **Extensible**: Add YAML files to expand coverage

### Tech Stack

- **Embeddings**: sentence-transformers (all-MiniLM-L6-v2)
- **Vector Store**: ChromaDB (persistent)
- **LLM**: Ollama with Llama 3.1 8B (runs locally, free)

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| Data Warehouse | DuckDB |
| Transformation | dbt-core + dbt-duckdb |
| ML Framework | scikit-learn, XGBoost |
| Experiment Tracking | MLflow |
| Vector Database | ChromaDB |
| LLM | Ollama (Llama 3.1) |
| App Framework | Streamlit |
| Data Generation | Faker, NumPy, Pandas |

## 📈 Key Metrics Tracked

- **MRR/ARR**: Monthly/Annual Recurring Revenue
- **Churn Rate**: Customer and revenue churn
- **NRR**: Net Revenue Retention
- **Quick Ratio**: Growth efficiency
- **NPS**: Net Promoter Score
- **Engagement Score**: Composite usage metric

## 🧪 Testing

```bash
# Run dbt tests
cd dbt_project
dbt test

# Run Python tests
pytest tests/
```

## 📝 Development

See `.cursorrules` for coding standards and best practices.

```bash
# Format code
black .
ruff check . --fix

# Type checking
mypy ml_pipeline/
```

## 📄 License

MIT License - See LICENSE file for details.

## 🔗 Related Projects

This is the third project in an analytics engineering portfolio series:

1. **E-Commerce Analytics Pipeline**: dbt + Airflow + PostgreSQL + Metabase
2. **SaaS Analytics & Data Quality**: dbt + DuckDB + Looker Studio + 120+ tests
3. **Intelligent SaaS Platform** (this project): ML + RAG + Streamlit

---

**Built with** dbt, DuckDB, scikit-learn, MLflow, ChromaDB, Ollama, and Streamlit
