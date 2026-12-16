from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def _response(
    payload: dict[str, object],
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> Mock:
    response = Mock()
    response.status_code = status_code
    response.json.return_value = payload
    response.headers = headers or {}
    return response


def test_get_workflow_run_returns_pipeline_and_job_conclusions():
    run = {
        "id": 123,
        "name": "CI",
        "status": "completed",
        "conclusion": "failure",
        "html_url": "https://github.com/example/project/actions/runs/123",
    }
    jobs = {
        "total_count": 2,
        "jobs": [
            {
                "id": 1,
                "name": "lint",
                "status": "completed",
                "conclusion": "success",
                "html_url": "https://github.com/example/project/actions/runs/123/job/1",
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:01:00Z",
            },
            {
                "id": 2,
                "name": "tests",
                "status": "completed",
                "conclusion": "failure",
                "html_url": "https://github.com/example/project/actions/runs/123/job/2",
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:02:00Z",
            },
        ],
    }

    with patch(
        "api.github_actions.views.requests.get",
        side_effect=[_response(run), _response(jobs)],
    ):
        response = client.get("/api/v1/github-actions/example/project/runs/123")

    assert response.status_code == 200
    assert response.json()["pipeline"]["conclusion"] == "failure"
    assert [job["conclusion"] for job in response.json()["jobs"]] == [
        "success",
        "failure",
    ]


def test_get_workflow_run_fetches_all_job_pages():
    run = {
        "id": 456,
        "name": "CI",
        "status": "in_progress",
        "conclusion": None,
        "html_url": "https://github.com/example/project/actions/runs/456",
    }
    job = {
        "id": 3,
        "name": "build",
        "status": "in_progress",
        "conclusion": None,
        "html_url": "https://github.com/example/project/actions/runs/456/job/3",
        "started_at": None,
        "completed_at": None,
    }

    with patch(
        "api.github_actions.views.requests.get",
        side_effect=[
            _response(run),
            _response({"total_count": 2, "jobs": [job]}),
            _response({"total_count": 2, "jobs": [{**job, "id": 4}]}),
        ],
    ) as github_get:
        response = client.get("/api/v1/github-actions/example/project/runs/456")

    assert response.status_code == 200
    assert response.json()["pipeline"]["conclusion"] is None
    assert len(response.json()["jobs"]) == 2
    assert github_get.call_count == 3


def test_get_workflow_run_returns_gateway_error_for_github_failures():
    with patch(
        "api.github_actions.views.requests.get",
        return_value=_response({}, status_code=403),
    ):
        response = client.get("/api/v1/github-actions/example/project/runs/123")

    assert response.status_code == 502
    assert response.json()["detail"] == "GitHub API returned HTTP 403."


def test_get_github_file_etag_returns_file_etag():
    with patch(
        "api.github_actions.views.requests.get",
        return_value=_response(
            {"sha": "file-sha-123"}, headers={"ETag": '"abc123"'}
        ),
    ) as github_get:
        response = client.get(
            "/api/v1/github-actions/MatthewCYLau/python-fastapi-postgresql/"
            "files/etag",
            params={"path": "sql/access.sql", "ref": "master"},
        )

    assert response.status_code == 200
    assert response.json() == {"etag": '"abc123"', "sha": "file-sha-123"}
    assert github_get.call_args.args[0] == (
        "https://api.github.com/repos/MatthewCYLau/python-fastapi-postgresql/"
        "contents/sql/access.sql"
    )
    assert github_get.call_args.kwargs["params"] == {"ref": "master"}


def test_get_github_file_etag_returns_gateway_error_without_etag():
    with patch(
        "api.github_actions.views.requests.get",
        return_value=_response({}),
    ):
        response = client.get(
            "/api/v1/github-actions/example/project/files/etag",
            params={"path": "sql/access.sql"},
        )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "GitHub API response did not include an ETag."
    )


def test_get_github_file_etag_returns_gateway_error_without_sha():
    with patch(
        "api.github_actions.views.requests.get",
        return_value=_response({}, headers={"ETag": '"abc123"'}),
    ):
        response = client.get(
            "/api/v1/github-actions/example/project/files/etag",
            params={"path": "sql/access.sql"},
        )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "GitHub API response did not include a file SHA."
    )
