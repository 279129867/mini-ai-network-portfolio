#!/usr/bin/env bash
# Run one ib_write_bw client test against the server.
# Usage: ./run-client.sh <server-ip> [rdma-device] [message-size] [duration-seconds]
set -euo pipefail

SERVER="${1:-}"
DEV="${2:-rxe0}"
SIZE="${3:-65536}"
DURATION="${4:-30}"

if [[ -z "$SERVER" ]]; then
  echo "usage: $0 <server-ip> [rdma-device] [message-size] [duration-seconds]" >&2
  exit 2
fi

if ! command -v ib_write_bw >/dev/null 2>&1; then
  echo "ib_write_bw not found. Install perftest first." >&2
  exit 1
fi

echo "ib_write_bw client: server=$SERVER dev=$DEV size=$SIZE duration=${DURATION}s"
exec ib_write_bw -d "$DEV" -s "$SIZE" -D "$DURATION" --report_gbits "$SERVER"

