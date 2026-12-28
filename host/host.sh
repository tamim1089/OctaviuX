#!/usr/bin/env bash
# Rents a T4 on your own Google Colab account and runs the language model there.
#   host/host.sh on [hours]    starts it and stops it by itself after that time (1 hour if you do not say)
#   host/host.sh off           stops it now
# Needs the colab command, signed in. A T4 costs about 1.3 units an hour, also while it does nothing.
set -euo pipefail
cd "$(dirname "$0")"
me=$PWD/host.sh; name=${OCTAVIUX_SESSION:-octaviux}; file=../models/llm/host.json; export COLUMNS=200

case "${1:-}" in
on)
  hours=${2:-1}; [[ $hours =~ ^[0-9]{1,2}$ ]] || { echo "hours must be a whole number"; exit 1; }
  mkdir -p ../models/llm; work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
  (umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$work/key")
  colab sessions 2>/dev/null | grep -q "$name" || colab new -s "$name" --gpu T4
  # The clock starts before anything else, so a failure below cannot leave the machine on.
  systemctl --user stop octaviux-host-off.timer 2>/dev/null || true
  systemd-run --user --quiet --collect --unit=octaviux-host-off --on-calendar="$(date -d "+$hours hours" '+%F %T')" --setenv=PATH="$PATH" --setenv=OCTAVIUX_SESSION="$name" "$me" off
  colab upload -s "$name" "$work/key" /content/key >/dev/null
  colab upload -s "$name" gate.py /content/gate.py >/dev/null
  address=$(colab exec -s "$name" --timeout 600 -f start.py 2>&1 | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1)
  [ -n "$address" ] || { echo "It did not start. Stopping the machine."; "$me" off; exit 1; }
  (umask 077; python3 -c 'import json,sys; print(json.dumps({"url": sys.argv[1], "key": open(sys.argv[2]).read().strip()}))' "$address" "$work/key" > "$file")
  # A new address can take a while to be known everywhere, so this asks a real question before it says "on".
  python3 - "$file" <<'PY' || { echo "The laptop cannot reach it. Stopping the machine."; "$me" off; exit 1; }
import json, sys, time, urllib.request
h, end = json.load(open(sys.argv[1])), time.time() + 120
q = json.dumps({"messages": [{"role": "user", "content": "Say yes."}], "options": {"num_predict": 3}}).encode()
while True:
    try:
        r = urllib.request.Request(h["url"] + "/api/chat", q, {"Authorization": "Bearer " + h["key"], "Content-Type": "application/json", "User-Agent": "octaviux"})
        json.load(urllib.request.urlopen(r, timeout=15))["message"]
        break
    except (OSError, ValueError, KeyError) as x:
        why = getattr(x, "reason", x)
        if time.time() > end:
            sys.exit(f"Last answer: {why}")
        time.sleep(3)
PY
  echo "On until $(date -d "+$hours hours" +%H:%M)."
  ;;
off)
  rm -f "$file"
  colab stop -s "$name" || true
  systemctl --user stop octaviux-host-off.timer 2>/dev/null || true
  colab sessions
  ;;
*) sed -n '2,5p' "$me" | cut -c3-; exit 1 ;;
esac
