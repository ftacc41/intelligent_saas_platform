"""
Analytics Q&A Chain.

Combines retrieval and generation for answering questions about
SaaS metrics and analytics.
"""

from typing import Optional

import duckdb
from loguru import logger

from rag_system.config import RAGConfig
from rag_system.indexing.index_builder import KnowledgeBaseIndexer


class AnalyticsQAChain:
    """Q&A chain for analytics questions."""

    def __init__(self, config: Optional[RAGConfig] = None):
        """Initialize the QA chain."""
        self.config = config or RAGConfig()
        self.indexer = KnowledgeBaseIndexer(config)
        self.indexer.initialize()
        self._ollama_available = None

    def _check_ollama(self) -> bool:
        """Check if Ollama is available."""
        if self._ollama_available is not None:
            return self._ollama_available

        try:
            import ollama

            ollama.list()
            self._ollama_available = True
            logger.info("Ollama is available")
        except Exception as e:
            logger.warning(f"Ollama not available: {e}")
            self._ollama_available = False

        return self._ollama_available

    def _get_context(self, query: str) -> str:
        """Retrieve relevant context for a query."""
        results = self.indexer.search(query, n_results=self.config.top_k)

        if not results:
            return "No relevant information found in the knowledge base."

        context_parts = []
        for i, result in enumerate(results):
            context_parts.append(f"--- Source {i+1} ---\n{result['content']}")

        return "\n\n".join(context_parts)

    def _get_data_context(self, query: str) -> Optional[str]:
        """Get real data context if the query asks for current values or specific metrics."""
        # Keywords that suggest the user wants actual data
        data_keywords = [
            "current",
            "now",
            "today",
            "latest",
            "how much",
            "how many",
            "total",
            "what is our",
            "what's our",
            "what is my",
            "what's my",
            "show me",
            "by segment",
            "each segment",
            "for each segment",
            "per segment",
            "lifetime",
            "lifetime value",
            "customer value",
            "ltv",
            "clv",
        ]

        query_lower = query.lower()
        needs_data = any(kw in query_lower for kw in data_keywords)

        if not needs_data:
            return None

        try:
            conn = duckdb.connect(str(self.config.database_path), read_only=True)

            # Check if this is an LTV/CLV by segment question
            ltv_keywords = ["lifetime", "lifetime value", "customer value", "ltv", "clv", "segment"]
            is_ltv_segment = any(kw in query_lower for kw in ltv_keywords)

            if is_ltv_segment:
                data_context = self._get_ltv_by_segment(conn)
                conn.close()
                return data_context

            # Get latest monthly metrics
            metrics_query = """
                SELECT * FROM marts.fct_monthly_metrics
                ORDER BY month_start DESC
                LIMIT 1
            """
            metrics = conn.execute(metrics_query).df()

            if metrics.empty:
                conn.close()
                return None

            latest = metrics.iloc[0]

            # Get customer counts
            customer_query = """
                SELECT
                    COUNT(*) as total_customers,
                    SUM(CASE WHEN is_churned THEN 1 ELSE 0 END) as churned_customers,
                    SUM(CASE WHEN NOT is_churned THEN 1 ELSE 0 END) as active_customers
                FROM marts.dim_customers
            """
            customers = conn.execute(customer_query).df().iloc[0]

            conn.close()

            data_context = f"""
--- Current Data (as of {latest['month_start']}) ---
MRR: ${latest['ending_mrr']:,.2f}
ARR: ${latest['ending_arr']:,.2f}
Active Customers: {customers['active_customers']:,}
Net Revenue Retention: {latest['net_revenue_retention']:.1%}
Customer Churn Rate: {latest['customer_churn_rate']:.1%}
Quick Ratio: {latest['quick_ratio']:.2f}
New MRR this month: ${latest['new_mrr']:,.2f}
Expansion MRR: ${latest['expansion_mrr']:,.2f}
Churned MRR: ${latest['churned_mrr']:,.2f}
"""
            return data_context

        except Exception as e:
            logger.warning(f"Could not fetch data context: {e}")
            return None

    def _get_ltv_by_segment(self, conn: duckdb.DuckDBPyConnection) -> str:
        """Fetch Customer Lifetime Value (total_revenue_lifetime) by multiple segments."""
        segments_data = []

        # LTV by Industry
        try:
            industry_ltv = conn.execute("""
                SELECT
                    industry as segment,
                    'Industry' as segment_type,
                    COUNT(*) as customers,
                    ROUND(AVG(total_revenue_lifetime), 2) as avg_ltv,
                    ROUND(SUM(total_revenue_lifetime), 2) as total_ltv
                FROM marts.dim_customers
                GROUP BY industry
                ORDER BY avg_ltv DESC
            """).df()
            if not industry_ltv.empty:
                segments_data.append(("Industry", industry_ltv))
        except Exception as e:
            logger.warning(f"Industry LTV query failed: {e}")

        # LTV by Company Size
        try:
            size_ltv = conn.execute("""
                SELECT
                    company_size as segment,
                    'Company Size' as segment_type,
                    COUNT(*) as customers,
                    ROUND(AVG(total_revenue_lifetime), 2) as avg_ltv,
                    ROUND(SUM(total_revenue_lifetime), 2) as total_ltv
                FROM marts.dim_customers
                GROUP BY company_size
                ORDER BY avg_ltv DESC
            """).df()
            if not size_ltv.empty:
                segments_data.append(("Company Size", size_ltv))
        except Exception as e:
            logger.warning(f"Company size LTV query failed: {e}")

        # LTV by Plan
        try:
            plan_ltv = conn.execute("""
                SELECT
                    current_plan as segment,
                    'Plan' as segment_type,
                    COUNT(*) as customers,
                    ROUND(AVG(total_revenue_lifetime), 2) as avg_ltv,
                    ROUND(SUM(total_revenue_lifetime), 2) as total_ltv
                FROM marts.dim_customers
                WHERE current_plan IS NOT NULL
                GROUP BY current_plan
                ORDER BY avg_ltv DESC
            """).df()
            if not plan_ltv.empty:
                segments_data.append(("Plan", plan_ltv))
        except Exception as e:
            logger.warning(f"Plan LTV query failed: {e}")

        if not segments_data:
            return "--- Customer Lifetime Value by Segment ---\nNo segment data available."

        result_parts = ["--- Customer Lifetime Value (LTV) by Segment ---\n"]
        result_parts.append("LTV = total_revenue_lifetime (sum of all invoices paid per customer)\n")

        for segment_name, df in segments_data:
            result_parts.append(f"\n**By {segment_name}:**")
            result_parts.append(f"| Segment | Customers | Avg LTV | Total LTV |")
            result_parts.append("|---------|-----------|---------|-----------|")
            for _, row in df.iterrows():
                result_parts.append(
                    f"| {row['segment']} | {int(row['customers'])} | "
                    f"${row['avg_ltv']:,.2f} | ${row['total_ltv']:,.2f} |"
                )

        return "\n".join(result_parts)

    def _build_prompt(self, query: str, context: str, data_context: Optional[str] = None) -> str:
        """Build the prompt for the LLM."""
        system_prompt = """You are a helpful SaaS analytics assistant. You help users understand 
business metrics, customer data, and analytics insights.

GUIDELINES:
1. Answer based on the provided context
2. If the answer isn't in the context, say so clearly
3. When discussing metrics, include their definitions
4. Be concise but thorough
5. Use bullet points for clarity when listing multiple items
6. Format numbers with proper formatting (e.g., $1,234.56 for currency, 12.5% for percentages)
"""

        user_prompt = f"""CONTEXT FROM KNOWLEDGE BASE:
{context}
"""

        if data_context:
            user_prompt += f"""
{data_context}
"""

        user_prompt += f"""
USER QUESTION: {query}

Please provide a helpful answer based on the context above."""

        return system_prompt, user_prompt

    def answer(self, query: str) -> dict:
        """Answer a question using RAG."""
        logger.info(f"Processing query: {query}")

        # Get knowledge base context
        kb_context = self._get_context(query)

        # Get data context if needed
        data_context = self._get_data_context(query)

        # Build prompt
        system_prompt, user_prompt = self._build_prompt(query, kb_context, data_context)

        # Try to use Ollama for generation
        if self._check_ollama():
            try:
                import ollama

                response = ollama.chat(
                    model=self.config.ollama_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                answer = response["message"]["content"]
                source = "ollama"
            except Exception as e:
                logger.error(f"Ollama generation failed: {e}")
                answer = self._fallback_answer(query, kb_context, data_context)
                source = "fallback"
        else:
            answer = self._fallback_answer(query, kb_context, data_context)
            source = "fallback"

        # Get sources from search results
        search_results = self.indexer.search(query, n_results=3)
        sources = [
            {"id": r["id"], "type": r["metadata"].get("type", "unknown")}
            for r in search_results
        ]

        return {
            "query": query,
            "answer": answer,
            "sources": sources,
            "generation_source": source,
        }

    def _fallback_answer(
        self, query: str, kb_context: str, data_context: Optional[str]
    ) -> str:
        """Provide a fallback answer when LLM is not available."""
        answer_parts = []

        # Data context (e.g. LTV by segment) directly answers the question - lead with it
        if data_context:
            answer_parts.append(data_context.strip())

        # Add KB definition if relevant and we don't have overlapping content
        if "No relevant information" not in kb_context:
            first_source = kb_context.split("--- Source 2 ---")[0] if "--- Source 2 ---" in kb_context else kb_context
            first_source = first_source.replace("--- Source 1 ---\n", "").strip()
            # Only add KB context if we don't already have rich data, or add as definition
            if not data_context:
                answer_parts.append("Based on the knowledge base:\n" + first_source)
            elif "Customer Lifetime Value" in first_source or "lifetime" in first_source.lower():
                answer_parts.append("**Definition:**\n" + first_source)

        answer_parts.append(
            "\n*Note: Full LLM-powered answers require Ollama. "
            "Run `ollama pull llama3.1:8b` for enhanced responses.*"
        )

        return "\n\n".join(p for p in answer_parts if p)


def main():
    """Interactive Q&A session."""
    from rich.console import Console
    from rich.prompt import Prompt

    console = Console()

    console.print("\n[bold blue]Analytics Q&A Assistant[/bold blue]")
    console.print("[dim]Ask questions about SaaS metrics and analytics.[/dim]")
    console.print("[dim]Type 'quit' to exit.[/dim]\n")

    qa = AnalyticsQAChain()

    while True:
        query = Prompt.ask("\n[bold]Your question[/bold]")

        if query.lower() in ["quit", "exit", "q"]:
            break

        result = qa.answer(query)

        console.print(f"\n[bold green]Answer:[/bold green]")
        console.print(result["answer"])

        console.print(f"\n[dim]Sources: {', '.join(s['id'] for s in result['sources'])}[/dim]")


if __name__ == "__main__":
    main()
