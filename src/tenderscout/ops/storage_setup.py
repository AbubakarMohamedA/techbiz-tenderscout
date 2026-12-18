"""The bucket at deployment (§16, ADR 0053): versioning on, replaced or deleted versions kept 30
days, and the run debug files under `runs/` deleted after 14 days (ADR 0030).

The bot itself never creates the bucket (ADR 0008). `manage.py storage_setup --create` makes it on
staging, where the deployment owns the S3 server; production's bucket is made by an admin.
"""

from __future__ import annotations

from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from common.storage import StorageError, object_store_from_settings

RUN_FILES_DAYS = 14  # §16: HAR/run debug files 14 days
OLD_VERSIONS_DAYS = 30  # §16: retention 30 days

LIFECYCLE = {
    "Rules": [
        {
            "ID": "run-debug-files-14-days",
            "Filter": {"Prefix": "runs/"},
            "Status": "Enabled",
            "Expiration": {"Days": RUN_FILES_DAYS},
        },
        {
            "ID": "old-versions-30-days",
            "Filter": {"Prefix": ""},
            "Status": "Enabled",
            "NoncurrentVersionExpiration": {"NoncurrentDays": OLD_VERSIONS_DAYS},
        },
    ]
}


class StorageSetupError(Exception):
    pass


def _exists(client: Any, bucket: str) -> bool:
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {
            "404",
            "NoSuchBucket",
            "NotFound",
        }:
            return False
        raise
    return True


def prepare(client: Any, bucket: str, *, create: bool) -> list[str]:
    """What was done, in words. Running it again changes nothing."""
    done = []
    try:
        if not _exists(client, bucket):
            if not create:
                raise StorageSetupError(
                    f"bucket {bucket} does not exist: an admin creates it"
                )
            client.create_bucket(Bucket=bucket)
            done.append(f"bucket {bucket} created")
        client.put_bucket_versioning(
            Bucket=bucket, VersioningConfiguration={"Status": "Enabled"}
        )
        done.append("versioning on")
        client.put_bucket_lifecycle_configuration(
            Bucket=bucket, LifecycleConfiguration=LIFECYCLE
        )
        done.append(
            f"lifecycle: runs/ {RUN_FILES_DAYS} days, old versions {OLD_VERSIONS_DAYS} days"
        )
    except (ClientError, BotoCoreError) as error:
        raise StorageSetupError(
            f"object storage refused the set-up: {error}"
        ) from error
    return done


def client_and_bucket() -> tuple[Any, str]:
    try:
        store = object_store_from_settings()
    except StorageError as error:
        raise StorageSetupError(str(error)) from error
    return store.client, store.bucket
