from google.cloud import secretmanager
from api.config.constants import GCP_PROJECT_ID


def get_secret(secret_id: str, version_id: str = "latest") -> str:
    """Fetch a secret payload from GCP Secret Manager."""
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{GCP_PROJECT_ID}/secrets/{secret_id}/versions/{version_id}"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")
