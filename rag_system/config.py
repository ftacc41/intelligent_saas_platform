"""
RAG System Configuration.
"""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class RAGConfig:
    """Configuration for the RAG system."""

    # Paths
    knowledge_base_dir: Path = field(
        default_factory=lambda: Path("rag_system/knowledge_base")
    )
    chroma_persist_dir: Path = field(
        default_factory=lambda: Path("rag_system/chroma_db")
    )
    database_path: Path = field(
        default_factory=lambda: Path("data/warehouse/analytics.duckdb")
    )

    # Embedding model
    embedding_model: str = "all-MiniLM-L6-v2"

    # LLM settings
    ollama_model: str = "llama3.1:8b"
    ollama_base_url: str = "http://localhost:11434"

    # Chunking settings
    chunk_size: int = 500
    chunk_overlap: int = 50

    # Retrieval settings
    top_k: int = 5
    
    # Collection name
    collection_name: str = "saas_analytics_kb"

    def __post_init__(self):
        """Ensure directories exist."""
        self.knowledge_base_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
