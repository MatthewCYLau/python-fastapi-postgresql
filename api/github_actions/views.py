import os
from typing import Any
from urllib.parse import quote

import requests
from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, ValidationError

from api.config.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/github-actions", tags=["github-actions"])

GITHUB_API_URL = "https://api.github.com"
GITHUB_API_TIMEOUT_SECONDS = 10


class WorkflowPipeline(BaseModel):
    id: int
    name: str
    status: str
    conclusion: str | None
    html_url: str


class WorkflowJob(BaseModel):
    id: int
    name: str
    status: str
    conclusion: str | None
    html_url: str
    started_at: str | None
    completed_at: str | None


class WorkflowRunResponse(BaseModel):
    pipeline: WorkflowPipeline
    jobs: list[WorkflowJob]


def _github_get_response(
    endpoint: str,
    params: dict[str, int | str] | None = None,
    not_found_detail: str = "GitHub workflow run not found.",
) -> requests.Response:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.get(
            f"{GITHUB_API_URL}{endpoint}",
            headers=headers,
            params=params,
            timeout=GITHUB_API_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        logger.exception("Could not reach the GitHub API")
        raise HTTPException(
            status_code=502, detail="Could not reach the GitHub API."
        ) from exc

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail=not_found_detail)
    if response.status_code != 200:
        logger.error("GitHub API returned HTTP %s", response.status_code)
        raise HTTPException(
            status_code=502,
            detail=f"GitHub API returned HTTP {response.status_code}.",
        )

    return response


def _github_get(endpoint: str, params: dict[str, int | str] | None = None) -> Any:
    response = _github_get_response(endpoint, params)
    try:
        return response.json()
    except ValueError as exc:
        logger.exception("GitHub API returned invalid JSON")
        raise HTTPException(
            status_code=502, detail="GitHub API returned an invalid response."
        ) from exc


def _get_workflow_jobs(owner: str, repo: str, run_id: int) -> list[WorkflowJob]:
    jobs: list[WorkflowJob] = []
    page = 1
    total_count: int | None = None

    while total_count is None or len(jobs) < total_count:
        response = _github_get(
            f"/repos/{owner}/{repo}/actions/runs/{run_id}/jobs",
            params={"per_page": 100, "page": page},
        )
        if not isinstance(response, dict):
            raise HTTPException(
                status_code=502, detail="GitHub returned an invalid jobs response."
            )

        page_jobs = response.get("jobs")
        page_total = response.get("total_count")
        if (
            not isinstance(page_jobs, list)
            or not isinstance(page_total, int)
            or page_total < 0
        ):
            raise HTTPException(
                status_code=502, detail="GitHub returned an invalid jobs response."
            )
        total_count = page_total

        try:
            jobs.extend(WorkflowJob.model_validate(job) for job in page_jobs)
        except (ValidationError, TypeError) as exc:
            logger.exception("GitHub API returned invalid job data")
            raise HTTPException(
                status_code=502, detail="GitHub returned invalid job data."
            ) from exc

        if len(jobs) < total_count and not page_jobs:
            raise HTTPException(
                status_code=502, detail="GitHub returned incomplete job data."
            )
        page += 1

    return jobs


@router.get(
    "/{owner}/{repo}/runs/{run_id}",
    response_model=WorkflowRunResponse,
    summary="Get a GitHub Actions workflow run and its jobs",
)
def get_workflow_run(
    owner: str = Path(pattern=r"^[A-Za-z0-9-]+$"),
    repo: str = Path(pattern=r"^[A-Za-z0-9._-]+$"),
    run_id: int = Path(gt=0),
) -> WorkflowRunResponse:
    run_data = _github_get(f"/repos/{owner}/{repo}/actions/runs/{run_id}")
    try:
        pipeline = WorkflowPipeline.model_validate(run_data)
    except (ValidationError, TypeError) as exc:
        logger.exception("GitHub API returned invalid workflow run data")
        raise HTTPException(
            status_code=502, detail="GitHub returned invalid workflow run data."
        ) from exc

    jobs = _get_workflow_jobs(owner, repo, run_id)
    return WorkflowRunResponse(pipeline=pipeline, jobs=jobs)


@router.get(
    "/{owner}/{repo}/files/etag",
    summary="Get the ETag for a GitHub repository file",
)
def get_github_file_etag(
    owner: str = Path(pattern=r"^[A-Za-z0-9-]+$"),
    repo: str = Path(pattern=r"^[A-Za-z0-9._-]+$"),
    path: str = Query(min_length=1),
    ref: str | None = None,
) -> dict[str, str]:
    encoded_path = quote(path, safe="/")
    params = {"ref": ref} if ref else None
    response = _github_get_response(
        f"/repos/{owner}/{repo}/contents/{encoded_path}",
        params=params,
        not_found_detail="GitHub file not found.",
    )
    etag = response.headers.get("ETag")
    if not etag:
        logger.error("GitHub API response did not include an ETag")
        raise HTTPException(
            status_code=502, detail="GitHub API response did not include an ETag."
        )

    try:
        file_data = response.json()
    except ValueError as exc:
        logger.exception("GitHub API returned invalid file data")
        raise HTTPException(
            status_code=502, detail="GitHub API returned an invalid file response."
        ) from exc

    sha = file_data.get("sha") if isinstance(file_data, dict) else None
    if not isinstance(sha, str) or not sha:
        logger.error("GitHub API response did not include a file SHA")
        raise HTTPException(
            status_code=502, detail="GitHub API response did not include a file SHA."
        )

    return {"etag": etag, "sha": sha}
