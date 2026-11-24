#!/usr/bin/env bash
# ============================================================
#  Перевірка повного голосового циклу БЕЗ вікна чату:
#
#    мікрофон -> Whisper large-v3-turbo -> ШІ (Ollama) ->
#    -> Ukrainian TTS (Dmytro) -> wav-файл
#
#  Корисно, щоб перевірити моделі окремо від GUI.
#  Запуск:  bash voice/test_cycle.sh
# ============================================================
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$(dirname "$HERE")/.venv-voice"
PY="$VENV/bin/python"
OUT="${TMPDIR:-/tmp}/alex_cycle_$$"
mkdir -p "$OUT"

echo "==> 1. Мікрофон (5 секунд). Скажіть щось українською..."
arecord -q -D default -f S16_LE -r 16000 -c 1 -t raw "$OUT/raw.pcm" &
AREC=$!
sleep 5
kill -TERM $AREC 2>/dev/null; wait $AREC 2>/dev/null

python3 - "$OUT/raw.pcm" "$OUT/mic.wav" <<'PY'
import sys, wave
raw, wav = sys.argv[1], sys.argv[2]
with open(raw, 'rb') as f: data = f.read()
with wave.open(wav, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(data)
print("    запис:", round(len(data)/2/16000, 2), "с ->", wav)
PY

echo "==> 2. Розпізнавання (Whisper large-v3-turbo)"
"$PY" - "$OUT/mic.wav" "$OUT/text.txt" <<'PY'
import sys, time
from faster_whisper import WhisperModel
import os
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
t0 = time.time()
model = WhisperModel(os.path.join(root, "voice", "whisper"),
                     device="cpu", compute_type="int8")
print("    модель завантажено за %.1f с" % (time.time() - t0))
t0 = time.time()
segs, info = model.transcribe(sys.argv[1], language="uk", beam_size=5,
                              vad_filter=True)
text = " ".join(s.text.strip() for s in segs).strip()
print("    розпізнано за %.1f с: %r" % (time.time() - t0, text))
open(sys.argv[2], "w").write(text)
PY

TEXT="$(cat "$OUT/text.txt" 2>/dev/null)"
if [ -z "$TEXT" ]; then
    echo "!! Нічого не розпізнано — тест зупинено"
    exit 1
fi

echo "==> 3. Відповідь ШІ (Ollama)"
ANSWER="$(curl -s --max-time 120 http://localhost:11434/api/chat \
    -d '{"model":"qwen3:4b-q4_K_M","stream":false,"think":false,
         "options":{"temperature":0.7},
         "messages":[{"role":"user","content":"'"$TEXT"'"}]}' \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["message"]["content"])')"
echo "    $(echo "$ANSWER" | head -c 300)"

echo "==> 4. Озвучення відповіді (Dmytro)"
"$PY" - "$ANSWER" "$OUT/answer.wav" <<'PY'
import sys, io, os
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
import soundfile as sf
from ukrainian_tts.tts import TTS, Voices, Stress
t0 = time.time()
tts = TTS(cache_folder=os.path.join(root, "voice", "models"), device="cpu")
print("    модель завантажено за %.1f с" % (time.time() - t0))
t0 = time.time()
wav, accented = tts.tts(sys.argv[1][:600], Voices.Dmytro.value,
                         Stress.Dictionary.value, io.BytesIO())
data, fs = sf.read(wav)
sf.write(sys.argv[2], data, fs, "PCM_16", format="wav")
print("    синтез %.1f с -> %s (%.2f с аудіо, %d Гц)"
      % (time.time() - t0, sys.argv[2], len(data)/fs, fs))
print("    наголосами: %s" % accented)
PY

echo "==> 5. Зворотне розпізнавання озвученого (round-trip)"
"$PY" - "$OUT/answer.wav" <<'PY'
import sys, os
from faster_whisper import WhisperModel
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
model = WhisperModel(os.path.join(root, "voice", "whisper"),
                     device="cpu", compute_type="int8")
segs, _ = model.transcribe(sys.argv[1], language="uk", beam_size=5)
print("    почули: %s" % " ".join(s.text.strip() for s in segs).strip())
PY

echo
echo "==> ЦИКЛ ПРАЦЮЄ. Файл озвучення: $OUT/answer.wav"
echo "    послухати:  paplay $OUT/answer.wav"