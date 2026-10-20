#!/usr/bin/env bash
# Daily copy of the cluster results to this Mac, run by the LaunchAgent that
# scripts/install_daily_sync.sh installs (it copies this script to ~/Library/Application Support,
# because macOS does not let background jobs read the Desktop folder). Copies only, computes
# nothing. Stops and removes itself after END_DATE.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

END_DATE="${MIETCHECK_SYNC_END:-2027-01-31}"   # presentation period; change when the date is fixed
KEEP_SNAPSHOTS=3
LABEL=de.bht.mietcheck.daily-sync

notify() {
  osascript -e "display notification \"$1\" with title \"MietCheck sync\"" >/dev/null 2>&1 || true
}

if [[ "$(date +%F)" > "$END_DATE" ]]; then
  echo "$(date '+%F %T') end date $END_DATE passed - removing the daily sync"
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
  rm -rf "$HERE"
  exit 0
fi

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! kubectl get pods --request-timeout=20s >/dev/null 2>&1; then
  echo "$(date '+%F %T') cluster not reachable (VPN off or login expired) - skipped"
  notify "Übersprungen: Cluster nicht erreichbar (VPN/Login). Nachholen mit: make sync"
  exit 0
fi

DEST="${MIETCHECK_SYNC_DIR:-$HOME/MietCheck-data}"
if "$HERE/sync_from_cluster.sh"; then
  ls -1t "$DEST"/snapshots/mietcheck-*.db 2>/dev/null | tail -n +$((KEEP_SNAPSHOTS + 1)) | xargs rm -f
  echo "$(date '+%F %T') sync ok"
  notify "Daten vom Cluster aktualisiert."
else
  echo "$(date '+%F %T') sync failed"
  notify "Sync fehlgeschlagen – Log: ~/Library/Logs/mietcheck-sync.log"
fi
