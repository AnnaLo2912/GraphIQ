"""Central configuration for GraphIQ.

Loads environment variables from a local ``.env`` file (never committed)
and exposes typed settings to the rest of the application.

Kept deliberately simple in Phase 0; more settings get added in later
phases (embeddings, Neo4j, retrieval defaults, etc.).
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load variables from ``backend/.env`` (never committed) using an explicit path
# so it is found regardless of the directory the process was started from.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _get(name: str, default: str) -> str:
    return os.getenv(name, default)


class Settings:
    """Typed accessor for configuration values read from the environment."""

    def __init__(self) -> None:
        # Groq (hosted LLM) — preferred for answer generation when a key is set.
        self.groq_api_key: str = _get("GROQ_API_KEY", "")
        self.groq_model: str = _get("GROQ_MODEL", "openai/gpt-oss-120b")
        self.groq_base_url: str = _get(
            "GROQ_BASE_URL", "https://api.groq.com/openai/v1"
        )

        # Ollama / local LLM (fallback when GROQ_API_KEY is unset)
        self.ollama_base_url: str = _get("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model: str = _get("OLLAMA_MODEL", "gemma3:4b")

        # Neo4j knowledge graph (AuraDB cloud URI like neo4j+s://...)
        self.neo4j_uri: str = _get("NEO4J_URI", "bolt://localhost:7687")
        self.neo4j_username: str = _get("NEO4J_USERNAME", "neo4j")
        self.neo4j_password: str = _get("NEO4J_PASSWORD", "")
        # Optional explicit database name (AuraDB exports NEO4J_DATABASE).
        # If unset, the driver uses the default database of the instance.
        self.neo4j_database: str | None = _get("NEO4J_DATABASE", "") or None

        # Embeddings
        self.embedding_model: str = _get(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        )
        self.embedding_dim: int = int(_get("EMBEDDING_DIM", "384"))

        # App / CORS
        cors = _get("CORS_ORIGINS", "http://localhost:5173")
        self.cors_origins: list[str] = [o.strip() for o in cors.split(",") if o.strip()]

        # Retrieval defaults (used from later phases)
        self.default_top_k: int = int(_get("DEFAULT_TOP_K", "5"))
        # Cap on entity-entity edges handed to generation / the API. Hub
        # entities (e.g. "RAG") can have 700+ edges, which would otherwise
        # blow up the prompt and the UI payload.
        self.max_graph_edges: int = int(_get("MAX_GRAPH_EDGES", "100"))

        # Chunking (Phase 3): chunk size in words and overlap between neighbours
        self.chunk_size_words: int = int(_get("CHUNK_SIZE_WORDS", "200"))
        self.chunk_overlap_words: int = int(_get("CHUNK_OVERLAP_WORDS", "50"))

        # Extraction (Phase 4): limit on chunks to process per run.
        # 0 means "all". Use a small number during development because calling
        # the local LLM on every chunk is slow.
        self.max_extract_chunks: int = int(_get("MAX_EXTRACT_CHUNKS", "0"))


# A single shared instance so every module reads the same values.
settings = Settings()
