# ADR 0008: Object storage client, key layout and the S3 test server

- Status: Accepted
- Date: 2026-12-15 (FR-003)

## Context

FR-003 asks for an S3-compatible storage client with the key layout of blueprint §7, a SHA-256 for
every stored file and server-side encryption on (§16). The blueprint names the servers (MinIO,
AWS S3, Cloudflare R2) and the variables (`S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`,
`S3_SECRET_KEY`). It does not say:

- whether the layout's root folder `tenderscout/` is the bucket or a prefix;
- what to do when a key already holds different bytes;
- how a free-text reference (`AFA/732/RFQ/0078/2026-27`) goes into a file name;
- the timestamp format in `notices/{portal}/{tender_id}/{timestamp}.pdf`;
- which region to sign with.

The FR also asks for a test against a real S3-compatible server if a maintained image exists.
MinIO's registry (`quay.io/minio/minio`) refused anonymous pulls on 15 Dec 2026.

## Decision

1. **Client.** `common/storage.py` (Appendix A puts storage in `common/`), built on `boto3`
   1.45.0. Path-style addressing when `S3_ENDPOINT` is set (self-hosted servers), automatic for AWS
   when it is empty. The region is fixed at `us-east-1`: it is the MinIO and SeaweedFS default and
   R2 accepts it. No new variable.
2. **Bucket = root.** The layout's `tenderscout/` is the bucket (`S3_BUCKET=tenderscout`, as in
   `.env.example`), so keys start at `docs/`, `notices/` and so on. Keys are built only by
   `common/storage_keys.py`.
3. **Encryption and hashes.** Every `put_object` sends `ServerSideEncryption=AES256` (SSE-S3) and the
   SHA-256 of the bytes as the object's `sha256` metadata. `get` checks the bytes against it and
   raises `StorageIntegrityError` on a mismatch or a missing hash.
4. **No duplicates.** Before writing, the store reads the key's metadata. If the same SHA-256 is
   already there it does not write, so storing a file twice does not create a second object (or a
   second version when bucket versioning is on). Documents are content-addressed
   (`docs/…/{sha256}.{ext}`). Under a fixed key (for example, today's Deadline Board), new bytes
   replace the old ones and bucket versioning keeps the history (§16 backups).
5. **Clear errors.** Missing settings raise `StorageConfigError` naming the variables. A missing
   bucket, refused credentials, an unreachable endpoint or any other server error raises
   `StorageError` with what to fix, and never shows a secret. The store checks the bucket once
   before its first write: SeaweedFS (and other servers, for an admin key) create a missing bucket
   on the first PUT, and a mistyped `S3_BUCKET` must stop the bot. Staging and production refuse
   to start without `S3_BUCKET`, `S3_ACCESS_KEY` and `S3_SECRET_KEY`.
6. **Safe names.** References and repository names become one file-name part: each run of
   characters other than letters, digits, `.`, `_` and `-` becomes `_`, and leading or trailing `.`
   and `_` are removed, so a reference can never add a folder. Portals are lower-case in keys
   (`ppip`, `egp`). Notice timestamps are UTC, `YYYYMMDDTHHMMSSZ`.
7. **Tests.** Unit tests use `moto` 5.2.7 (in-process fake, versioned bucket) and botocore's
   `Stubber` for refused credentials. One integration module runs against **SeaweedFS 4.58**
   (`docker.io/chrislusf/seaweedfs:4.58`, published 15 Dec 2026), started by the test as the podman
   container `tenderscout-s3-test` on `127.0.0.1:18334`. It uses throwaway credentials and a new
   random SSE key per run, and the container is removed afterwards. `S3_TEST_ENDPOINT` points the
   test at a server that is already running. Like the database tests it is never skipped.

## Consequences

- One extra HEAD request per write (and one per store for the bucket check). That is cheap next
  to the downloads.
- Self-hosted servers must have SSE-S3 configured (MinIO: a KMS key; SeaweedFS: `s3.sse.kek`), or
  writes fail. That is wanted: §16 requires encryption, so the bot must not store without it.
- The deployment (FR-049) chooses the server and sets `S3_ENDPOINT`; the staging and production
  env files leave it empty (AWS) until then.
- `EGP_ENABLED`, added to Appendix B by the blueprint 3.6 commit during this FR, made FR-001's
  Appendix B coverage test fail. The setting is now read as a typed boolean (`crawl.egp_enabled`,
  default true) and documented in `.env.example`, so `make check` is green again. Honouring the
  switch is left to FR-011.
