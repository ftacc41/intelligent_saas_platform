"""
Knowledge Base Indexer.

Loads documents from the knowledge base and creates a vector index
for semantic search and retrieval.
"""

from pathlib import Path
from typing import Optional

import chromadb
import yaml
from chromadb.utils import embedding_functions
from loguru import logger

from rag_system.config import RAGConfig


class KnowledgeBaseIndexer:
    """Builds and manages the vector index for RAG."""

    def __init__(self, config: Optional[RAGConfig] = None):
        """Initialize the indexer."""
        self.config = config or RAGConfig()
        self.client: Optional[chromadb.PersistentClient] = None
        self.collection = None
        self.embedding_fn = None

    def initialize(self) -> None:
        """Initialize ChromaDB client and embedding function."""
        logger.info(f"Initializing ChromaDB at {self.config.chroma_persist_dir}")

        # Create embedding function
        self.embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=self.config.embedding_model
        )

        # Create persistent client
        self.client = chromadb.PersistentClient(
            path=str(self.config.chroma_persist_dir)
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=self.config.collection_name,
            embedding_function=self.embedding_fn,
            metadata={"description": "SaaS Analytics Knowledge Base"},
        )

        logger.info(f"Collection '{self.config.collection_name}' ready")

    def load_yaml_documents(self, filepath: Path) -> list[dict]:
        """Load and parse a YAML document into chunks."""
        with open(filepath) as f:
            data = yaml.safe_load(f)

        documents = []

        # Handle metrics format
        if "metrics" in data:
            for metric in data["metrics"]:
                doc = self._format_metric_doc(metric)
                documents.append(
                    {
                        "id": f"metric_{metric['name']}",
                        "content": doc,
                        "metadata": {
                            "type": "metric",
                            "name": metric["name"],
                            "category": metric.get("category", ""),
                            "source": str(filepath),
                        },
                    }
                )

        # Handle glossary format
        if "terms" in data:
            for term in data["terms"]:
                doc = self._format_term_doc(term)
                documents.append(
                    {
                        "id": f"term_{term['term'].lower().replace(' ', '_')}",
                        "content": doc,
                        "metadata": {
                            "type": "glossary",
                            "term": term["term"],
                            "source": str(filepath),
                        },
                    }
                )

        return documents

    def _format_metric_doc(self, metric: dict) -> str:
        """Format a metric definition as a text document."""
        parts = [
            f"Metric: {metric.get('display_name', metric['name'])}",
            f"\nDefinition: {metric.get('definition', '').strip()}",
        ]

        if "calculation" in metric:
            parts.append(f"\nCalculation: {metric['calculation']}")

        if "unit" in metric:
            parts.append(f"\nUnit: {metric['unit']}")

        if "interpretation" in metric:
            parts.append(f"\nInterpretation: {metric['interpretation'].strip()}")

        if "good_values" in metric:
            parts.append(f"\nBenchmarks: {metric['good_values']}")

        if "related_metrics" in metric:
            parts.append(f"\nRelated metrics: {', '.join(metric['related_metrics'])}")

        return "".join(parts)

    def _format_term_doc(self, term: dict) -> str:
        """Format a glossary term as a text document."""
        parts = [f"Term: {term['term']}"]

        if "full_name" in term:
            parts.append(f" ({term['full_name']})")

        parts.append(f"\nDefinition: {term.get('definition', '').strip()}")

        if "context" in term:
            parts.append(f"\nContext: {term['context']}")

        if "examples" in term:
            parts.append(f"\nExamples: {', '.join(term['examples'])}")

        if "related_terms" in term:
            parts.append(f"\nRelated terms: {', '.join(term['related_terms'])}")

        return "".join(parts)

    def index_knowledge_base(self) -> int:
        """Index all documents from the knowledge base."""
        if self.collection is None:
            self.initialize()

        all_documents = []

        # Find all YAML files in knowledge base
        kb_path = self.config.knowledge_base_dir
        yaml_files = list(kb_path.glob("**/*.yml")) + list(kb_path.glob("**/*.yaml"))

        logger.info(f"Found {len(yaml_files)} YAML files to index")

        for filepath in yaml_files:
            logger.info(f"Processing {filepath}")
            docs = self.load_yaml_documents(filepath)
            all_documents.extend(docs)
            logger.info(f"  Extracted {len(docs)} documents")

        if not all_documents:
            logger.warning("No documents found to index")
            return 0

        # Clear existing documents
        try:
            existing = self.collection.get()
            if existing["ids"]:
                self.collection.delete(ids=existing["ids"])
                logger.info(f"Cleared {len(existing['ids'])} existing documents")
        except Exception:
            pass

        # Add documents to collection
        self.collection.add(
            ids=[doc["id"] for doc in all_documents],
            documents=[doc["content"] for doc in all_documents],
            metadatas=[doc["metadata"] for doc in all_documents],
        )

        logger.info(f"Indexed {len(all_documents)} documents")
        return len(all_documents)

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        """Search the knowledge base."""
        if self.collection is None:
            self.initialize()

        results = self.collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        # Format results
        formatted = []
        for i in range(len(results["ids"][0])):
            formatted.append(
                {
                    "id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                }
            )

        return formatted


def main():
    """Main entry point for indexing."""
    from rich.console import Console

    console = Console()

    console.print("\n[bold blue]Knowledge Base Indexer[/bold blue]\n")

    indexer = KnowledgeBaseIndexer()
    num_docs = indexer.index_knowledge_base()

    console.print(f"\n[bold green]Indexed {num_docs} documents![/bold green]")

    # Test search
    console.print("\n[bold]Testing search...[/bold]")
    results = indexer.search("What is MRR?", n_results=3)

    for i, result in enumerate(results):
        console.print(f"\n[bold]Result {i+1}:[/bold]")
        console.print(f"  ID: {result['id']}")
        console.print(f"  Distance: {result['distance']:.4f}")
        console.print(f"  Content: {result['content'][:200]}...")


if __name__ == "__main__":
    main()
