#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "==> Creating virtualenv"
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "==> Installing package (editable) with dev extras"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -e ".[dev]"

echo "==> Lint (ruff)"
ruff check seo_audit tests

echo "==> Tests (pytest)"
pytest -q

echo "==> verify.sh OK"
