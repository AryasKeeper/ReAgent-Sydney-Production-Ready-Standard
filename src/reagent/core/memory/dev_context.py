"""Development context provider - optional integration component.

This module is conditionally enabled to avoid import-time errors and to keep
developer workflows fast. It surfaces project development decisions and
patterns via the CipherMemoryProvider for autonomous coding assistance.
"""

import os
from dataclasses import dataclass
from typing import List, Dict

# Only import when explicitly enabled to avoid unnecessary dependencies during fast unit runs
_INTEGRATION_ENABLED = bool(os.getenv("REAGENT_INTEGRATION_TESTS") or os.getenv("REAGENT_DEV_CONTEXT"))

if _INTEGRATION_ENABLED:
    from .cipher_provider import CipherMemoryProvider  # type: ignore[attr-defined]
else:
    CipherMemoryProvider = None  # type: ignore[assignment]

# Development memory collections
DEV_COLLECTIONS: Dict[str, str] = {
    "architecture": "System design decisions and rationale",
    "patterns": "Code patterns and best practices",
    "bugs": "Bug fixes and solutions",
    "reviews": "Code review feedback and standards",
    "coordination": "Agent orchestration patterns",
    "migrations": "Technology migration decisions",
    "performance": "Optimization decisions and benchmarks",
}


@dataclass
class DevContext:
    """Development context record."""
    content: str
    collection: str
    relevance_score: float
    created_by: str
    timestamp: str


class DevContextProvider:
    """Provides autonomous development context for coding assistants."""

    def __init__(self, cipher_provider: "CipherMemoryProvider"):
        if not _INTEGRATION_ENABLED:
            raise RuntimeError(
                "DevContextProvider requires REAGENT_INTEGRATION_TESTS=1 or REAGENT_DEV_CONTEXT=1"
            )
        if cipher_provider is None:
            raise ValueError("cipher_provider is required")
        self.cipher: CipherMemoryProvider = cipher_provider  # type: ignore[assignment]
        self.context_cache: Dict[str, List[DevContext]] = {}

    def get_relevant_context(self, task_description: str, limit: int = 10) -> List[DevContext]:
        """Get relevant development context for current coding task, searching across collections."""
        contexts: List[DevContext] = []

        for collection in DEV_COLLECTIONS.keys():
            try:
                memories = self.cipher.search(
                    query=task_description,
                    collection=collection,
                    limit=3,
                )
                for memory in memories:
                    contexts.append(
                        DevContext(
                            content=memory.get("content", ""),
                            collection=memory.get("collection", collection),
                            relevance_score=float(memory.get("score") or 0.0),
                            created_by=str(memory.get("created_by_agent") or "unknown"),
                            timestamp=str(memory.get("created_at") or ""),
                        )
                    )
            except Exception:
                # Skip failed collections to keep best-effort behavior
                continue

        contexts.sort(key=lambda x: x.relevance_score or 0.0, reverse=True)
        return contexts[:limit]

    def store_decision(self, decision: str, rationale: str, category: str, agent: str = "dev-team") -> str:
        """Store development decision for future context."""
        if category not in DEV_COLLECTIONS:
            # Default to patterns if unknown
            category = "patterns"

        content = f"Decision: {decision}\n\nRationale: {rationale}"

        result = self.cipher.store(
            collection=category,
            content=content,
            tags=["decision", "dev-context", category],
            created_by_agent=agent,
        )
        return str(result["id"])

    def seed_project_context(self) -> None:
        """Seed initial project context helpful for ReAgent."""
        contexts = [
            {
                "collection": "migrations",
                "content": (
                    "Migration from CrewAI to LangGraph: We migrated from CrewAI to LangGraph "
                    "because CrewAI had limitations with state management and PostgreSQL checkpointing. "
                    "LangGraph provides better control over agent workflows, native PostgreSQL integration, "
                    "and supports our complex multi-agent orchestration."
                ),
                "tags": ["langgraph", "crewai", "migration", "architecture"],
            },
            {
                "collection": "architecture",
                "content": (
                    "ReAgent Tech Stack: Python 3.11 + FastAPI backend, PostgreSQL + TimescaleDB for time-series, "
                    "Qdrant for vector search via CipherMemoryProvider, Redis for caching, LangGraph for agent orchestration."
                ),
                "tags": ["tech-stack", "fastapi", "postgresql", "qdrant", "redis"],
            },
            {
                "collection": "patterns",
                "content": (
                    "Database Session Pattern: Use sync SQLAlchemy sessions in CipherMemoryProvider via a session factory, "
                    "aligned with provider unit testing and API dependency overrides."
                ),
                "tags": ["database", "sqlalchemy", "sessions", "patterns"],
            },
        ]

        for ctx in contexts:
            self.cipher.store(
                collection=ctx["collection"],
                content=ctx["content"],
                tags=ctx["tags"],
                created_by_agent="system-seed",
            )