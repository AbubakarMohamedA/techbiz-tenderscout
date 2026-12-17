"""`manage.py metrics`: the page that Prometheus reads (§17.1, ADR 0041)."""

from __future__ import annotations

from argparse import ArgumentParser
from typing import Any

from django.core.management import BaseCommand, CommandError

from tenderscout.monitoring import metrics


class Command(BaseCommand):
    help = "Serves the metrics on 127.0.0.1 for Prometheus. Stop it with Ctrl+C."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--port", type=int, default=metrics.PORT)

    def handle(self, *args: Any, **options: Any) -> None:
        port = options["port"]
        try:
            server, thread = metrics.serve(port)
        except OSError as error:
            raise CommandError(f"port {port}: {error.strerror}") from None
        self.stdout.write(f"Metrics: http://{metrics.ADDRESS}:{port}/metrics")
        try:
            thread.join()
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")
        finally:
            server.shutdown()
            server.server_close()
