# Contract

This service **publishes** its contract; it lives in [`../api/openapi.yaml`](../api/openapi.yaml), with
the lint rules in [`../api/spectral.yaml`](../api/spectral.yaml). Playbook 3D §4.1 puts the contract in
`api/` for every backend, and the playbook wins over the kit conventions (PROGRESS.md §4). This folder
only points there, so readers of other kits find it.

- **Status:** placeholder for the kit's example feature (`GET /api/v1/applications`, `/health/live`,
  `/health/ready`). It is not an approved MCDA API.
- **Before code:** change `api/openapi.yaml` first, in the same pull request, and bump `info.version`
  (SemVer, separate from the service version; `S3-API-13`).
- **Checks:** the HTTP test `tests/api/test_contract_routes.py` (IT-110: every route Django's URL
  resolver knows is in the contract, and the reverse; IT-111: problem codes match the catalogue); the
  HTTP tests IT-020 and IT-070 check the response and problem shapes; CI adds Spectral, `oasdiff`
  against the last release and Schemathesis against the running service (3D §6 step 4).
- **Consumers** (the mobile and web kits) generate their clients from the tagged release of this file,
  not from a copy.
