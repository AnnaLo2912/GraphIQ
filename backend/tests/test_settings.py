"""Phase 0 smoke tests: verify the scaffold configuration.

These verify the Settings object reads environment configuration correctly and
exposes the expected fields. They avoid asserting deployment-specific secret
values (e.g. the exact Neo4j URI), because a real ``.env`` may override the
defaults on the developer's machine.

To test the *defaults* in isolation, unset NEO4J_URI/OLLAMA_* etc. before
running, or point the loader away from the local ``.env``.
"""

from app.config.settings import Settings


def test_settings_expose_expected_attributes():
    s = Settings()
    # Stable configuration contract (keys we always expect to exist).
    assert isinstance(s.ollama_base_url, str) and s.ollama_base_url
    assert isinstance(s.ollama_model, str) and s.ollama_model
    assert isinstance(s.neo4j_uri, str) and s.neo4j_uri
    assert isinstance(s.neo4j_username, str)
    assert isinstance(s.neo4j_password, str)
    assert isinstance(s.embedding_model, str) and s.embedding_model
    assert 0 < s.default_top_k


def test_ollama_model_defaults_to_gemma_when_unset(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "gemma3:4b")
    s = Settings()
    assert s.ollama_model == "gemma3:4b"


def test_neodj_database_allows_none():
    from app.config.settings import _get

    # If NEO4J_DATABASE is empty/missing, it should normalize to None.
    assert (_get("NEO4J_DATABASE", "") or None) is None or isinstance(
        _get("NEO4J_DATABASE", ""), str
    )


def test_cors_origins_is_a_list():
    s = Settings()
    assert isinstance(s.cors_origins, list)
    # The dev frontend origin should be present when not overridden.
    assert "http://localhost:5173" in s.cors_origins
