#!/usr/bin/env bash
# Capture environment and counter evidence for a Soft-RoCE run.
# Usage: ./collect-evidence.sh [netdev] [rdma-device] [output-dir]
set -euo pipefail

IFACE="${1:-eth0}"
DEV="${2:-rxe0}"
OUT="${3:-out/$(date -u +%Y%m%dT%H%M%SZ)}"

mkdir -p "$OUT"

{
  date -u
  hostname
  uname -a
  echo
  echo "## interfaces"
  ip -br addr
  echo
  echo "## routes"
  ip route
  echo
  echo "## link"
  ip -s link show dev "$IFACE" || true
} >"$OUT/host.txt" 2>&1

rdma link show >"$OUT/rdma-link.txt" 2>&1 || true
ibv_devices >"$OUT/ibv-devices.txt" 2>&1 || true
ethtool -S "$IFACE" >"$OUT/ethtool-S-$DEV-$(date -u +%Y%m%dT%H%M%SZ).txt" 2>&1 || true

echo "Evidence written to $OUT"
echo "Soft-RoCE host counters do not include hardware PFC/ECN telemetry."

