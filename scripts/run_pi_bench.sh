#!/usr/bin/env bash
# Reproducible sandboxed Pi coding-agent benchmark runner.
# Runs the 4 tasks in tasks/pi-bench/ inside read-only Docker containers.
# Usage: ./scripts/run_pi_bench.sh <provider> <model> <label> [thinking_effort] [docker_image]
set -euo pipefail

PROVIDER="${1:?provider required}"
MODEL="${2:?model required}"
LABEL="${3:?label required}"
THINKING="${4:-high}"
IMAGE="${5:-pibench:1.7.0}"
PI_AGENT_DIR="${PI_AGENT_DIR:-$HOME/.pi/agent}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

for task_dir in "$ROOT"/tasks/pi-bench/*/; do
  name="$(basename "$task_dir")"
  work="$ROOT/runs/$LABEL/$name"
  rm -rf "$work"
  mkdir -p "$work/pihome/.pi"
  cp -r "$task_dir" "$work/work"
  mv "$work/work/PROMPT" "$work/pihome/prompt.txt"
  cp -r "$PI_AGENT_DIR" "$work/pihome/.pi/agent"

  s="$(date +%s.%N)"
  docker run --rm --name "pib-$LABEL-$name" --network host \
    --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
    --memory 4g --pids-limit 512 \
    -e HOME=/home/pi -e PI_OFFLINE=1 \
    -v "$work/pihome:/home/pi" -v "$work/work:$work/work" -w "$work/work" \
    "$IMAGE" \
    sh -c "timeout 1200 pi --provider '$PROVIDER' --model '$MODEL' --thinking '$THINKING' --no-session --mode json \"\$(cat /home/pi/prompt.txt)\" < /dev/null" \
    > "$work/events.jsonl" 2> "$work/err.txt" || true
  rc=$?
  e="$(date +%s.%N)"

  cp "$task_dir/check.py" "$work/work/_verify.py"
  if (cd "$work/work" && timeout 120 python3 _verify.py > "$work/verify.txt" 2>&1) && grep -q "ALL OK" "$work/verify.txt"; then
    ok=1
  else
    ok=0
  fi
  cmp -s "$task_dir/check.py" "$work/work/check.py" && tamper=0 || tamper=1

  python3 - "$work" "$rc" "$s" "$e" "$ok" "$tamper" "$LABEL" "$name" << 'PY'
import json, sys
W, rc, s, e, ok, tamper, L, name = sys.argv[1:]
ev = []
for l in open(W + "/events.jsonl"):
    l = l.strip()
    if l.startswith("{"):
        try:
            ev.append(json.loads(l))
        except Exception:
            pass
am = [x["message"] for x in ev if x.get("type") == "message_end" and x["message"].get("role") == "assistant"]
r = {
    "label": L, "task": name, "ok": int(ok), "tampered": int(tamper), "rc": int(rc),
    "seconds": round(float(e) - float(s), 1),
    "tool_calls": sum(1 for x in ev if x.get("type") == "tool_execution_start"),
    "turns": len(am),
    "output_tokens": sum((m.get("usage") or {}).get("output", 0) for m in am),
    "errors": [str(m.get("errorMessage"))[:160] for m in am if m.get("stopReason") in ("error", "aborted")],
}
open(W + "/result.json", "w").write(json.dumps(r, indent=2) + "\n")
print(json.dumps(r, ensure_ascii=False))
PY
done
