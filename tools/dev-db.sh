#!/usr/bin/env bash
# tools/dev-db.sh: the local PostgreSQL 16 with pgvector that dev and the tests use (ADR 0006).
# One podman container, tenderscout-pg, on 127.0.0.1:5442 only, trust authentication (no password:
# it is reachable from this machine alone and holds test data only).
#   tools/dev-db.sh start    start it if nothing answers on the port yet, then wait until ready
#   tools/dev-db.sh stop     stop the container (data is kept until `rm`)
#   tools/dev-db.sh rm       stop and remove the container and its data
#   tools/dev-db.sh status   say whether the database answers
# With Compose instead of podman: docker compose -f docker/compose.dev.yml up -d
# In CI the database is a service container on the same port; `start` then finds it running.
set -euo pipefail

NAME=tenderscout-pg
IMAGE=docker.io/pgvector/pgvector:pg16
HOST=127.0.0.1
PORT=${TENDERSCOUT_DEV_DB_PORT:-5442}

answers() { (exec 3<>"/dev/tcp/$HOST/$PORT") 2>/dev/null; }

ready() { # the server accepts queries, not only connections
  if command -v podman >/dev/null && podman container exists "$NAME" 2>/dev/null; then
    # Over TCP: during first-time setup the image runs a socket-only server that must not count.
    podman exec "$NAME" pg_isready -q -h 127.0.0.1 -U tenderscout -d tenderscout
  else
    answers
  fi
}

wait_ready() {
  for _ in $(seq 1 60); do
    ready && return 0
    sleep 1
  done
  echo "dev-db: PostgreSQL on $HOST:$PORT did not become ready in 60 s" >&2
  exit 1
}

start() {
  if answers; then
    wait_ready
    return 0
  fi
  if ! command -v podman >/dev/null; then
    echo "dev-db: nothing answers on $HOST:$PORT and podman is not installed." >&2
    echo "Start the database with: docker compose -f docker/compose.dev.yml up -d" >&2
    exit 1
  fi
  if podman container exists "$NAME"; then
    podman start "$NAME" >/dev/null
  else
    podman run -d --name "$NAME" -p "$HOST:$PORT:5432" \
      -e POSTGRES_USER=tenderscout -e POSTGRES_DB=tenderscout \
      -e POSTGRES_HOST_AUTH_METHOD=trust "$IMAGE" >/dev/null
  fi
  wait_ready
  echo "dev-db: PostgreSQL 16 with pgvector ready on $HOST:$PORT"
}

case "${1:-}" in
  start) start ;;
  stop) podman stop "$NAME" >/dev/null && echo "dev-db: stopped $NAME" ;;
  rm) podman rm -f "$NAME" >/dev/null && echo "dev-db: removed $NAME" ;;
  status)
    if answers; then echo "dev-db: PostgreSQL answers on $HOST:$PORT"; else
      echo "dev-db: nothing answers on $HOST:$PORT (run tools/dev-db.sh start)"; exit 1
    fi
    ;;
  *) echo "usage: tools/dev-db.sh start|stop|rm|status" >&2; exit 2 ;;
esac
