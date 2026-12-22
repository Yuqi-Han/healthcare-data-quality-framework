#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m unittest -v
python3 run.py
python3 run.py --stage recovery --strict
