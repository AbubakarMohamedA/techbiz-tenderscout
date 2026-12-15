"""Storage test fixtures: an in-process S3 fake (moto) with a versioned bucket, as on the servers
(blueprint §16: object-storage versioning), so a second write would show as a second version."""

from __future__ import annotations

from collections.abc import Iterator

import boto3
import pytest
from moto import mock_aws
from types_boto3_s3 import S3Client

from common.config_types import StorageConfig

BUCKET = "tenderscout"


def storage_config(**changes: str) -> StorageConfig:
    values = {
        "endpoint": "",
        "bucket": BUCKET,
        "access_key": "fake-access-key",
        "secret_key": "fake-secret-key",
    } | changes
    return StorageConfig(**values)


@pytest.fixture
def s3() -> Iterator[S3Client]:
    with mock_aws():
        client = boto3.client(
            "s3",
            region_name="us-east-1",
            aws_access_key_id="fake-access-key",
            aws_secret_access_key="fake-secret-key",
        )
        client.create_bucket(Bucket=BUCKET)
        client.put_bucket_versioning(
            Bucket=BUCKET, VersioningConfiguration={"Status": "Enabled"}
        )
        yield client


def versions(client: S3Client) -> list[str]:
    """Every stored object version in the bucket, as key@version."""
    listing = client.list_object_versions(Bucket=BUCKET)
    return [f"{v['Key']}@{v['VersionId']}" for v in listing.get("Versions", [])]
