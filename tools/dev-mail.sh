#!/usr/bin/env bash
# tools/dev-mail.sh: the local catch-all mail server of staging on the laptop, and for looking at
# e-mails while developing (FR-032, ADR 0038). Mailpit takes every e-mail and delivers none. One podman
# container, tenderscout-mailpit, on 127.0.0.1 only: SMTP on 1025, web page on http://127.0.0.1:8025.
# Its e-mails are in memory: they are gone when the container is removed. The tests do not need it.
#   tools/dev-mail.sh start    start it if nothing answers on the port yet, then wait until ready
#   tools/dev-mail.sh stop     stop the container
#   tools/dev-mail.sh rm       stop and remove the container
#   tools/dev-mail.sh status   say whether it answers
# With Compose instead of podman: docker compose -f docker/compose.dev.yml up -d mailpit
set -euo pipefail

NAME=tenderscout-mailpit
IMAGE=ghcr.io/axllent/mailpit:v1.35.1
HOST=127.0.0.1
SMTP_PORT=1025
WEB_PORT=8025

answers() { # an SMTP server greets with 220
  local greeting
  { exec 3<>"/dev/tcp/$HOST/$SMTP_PORT"; } 2>/dev/null || return 1
  read -r -t 2 greeting <&3 || greeting=""
  exec 3>&-
  [[ "$greeting" == 220* ]]
}

start() {
  answers && return 0
  if ! command -v podman >/dev/null; then
    echo "dev-mail: nothing answers on $HOST:$SMTP_PORT and podman is not installed." >&2
    echo "Start it with: docker compose -f docker/compose.dev.yml up -d mailpit" >&2
    exit 1
  fi
  if podman container exists "$NAME"; then
    podman start "$NAME" >/dev/null
  else
    podman run -d --name "$NAME" -p "$HOST:$SMTP_PORT:1025" -p "$HOST:$WEB_PORT:8025" \
      "$IMAGE" >/dev/null
  fi
  for _ in $(seq 1 30); do
    answers && { echo "dev-mail: ready, read the e-mails at http://$HOST:$WEB_PORT"; return 0; }
    sleep 1
  done
  echo "dev-mail: the mail server on $HOST:$SMTP_PORT did not become ready in 30 s" >&2
  exit 1
}

case "${1:-}" in
  start) start ;;
  stop) podman stop "$NAME" >/dev/null && echo "dev-mail: stopped $NAME" ;;
  rm) podman rm -f "$NAME" >/dev/null && echo "dev-mail: removed $NAME" ;;
  status)
    if answers; then echo "dev-mail: the mail server answers on $HOST:$SMTP_PORT"; else
      echo "dev-mail: nothing answers on $HOST:$SMTP_PORT (run tools/dev-mail.sh start)"; exit 1
    fi
    ;;
  *) echo "usage: tools/dev-mail.sh start|stop|rm|status" >&2; exit 2 ;;
esac
