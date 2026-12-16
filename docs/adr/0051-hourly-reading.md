# ADR 0051: PPIP every hour, e-GP four times a day

**Status:** Accepted · **Date:** 16 December 2026 · **Requirement:** §8.1, FR-007 · **Decided by:** the owner

## Context
The blueprint had one run a night. The owner wants new tenders sooner and a missed night to matter less.
Every e-GP run opens the whole Active list, and e-GP's exception is for a bot that browses like a person (§3.1.1).

## Decision
1. Staging and production read PPIP every hour and e-GP at 00:00, 08:00, 12:00 and 16:00 (Nairobi time).
2. `EGP_RUN_CRON` gives e-GP its own times. Empty means both portals in the main run, as before; dev keeps that.
3. An hourly PPIP run that cannot start within 55 minutes is dropped; the next one does its work.

## Consequence
The ledger (ADR 0036) skips unchanged tenders. One crawl worker still reads one portal at a time. The Deadline Board,
reminders and catch-up times do not change; FR-016 must take the new times into account. If e-GP objects, set fewer
times or `EGP_ENABLED=false`.
