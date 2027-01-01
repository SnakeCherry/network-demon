# Export WhatsApp chats on macOS

Double-click **Export WhatsApp Chats.command** in the repository root to start a full export. Keep Terminal open and press Return after Firefox has synced.

With Firefox and uv installed, run `./scripts/export-whatsapp --limit 1` from the project root. The first run needs internet access for Selenium and its Firefox driver. Link the dedicated Firefox window with your phone. Use English, maximize the window, select All, clear filters, wait for sync, then press Return in Terminal. Opening conversations may mark them read.

Check the ZIP in ~/Downloads/WhatsApp Exports. Run `./scripts/export-whatsapp` to continue through the visible list and attempt Archived. Ctrl-C stops the run. Keep the window undisturbed. If a download times out, rerun with `--timeout 900`. Incomplete transfers stay in a hidden .incoming- directory. Unsupported menus are counted and skipped. An unexpected interface or ambiguous download stops the run.

Each ZIP retains WhatsApp's contents. Filenames use a hash of list, display name and occurrence to avoid revealing names in logs. Resume assumes stable names and ordering among namesakes. A new message, renamed contact or reordered list can lead to omissions or repeats. Use `--output "$HOME/Downloads/WhatsApp-$(date +%Y%m%d-%H%M%S)"` for a fresh snapshot. A completed pass cannot establish that every phone conversation was available. Locked or unsynced chats may be missing. Web exports exclude media and disappearing or view-once messages. Group exports are saved too, although Networker's contact importer expects two-person exports.

Protect these unencrypted archives. The separate Firefox profile in ~/Library/Application Support/Networker WhatsApp Export/Firefox stays linked until you sign out or unlink it from your phone. After export, completed ZIPs including resumed files go into Live contacts. Existing matches use the normal WhatsApp evidence checks. Open Review for unresolved contacts and separately archived group or sparse transcripts. Use `--export-only` to disable import or `--import-only` to retry the folder without Firefox.
