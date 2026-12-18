"""The bucket at deployment (§16): versioning on, 30 days for replaced or deleted versions, and the
run debug files under `runs/` deleted after 14 days (ADR 0030)."""

from __future__ import annotations

from collections.abc import Iterator
from io import StringIO

import boto3
import pytest
from botocore.exceptions import ClientError
from django.core.management import CommandError, call_command
from moto import mock_aws
from types_boto3_s3 import S3Client

from tenderscout.ops import storage_setup
from tenderscout.ops.storage_setup import StorageSetupError

pytestmark = pytest.mark.fr("FR-049")

BUCKET = "tenderscout-setup-test"


@pytest.fixture
def s3() -> Iterator[S3Client]:
    with mock_aws():
        yield boto3.client("s3", region_name="us-east-1")


def _rules(s3: S3Client) -> dict[str, dict[str, object]]:
    rules = s3.get_bucket_lifecycle_configuration(Bucket=BUCKET)["Rules"]
    return {str(rule["ID"]): dict(rule) for rule in rules}


def test_an_existing_bucket_gets_versioning_and_retention(s3: S3Client) -> None:
    s3.create_bucket(Bucket=BUCKET)

    done = storage_setup.prepare(s3, BUCKET, create=False)

    assert s3.get_bucket_versioning(Bucket=BUCKET)["Status"] == "Enabled"
    rules = _rules(s3)
    assert rules["run-debug-files-14-days"]["Filter"] == {"Prefix": "runs/"}
    assert rules["run-debug-files-14-days"]["Expiration"] == {"Days": 14}
    assert rules["old-versions-30-days"]["NoncurrentVersionExpiration"] == {
        "NoncurrentDays": 30
    }
    assert done == ["versioning on", "lifecycle: runs/ 14 days, old versions 30 days"]


def test_a_missing_bucket_is_refused_unless_asked_to_create_it(s3: S3Client) -> None:
    with pytest.raises(StorageSetupError, match="does not exist"):
        storage_setup.prepare(s3, BUCKET, create=False)
    done = storage_setup.prepare(s3, BUCKET, create=True)
    assert done[0] == f"bucket {BUCKET} created"
    assert s3.get_bucket_versioning(Bucket=BUCKET)["Status"] == "Enabled"


def test_running_it_twice_changes_nothing(s3: S3Client) -> None:
    storage_setup.prepare(s3, BUCKET, create=True)
    first = _rules(s3)
    storage_setup.prepare(s3, BUCKET, create=True)
    assert _rules(s3) == first


def test_the_command_uses_the_object_storage_settings(
    s3: S3Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(storage_setup, "client_and_bucket", lambda: (s3, BUCKET))
    out = StringIO()
    call_command("storage_setup", "--create", stdout=out)
    assert "versioning on" in out.getvalue()
    s3.delete_bucket_lifecycle(Bucket=BUCKET)
    monkeypatch.setattr(
        storage_setup, "client_and_bucket", lambda: (s3, "absent-bucket")
    )
    with pytest.raises(CommandError, match="does not exist"):
        call_command("storage_setup", stdout=out)


def test_client_and_bucket_come_from_the_settings(settings: object) -> None:
    with mock_aws():
        try:
            client, bucket = storage_setup.client_and_bucket()
        except StorageSetupError as error:  # tests have no S3 settings
            assert "not configured" in str(error)
        else:
            assert bucket
            assert client is not None


class _Refusing:
    def head_bucket(self, **_: object) -> None:
        raise ClientError({"Error": {"Code": "403", "Message": "no"}}, "HeadBucket")


def test_a_refusal_of_the_server_is_named() -> None:
    with pytest.raises(StorageSetupError, match="refused the set-up"):
        storage_setup.prepare(_Refusing(), BUCKET, create=True)
