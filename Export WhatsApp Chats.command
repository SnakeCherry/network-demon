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
echo 'Opening WhatsApp Web in Firefox. Follow the instructions in this window.'
./scripts/export-whatsapp "$@"
