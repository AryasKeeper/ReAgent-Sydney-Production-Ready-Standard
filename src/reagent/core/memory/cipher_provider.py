from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID, uuid4
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import text

# Qdrant imports are optional until used
try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
except Exception:  # pragma: no cover - optional at import time
    QdrantClient = None  # type: ignore

# Provider configuration (Phase 1 minimal)
DEFAULT_COLLECTION = "global"
QDRANT_COLLECTION = "reagent_dev_memories"
EMBEDDING_DIM = 1536  # aligned with existing embedding pipeline


@dataclass
class MemoryRecord:
    id: UUID
    collection: str
    content: str
    tags: List[str]
    created_by_agent: Optional[str]
    created_at: datetime
    updated_at: datetime


class CipherMemoryProvider:
    """
    Phase 1 minimal provider:
      - store(collection, content, tags?, created_by_agent?)
      - search(query, collection?, limit=10)  [semantic via Qdrant when embedding_fn provided; fallback to keyword]
      - get_recent(collection?, limit=10)
      - health() for Postgres + Qdrant + collection presence

    Notes:
      - Postgres is source of truth for content/metadata
      - Qdrant stores vectors and mirrors minimal payload for filtering
      - Embedding function is expected to be provided by caller or injected later.
    """

    def __init__(
        self,
        db_session_factory,
        qdrant_client: Optional[Any] = None,
        embedding_fn: Optional[Any] = None,
    ) -> None:
        """
        db_session_factory: callable -> Session
        qdrant_client: optional pre-configured QdrantClient
        embedding_fn: callable that accepts text -> List[float] of length EMBEDDING_DIM
        """
        self._db_session_factory = db_session_factory
        self._qdrant = qdrant_client
        self._embed = embedding_fn

    # ---------- bootstrap / helpers ----------

    def _ensure_qdrant(self) -> QdrantClient:
        if self._qdrant is None:
            if QdrantClient is None:
                raise RuntimeError("QdrantClient unavailable; install qdrant-client or provide a client instance")
            # Default to localhost; production should inject client via DI
            self._qdrant = QdrantClient(host="localhost", port=6333)
        return self._qdrant  # type: ignore

    def ensure_vector_collection(self) -> None:
        client = self._ensure_qdrant()
        try:
            existing = client.get_collection(QDRANT_COLLECTION)
            # If call succeeds, assume exists
            if existing:
                return
        except Exception:
            # create collection if missing
            client.recreate_collection(
                collection_name=QDRANT_COLLECTION,
                vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
            )

    def _get_session(self) -> Session:
        session = self._db_session_factory()
        if not isinstance(session, Session):
            raise RuntimeError("db_session_factory must return a SQLAlchemy Session")
        return session

    # ---------- public API ----------

    def store(
        self,
        *,
        collection: Optional[str],
        content: str,
        tags: Optional[List[str]] = None,
        created_by_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Insert record into Postgres; embed and upsert into Qdrant if embedding_fn available.
        Returns minimal metadata with id and timestamps.
        """
        coll = collection or DEFAULT_COLLECTION
        tgs = tags or []

        # Insert into Postgres
        session = self._get_session()
        try:
            insert_sql = text(
                """
                INSERT INTO memories (id, collection, content, tags, created_by_agent, created_at, updated_at)
                VALUES (:id, :collection, :content, :tags, :created_by_agent, NOW(), NOW())
                RETURNING id, collection, content, tags, created_by_agent, created_at, updated_at
                """
            )
            new_id = str(uuid4())
            row = session.execute(
                insert_sql,
                {
                    "id": new_id,
                    "collection": coll,
                    "content": content,
                    "tags": tgs,
                    "created_by_agent": created_by_agent,
                },
            ).fetchone()
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

        # Upsert into Qdrant if embeddings available
        if self._embed is not None:
            try:
                self.ensure_vector_collection()
                vector = self._embed(content)
                if not isinstance(vector, list) or len(vector) != EMBEDDING_DIM:
                    raise ValueError(f"Embedding function must return list[float] of length {EMBEDDING_DIM}")
                payload = {
                    "collection": coll,
                    "tags": tgs,
                    "created_by_agent": created_by_agent,
                }
                self._qdrant.upsert(  # type: ignore
                    collection_name=QDRANT_COLLECTION,
                    points=[
                        PointStruct(
                            id=new_id,
                            vector=vector,
                            payload=payload,
                        )
                    ],
                )
            except Exception:
                # Postgres is source of truth; log and continue (production: add retry/backoff)
                pass

        return {
            "id": row.id,  # type: ignore
            "collection": row.collection,  # type: ignore
            "created_at": row.created_at,  # type: ignore
            "updated_at": row.updated_at,  # type: ignore
        }

    def search(
        self,
        *,
        query: str,
        collection: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Semantic search via Qdrant if embedding_fn provided; falls back to Postgres ILIKE search on content.
        Returns list of {id, collection, content, tags, created_by_agent, created_at, updated_at, score}
        """
        coll = collection or DEFAULT_COLLECTION
        results: List[Tuple[str, float]] = []

        # Try semantic search if embeddings available
        if self._embed is not None:
            try:
                self.ensure_vector_collection()
                query_vec = self._embed(query)
                if not isinstance(query_vec, list) or len(query_vec) != EMBEDDING_DIM:
                    raise ValueError(f"Embedding function must return list[float] of length {EMBEDDING_DIM}")

                flt = Filter(
                    must=[
                        FieldCondition(key="collection", match=MatchValue(value=coll)),
                    ]
                )
                search_res = self._qdrant.search(  # type: ignore
                    collection_name=QDRANT_COLLECTION,
                    query_vector=query_vec,
                    limit=limit,
                    query_filter=flt,
                    with_payload=True,
                    with_vectors=False,
                )
                # Collect IDs and scores
                for p in search_res:
                    results.append((str(p.id), float(p.score)))
            except Exception:
                # fallback below
                results = []

        session = self._get_session()
        try:
            if results:
                # Hydrate from Postgres preserving order by score
                ids = [rid for rid, _ in results]
                if not ids:
                    return []
                rows = session.execute(
                    text(
                        """
                        SELECT id::text, collection, content, tags, created_by_agent, created_at, updated_at
                        FROM memories
                        WHERE id = ANY(:ids)
                        """
                    ),
                    {"ids": ids},
                ).fetchall()
                row_map = {r.id: r for r in rows}  # type: ignore
                ordered: List[Dict[str, Any]] = []
                for rid, score in results:
                    r = row_map.get(rid)
                    if r:
                        ordered.append(
                            {
                                "id": r.id,
                                "collection": r.collection,
                                "content": r.content,
                                "tags": r.tags,
                                "created_by_agent": r.created_by_agent,
                                "created_at": r.created_at,
                                "updated_at": r.updated_at,
                                "score": score,
                            }
                        )
                return ordered[:limit]
            else:
                # Keyword fallback: simple ILIKE search
                rows = session.execute(
                    text(
                        """
                        SELECT id::text, collection, content, tags, created_by_agent, created_at, updated_at
                        FROM memories
                        WHERE collection = :collection AND content ILIKE :pattern
                        ORDER BY created_at DESC
                        LIMIT :limit
                        """
                    ),
                    {"collection": coll, "pattern": f"%{query}%", "limit": limit},
                ).fetchall()
                return [
                    {
                        "id": r.id,
                        "collection": r.collection,
                        "content": r.content,
                        "tags": r.tags,
                        "created_by_agent": r.created_by_agent,
                        "created_at": r.created_at,
                        "updated_at": r.updated_at,
                        "score": None,
                    }
                    for r in rows
                ]
        finally:
            session.close()

    def get_recent(self, *, collection: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        coll = collection or DEFAULT_COLLECTION
        session = self._get_session()
        try:
            rows = session.execute(
                text(
                    """
                    SELECT id::text, collection, content, tags, created_by_agent, created_at, updated_at
                    FROM memories
                    WHERE collection = :collection
                    ORDER BY created_at DESC
                    LIMIT :limit
                    """
                ),
                {"collection": coll, "limit": limit},
            ).fetchall()
            return [
                {
                    "id": r.id,
                    "collection": r.collection,
                    "content": r.content,
                    "tags": r.tags,
                    "created_by_agent": r.created_by_agent,
                    "created_at": r.created_at,
                    "updated_at": r.updated_at,
                }
                for r in rows
            ]
        finally:
            session.close()

    def health(self) -> Dict[str, Any]:
        # Postgres
        pg_ok = False
        try:
            session = self._get_session()
            session.execute(text("SELECT 1"))
            session.close()
            pg_ok = True
        except Exception:
            pg_ok = False

        # Qdrant
        q_ok = False
        coll_ok = False
        try:
            client = self._ensure_qdrant()
            # lightweight call
            _ = client.get_collections()
            q_ok = True
            try:
                self.ensure_vector_collection()
                coll_ok = True
            except Exception:
                coll_ok = False
        except Exception:
            q_ok = False
            coll_ok = False

        return {
            "postgres": "ok" if pg_ok else "error",
            "qdrant": "ok" if q_ok else "error",
            "qdrant_collection": "ok" if coll_ok else "missing",
        }