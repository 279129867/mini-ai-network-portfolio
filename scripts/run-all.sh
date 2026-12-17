#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONUTF8=1

echo "== unit tests =="
python3 -m unittest discover -s tests

echo "== automation demo =="
python3 -m netops demo

echo "== PFC/ECN teaching simulation =="
python3 -m simulation.pfc_ecn_model

echo "== done =="

