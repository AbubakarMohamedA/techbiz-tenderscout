"""The store against a real S3-compatible server: SeaweedFS in a podman container (ADR 0008).

The fixture starts `tenderscout-s3-test` on 127.0.0.1 with throwaway credentials and removes it
afterwards. S3_TEST_ENDPOINT points the tests at a server that is already running instead (with
the same throwaway credentials). Like the database tests, these are never skipped: without
podman or S3_TEST_ENDPOINT they fail with what to do."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import boto3
import pytest
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from types_boto3_s3 import S3Client

from common.config_types import StorageConfig
from common.storage import ObjectStore, StorageError

pytestmark = pytest.mark.fr("FR-003")

IMAGE = "docker.io/chrislusf/seaweedfs:4.58"
CONTAINER = "tenderscout-s3-test"
PORT = 18334
ACCESS_KEY = "tenderscout-test-access"
SECRET_KEY = "tenderscout-test-secret-not-real"
BUCKET = "tenderscout-it"


def _podman(*args: str, check: bool = False) -> None:
    podman = shutil.which("podman")
    if podman is None:
        pytest.fail("S3 integration test: install podman or set S3_TEST_ENDPOINT")
    subprocess.run(  # noqa: S603 - fixed program and arguments
        [podman, *args], check=check, capture_output=True
    )


def _start_container(config_dir: Path) -> str:
    identities = {
        "identities": [
            {
                "name": "tests",
                "credentials": [{"accessKey": ACCESS_KEY, "secretKey": SECRET_KEY}],
                "actions": ["Admin", "Read", "Write", "List", "Tagging"],
            }
        ]
    }
    (config_dir / "s3.json").write_text(json.dumps(identities))
    # The server runs as another user inside the container; pytest's temp dirs are 0700.
    config_dir.chmod(0o755)
    (config_dir / "s3.json").chmod(0o644)
    _podman("rm", "-f", "-t", "0", CONTAINER)
    _podman(
            "run", "-d", "--name", CONTAINER,
            "-p", f"127.0.0.1:{PORT}:8333",
            "-v", f"{config_dir}:/cfg:ro",
            # SSE-S3 needs a key-encryption key; a new throwaway one for every run.
            "-e", f"WEED_S3_SSE_KEK={secrets.token_hex(32)}",
            IMAGE, "server", "-dir=/data", "-s3", "-s3.port=8333",
            "-s3.config=/cfg/s3.json", "-master.volumeSizeLimitMB=64",
        check=True,
    )  # fmt: skip
    return f"http://127.0.0.1:{PORT}"


def _client(endpoint: str, secret: str = SECRET_KEY) -> S3Client:
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name="us-east-1",
        aws_access_key_id=ACCESS_KEY,
        aws_secret_access_key=secret,
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 1}),
    )


def _wait_for_bucket(client: S3Client) -> None:
    deadline = time.monotonic() + 90
    while True:
        try:
            client.create_bucket(Bucket=BUCKET)
            return
        except ClientError as error:
            if error.response["Error"]["Code"] in ("BucketAlreadyOwnedByYou",):
                return
            last: Exception = error
        except BotoCoreError as error:
            last = error
        if time.monotonic() > deadline:
            pytest.fail(f"S3 test server did not start in 90 s: {last}")
        time.sleep(1)


@pytest.fixture(scope="module")
def endpoint(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    given = os.environ.get("S3_TEST_ENDPOINT")
    url = given or _start_container(tmp_path_factory.mktemp("seaweedfs"))
    try:
        _wait_for_bucket(_client(url))
        yield url
    finally:
        if not given:
            _podman("rm", "-f", "-t", "0", CONTAINER)


def _config(endpoint: str, **changes: str) -> StorageConfig:
    values = {
        "endpoint": endpoint,
        "bucket": BUCKET,
        "access_key": ACCESS_KEY,
        "secret_key": SECRET_KEY,
    } | changes
    return StorageConfig(**values)


def test_round_trip_dedup_and_encryption_on_real_server(endpoint: str) -> None:
    store = ObjectStore(_config(endpoint))
    store.check()
    data = b"%PDF-1.7 integration " * 500
    first = store.put_document("PPIP", 2026, 9001, data, "pdf")
    again = store.put_document("PPIP", 2026, 9001, data, "pdf")
    assert (first.created, again.created) == (True, False)
    assert store.get(first.key) == data
    assert store.sha256_of(first.key) == first.sha256
    head = _client(endpoint).head_object(Bucket=BUCKET, Key=first.key)
    assert head["ServerSideEncryption"] == "AES256"


def test_missing_bucket_on_real_server_fails_clearly(endpoint: str) -> None:
    store = ObjectStore(_config(endpoint, bucket="tenderscout-missing"))
    with pytest.raises(StorageError, match="'tenderscout-missing' does not exist"):
        store.check()
    with pytest.raises(StorageError, match="'tenderscout-missing' does not exist"):
        store.put("runs/1/har.zip", b"x", "application/zip")


def test_wrong_secret_on_real_server_fails_clearly(endpoint: str) -> None:
    store = ObjectStore(_config(endpoint, secret_key="wrong-secret-for-tests"))
    with pytest.raises(StorageError, match="S3_ACCESS_KEY") as caught:
        store.check()
    assert "wrong-secret-for-tests" not in str(caught.value)
    with pytest.raises(StorageError, match="S3_ACCESS_KEY"):
        store.put("runs/1/har.zip", b"x", "application/zip")
