from fastapi import APIRouter
from google.api_core.exceptions import NotFound, PermissionDenied
from api.config.exception import NotFoundException
from api.config.logging import get_logger
from api.utils.secrets_util import get_secret

logger = get_logger(__name__)


router = APIRouter(prefix="/api/v1/secrets", tags=["secrets"])


@router.get("/")
def get_gcp_secret(secret_id: str):
    try:
        return {"value": get_secret(secret_id)}

    except (NotFound, PermissionDenied):
        logger.warning(f"Secret not found: {secret_id}")
        raise NotFoundException(f"Secret not found: {secret_id}")
    except Exception as e:
        logger.error(f"Failed to get GCP secret: {str(e)}")
        raise
