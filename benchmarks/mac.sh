#!/bin/bash
# Mac defaults for the existing GGUF downloads. Override paths when relocated.
set -euo pipefail
cd "$(dirname "$0")/.."
runtime=${ND_RUNTIME:-/tmp/nd4.mkKUI8}
models=${ND_MODELS:-$HOME/.cache/openwhispr/models}
server="$runtime/bin/llama-server"
gemma="$models/google_gemma-4-E4B-it-Q4_K_M.gguf"
qwen="$models/Qwen_Qwen3.5-9B-Q4_K_M.gguf"
large="$runtime/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf"
for path in "$server" "$gemma" "$qwen" "$large" "${large/00001-of/00002-of}"; do
    if [[ ! -f "$path" ]]; then
        echo "Missing $path" >&2
        exit 1
    fi
done
uv run --locked python -m unittest
case "${1:-all}" in
    all) uv run --locked python -m benchmarks.metal "$server" "$gemma" "$qwen" --suite legacy ;;
    --structured-only) ;;
    *) echo "Usage: bash benchmarks/mac.sh [--structured-only]" >&2; exit 2 ;;
esac
uv run --locked python -m benchmarks.metal "$server" "$gemma" "$qwen" "$large" --suite structured
