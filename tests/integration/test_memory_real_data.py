"""Real memory integration tests - conditional execution."""

import os
import pytest

from fastapi.testclient import TestClient

# Skip entire module if integration not enabled
pytestmark = pytest.mark.skipif(
    not os.getenv("REAGENT_INTEGRATION_TESTS"),
    reason="Integration tests disabled. Set REAGENT_INTEGRATION_TESTS=1 to enable.",
)


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("QDRANT_URL"), reason="Qdrant not configured")
def test_real_memory_store_and_search(real_memory_test_client, real_cipher_provider):
    """Test with real Qdrant + embeddings."""
    # Store real development context
    response = real_memory_test_client.post(
        "/api/v1/memory/store",
        json={
            "collection": "architecture",
            "content": (
                "FastAPI was chosen over Flask for ReAgent because of native async support, "
                "automatic OpenAPI generation, and better performance for our API endpoints."
            ),
            "tags": ["fastapi", "architecture", "decision"],
            "created_by_agent": "dev-team",
        },
    )
    assert response.status_code == 200
    memory_id = response.json()["id"]
    assert memory_id

    # Semantic search retrieval
    search_response = real_memory_test_client.get(
        "/api/v1/memory/search",
        params={
            "query": "why FastAPI instead of Flask",
            "collection": "architecture",
            "limit": 5,
        },
    )
    assert search_response.status_code == 200
    results = search_response.json()
    assert isinstance(results, list)
    assert len(results) > 0
    assert "FastAPI" in results[0]["content"]
    if results[0].get("score") is not None:
        assert results[0]["score"] >= 0.5


@pytest.mark.integration
@pytest.mark.slow
def test_dev_context_provider_integration(real_cipher_provider):
    """Test DevContextProvider with real memory backend."""
    from reagent.core.memory.dev_context import DevContextProvider

    provider = DevContextProvider(real_cipher_provider)

    # Seed project context
    provider.seed_project_context()

    # Test context retrieval
    contexts = provider.get_relevant_context("agent orchestration patterns")
    assert len(contexts) > 0
    # Should find LangGraph migration context if seeded
    langgraph_context = [c for c in contexts if "LangGraph" in c.content]
    assert len(langgraph_context) > 0

    # Test storing new decision
    decision_id = provider.store_decision(
        decision="Use dependency injection for CipherMemoryProvider in FastAPI routes",
        rationale="Enables easy mocking for tests while maintaining clean separation of concerns",
        category="patterns",
    )
    assert decision_id


@pytest.mark.integration
def test_memory_collections_coverage(real_cipher_provider):
    """Test that all development collections work correctly."""
    from reagent.core.memory.dev_context import DevContextProvider, DEV_COLLECTIONS

    provider = DevContextProvider(real_cipher_provider)

    # Test each collection
    for collection, description in DEV_COLLECTIONS.items():
        test_content = f"Test content for {collection}: {description}"

        provider.cipher.store(
            collection=collection,
            content=test_content,
            tags=["test", collection],
            created_by_agent="test-runner",
        )

        # Verify retrieval
        results = provider.cipher.search(
            query=f"test {collection}",
            collection=collection,
            limit=1,
        )

        assert len(results) > 0
        assert collection in results[0]["content"]