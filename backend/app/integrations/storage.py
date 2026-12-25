from __future__ import annotations

import hashlib
import hmac
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings, get_settings


class StorageError(Exception):
    pass


class Storage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.backend = settings.storage_backend.lower()
        if self.backend == "local":
            self.root = Path(settings.local_storage_dir).expanduser().resolve()
            self.root.mkdir(parents=True, exist_ok=True)
            self.client = None
        elif self.backend == "s3":
            if not settings.s3_bucket:
                raise StorageError("S3_BUCKET is required when STORAGE_BACKEND=s3.")
            self.client = boto3.client(
                "s3",
                endpoint_url=settings.s3_endpoint_url or None,
                region_name=settings.s3_region,
                aws_access_key_id=settings.s3_access_key_id or None,
                aws_secret_access_key=settings.s3_secret_access_key or None,
                config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
            )
            try:
                self.client.head_bucket(Bucket=settings.s3_bucket)
            except (BotoCoreError, ClientError):
                try:
                    self.client.create_bucket(Bucket=settings.s3_bucket)
                except (BotoCoreError, ClientError) as exc:
                    raise StorageError(f"Could not prepare S3 bucket: {exc}") from exc
        else:
            raise StorageError("STORAGE_BACKEND must be 'local' or 's3'.")

    def _local_path(self, key: str) -> Path:
        if not key or key.startswith("/") or ".." in Path(key).parts:
            raise StorageError("Invalid storage key.")
        path = (self.root / key).resolve()
        if self.root not in path.parents and path != self.root:
            raise StorageError("Invalid storage key.")
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        if self.backend == "local":
            path = self._local_path(key)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
            return
        try:
            self.client.put_object(
                Bucket=self.settings.s3_bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"Could not store media: {exc}") from exc

    def read(self, key: str) -> bytes:
        if self.backend == "local":
            path = self._local_path(key)
            if not path.is_file():
                raise StorageError("Media file not found.")
            return path.read_bytes()
        try:
            obj = self.client.get_object(Bucket=self.settings.s3_bucket, Key=key)
            return obj["Body"].read()
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"Could not read media: {exc}") from exc

    def delete(self, key: str) -> None:
        if self.backend == "local":
            path = self._local_path(key)
            if path.is_file():
                path.unlink()
            return
        try:
            self.client.delete_object(Bucket=self.settings.s3_bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"Could not delete media: {exc}") from exc

    def sign_local(self, key: str, expires: int) -> str:
        message = f"{key}:{expires}".encode("utf-8")
        return hmac.new(self.settings.signing_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()

    def verify_local(self, key: str, expires: int, signature: str) -> bool:
        if expires < int(time.time()):
            return False
        expected = self.sign_local(key, expires)
        return hmac.compare_digest(expected, signature)

    def signed_url(self, key: str, ttl: int | None = None) -> str:
        ttl = ttl or self.settings.media_url_ttl_seconds
        if self.backend == "s3":
            try:
                return self.client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self.settings.s3_bucket, "Key": key},
                    ExpiresIn=ttl,
                )
            except (BotoCoreError, ClientError) as exc:
                raise StorageError(f"Could not sign media URL: {exc}") from exc
        expires = int(time.time()) + ttl
        signature = self.sign_local(key, expires)
        encoded = quote(key, safe="")
        return (
            f"{self.settings.public_api_url.rstrip('/')}/api/media/file/{encoded}"
            f"?expires={expires}&sig={signature}"
        )


@lru_cache
def get_storage() -> Storage:
    return Storage(get_settings())
