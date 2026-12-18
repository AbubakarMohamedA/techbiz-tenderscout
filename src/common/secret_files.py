"""Where the value of a <NAME>_FILE setting comes from (§16, ADR 0052).

The default reads a file: under ~/.config/tenderscout/ on the laptop, mounted by the secret manager on
a server (Docker secrets, Vault Agent and Doppler all give files). For a manager that does not,
give EnvReader another `SecretReader`: it gets what stands in <NAME>_FILE.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

type SecretReader = Callable[[str], str]

_OTHERS = 0o077


class SecretUnreadable(Exception):
    """The message completes "<NAME>_FILE ..." and never holds the path or the value."""


def read_secret_file(path: str) -> str:
    """A file of our own must be closed to other users. One that another user owns (root, for a
    mounted secret) is the secret manager's affair."""
    try:
        with Path(path).open(encoding="utf-8") as file:
            status = os.fstat(file.fileno())
            if status.st_uid == os.geteuid() and status.st_mode & _OTHERS:
                raise SecretUnreadable("can be read by other users: chmod 600")
            return file.read()
    except (OSError, UnicodeDecodeError) as error:
        raise SecretUnreadable("cannot be read") from error
