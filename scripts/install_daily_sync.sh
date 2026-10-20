#!/usr/bin/env bash
# Install (or reinstall) the daily sync as a macOS LaunchAgent: every day at 20:00, or when the
# Mac wakes up if it was asleep then. Remove with: scripts/install_daily_sync.sh --remove
set -euo pipefail
cd "$(dirname "$0")/.."

LABEL=de.bht.mietcheck.daily-sync
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
# Background jobs may not read the Desktop folder: run copies of the scripts from here.
SUPPORT="$HOME/Library/Application Support/MietCheck"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$PLIST"
if [[ "${1:-}" == "--remove" ]]; then
  rm -rf "$SUPPORT"
  echo "daily sync removed"
  exit 0
fi

mkdir -p "$SUPPORT"
cp scripts/daily_sync.sh scripts/sync_from_cluster.sh k8s/sync-pod.yml "$SUPPORT/"

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$SUPPORT/daily_sync.sh</string></array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>20</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/mietcheck-sync.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/mietcheck-sync.log</string>
</dict>
</plist>
PLIST
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "daily sync installed: 20:00 every day until ${MIETCHECK_SYNC_END:-2027-01-31}; log ~/Library/Logs/mietcheck-sync.log"
