#!/usr/bin/env bash
# Install Downloader for the current user (no sudo needed).
#
#   ./install.sh               install or update
#   ./install.sh --uninstall   remove
set -euo pipefail

APP_DIR="$HOME/.local/share/downloader"
BIN="$HOME/.local/bin/downloader"
DESKTOP_FILE="$HOME/.local/share/applications/downloader.desktop"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -rf "$APP_DIR"
    rm -f "$BIN" "$DESKTOP_FILE"
    echo "Downloader has been removed."
    exit 0
fi

missing=()
for command in python3 yt-dlp ffmpeg; do
    command -v "$command" >/dev/null || missing+=("$command")
done
if ! python3 -c '
import sys, gi
assert sys.version_info >= (3, 11)
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
' 2>/dev/null; then
    missing+=("Python 3.11+ with PyGObject, GTK 4 and libadwaita")
fi

if (( ${#missing[@]} )); then
    echo "Missing dependencies:"
    printf '  - %s\n' "${missing[@]}"
    echo "See README.md for how to install them."
    exit 1
fi

command -v mpv >/dev/null || echo "Tip: install mpv to play downloads in mpv (otherwise your default player is used)."

rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$(dirname "$BIN")" "$(dirname "$DESKTOP_FILE")"
cp "$REPO"/src/*.py "$REPO"/src/style.css "$APP_DIR/"

cat > "$BIN" <<EOF
#!/bin/sh
exec python3 "$APP_DIR/main.py" "\$@"
EOF
chmod +x "$BIN"

install -m 644 "$REPO/downloader.desktop" "$DESKTOP_FILE"

echo "Downloader is installed. Open it from your app menu or run: downloader"
