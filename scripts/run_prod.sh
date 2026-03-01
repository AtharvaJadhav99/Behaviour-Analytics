#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -d ".venv" ]]; then
  echo "Missing .venv. Create it first: python -m venv .venv"
  exit 1
fi

source .venv/bin/activate

if [[ $# -gt 0 ]]; then
  python src/run_production.py --config "$1"
else
  python src/run_production.py
fi

echo "Production-style run completed successfully."
