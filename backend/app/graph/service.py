"""Small factory helpers to obtain a configured Neo4j client.

Centralises building a client from the app settings so routes, scripts, and
tests all construct it the same way.
"""

from __future__ import annotations

from app.config.settings import settings

from .neo4j_client import Neo4jClient


def build_client(
    uri: str | None = None,
    username: str | None = None,
    password: str | None = None,
    database: str | None = None,
) -> Neo4jClient:
    """Build a Neo4jClient, defaulting to the values from app settings."""
    return Neo4jClient(
        uri=uri or settings.neo4j_uri,
        username=username or settings.neo4j_username,
        password=password if password is not None else settings.neo4j_password,
        database=database if database is not None else settings.neo4j_database,
    )
