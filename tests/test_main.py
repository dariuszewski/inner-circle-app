from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient

import services.health as health_service
from main import app


@pytest.fixture
def sync_client() -> TestClient:
    """Fixture to provide a TestClient instance"""
    return TestClient(app)


def test_root_endpoint(sync_client: TestClient) -> None:
    """Test that the / endpoint is working"""
    response = sync_client.get("/")
    assert response.status_code == 200


def test_upload_limit_endpoint(sync_client: TestClient) -> None:
    response = sync_client.get("/api/upload-limit")
    assert response.status_code == 200
    assert response.json()["max_upload_size_bytes"] > 0


@pytest.mark.anyio
async def test_backend_health(client: AsyncClient) -> None:
    response = await client.get("/api/health/backend")
    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.anyio
async def test_ready_health(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    mock_s3_client: AsyncMock,
) -> None:
    monkeypatch.setattr(health_service, "check_email_health", lambda: None)
    response = await client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "detail": "All services are up and running",
        "checks": {
            "database": "ok",
            "email": "ok",
            "storage": "ok",
        },
    }


@pytest.mark.anyio
async def test_ready_health_unavailable(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    mock_s3_client: AsyncMock,
) -> None:
    def fail_email_check() -> None:
        raise OSError("SMTP unavailable")

    monkeypatch.setattr(health_service, "check_email_health", fail_email_check)
    mock_s3_client.list_buckets.side_effect = OSError("Storage unavailable")
    response = await client.get("/api/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "Services unavailable: email, storage"


@pytest.mark.anyio
@pytest.mark.parametrize("service", ["email", "storage", "database"])
async def test_service_health(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    service: str,
) -> None:
    monkeypatch.setattr(health_service, "check_email_health", lambda: None)
    response = await client.get(f"/api/health/{service}")
    assert response.status_code == 204
    assert response.content == b""
