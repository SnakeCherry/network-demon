#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$HOME/.nix-profile/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
app="$PWD/runs/faces/The Networker.app"

trap 'echo "Rebuild stopped. See the error above."; if [[ -t 0 ]]; then read -r -p "Press Return to close." || true; fi' ERR
command -v uv >/dev/null || { echo 'Install uv before rebuilding.'; false; }

echo 'Closing The Networker…'
/usr/bin/swift - <<'SWIFT'
import AppKit
let apps = NSRunningApplication.runningApplications(withBundleIdentifier: "local.thenetworker.workspace")
for app in apps { app.terminate() }
let deadline = Date().addingTimeInterval(30)
while apps.contains(where: { !$0.isTerminated }) {
    if Date() >= deadline {
        print("The Networker did not quit within 30 seconds. Quit it from the menu bar and retry.")
        exit(1)
    }
    RunLoop.current.run(until: Date().addingTimeInterval(0.2))
}
SWIFT

echo 'Building The Networker with photo tagging…'
bash mac/build.sh --faces
echo 'Opening the rebuilt app…'
/usr/bin/open "$app"
echo 'Done.'
