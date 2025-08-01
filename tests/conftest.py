import os
from typing import List, Callable, Optional

import pytest
from fastapi.testclient import TestClient

from reagent.api.main import app


@pytest.fixture
def real_cipher_provider(db_session):
    """Real CipherMemoryProvider - requires REAGENT_INTEGRATION_TESTS=1."""
    if not os.getenv("REAGENT_INTEGRATION_TESTS"):
        pytest.skip("Real memory integration tests disabled. Set REAGENT_INTEGRATION_TESTS=1 to enable.")

    from reagent.core.vector_db.embeddings import PropertyVectorizer
    from reagent.core.memory.cipher_provider import CipherMemoryProvider

    def session_factory():
        return db_session

    # Real embedding function with graceful fallback
    try:
        vectorizer = PropertyVectorizer()

        def embed_fn(text: str) -> List[float]:
            return vectorizer.generate_embedding(text)
    except Exception as e:
        pytest.skip(f"PropertyVectorizer unavailable: {e}")

    return CipherMemoryProvider(
        db_session_factory=session_factory,
        qdrant_client=None,
        embedding_fn=embed_fn,
    )


@pytest.fixture
def real_memory_test_client(real_cipher_provider):
    """FastAPI client with real memory - requires integration environment."""
    from reagent.api.routers.memory import _provider_factory

    def real_provider_factory():
        return real_cipher_provider

    app.dependency_overrides[_provider_factory] = real_provider_factory
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()