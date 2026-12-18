#!/usr/bin/env bash
# Lightweight unified-memory watchdog for local llama-server systemd user units on Strix Halo.
# Stops the LLM unit if Linux MemAvailable drops below LOW_GIB, and restarts it once
# MemAvailable stays >= HIGH_GIB for RECOVER_SECONDS consecutive seconds.
set -euo pipefail

SVC="${SVC:-muse-glimmer-evo.service}"
LOW_GIB="${LOW_GIB:-8}"
HIGH_GIB="${HIGH_GIB:-36}"
INTERVAL_S="${INTERVAL_S:-5}"
RECOVER_S="${RECOVER_S:-60}"

stopped_by_guard=0
high_streak=0

mem_avail_gib() {
  awk '/^MemAvailable:/ { printf "%d\n", $2 / 1048576 }' /proc/meminfo
}

while true; do
  avail="$(mem_avail_gib)"
  active="$(systemctl --user is-active "$SVC" 2>/dev/null || true)"

  if [[ "$active" == "active" && "$avail" -lt "$LOW_GIB" ]]; then
    echo "$(date -u +%FT%TZ) [memguard] MemAvailable ${avail} GiB < ${LOW_GIB} GiB: stopping ${SVC}" >&2
    systemctl --user stop "$SVC" || true
    stopped_by_guard=1
    high_streak=0
  elif [[ "$stopped_by_guard" -eq 1 && "$active" != "active" ]]; then
    if [[ "$avail" -ge "$HIGH_GIB" ]]; then
      high_streak=$((high_streak + INTERVAL_S))
      if [[ "$high_streak" -ge "$RECOVER_S" ]]; then
        echo "$(date -u +%FT%TZ) [memguard] MemAvailable ${avail} GiB >= ${HIGH_GIB} GiB for ${RECOVER_S}s: restarting ${SVC}" >&2
        systemctl --user start "$SVC" || true
        stopped_by_guard=0
        high_streak=0
      fi
    else
      high_streak=0
    fi
  fi

  sleep "$INTERVAL_S"
done
