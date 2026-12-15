#!/usr/bin/env bash
# tools/dev-redis.sh: the local Redis for the job queue and the run locks, for dev and the tests
# (FR-007, ADR 0011). One podman container, tenderscout-redis, on 127.0.0.1:6390 only, without a
# password (reachable from this machine alone) and without persistence: nothing in it must survive.
# Database 0 is for dev, 15 for the tests, which empty it.
#   tools/dev-redis.sh start    start it if nothing answers on the port yet, then wait until ready
#   tools/dev-redis.sh stop     stop the container
#   tools/dev-redis.sh rm       stop and remove the container
#   tools/dev-redis.sh status   say whether Redis answers
# With Compose instead of podman: docker compose -f docker/compose.dev.yml up -d
# In CI Redis is a service container on the same port; `start` then finds it running.
set -euo pipefail

NAME=tenderscout-redis
# The Docker official image, from the AWS mirror (no pull limits).
IMAGE=public.ecr.aws/docker/library/redis:8.12.2-alpine
HOST=127.0.0.1
PORT=6390

answers() { # Redis itself replies, not only the port
  local reply
  { exec 3<>"/dev/tcp/$HOST/$PORT"; } 2>/dev/null || return 1
  printf 'PING\r\n' >&3
  read -r -t 2 reply <&3 || reply=""
  exec 3>&-
  [ "${reply%$'\r'}" = "+PONG" ]
}

start() {
  answers && return 0
  if ! command -v podman >/dev/null; then
    echo "dev-redis: nothing answers on $HOST:$PORT and podman is not installed." >&2
    echo "Start Redis with: docker compose -f docker/compose.dev.yml up -d" >&2
    exit 1
  fi
  if podman container exists "$NAME"; then
    podman start "$NAME" >/dev/null
  else
    podman run -d --name "$NAME" -p "$HOST:$PORT:6379" "$IMAGE" \
      redis-server --save "" --appendonly no >/dev/null
  fi
  for _ in $(seq 1 30); do
    answers && { echo "dev-redis: Redis ready on $HOST:$PORT"; return 0; }
    sleep 1
  done
  echo "dev-redis: Redis on $HOST:$PORT did not become ready in 30 s" >&2
  exit 1
}

case "${1:-}" in
  start) start ;;
  stop) podman stop "$NAME" >/dev/null && echo "dev-redis: stopped $NAME" ;;
  rm) podman rm -f "$NAME" >/dev/null && echo "dev-redis: removed $NAME" ;;
  status)
    if answers; then echo "dev-redis: Redis answers on $HOST:$PORT"; else
      echo "dev-redis: nothing answers on $HOST:$PORT (run tools/dev-redis.sh start)"; exit 1
    fi
    ;;
  *) echo "usage: tools/dev-redis.sh start|stop|rm|status" >&2; exit 2 ;;
esac
