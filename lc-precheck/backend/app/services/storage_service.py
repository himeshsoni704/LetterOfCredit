import uuid
from pathlib import Path

import boto3
from botocore.client import Config

from app.core.config import get_settings

settings = get_settings()


class StorageService:
    def __init__(self) -> None:
        self._client = None
        if settings.s3_access_key:
            self._client = boto3.client(
                "s3",
                endpoint_url=settings.s3_endpoint_url or None,
                aws_access_key_id=settings.s3_access_key,
                aws_secret_access_key=settings.s3_secret_key,
                region_name=settings.s3_region,
                config=Config(signature_version="s3v4"),
            )
        self._local_root = Path("/tmp/lc-documents")
        self._local_root.mkdir(parents=True, exist_ok=True)

    def upload_file(self, file_bytes: bytes, key: str, content_type: str = "application/pdf") -> str:
        if self._client:
            self._client.put_object(
                Bucket=settings.s3_bucket,
                Key=key,
                Body=file_bytes,
                ContentType=content_type,
            )
            if settings.s3_endpoint_url:
                return f"{settings.s3_endpoint_url}/{settings.s3_bucket}/{key}"
            return f"https://{settings.s3_bucket}.s3.{settings.s3_region}.amazonaws.com/{key}"

        local_path = self._local_root / key.replace("/", "_")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(file_bytes)
        return f"file://{local_path}"

    def download_file(self, file_url: str) -> bytes:
        if file_url.startswith("file://"):
            return Path(file_url.removeprefix("file://")).read_bytes()

        if self._client and settings.s3_bucket in file_url:
            key = file_url.split(f"{settings.s3_bucket}/")[-1]
            response = self._client.get_object(Bucket=settings.s3_bucket, Key=key)
            return response["Body"].read()

        raise FileNotFoundError(f"Cannot download: {file_url}")

    @staticmethod
    def make_key(transaction_id: uuid.UUID, document_type: str, filename: str) -> str:
        safe_name = filename.replace(" ", "_")
        return f"transactions/{transaction_id}/{document_type}/{uuid.uuid4()}_{safe_name}"


storage_service = StorageService()
