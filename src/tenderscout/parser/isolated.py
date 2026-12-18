"""One process per file: a crash, a hang or a file that fills the memory ends that process only."""

from __future__ import annotations

import sys
from pathlib import Path

from tenderscout.documents import programs
from tenderscout.documents.errors import ConversionFailed, ParserStopped

# Twice OCR and conversion, which have limits of their own; a file that takes longer is refused.
TIMEOUT_S = 2 * (programs.OCR_TIMEOUT_S + programs.TIMEOUT_S)
# Address space of the process, and of each program it starts (OCR runs one job, so at most the
# process, ocrmypdf and one of tesseract or gs at a time). Two parsers fit the container's 6 GB; on a
# laptop without the container it bounds what one hostile file can take (ADR 0052).
MAX_MEMORY = 2 * 1024**3
_SOURCE = Path(__file__).resolve().parents[2]
# -I: no PYTHON* variables, and no modules from the folder the document lies in.
_BOOT = (
    "import sys; sys.path.insert(0, sys.argv[1]);"
    "from tenderscout.parser.work import main; main(*sys.argv[2:])"
)


def answer_request(request: Path, answer: Path, work: Path) -> None:
    """`work` is the folder of the process: its temporary files, and nothing else, go there. It gets
    the clean environment of `programs.run`."""
    paths = [str(_SOURCE), str(request), str(answer)]
    command = [sys.executable, "-I", "-c", _BOOT, *paths]
    try:
        programs.run(command, work, timeout_s=TIMEOUT_S, max_memory=MAX_MEMORY)
    except ConversionFailed as error:
        raise ParserStopped("the parser stopped while it read the file") from error
