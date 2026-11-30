"""Tests for the service health check endpoint."""

from fastapi.testclient import TestClient


def test_health_check_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "app_name" in data
    assert "version" in data
    assert "environment" in data
    assert "timestamp" in data
    # Ensure sensitive fields are not leaked
    assert "database_url" not in data
    assert "password" not in data
