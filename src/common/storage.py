"""Object storage for every file the bot keeps (blueprint §7 storage layout, §16 encryption).

ObjectStore talks to any S3-compatible server (MinIO, SeaweedFS, AWS S3, Cloudflare R2):

- every object is written with server-side encryption (SSE-S3, AES256) and carries the SHA-256
  of its bytes in its metadata; reads check the bytes against it;
- a file already stored under its key with the same SHA-256 is not written again, so storing
  the same document twice never adds an object (or, with versioning on, a version);
- missing settings, a missing bucket, refused credentials or an unreachable server raise a
  StorageError that says what to fix and names variables, never secret values.

Keys come from common.storage_keys. See ADR 0008.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from botocore.exceptions import ConnectionError as BotoConnectionError

from common import storage_keys
from common.config_types import StorageConfig

if TYPE_CHECKING:  # the stubs are a development dependency only
    from types_boto3_s3 import S3Client

SSE: Final = "AES256"
SHA256_META = "sha256"
REGION = "us-east-1"  # MinIO and SeaweedFS default; R2 accepts it for "auto" (ADR 0008)
_NOT_FOUND = frozenset({"404", "NoSuchKey", "NotFound"})
_DENIED = frozenset(
    {"403", "AccessDenied", "Forbidden", "InvalidAccessKeyId", "SignatureDoesNotMatch"}
)


class StorageError(RuntimeError):
    """Object storage cannot do what was asked; the message says why."""


class StorageConfigError(StorageError):
    """Object storage settings are missing."""


class ObjectNotFoundError(StorageError):
    """No object under the key."""


class StorageIntegrityError(StorageError):
    """Stored bytes do not match their SHA-256, or the object has none."""


@dataclass(frozen=True)
class StoredObject:
    key: str
    sha256: str
    size: int
    created: bool  # False when the same bytes were already stored under the key


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _required(config: StorageConfig) -> list[str]:
    checks = (
        (config.bucket, "S3_BUCKET"),
        (config.access_key, "S3_ACCESS_KEY (or S3_ACCESS_KEY_FILE)"),
        (config.secret_key, "S3_SECRET_KEY (or S3_SECRET_KEY_FILE)"),
    )
    return [name for value, name in checks if not value]


class ObjectStore:
    def __init__(self, config: StorageConfig) -> None:
        missing = _required(config)
        if missing:
            raise StorageConfigError(
                f"object storage is not configured: set {', '.join(missing)}"
            )
        self.bucket = config.bucket
        self.endpoint = config.endpoint
        self.client: S3Client = boto3.client(
            "s3",
            endpoint_url=config.endpoint or None,
            region_name=REGION,
            aws_access_key_id=config.access_key,
            aws_secret_access_key=config.secret_key,
            config=Config(
                s3={"addressing_style": "path" if config.endpoint else "auto"},
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=10,
                read_timeout=120,
            ),
        )
        self._bucket_checked = False

    def check(self) -> None:
        """Raise StorageError unless the bucket exists and the credentials are accepted."""
        with self._errors(None):
            self.client.head_bucket(Bucket=self.bucket)
        self._bucket_checked = True

    def put(self, key: str, data: bytes, content_type: str) -> StoredObject:
        """Store data under key, encrypted, with its SHA-256; skip it if already there."""
        if not self._bucket_checked:
            # Some servers create a missing bucket on the first write; a mistyped S3_BUCKET
            # must stop the bot instead of filling a new bucket.
            self.check()
        digest = sha256_hex(data)
        metadata = self._metadata(key)
        if metadata is not None and metadata.get(SHA256_META) == digest:
            return StoredObject(key, digest, len(data), created=False)
        with self._errors(key):
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                ServerSideEncryption=SSE,
                Metadata={SHA256_META: digest},
            )
        return StoredObject(key, digest, len(data), created=True)

    def put_document(
        self, portal: str, year: int, tender_id: int, data: bytes, ext: str
    ) -> StoredObject:
        """Store a tender document under docs/{portal}/{yyyy}/{tender_id}/{sha256}.{ext}."""
        key = storage_keys.document(portal, year, tender_id, sha256_hex(data), ext)
        return self.put(key, data, "application/octet-stream")

    def get(self, key: str) -> bytes:
        """The object's bytes, after checking them against the stored SHA-256."""
        with self._errors(key):
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            data = response["Body"].read()
        expected = self._expected_sha256(key, response["Metadata"])
        if sha256_hex(data) != expected:
            raise StorageIntegrityError(
                f"object {key} does not match its sha256: it was changed or damaged"
            )
        return data

    def sha256_of(self, key: str) -> str:
        """The SHA-256 recorded for the object, without downloading it."""
        metadata = self._metadata(key)
        if metadata is None:
            raise ObjectNotFoundError(self._not_found(key))
        return self._expected_sha256(key, metadata)

    def _metadata(self, key: str) -> dict[str, str] | None:
        """The object's user metadata, or None when there is no object under the key."""
        try:
            with self._errors(key):
                return self.client.head_object(Bucket=self.bucket, Key=key)["Metadata"]
        except ObjectNotFoundError:
            return None

    @staticmethod
    def _expected_sha256(key: str, metadata: dict[str, str]) -> str:
        expected = metadata.get(SHA256_META)
        if not expected:
            raise StorageIntegrityError(f"object {key} has no sha256 in its metadata")
        return expected

    def _not_found(self, key: str) -> str:
        return f"object {key} not found in bucket {self.bucket!r}"

    @contextmanager
    def _errors(self, key: str | None) -> Iterator[None]:
        """Turn boto errors into StorageError with a message that says what to fix."""
        try:
            yield
        except ClientError as error:
            raise self._client_error(error, key) from error
        except BotoConnectionError as error:
            where = self.endpoint or "(AWS S3 default)"
            raise StorageError(f"cannot reach S3_ENDPOINT {where}: {error}") from error
        except BotoCoreError as error:
            raise StorageError(f"object storage error: {error}") from error

    def _client_error(self, error: ClientError, key: str | None) -> StorageError:
        code = str(error.response.get("Error", {}).get("Code", ""))
        if code == "NoSuchBucket" or (key is None and code in _NOT_FOUND):
            return StorageError(
                f"bucket {self.bucket!r} does not exist (S3_BUCKET): create it first"
            )
        if code in _NOT_FOUND and key is not None:
            return ObjectNotFoundError(self._not_found(key))
        if code in _DENIED:
            return StorageError(
                f"access to bucket {self.bucket!r} was refused ({code}): "
                "check S3_ACCESS_KEY and S3_SECRET_KEY"
            )
        return StorageError(
            f"object storage error {code} on {key or self.bucket}: {error}"
        )


def object_store_from_settings() -> ObjectStore:
    """The store for the running bot, from the S3_* settings (Appendix B)."""
    from django.conf import settings

    return ObjectStore(settings.TENDERSCOUT_ENV.storage)
