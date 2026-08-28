"""Phase 0 smoke tests: verify the scaffold configuration.

These are intentionally minimal — they confirm the backend foundation is sound
before feature work begins. More thorough tests arrive with each feature phase.
"""

from app.config.settings import Settings


def test_settings_expose_defaults():
    s = Settings()
    # Reasonable defaults for the local stack.
    assert s.ollama_base_url == "http://localhost:11434"
    assert s.ollama_model == "gemma:7b"
    assert s.neo4j_uri == "bolt://localhost:7687"
    assert s.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"
    assert 0 < s.default_top_k


def test_cors_origins_is_a_list():
    s = Settings()
    assert isinstance(s.cors_origins, list)
    # The dev frontend origin should be present by default.
    assert "http://localhost:5173" in s.cors_origins
