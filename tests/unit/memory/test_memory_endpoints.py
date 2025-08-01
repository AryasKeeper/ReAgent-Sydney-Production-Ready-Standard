import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from reagent.api.main import app
from reagent.api.routers.memory import _provider_factory
from reagent.core.memory.cipher_provider import CipherMemoryProvider


@pytest.fixture
def mock_cipher_provider():
    """Mock CipherMemoryProvider for API tests."""
    mock = MagicMock(spec=CipherMemoryProvider)

    # Default mock responses
    mock.store.return_value = {
        "id": "test-uuid",
        "collection": "default",
        "created_at": "2025-01-01T00:00:00Z",
        "updated_at": "2025-01-01T00:00:00Z",
    }

    mock.search.return_value = [
        {
            "id": "test-uuid",
            "collection": "default",
            "content": "test content",
            "tags": ["test"],
            "created_by_agent": "test-agent",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:00:00Z",
            "score": 0.95,
        }
    ]

    mock.get_recent.return_value = [
        {
            "id": "test-uuid",
            "collection": "default",
            "content": "recent content",
            "tags": ["api"],
            "created_by_agent": "test-agent",
            "created_at": "2025-01-01T00:00:00Z",
            "updated_at": "2025-01-01T00:00:00Z",
        }
    ]

    mock.health.return_value = {
        "postgres": {"ok": True},
        "qdrant": {"ok": True},
        "qdrant_collection": {"ok": True, "name": "reagent_dev_memories"},
    }

    return mock


@pytest.fixture
def test_client_with_mock_provider(mock_cipher_provider):
    """FastAPI TestClient with provider dependency override."""
    def mock_provider_factory():
        return mock_cipher_provider

    app.dependency_overrides[_provider_factory] = mock_provider_factory
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()


def test_store_memory_endpoint(test_client_with_mock_provider, mock_cipher_provider):
    """Test /api/v1/memory/store endpoint."""
    resp = test_client_with_mock_provider.post(
        "/api/v1/memory/store",
        json={
            "content": "test memory content",
            "tags": ["test", "api"],
            "created_by_agent": "test-agent",
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == "test-uuid"

    mock_cipher_provider.store.assert_called_once_with(
        collection=None,
        content="test memory content",
        tags=["test", "api"],
        created_by_agent="test-agent",
    )


def test_search_memory_endpoint(test_client_with_mock_provider, mock_cipher_provider):
    """Test /api/v1/memory/search endpoint."""
    resp = test_client_with_mock_provider.get(
        "/api/v1/memory/search",
        params={"query": "test", "limit": 5},
    )

    assert resp.status_code == 200
    results = resp.json()
    assert isinstance(results, list)
    assert len(results) == 1
    assert results[0]["id"] == "test-uuid"

    mock_cipher_provider.search.assert_called_once_with(
        query="test", collection=None, limit=5
    )


def test_recent_memory_endpoint(test_client_with_mock_provider, mock_cipher_provider):
    """Test /api/v1/memory/recent endpoint."""
    resp = test_client_with_mock_provider.get(
        "/api/v1/memory/recent",
        params={"limit": 3},
    )

    assert resp.status_code == 200
    results = resp.json()
    assert isinstance(results, list)
    assert len(results) == 1
    assert results[0]["content"] == "recent content"

    mock_cipher_provider.get_recent.assert_called_once_with(
        collection=None, limit=3
    )


def test_health_memory_endpoint(test_client_with_mock_provider, mock_cipher_provider):
    """Test /api/v1/health/memory endpoint."""
    resp = test_client_with_mock_provider.get("/api/v1/health/memory")

    assert resp.status_code == 200
    health = resp.json()
    for key in ("postgres", "qdrant", "qdrant_collection"):
        assert key in health

    mock_cipher_provider.health.assert_called_once_with()


def test_store_memory_provider_error(test_client_with_mock_provider, mock_cipher_provider):
    """Negative path: provider raises error on store."""
    mock_cipher_provider.store.side_effect = RuntimeError("provider failure")

    resp = test_client_with_mock_provider.post(
        "/api/v1/memory/store",
        json={"content": "x"},
    )

    # Adjust to actual router error mapping if different
    assert resp.status_code in (400, 422, 500)