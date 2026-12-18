"""The outside programs that read untrusted files: LibreOffice and ocrmypdf (ADR 0014).

They get a clean environment (no credentials of the bot), a home folder of their own, only file
names the bot chose, and a time limit after which they and their children are stopped.
"""

from __future__ import annotations

import os
import resource
import shutil
import signal
import subprocess
import sys
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from tenderscout.documents.archive import MAX_BYTES
from tenderscout.documents.errors import ConversionFailed

TIMEOUT_S = 300.0
OCR_TIMEOUT_S = 3600.0  # a fully scanned tender of 300 pages
_CPU_S = 2 * 3600
_FILE_BYTES = 4 * MAX_BYTES  # what a ZIP unpacks to, and room to convert it

# No macros, no active content, no fetching of linked pictures or sheets.
_PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
{items}
</oor:items>
"""
_SECURITY = {
    "DisableMacrosExecution": "true",
    "MacroSecurityLevel": "3",
    "DisableActiveContent": "true",
    "BlockUntrustedRefererLinks": "true",
}
_SCRIPTING = "/org.openoffice.Office.Common/Security/Scripting"


class ProgramMissing(RuntimeError):
    """A program the worker needs is not installed: not the document's fault."""


def run(
    command: Sequence[str],
    workdir: Path,
    *,
    timeout_s: float = TIMEOUT_S,
    max_memory: int | None = None,
) -> None:
    """`max_memory`: the address space of the program and of each program it starts, set before
    it runs its first instruction (ADR 0052)."""
    program = _find(command[0])
    environment = {
        "PATH": os.pathsep.join([str(Path(program).parent), os.defpath]),
        "HOME": str(workdir),
        "TMPDIR": str(workdir),
        "LANG": "C.UTF-8",
    }
    name = Path(program).name
    process = subprocess.Popen(  # noqa: S603  (a fixed program; no shell)
        [program, *command[1:]],
        cwd=workdir,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        preexec_fn=None if max_memory is None else partial(_set_limits, max_memory),  # noqa: PLW1509 (no threads touched)
    )
    try:
        code = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired as error:
        raise ConversionFailed(f"{name} did not finish in {timeout_s:g} s") from error
    finally:
        _stop_group(process)
    if code != 0:
        raise ConversionFailed(f"{name} stopped with exit code {code}")


def _set_limits(max_memory: int) -> None:
    """In the new process, before the program: they hold for whatever it starts too."""
    limits = {
        resource.RLIMIT_AS: max_memory,
        resource.RLIMIT_CPU: _CPU_S,
        resource.RLIMIT_FSIZE: _FILE_BYTES,
        resource.RLIMIT_CORE: 0,  # a core dump would hold the document
    }
    for kind, most in limits.items():
        _, hard = resource.getrlimit(kind)
        if hard != resource.RLIM_INFINITY:
            most = min(most, hard)
        resource.setrlimit(kind, (most, most))


def _find(name: str) -> str:
    program = shutil.which(name)
    if program is None:
        raise ProgramMissing(f"{name} is not installed on this machine")
    return program


def _stop_group(process: subprocess.Popen[bytes]) -> None:
    """Stop the program and whatever it started and left running."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def convert(source: Path, to: str, workdir: Path) -> Path:
    """`source` as a `to` file (pdf, xlsx), made by LibreOffice."""
    profile = workdir / "profile"
    _write_profile(profile)
    command = [
        "soffice", f"-env:UserInstallation={profile.as_uri()}",
        "--headless", "--norestore", "--nolockcheck", "--nodefault",
        "--convert-to", to, "--outdir", str(workdir / "converted"), str(source),
    ]  # fmt: skip
    run(command, workdir)
    result = workdir / "converted" / f"{source.stem}.{to}"
    if not result.is_file():  # it exits with 0 when it cannot open the file
        raise ConversionFailed("LibreOffice could not open the file")
    return result


def _write_profile(profile: Path) -> None:
    items = "\n".join(
        f'<item oor:path="{_SCRIPTING}"><prop oor:name="{name}" oor:op="fuse">'
        f"<value>{value}</value></prop></item>"
        for name, value in _SECURITY.items()
    )
    (profile / "user").mkdir(parents=True, exist_ok=True)
    (profile / "user/registrymodifications.xcu").write_text(
        _PROFILE.format(items=items), encoding="utf-8"
    )


def ocr(source: Path, target: Path, mode: str, workdir: Path) -> None:
    """Add a text layer to the scanned pages of `source`. `-I`: Python modules lying next to
    the document are never imported. One job: each job is a process with the parser's whole
    memory cap, so more jobs would multiply it (ADR 0052)."""
    for needed in ("tesseract", "gs"):  # ocrmypdf starts these itself
        _find(needed)
    command = [
        sys.executable, "-I", "-m", "ocrmypdf", mode, "--language", "eng",
        "--rotate-pages", "--optimize", "0", "--output-type", "pdf", "--jobs", "1",
        "--quiet", str(source), str(target),
    ]  # fmt: skip
    run(command, workdir, timeout_s=OCR_TIMEOUT_S)
