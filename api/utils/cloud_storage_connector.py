from datetime import datetime, timezone
from google.cloud import storage
import pytz


class CloudStorageConnector:
    def __init__(
        self,
        bucket_name,
    ) -> None:

        self.bucket_name = bucket_name
        self.storage_client = storage.Client()
        self.placeholder_text = ["Column A,Column B", "Value A,Value B"]

    def upload_csv_content(
        self, csv_content: str, file_name_prefix: str = "export"
    ) -> str:
        bucket = self.storage_client.bucket(self.bucket_name)

        london_timezone = pytz.timezone("Europe/London")
        timestamp = (
            datetime.now(timezone.utc)
            .astimezone(london_timezone)
            .strftime("%Y%m%d%H%M%S")
        )
        blob_name = f"uploads/{timestamp}-{file_name_prefix}.csv"
        blob = bucket.blob(blob_name)
        blob.upload_from_string(csv_content, content_type="text/csv")

        return blob_name

    def upload_csv_file(self) -> str:
        bucket = self.storage_client.bucket(self.bucket_name)

        GB = pytz.timezone("Europe/London")
        timestamp = datetime.now(timezone.utc).astimezone(GB).strftime("%Y%m%d%H%M%S")
        csv_file_name = f"{timestamp}-export.csv"

        blob = bucket.blob(f"uploads/{csv_file_name}")
        with open(csv_file_name, "wt", encoding="utf-8") as f:
            for line in self.placeholder_text:
                f.write(line + "\n")

        with open(csv_file_name, "rb") as f:
            blob.upload_from_file(f)

        return blob.public_url
