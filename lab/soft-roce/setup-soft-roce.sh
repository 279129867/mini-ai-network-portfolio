#!/usr/bin/env bash
# Bind Linux soft-RoCE (rxe) to a physical Ethernet netdev.
# Usage: sudo ./setup-soft-roce.sh <netdev> [rdma-device-name]
set -euo pipefail

IFACE="${1:-}"
RDMA_DEV="${2:-rxe0}"

if [[ -z "$IFACE" ]]; then
  echo "usage: sudo $0 <netdev> [rdma-device-name]" >&2
  echo "example: sudo $0 eth0 rxe0" >&2
  exit 2
fi

if [[ "$(id -u)" -ne 0 ]]; then
  echo "run as root (sudo)" >&2
  exit 1
fi

if ! command -v rdma >/dev/null 2>&1; then
  echo "rdma tool not found. Install rdma-core / iproute2 first." >&2
  exit 1
fi

if ! command -v ib_write_bw >/dev/null 2>&1; then
  echo "warning: ib_write_bw not found (install perftest)" >&2
fi

modprobe rdma_rxe
ip link show dev "$IFACE" >/dev/null

if rdma link show | grep -q "netdev $IFACE"; then
  echo "Soft-RoCE is already bound to $IFACE:"
  rdma link show
  exit 0
fi

if rdma link show | grep -qE "link ${RDMA_DEV}/"; then
  echo "RDMA device name $RDMA_DEV already exists. Pick another name." >&2
  rdma link show >&2
  exit 1
fi

# Bring the link up but do not assign an IP here; assign the lab IP separately.
ip link set dev "$IFACE" up

rdma link add "$RDMA_DEV" type rxe netdev "$IFACE"

echo "Soft-RoCE device $RDMA_DEV bound to $IFACE:"
rdma link show

if command -v ibv_devices >/dev/null 2>&1; then
  echo
  echo "Verbs devices:"
  ibv_devices
fi

echo
echo "Reminder: rxe is software RoCE. It does not provide hardware PFC/ECN."
