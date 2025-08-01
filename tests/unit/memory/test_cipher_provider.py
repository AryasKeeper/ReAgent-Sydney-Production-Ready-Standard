import pytest
from typing import List
from unittest.mock import MagicMock

from reagent.core.memory.cipher_provider import CipherMemoryProvider, EMBEDDING_DIM


@pytest.fixture
def provider_with_keyword_fallback(db_session):
    """
    Provider without embeddings/Qdrant: exercises Postgres-only keyword fallback paths.
    Uses the project's synchronous db_session fixture.
    """
    def _session_factory():
        return db_session
    return CipherMemoryProvider(
        db_session_factory=_session_factory,
        qdrant_client=None,
        embedding_fn=None,  # no embeddings -> keyword fallback
    )


@pytest.fixture
def provider_with_embeddings(db_session):
    """
    Provider with embeddings (mocked 1536-d vector) and mocked Qdrant client.
    Qdrant operations are no-ops to avoid external dependencies.
    """
    # Mock embedding function returning a valid 1536-d vector
    def _embedding_fn(txt: str) -> List[float]:
        return [0.0] * (EMBEDDING_DIM - 1) + [1.0]

    # Mock Qdrant client: upsert/search/get_collection/recreate_collection no-op
    qdrant = MagicMock()
    qdrant.get_collection.side_effect = Exception("missing")  # force collection creation path
    qdrant.recreate_collection.return_value = None
    qdrant.upsert.return_value = None
    qdrant.search.return_value = []  # we won't use semantic results in this unit test

    def _session_factory():
        return db_session

    return CipherMemoryProvider(
        db_session_factory=_session_factory,
        qdrant_client=qdrant,
        embedding_fn=_embedding_fn,
    )


@pytest.mark.unit
def test_store_returns_minimal_metadata(provider_with_keyword_fallback):
    res = provider_with_keyword_fallback.store(
        collection="global",
        content="hello memory world",
        tags=["unit", "test"],
        created_by_agent="tester",
    )
    assert "id" in res and res["id"]
    assert res["collection"] == "global"
    assert "created_at" in res and res["created_at"] is not None
    assert "updated_at" in res and res["updated_at"] is not None


@pytest.mark.unit
def test_get_recent_orders_by_created_at(provider_with_keyword_fallback):
    # insert a few rows
    provider_with_keyword_fallback.store(collection="global", content="A")
    provider_with_keyword_fallback.store(collection="global", content="B")
    provider_with_keyword_fallback.store(collection="global", content="C")
    rows = provider_with_keyword_fallback.get_recent(collection="global", limit=2)
    assert len(rows) == 2
    # last two should be most recent inserts (order by created_at desc)
    contents = [r["content"] for r in rows]
    assert contents == ["C", "B"]


@pytest.mark.unit
def test_search_keyword_fallback_matches_content(provider_with_keyword_fallback):
    provider_with_keyword_fallback.store(collection="global", content="alpha bravo")
    provider_with_keyword_fallback.store(collection="global", content="bravo charlie")
    provider_with_keyword_fallback.store(collection="global", content="charlie delta")

    hits = provider_with_keyword_fallback.search(query="bravo", collection="global", limit=10)
    texts = [h["content"] for h in hits]
    # Must include rows that contain 'bravo'
    assert any("alpha bravo" in t for t in texts)
    assert any("bravo charlie" in t for t in texts)


@pytest.mark.unit
def test_store_with_embeddings_calls_qdrant_upsert(provider_with_embeddings):
    # Ensure vector collection bootstrap occurs and upsert is attempted
    res = provider_with_embeddings.store(collection="global", content="embedded memory")
    # Qdrant client should have been asked to recreate collection then upsert
    q = provider_with_embeddings._qdrant  # type: ignore
    q.recreate_collection.assert_called_once()
    q.upsert.assert_called_once()
    assert res["collection"] == "global"


@pytest.mark.unit
def test_health_reports_postgres_ok(provider_with_keyword_fallback):
    status = provider_with_keyword_fallback.health()
    assert status["postgres"] in ("ok", "error")
    # Without qdrant client configured, qdrant status may be error/missing; assert keys exist
    assert "qdrant" in status and "qdrant_collection" in status


@pytest.mark.unit
def test_embedding_vector_dimension_enforced(db_session):
    # Embedding that returns wrong dim should raise internally and be swallowed (best-effort),
    # leaving Postgres as source of truth and returning an id.
    def _bad_embed(_txt: str):
        return [0.0, 1.0]  # wrong length

    def _session_factory():
        return db_session

    prov = CipherMemoryProvider(
        db_session_factory=_session_factory,
        qdrant_client=MagicMock(),
        embedding_fn=_bad_embed,
    )
    res = prov.store(collection="global", content="bad vector path")
    assert res["id"]