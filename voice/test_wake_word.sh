#!/usr/bin/env bash
# ============================================================
#  Перевірка режиму «завжди слухаю» на живому мікрофоні.
#
#  Запускає рушій, вмикає слухання і просить сказати фрази.
#  Показує, що Алекс почув, а що проігнорував.
#
#  Запуск:  bash voice/test_wake_word.sh
# ============================================================
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$(dirname "$HERE")/.venv-voice"
PY="$VENV/bin/python"
WORD="${1:-алекс}"
SECONDS_TO_LISTEN="${2:-25}"

[ -x "$PY" ] || { echo "!! немає .venv-voice — запусти voice/install_voice.sh"; exit 1; }

cat <<EOF

  👂 Перевірка «завжди слухаю»
  ------------------------------------------
  1) скажіть будь-яку фразу без слова-активатора
     (наприклад «яка сьогодні погода») — її мають проігнорувати
  2) скажіть «$WORD» — пролунає короткий сигнал
  3) після сигналу скажіть команду окремо, наприклад «покажи час»

  (Якщо сказати «$WORD, покажи час» одним подихом, команду
   доведеться повторити після сигналу — так і має бути.)

  Слухаю ${SECONDS_TO_LISTEN} секунд…

EOF

"$PY" - "$WORD" "$SECONDS_TO_LISTEN" "$HERE" <<'PY'
import json
import os
import subprocess
import sys
import time

word, seconds, here = sys.argv[1], int(sys.argv[2]), sys.argv[3]
engine = os.path.join(here, "engine.py")
py = sys.executable

proc = subprocess.Popen([py, engine], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        text=True, bufsize=1)

events = []
import threading


def reader():
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        events.append(msg)


threading.Thread(target=reader, daemon=True).start()


def send(msg):
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()


def wait_for_event(event, timeout):
    end = time.time() + timeout
    while time.time() < end:
        for msg in events:
            if msg.get("event") == event:
                return msg
        time.sleep(0.1)
    return None


send({"cmd": "load_asr", "device": "cpu", "compute_type": "int8", "id": 1})
print("завантажую Whisper…", flush=True)
if not wait_for_event("log", 240) or not any(
        "готовий" in m.get("message", "") for m in events):
    time.sleep(1)
print("Whisper готовий, вмикаю слухання…", flush=True)
send({"cmd": "wake_start", "word": word, "beep": True, "timeout": 8.0,
      "id": 2})
wait_for_event("wake_state", 10)

deadline = time.time() + seconds
beeps = 0
while time.time() < deadline:
    time.sleep(0.3)
    for msg in list(events):
        if msg.get("event") == "beep":
            events.remove(msg)
            beeps += 1
            print("  🔔 почув слово-активатор «%s»" % word, flush=True)
        elif msg.get("event") == "wake_command":
            events.remove(msg)
            print("  💬 команда: %s" % msg.get("text", ""), flush=True)
send({"cmd": "wake_stop", "id": 3})
send({"cmd": "quit", "id": 4})
try:
    proc.wait(timeout=8)
except subprocess.TimeoutExpired:
    proc.kill()

print("\nсигналів: %d, команд: %d" % (
    beeps, sum(1 for m in events if m.get("event") == "wake_command")))
print("Перевірка завершена.")
PY
