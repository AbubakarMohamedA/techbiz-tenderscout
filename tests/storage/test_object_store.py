"""The object store (blueprint §7 storage, §16 encryption): SHA-256 for every stored file,
server-side encryption on, no duplicate objects, and clear errors instead of silent skips."""

from __future__ import annotations

import hashlib
from datetime import date

import pytest
from botocore.stub import Stubber
from types_boto3_s3 import S3Client

from common import storage_keys as keys
from common.storage import (
    ObjectStore,
    StorageConfigError,
    StorageError,
    StorageIntegrityError,
    sha256_hex,
)
from tests.storage.conftest import BUCKET, storage_config, versions

pytestmark = pytest.mark.fr("FR-003")

PDF = b"%PDF-1.7\n" + bytes(range(256)) * 40 + b"\n%%EOF\n"


def test_round_trip_returns_identical_bytes_and_same_sha256(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    stored = store.put_document("PPIP", 2026, 42, PDF, "pdf")
    assert stored.sha256 == hashlib.sha256(PDF).hexdigest()
    assert stored.size == len(PDF)
    assert stored.key == f"docs/ppip/2026/42/{stored.sha256}.pdf"

    data = store.get(stored.key)
    assert data == PDF
    assert sha256_hex(data) == stored.sha256
    assert store.sha256_of(stored.key) == stored.sha256


def test_storing_same_file_twice_does_not_create_second_object(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    first = store.put_document("EGP", 2026, 7, PDF, "pdf")
    second = store.put_document("EGP", 2026, 7, PDF, "pdf")
    assert first.created is True
    assert second.created is False
    assert second.key == first.key
    assert [v.split("@")[0] for v in versions(s3)] == [first.key]


def test_same_bytes_under_a_fixed_key_are_not_written_again(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    key = keys.deadline_board_ics(date(2026, 12, 15))
    assert store.put(key, b"BEGIN:VCALENDAR", "text/calendar").created is True
    assert store.put(key, b"BEGIN:VCALENDAR", "text/calendar").created is False
    assert len(versions(s3)) == 1
    # New content for the same day's board replaces it; versioning keeps the old one.
    assert store.put(key, b"BEGIN:VCALENDAR\nX", "text/calendar").created is True
    assert store.get(key) == b"BEGIN:VCALENDAR\nX"
    assert len(versions(s3)) == 2


def test_every_object_is_encrypted_and_carries_its_sha256(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    stored = store.put("runs/1/har.zip", b"zip-bytes", "application/zip")
    head = s3.head_object(Bucket=BUCKET, Key=stored.key)
    assert head["ServerSideEncryption"] == "AES256"
    assert head["Metadata"]["sha256"] == sha256_hex(b"zip-bytes")
    assert head["ContentType"] == "application/zip"


def test_changed_object_fails_integrity_check(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    stored = store.put("runs/1/list-p1.png", b"original", "image/png")
    s3.put_object(
        Bucket=BUCKET,
        Key=stored.key,
        Body=b"tampered",
        Metadata={"sha256": stored.sha256},
    )
    with pytest.raises(StorageIntegrityError, match=r"runs/1/list-p1\.png"):
        store.get(stored.key)


def test_object_without_sha256_is_rewritten_with_it(s3: S3Client) -> None:
    s3.put_object(Bucket=BUCKET, Key="runs/2/har.zip", Body=b"legacy")
    store = ObjectStore(storage_config())
    with pytest.raises(StorageIntegrityError, match="no sha256"):
        store.get("runs/2/har.zip")
    assert store.put("runs/2/har.zip", b"legacy", "application/zip").created is True
    assert store.get("runs/2/har.zip") == b"legacy"


def test_missing_object_is_a_clear_error(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    with pytest.raises(StorageError, match=r"docs/none\.pdf.*not found"):
        store.get("docs/none.pdf")
    with pytest.raises(StorageError, match="not found"):
        store.sha256_of("docs/none.pdf")


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"bucket": ""}, "S3_BUCKET"),
        ({"access_key": ""}, "S3_ACCESS_KEY"),
        ({"secret_key": ""}, "S3_SECRET_KEY"),
    ],
)
def test_missing_bucket_or_credentials_setting_fails_clearly(
    changes: dict[str, str], named: str
) -> None:
    with pytest.raises(StorageConfigError, match=named):
        ObjectStore(storage_config(**changes))


def test_missing_settings_are_all_named_and_values_never_shown() -> None:
    with pytest.raises(StorageConfigError) as caught:
        ObjectStore(storage_config(bucket="", access_key="", secret_key=""))
    message = str(caught.value)
    for name in ("S3_BUCKET", "S3_ACCESS_KEY", "S3_SECRET_KEY"):
        assert name in message


def test_bucket_that_does_not_exist_fails_clearly(s3: S3Client) -> None:
    store = ObjectStore(storage_config(bucket="no-such-bucket"))
    with pytest.raises(StorageError, match="'no-such-bucket' does not exist"):
        store.check()
    with pytest.raises(StorageError, match="'no-such-bucket' does not exist"):
        store.put_document("PPIP", 2026, 1, PDF, "pdf")
    with pytest.raises(StorageError, match="'no-such-bucket' does not exist"):
        store.get("docs/x.pdf")


def test_existing_bucket_passes_check(s3: S3Client) -> None:
    ObjectStore(storage_config()).check()


@pytest.mark.parametrize(
    ("code", "status"),
    [("403", 403), ("InvalidAccessKeyId", 403), ("SignatureDoesNotMatch", 403)],
)
def test_rejected_credentials_fail_clearly(
    s3: S3Client, code: str, status: int
) -> None:
    store = ObjectStore(storage_config())
    with Stubber(store.client) as stub:
        stub.add_client_error(
            "head_bucket", service_error_code=code, http_status_code=status
        )
        with pytest.raises(StorageError) as caught:
            store.check()
    message = str(caught.value)
    assert "S3_ACCESS_KEY" in message and "S3_SECRET_KEY" in message
    assert "fake-secret-key" not in message


def test_other_server_errors_are_not_swallowed(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    with Stubber(store.client) as stub:
        stub.add_response("head_bucket", {}, {"Bucket": BUCKET})
        stub.add_client_error(
            "head_object", service_error_code="InternalError", http_status_code=500
        )
        with pytest.raises(StorageError, match="InternalError"):
            store.put("runs/3/har.zip", b"x", "application/zip")


def test_unreachable_endpoint_fails_clearly() -> None:
    # Port 9 on this machine: nothing listens, so the connection is refused at once.
    store = ObjectStore(storage_config(endpoint="http://127.0.0.1:9"))
    with pytest.raises(
        StorageError, match=r"cannot reach S3_ENDPOINT http://127\.0\.0\.1:9"
    ):
        store.check()


def test_request_the_client_refuses_is_a_storage_error(s3: S3Client) -> None:
    store = ObjectStore(storage_config())
    with pytest.raises(StorageError, match="object storage error"):
        store.get("")
