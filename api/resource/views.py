from fastapi import APIRouter, BackgroundTasks, Depends, status
from google.cloud import storage
from pydantic import BaseModel, Field

from api.config.constants import GCP_PROJECT_ID
from api.config.logging import get_logger
from api.config.security import get_current_user

logger = get_logger(__name__)

router = APIRouter(
    prefix="/api/v1/resources",
    tags=["resources"],
    dependencies=[Depends(get_current_user)],
)


class CreateStorageBucketRequest(BaseModel):
    bucket_name: str = Field(
        min_length=3,
        max_length=63,
        pattern=r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$",
    )


def create_storage_bucket(bucket_name: str) -> None:
    client = storage.Client(project=GCP_PROJECT_ID)
    bucket = client.bucket(bucket_name)
    bucket.iam_configuration.uniform_bucket_level_access_enabled = True
    bucket.iam_configuration.public_access_prevention = "enforced"
    bucket.labels = dict.fromkeys(("created-by", "managed-by"), "api")
    bucket.create(location="US", project=GCP_PROJECT_ID)
    logger.info(
        "Created Cloud Storage bucket %s in project %s", bucket_name, GCP_PROJECT_ID
    )


@router.post("/storage-buckets", status_code=status.HTTP_202_ACCEPTED)
def request_storage_bucket(
    request: CreateStorageBucketRequest,
    background_tasks: BackgroundTasks,
):
    background_tasks.add_task(create_storage_bucket, request.bucket_name)
    logger.info("Queued Cloud Storage bucket creation for %s", request.bucket_name)
    return {
        "status": "accepted",
        "bucket_name": request.bucket_name,
        "message": "Bucket creation queued.",
    }
