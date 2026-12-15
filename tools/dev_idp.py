"""
Module name   : dev_idp
Purpose       : Local stand-in for the government IdP on a developer machine: issue test tokens.
Description   : On first use creates an ES256 key pair in .dev-idp/ (git-ignored; private key
                file mode 0600) and writes the public key set to .dev-idp/jwks.json, which
                dev.env names in CITIZEN_API_AUTH_JWKS_FILE. Then prints one access token
                (typ at+jwt, <= 60 minutes, issuer and audience of dev.env) for a synthetic
                subject. common.env refuses AUTH_JWKS_FILE outside dev, so these tokens can
                never work in test, UAT or production (S3-IAM-01). Refuses to run when
                CITIZEN_API_ENV is set to anything but dev. Keys come from the cryptography
                library's CSPRNG (S3-SEC-29). The test suite uses issue_token() with its own
                throwaway key directory.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 SEC-01      Requirements : REQ-TBD
Unit tests    : tests/support/tokens.py uses it for every API test; tools/smoke.sh (SMK-05..SMK-18)
Hard-coding approval : none (dev tool; values match config/environments/dev.env)
Security notes: S3-IAM-01, S3-IAM-04, S3-SEC-29
Sample execute: .venv/bin/python tools/dev_idp.py citizen-demo-001 --scope applications:read --minutes 15

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
2026-12-12 | Project-Kits R06 | CR-0001 | SAST | P-256 kept for ES256 (nosemgrep with reason)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

DEFAULT_DIR = Path(".dev-idp")
ISSUER = "https://idp.dev.example.go.ke"
AUDIENCE = "citizen-api"
MAX_MINUTES = 60  # S3-IAM-04: access tokens live at most 60 minutes


def signing_key(directory: Path) -> tuple[ec.EllipticCurvePrivateKey, str]:
    """Load the dev key pair, creating it (and jwks.json) on first use."""
    private_file = directory / "private.pem"
    kid_file = directory / "kid"
    if not private_file.exists():
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Semgrep insufficient-ec-key-size wants P-384+, but ES256 is defined on P-256 (RFC 7518
        # §3.4) and is in the HC-004 allow-list the IdP uses; this is the dev stand-in only.
        key = ec.generate_private_key(ec.SECP256R1())  # nosemgrep: python.cryptography.security.insufficient-ec-key-size.insufficient-ec-key-size  # fmt: skip
        kid = str(uuid.uuid4())
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        fd = os.open(private_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(pem)
        kid_file.write_text(kid, encoding="utf-8")
        public: dict[str, Any] = json.loads(
            jwt.algorithms.ECAlgorithm.to_jwk(key.public_key())
        )
        public.update({"kid": kid, "alg": "ES256", "use": "sig"})
        (directory / "jwks.json").write_text(json.dumps({"keys": [public]}, indent=2))
    loaded = serialization.load_pem_private_key(
        private_file.read_bytes(), password=None
    )
    if not isinstance(loaded, ec.EllipticCurvePrivateKey):
        raise SystemExit("dev-idp: unexpected key type")
    return loaded, kid_file.read_text(encoding="utf-8").strip()


def issue_token(  # noqa: PLR0913 - mirrors the token claims one to one
    subject: str,
    *,
    scope: str = "applications:read",
    minutes: int = 15,
    client: str = "citizen-portal-dev",
    directory: Path = DEFAULT_DIR,
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    extra: dict[str, Any] | None = None,
    headers: dict[str, Any] | None = None,
) -> str:
    key, kid = signing_key(directory)
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "iat": now,
        "nbf": now,
        "exp": now + minutes * 60,
        "jti": str(uuid.uuid4()),
        "scope": scope,
        "client_id": client,
    }
    claims.update(extra or {})
    header = {"typ": "at+jwt", "kid": kid}
    header.update(headers or {})
    return jwt.encode(claims, key, algorithm="ES256", headers=header)


def main(argv: list[str]) -> int:
    if os.environ.get("CITIZEN_API_ENV", "dev") != "dev":
        print("dev-idp: refused, CITIZEN_API_ENV is not dev", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description="Issue a dev access token")
    parser.add_argument("subject", nargs="?", default="citizen-demo-001")
    parser.add_argument("--scope", default="applications:read")
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--client", default="citizen-portal-dev")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9._:@|-]{1,64}", args.subject) or not (
        1 <= args.minutes <= MAX_MINUTES
    ):
        parser.error("subject must be 1-64 safe characters; minutes 1..60")
    print(
        issue_token(
            args.subject, scope=args.scope, minutes=args.minutes, client=args.client
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
