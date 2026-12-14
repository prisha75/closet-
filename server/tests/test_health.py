"""Tests for the health endpoint."""


def test_health(client):
    """The health endpoint reports database connectivity."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["db_ok"] is True
