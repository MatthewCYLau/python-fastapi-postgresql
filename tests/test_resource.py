import pytest
from fastapi.testclient import TestClient

from api.config.constants import GCP_PROJECT_ID
from api.config.security import get_current_user
from api.main import app
from api.resource.views import create_storage_bucket, update_dummy_dataframe_csv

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
        "message": "Bucket creation and CSV initialization queued.",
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


def test_parse_yaml_file_returns_parsed_json(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/resources/parse-yaml",
        files={
            "file": (
                "example.yaml",
                "data:\n"
                "  parent:\n"
                "    mandatory_child: foo\n"
                "    optional_child: bar\n",
                "application/yaml",
            )
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "data": {
            "parent": {
                "mandatory_child": "foo",
                "optional_child": "bar",
            },
        }
    }


@pytest.mark.parametrize(
    ("filename", "content", "expected_status"),
    [
        ("example.yml", "data:\n  parent: {}\n", 400),
        ("example.yaml", "data: [", 400),
        ("example.yaml", "children: {}\n", 422),
        ("example.yaml", "data: {}\n", 422),
        ("example.yaml", "data:\n  parent: {}\n", 422),
    ],
)
def test_parse_yaml_file_rejects_invalid_input(
    authenticated_client, filename, content, expected_status
):
    response = authenticated_client.post(
        "/api/v1/resources/parse-yaml",
        files={"file": (filename, content, "application/yaml")},
    )

    assert response.status_code == expected_status


def test_create_storage_bucket_requests_private_bucket(mocker):
    client_factory = mocker.patch("api.resource.views.storage.Client")
    bucket = client_factory.return_value.bucket.return_value
    blob = bucket.blob.return_value

    create_storage_bucket("demo-bucket-123")

    client_factory.assert_called_once_with(project=GCP_PROJECT_ID)
    client_factory.return_value.bucket.assert_called_once_with("demo-bucket-123")
    assert bucket.iam_configuration.uniform_bucket_level_access_enabled is True
    assert bucket.iam_configuration.public_access_prevention == "enforced"
    assert bucket.labels == {"created-by": "api", "managed-by": "api"}
    bucket.create.assert_called_once_with(location="US", project=GCP_PROJECT_ID)
    bucket.blob.assert_called_once_with("data/dummy.csv")
    blob.upload_from_string.assert_called_once_with(
        "id,name\n1,example-1\n2,example-2\n3,example-3\n",
        content_type="text/csv",
    )


def test_update_dummy_dataframe_csv_overwrites_the_data_blob(mocker):
    bucket = mocker.Mock()
    blob = bucket.blob.return_value

    update_dummy_dataframe_csv(bucket)

    bucket.blob.assert_called_once_with("data/dummy.csv")
    blob.upload_from_string.assert_called_once_with(
        "id,name\n1,example-1\n2,example-2\n3,example-3\n",
        content_type="text/csv",
    )
