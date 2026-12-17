# ADR 0040: Deadline Board

- Status: Accepted
- Date: 2026-12-17 (FR-044)

## Context

Blueprint §14.7 wants one board a night, after the last tender message or at 06:30, by email and pinned in
Telegram. Open points:

- A Celery chord cannot tell when the night is over: no task results are stored, and a Claude usage limit can
  pause a tender for hours.
- PPIP is read every hour (ADR 0051) and e-GP once a night, so "the run" is not one run.
- The pipeline that queues the tender messages comes later (FR-042).

## Decision

1. **The state is read from the database.** Beat sends `notify.deadline_board` every 5 minutes. Before the cut-off
   the board goes when every portal that is on has a successful main or catch-up run since midnight, none is
   running, and each tender evaluated or first seen since the last board has had all its messages (or they
   failed for good). From `DEADLINE_BOARD_CUTOFF` it goes as it is, with "STILL PROCESSING" rows and the
   portals that could not be read.
2. **Once a night.** One `notification` row per night, channel and receiver, without a tender; `payload.night` is the
   key. What failed is tried again at the next look, four times in all.
3. **"New" and "updated"** are counted from the last board that arrived, whose time and closing dates are in its row.
4. **The table** holds the open software tenders of the main queue, and those a person chose to pursue or watch.
   Other tenders with nothing to build are only counted: they are in the weekly digest (§9.3.1).
5. **Days off** are weekends, the Kenyan holidays of the `holidays` package and `deadline_board.extra_holidays`. The
   warning shows on a day off and on the first working day after it, and names every day off before it.
6. **Calendar file:** closing and clarification dates only. Event IDs stay the same every night, so a calendar moves
   an event instead of adding one. The `icalendar` package writes it.
7. **Telegram:** one message that fits, then the two files, then the pin. The last board is unpinned. `/deadlines`
   gives every row.
8. **Storage down:** the board still goes; only the stored copy is missing, and that is logged.

## Consequence

- Until FR-042 queues the messages, a new tender stays "STILL PROCESSING" and the board goes at the cut-off.
- The package does not know holidays gazetted at short notice, nor Eid al-Adha. A person adds them to
  `extra_holidays`.
- Left to their own FRs: other dated events and reminders (FR-045, FR-057), clarification letters (FR-063),
  clashes (FR-064), topic links (FR-079), the first-night summary (FR-033).
