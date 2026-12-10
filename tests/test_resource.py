import pytest
from fastapi.testclient import TestClient

from api.config.constants import GCP_PROJECT_ID
from api.config.security import get_current_user
from api.main import app
from api.resource.views import create_storage_bucket

client = TestClient(app)


@pytest.fixture
def authenticated_client():
    app.dependency_overrides[get_current_user] = lambda: {"id": "test-user"}
    yield client
    app.dependency_overrides.pop(get_current_user, None)


def test_request_storage_bucket_queues_creation(authenticated_client, mocker):
    create_bucket = mocker.patch("api.resource.views.create_storage_bucket")

    response = authenticated_client.post(
        "/api/v1/resources/storage-buckets",
        json={"bucket_name": "demo-bucket-123"},
    )

    assert response.status_code == 202
    assert response.json() == {
        "status": "accepted",
        "bucket_name": "demo-bucket-123",
        "message": "Bucket creation queued.",
    }
    create_bucket.assert_called_once_with("demo-bucket-123")


def test_request_storage_bucket_rejects_invalid_name(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/resources/storage-buckets",
        json={"bucket_name": "INVALID"},
    )

    assert response.status_code == 422


def test_request_storage_bucket_requires_authentication():
    response = client.post(
        "/api/v1/resources/storage-buckets",
        json={"bucket_name": "demo-bucket-123"},
    )

    assert response.status_code == 401


def test_create_storage_bucket_requests_private_bucket(mocker):
    client_factory = mocker.patch("api.resource.views.storage.Client")
    bucket = client_factory.return_value.bucket.return_value

    create_storage_bucket("demo-bucket-123")

    client_factory.assert_called_once_with(project=GCP_PROJECT_ID)
    client_factory.return_value.bucket.assert_called_once_with("demo-bucket-123")
    assert bucket.iam_configuration.uniform_bucket_level_access_enabled is True
    assert bucket.iam_configuration.public_access_prevention == "enforced"
    assert bucket.labels == {"created-by": "api", "managed-by": "api"}
    bucket.create.assert_called_once_with(location="US", project=GCP_PROJECT_ID)
