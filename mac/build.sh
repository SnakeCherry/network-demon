#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
  "") uv run --locked python mac/build.py ;;
  --faces)
    export UV_PROJECT_ENVIRONMENT="${ND_FACE_ENV:-$PWD/runs/faces-env}"
    uv run --locked --extra faces python mac/install_faces.py
    uv run --locked --extra faces python mac/build.py --faces ;;
  *) echo "Usage: bash mac/build.sh [--faces]" >&2; exit 2 ;;
esac
