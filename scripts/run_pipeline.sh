#!/bin/bash

# =============================================================================
# Intelligent SaaS Analytics Platform - Full Pipeline Runner
# =============================================================================
# This script runs the complete data pipeline from data generation to app launch.
# Usage: ./scripts/run_pipeline.sh
# =============================================================================

set -e  # Exit on error

echo "=============================================="
echo "Intelligent SaaS Analytics Platform"
echo "=============================================="
echo ""

# Check if we're in the right directory
if [ ! -f "requirements.txt" ]; then
    echo "Error: Please run this script from the project root directory"
    exit 1
fi

# Step 1: Generate synthetic data
echo "[1/5] Generating synthetic SaaS data..."
python -m data_generation.generate_saas_data
echo "✓ Data generation complete"
echo ""

# Step 2: Run dbt models
echo "[2/5] Running dbt transformations..."
cd dbt_project

# Install packages if needed
if [ ! -d "dbt_packages" ]; then
    echo "  Installing dbt packages..."
    dbt deps
fi

dbt run
echo "✓ dbt models complete"

# Run tests
echo ""
echo "[3/5] Running dbt tests..."
dbt test || echo "⚠ Some tests failed (check output above)"
echo "✓ dbt tests complete"

cd ..
echo ""

# Step 4: Train ML model
echo "[4/5] Training churn prediction model..."
python -m ml_pipeline.training.train
echo "✓ Model training complete"
echo ""

# Step 5: Index knowledge base
echo "[5/5] Indexing knowledge base for RAG..."
python -m rag_system.indexing.index_builder
echo "✓ Knowledge base indexed"
echo ""

echo "=============================================="
echo "Pipeline Complete!"
echo "=============================================="
echo ""
echo "To launch the Streamlit app, run:"
echo "  streamlit run app/streamlit_app.py"
echo ""
echo "For full Q&A capabilities, install Ollama:"
echo "  1. Visit https://ollama.ai"
echo "  2. Run: ollama pull llama3.1:8b"
echo ""
