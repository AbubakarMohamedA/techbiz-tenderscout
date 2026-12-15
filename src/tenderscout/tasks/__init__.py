"""Celery tasks (Appendix A). The worker imports this package, which imports every task module."""

from __future__ import annotations

from tenderscout.tasks import crawl, llm, notify, process

__all__ = ["crawl", "llm", "notify", "process"]
