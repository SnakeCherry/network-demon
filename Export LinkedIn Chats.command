#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$HOME/.nix-profile/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

finish() {
    status=$?
    if [[ -t 0 ]]; then
        if [[ $status -ne 0 ]]; then echo 'Export stopped. Check the message above.'; fi
        read -r -p 'Press Return to close.' || true
    fi
}
trap finish EXIT
echo 'LinkedIn exports import into The Networker (Live contacts). Follow the instructions in this window.'
export SE_AVOID_STATS=true
uv run --inexact --locked --group export python -m the_networker.linkedin_export "$@"
