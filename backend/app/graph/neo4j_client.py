"""Neo4j client wrapper for GraphIQ.

Wraps the official ``neo4j`` async driver behind a small, understandable API:

- open/close a driver connection to a Neo4j instance (local or AuraDB cloud)
- verify connectivity
- run any Cypher query with parameters and get results back as plain dicts

This keeps the rest of the codebase free of low-level driver plumbing, and it is
the single place we manage the connection. GraphRAG graph building/retrieval
(built in later phases) will call ``run_query``.
"""

from __future__ import annotations

import logging
from typing import Any

from neo4j import AsyncDriver, AsyncGraphDatabase

logger = logging.getLogger("graphiq.neo4j")


class Neo4jClient:
    """Async wrapper around the Neo4j driver."""

    def __init__(
        self,
        uri: str,
        username: str,
        password: str,
        database: str | None = None,
    ) -> None:
        self.uri = uri
        self.username = username
        self.password = password
        self.database = database
        self._driver: AsyncDriver | None = None

    @property
    def connected(self) -> bool:
        """True once a driver has been created (does not guarantee the DB is up)."""
        return self._driver is not None

    async def connect(self) -> None:
        """Create the driver. Call once at startup."""
        if self._driver is not None:
            return
        self._driver = AsyncGraphDatabase.driver(
            self.uri,
            auth=(self.username, self.password),
        )
        logger.info("Neo4j driver created for %s", self.uri)
        if not await self.verify_connectivity():
            logger.warning("Neo4j driver created but connectivity NOT verified")
            # Keep the driver; callers can retry later.

    async def close(self) -> None:
        """Close the driver and release resources."""
        if self._driver is not None:
            await self._driver.close()
            self._driver = None
            logger.info("Neo4j driver closed")

    async def verify_connectivity(self) -> bool:
        """Return True if the database can be reached with current credentials."""
        if self._driver is None:
            return False
        try:
            await self._driver.verify_connectivity()
            return True
        except Exception as exc:  # pragma: no cover - depends on external service
            logger.warning("Neo4j connectivity check failed: %s", exc)
            return False

    def _session_kwargs(self) -> dict[str, Any]:
        kwargs: dict[str, Any] = {}
        if self.database:
            kwargs["database"] = self.database
        return kwargs

    async def run_query(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Run a Cypher query and return the records as a list of dicts."""
        if self._driver is None:
            raise RuntimeError("Neo4j client is not connected. Call connect() first.")
        params = params or {}
        results: list[dict[str, Any]] = []
        async with self._driver.session(**self._session_kwargs()) as session:
            result = await session.run(query, **params)
            async for record in result:
                results.append(dict(record))
        return results

    async def run_write(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Run a Cypher write (or arbitrary) query inside a write transaction."""
        if self._driver is None:
            raise RuntimeError("Neo4j client is not connected. Call connect() first.")
        params = params or {}
        async with self._driver.session(**self._session_kwargs()) as session:
            return await session.execute_write(lambda tx: self._collect_tx(tx, query, params))

    @staticmethod
    async def _collect_tx(tx, query: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        result = await tx.run(query, **params)
        records = await result.data()
        # result.data() returns list[dict] already; coerce keys to str.
        return [dict(record) for record in records]
