"""
FastAPI endpoints for ByteRover memory layer operations
"""

from __future__ import annotations
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from prometheus_client import Counter, Histogram

from reagent.core.database.dependencies import get_db_session  # provides SQLAlchemy Session
from reagent.core.memory import CipherMemoryProvider  # exposed in __init__
from reagent.core.vector_db.embeddings import PropertyVectorizer  # for 1536-d embeddings if available

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["memory"])

# Metrics
memory_requests_total = Counter(
    "reagent_memory_requests_total",
    "Total memory API requests",
    ["method", "endpoint", "status"],
)
memory_request_duration = Histogram(
    "reagent_memory_request_duration_seconds",
    "Memory API request duration in seconds",
    ["method", "endpoint"],
)
memory_errors_total = Counter(
    "reagent_memory_errors_total",
    "Total memory API errors",
    ["endpoint", "error_type"],
)

# ---------- DTOs ----------

class StoreMemoryRequest(BaseModel):
    collection: Optional[str] = Field(default=None, max_length=50)
    content: str = Field(..., min_length=1)
    tags: Optional[List[str]] = None
    created_by_agent: Optional[str] = Field(default=None, max_length=20)


class StoreMemoryResponse(BaseModel):
    id: str
    collection: str
    created_at: str
    updated_at: str


class SearchResponseItem(BaseModel):
    id: str
    collection: str
    content: str
    tags: List[str]
    created_by_agent: Optional[str] = None
    created_at: str
    updated_at: str
    score: Optional[float] = None


# ---------- Helpers ----------

def _embedding_fn_or_none():
    # Use existing embedding pipeline if available; else return None to enable keyword fallback
    try:
        vec = PropertyVectorizer()
        def _embed(txt: str) -> List[float]:
            return vec.generate_embedding(txt)  # must be 1536-d
        return _embed
    except Exception:
        return None


def _provider_factory(db_session=Depends(get_db_session)) -> CipherMemoryProvider:
    if CipherMemoryProvider is None:
        raise HTTPException(status_code=500, detail="CipherMemoryProvider not available")
    # We construct provider per-request with session factory and optional embedding fn
    def _session_factory():
        return db_session
    return CipherMemoryProvider(db_session_factory=_session_factory, qdrant_client=None, embedding_fn=_embedding_fn_or_none())


# ---------- Routes (Cipher-only) ----------

@router.post("/memory/store")
@memory_request_duration.labels(method="POST", endpoint="store").time()
def store_memory(payload: StoreMemoryRequest, provider: CipherMemoryProvider = Depends(_provider_factory)):
    try:
        result = provider.store(
            collection=payload.collection,
            content=payload.content,
            tags=payload.tags,
            created_by_agent=payload.created_by_agent,
        )
        memory_requests_total.labels(method="POST", endpoint="store", status="success").inc()
        return result
    except HTTPException as he:
        memory_errors_total.labels(endpoint="store", error_type=f"HTTP_{he.status_code}").inc()
        memory_requests_total.labels(method="POST", endpoint="store", status="error").inc()
        raise
    except Exception as e:
        memory_errors_total.labels(endpoint="store", error_type=type(e).__name__).inc()
        memory_requests_total.labels(method="POST", endpoint="store", status="error").inc()
        raise


@router.get("/memory/search")
@memory_request_duration.labels(method="GET", endpoint="search").time()
def search_memory(
    query: str = Query(..., alias="query"),
    collection: str | None = None,
    limit: int = 10,
    provider: CipherMemoryProvider = Depends(_provider_factory),
):
    try:
        results = provider.search(query=query, collection=collection, limit=limit)
        memory_requests_total.labels(method="GET", endpoint="search", status="success").inc()
        return results
    except HTTPException as he:
        memory_errors_total.labels(endpoint="search", error_type=f"HTTP_{he.status_code}").inc()
        memory_requests_total.labels(method="GET", endpoint="search", status="error").inc()
        raise
    except Exception as e:
        memory_errors_total.labels(endpoint="search", error_type=type(e).__name__).inc()
        memory_requests_total.labels(method="GET", endpoint="search", status="error").inc()
        raise


@router.get("/memory/recent")
@memory_request_duration.labels(method="GET", endpoint="recent").time()
def get_recent_memory(
    collection: str | None = None,
    limit: int = 10,
    provider: CipherMemoryProvider = Depends(_provider_factory),
):
    try:
        results = provider.get_recent(collection=collection, limit=limit)
        memory_requests_total.labels(method="GET", endpoint="recent", status="success").inc()
        return results
    except HTTPException as he:
        memory_errors_total.labels(endpoint="recent", error_type=f"HTTP_{he.status_code}").inc()
        memory_requests_total.labels(method="GET", endpoint="recent", status="error").inc()
        raise
    except Exception as e:
        memory_errors_total.labels(endpoint="recent", error_type=type(e).__name__).inc()
        memory_requests_total.labels(method="GET", endpoint="recent", status="error").inc()
        raise


@router.get("/health/memory")
@memory_request_duration.labels(method="GET", endpoint="health_memory").time()
def memory_health(provider: CipherMemoryProvider = Depends(_provider_factory)):
    try:
        status = provider.health()
        memory_requests_total.labels(method="GET", endpoint="health_memory", status="success").inc()
        return status
    except HTTPException as he:
        memory_errors_total.labels(endpoint="health_memory", error_type=f"HTTP_{he.status_code}").inc()
        memory_requests_total.labels(method="GET", endpoint="health_memory", status="error").inc()
        raise
    except Exception as e:
        memory_errors_total.labels(endpoint="health_memory", error_type=type(e).__name__).inc()
        memory_requests_total.labels(method="GET", endpoint="health_memory", status="error").inc()
        raise
