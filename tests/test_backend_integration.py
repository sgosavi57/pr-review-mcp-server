"""Integration tests for the backend API."""
from __future__ import annotations

from fastapi.testclient import TestClient

# Note: These tests use TestClient without lifespan, so app.state.mcp_service
# won't be initialized. We'll mock where needed or test only stateless endpoints.
from mcp_pr_manager.backend.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_health_endpoint():
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_get_config():
    """Test retrieving configuration."""
    response = client.get("/config")
    assert response.status_code == 200
    data = response.json()
    assert "github_url" in data
    assert "supported_languages" in data
    assert "python" in data["supported_languages"]


def test_stats_endpoint():
    """Test the stats endpoint."""
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_reviews" in data
    assert "auto_merge_rate" in data
    assert "issues_by_severity" in data
    assert "recent_events" in data


def test_review_request_validation():
    """Test that review endpoint validates input."""
    # Missing required fields
    response = client.post("/review", json={})
    assert response.status_code == 422  # Validation error


def test_expert_agents_request_structure():
    """Test that expert agent flags are in the request model."""
    # This tests the Pydantic model accepts these fields
    from mcp_pr_manager.backend.main import PRReviewRequest
    
    request = PRReviewRequest(
        repo="owner/repo",
        pr_number=1,
        run_checks=False,
        post_review=False,
        enable_security=True,
        enable_performance=True,
        enable_docs=False,
    )
    
    assert request.enable_security is True
    assert request.enable_performance is True
    assert request.enable_docs is False
