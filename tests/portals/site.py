"""A small web site on 127.0.0.1 that stands in for a portal. No test opens a real one."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

PDF = b"%PDF-1.7 tender document"


@dataclass(frozen=True)
class Answer:
    body: bytes = b""
    status: int = 200
    content_type: str = "text/html; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)


def html(body: str, status: int = 200) -> Answer:
    page = f"<!doctype html><title>Portal</title><body>{body}</body>"
    return Answer(page.encode(), status)


def as_json(value: object, status: int = 200) -> Answer:
    return Answer(json.dumps(value).encode(), status, "application/json")


def redirect(to: str) -> Answer:
    return Answer(status=302, headers={"Location": to})


def attachment(data: bytes, name: str) -> Answer:
    disposition = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Answer(data, 200, "application/pdf", disposition)


PostHandler = Callable[[str, Any], Answer]  # (path, JSON body)


class Site:
    def __init__(self, port: int) -> None:
        self.port = port
        self.url = f"http://127.0.0.1:{port}"
        self.hits: list[str] = []
        self.requests: list[str] = []  # with the query string
        self.user_agents: set[str] = set()
        self.posts: list[tuple[str, Any]] = []
        self._answers: dict[str, list[Answer]] = {}
        self._under: dict[str, Answer] = {}
        self._on_post: dict[str, PostHandler] = {}

    def serve(self, path: str, *answers: Answer) -> None:
        """Give the answers one after the other; the last one stays."""
        self._answers[path] = list(answers)

    def serve_under(self, prefix: str, answer: Answer) -> None:
        """One answer for every path that starts so and has no answer of its own."""
        self._under[prefix] = answer

    def on_post(self, prefix: str, handler: PostHandler) -> None:
        self._on_post[prefix] = handler

    def answer_post(self, path: str, body: Any) -> Answer:
        self.hits.append(path)
        self.posts.append((path, body))
        for prefix, handler in self._on_post.items():
            if path.startswith(prefix):
                return handler(path, body)
        return Answer(b"not here", 404, "text/plain")

    def answer(self, path: str) -> Answer:
        self.hits.append(path)
        waiting = self._answers.get(path)
        if not waiting:
            for prefix, answer in self._under.items():
                if path.startswith(prefix):
                    return answer
            return Answer(b"not here", 404, "text/plain")
        return waiting.pop(0) if len(waiting) > 1 else waiting[0]

    def count(self, path: str) -> int:
        return self.hits.count(path)


@contextmanager
def running_site() -> Iterator[Site]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = self.path.partition("?")[0]
            if path == "/favicon.ico":
                self.send_error(404)
                return
            site.user_agents.add(self.headers.get("User-Agent", ""))
            site.requests.append(self.path)
            self._send(site.answer(path))

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length))
            path = self.path.partition("?")[0]
            self._send(site.answer_post(path, body))

        def _send(self, answer: Answer) -> None:
            self.send_response(answer.status)
            self.send_header("Content-Type", answer.content_type)
            self.send_header("Content-Length", str(len(answer.body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            for name, value in answer.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(answer.body)

        def log_message(self, format: str, *args: object) -> None:
            """Quiet."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    site = Site(server.server_port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield site
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
