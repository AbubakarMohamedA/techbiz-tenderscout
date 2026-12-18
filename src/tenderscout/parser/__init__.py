"""Untrusted files are opened here, away from the bot's secrets (§16, ADR 0052).

The worker calls `client`. Each file is parsed by a process of its own (`isolated` starts it, `work`
is what it does), which has no secrets, a time limit and a memory limit. On the servers that process
runs in the parser container, behind a Unix socket (`server`); in development on this machine.

Only `client` may import Django or other parts of the bot: the container has none of them.
"""
