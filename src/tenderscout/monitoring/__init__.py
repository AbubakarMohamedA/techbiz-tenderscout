"""Monitoring and system alerts (blueprint §17.1, §17.2; FR-047, ADR 0041).

    raise_alert(...)    alerts.py   one alert for the owner (Telegram) and the System Admin (e-mail)
    run_checks()        checks.py   looks for what no job notices by itself, such as a missed run
    send_alert_emails() email.py    sends the System Admin's copies
    registry()          metrics.py  the numbers that Prometheus reads from `manage.py metrics`

Nothing is imported here: portals and the Claude queue use `alerts`, and `checks` uses them.
"""
