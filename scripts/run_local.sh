#!/usr/bin/env bash
# Run Rantai Siaga locally in replay mode (no MAGMA credentials needed).
set -euo pipefail
cd "$(dirname "$0")/.."
export MAGMA_MODE=replay DB_PATH=var/local.db
export JWT_SECRET="${JWT_SECRET:-$(head -c 32 /dev/urandom | base64)}"
export JURI_PASSWORD="${JURI_PASSWORD:-juri-lokal-123}" ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin-lokal-123}"
mkdir -p var
uv sync && uv run rantai-seed --reset && uv run rantai-worker --once
uv run rantai-api & uv run rantai-worker &
cd frontend && npm ci && echo "Buka http://localhost:5173 (BPBD: juri / $JURI_PASSWORD)" && npm run dev
