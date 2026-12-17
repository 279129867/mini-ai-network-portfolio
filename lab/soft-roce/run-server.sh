#!/usr/bin/env bash
# Run one ib_write_bw server test on the host that receives traffic.
# Usage: ./run-server.sh [rdma-device] [message-size] [duration-seconds]
set -euo pipefail

DEV="${1:-rxe0}"
SIZE="${2:-65536}"
DURATION="${3:-30}"

if ! command -v ib_write_bw >/dev/null 2>&1; then
  echo "ib_write_bw not found. Install perftest first." >&2
  exit 1
fi

echo "ib_write_bw server: dev=$DEV size=$SIZE duration=${DURATION}s"
exec ib_write_bw -d "$DEV" -s "$SIZE" -D "$DURATION" --report_gbits

