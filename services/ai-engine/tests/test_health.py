from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "nyayasetu-ai-engine",
        "version": "0.1.0",
    }


def test_unversioned_health_is_not_exposed() -> None:
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 404
