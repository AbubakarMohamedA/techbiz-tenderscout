"""Celery tasks (Appendix A). The worker imports this package, which imports every task module."""

from __future__ import annotations

from tenderscout.tasks import backup, catalogue, crawl, llm, monitoring, notify, process

__all__ = ["backup", "catalogue", "crawl", "llm", "monitoring", "notify", "process"]
