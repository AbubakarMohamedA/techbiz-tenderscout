"""Celery tasks (Appendix A). The worker imports this package, which imports every task module."""

from __future__ import annotations

from tenderscout.tasks import catalogue, crawl, llm, notify, process

__all__ = ["catalogue", "crawl", "llm", "notify", "process"]
