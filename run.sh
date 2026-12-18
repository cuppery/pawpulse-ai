#!/usr/bin/env bash
# Start PawPulse on $PORT (default 8000), bound to 0.0.0.0 so it works on any host.
# The database and demo seed data are created automatically on first boot.
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8000}"
exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "$PORT"
