"""The owner's private Telegram bot (§14.3, ADR 0050, ADR 0039).

    send_tender_alert(tender_id)      # alert.py, from the task `notify.tender_telegram`
    manage.py telegram_bot            # bot.py: commands, buttons, files, and what waits (outbox.py)

`commands.py` has the table of commands and names the FR that builds each of the others.
"""
