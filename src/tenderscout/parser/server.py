"""The parser container's only program: it answers on a Unix socket (ADR 0052).

    python -m tenderscout.parser.server /run/parser/parser.sock

It has no network, so the socket in a shared volume is the only way in. A request is the length of
the message and the message (`wire`); so is the answer.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from socketserver import StreamRequestHandler, ThreadingUnixStreamServer
from tempfile import TemporaryDirectory
from typing import BinaryIO, cast

from tenderscout.documents.errors import ParserStopped
from tenderscout.parser import isolated, wire

MAX_REQUEST = 1024**3
IDLE_S = 60.0  # a worker that stops in the middle of its request


class _Handler(StreamRequestHandler):
    timeout = IDLE_S

    def handle(self) -> None:
        source, target = cast(BinaryIO, self.rfile), cast(BinaryIO, self.wfile)
        with TemporaryDirectory(prefix="parser-") as name:
            work = Path(name)
            request, answer = work / "request", work / "answer"
            try:
                size = wire.read_length(source, MAX_REQUEST)
                wire.copy_exactly(source, request, size)
                isolated.answer_request(request, answer, work)
            except wire.BrokenMessage, ParserStopped, OSError:
                return  # no answer: the worker records that the parser stopped
            wire.write_length(target, answer.stat().st_size)
            with answer.open("rb") as file:
                shutil.copyfileobj(file, target)


class ParserServer(ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path: Path) -> None:
        path.unlink(missing_ok=True)  # left by the container that ran before
        super().__init__(str(path), _Handler)
        # The worker runs as another user; only the two of them have the volume.
        path.chmod(0o666)


def main() -> None:
    with ParserServer(Path(sys.argv[1])) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
