#!/usr/bin/env bash
# ============================================================
#  Встановлення голосового режиму Алекса
#  (Whisper large-v3-turbo + Ukrainian TTS, голос Дмитра)
#
#  Усе ставиться ОКРЕМО, у .venv-voice — системний Python і
#  працюючий чат не чіпаються. Після встановлення все працює
#  локально, без хмарних API.
#
#  Запуск:  bash voice/install_voice.sh
# ============================================================
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$HERE")"
VENV="$APP_DIR/.venv-voice"
PY_VER="3.10"

say() { printf '\n\033[1;31m==> %s\033[0m\n' "$*"; }

# ---------------------------------------------------------------- uv
if ! command -v uv >/dev/null 2>&1; then
    say "Встановлюю uv (менеджер Python-пакетів)"
    mkdir -p "$HOME/.uvtool"
    TMP="$(mktemp -d)"
    curl -sSL --retry 8 -o "$TMP/uv.tar.gz" \
      "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz"
    tar xzf "$TMP/uv.tar.gz" -C "$HOME/.uvtool" --strip-components=1
    rm -rf "$TMP"
fi
export PATH="$HOME/.uvtool:$PATH"
command -v uv >/dev/null || { echo "uv не знайдено"; exit 1; }

# ---------------------------------------------------------------- Python 3.10
say "Готую окреме середовище (.venv-voice)"
# ESPNET 202301, на якому побудований robinhad/ukrainian-tts,
# офіційно підтримує Python 3.8–3.10. На системі стоїть 3.12,
# тому беремо окремий інтерпретатор.
uv python install "$PY_VER"
uv venv --python "$PY_VER" "$VENV"

PIP_ARGS=(--python "$VENV/bin/python"
          --index-strategy unsafe-best-match
          --extra-index-url https://download.pytorch.org/whl/cpu)

# ---------------------------------------------------------------- torch (CPU)
say "Встановлюю PyTorch (CPU) — без CUDA, щоб не забирати пам'ять у Ollama"
uv pip install "${PIP_ARGS[@]}" "torch==2.0.0+cpu" "torchaudio==2.0.0+cpu"

# ---------------------------------------------------------------- espnet
say "Встановлюю ESPNET та залежні"
# setuptools<81 обов'язковий: pyworld (через ESPNET) ідефрімно імпортує
# pkg_resources, який прибрали у сучасних setuptools
uv pip install "${PIP_ARGS[@]}" \
    "numpy<2" "scipy<1.12.0" "typeguard<3" "setuptools<81" \
    "espnet==202301" \
    "torch==2.0.0+cpu" "torchaudio==2.0.0+cpu"

# ---------------------------------------------------------------- TTS
say "Встановлюю robinhad/ukrainian-tts (голос Дмитра)"
uv pip install "${PIP_ARGS[@]}" \
    "ukrainian-word-stress==1.1.0" \
    "num2words @ git+https://github.com/savoirfairelinux/num2words.git@3e39091d052829fc9e65c18176ce7b7ff6169772" \
    "ukrainian_accentor @ git+https://github.com/egorsmkv/ukrainian-accentor.git@5b7971c4e135e3ff3283336962e63fc0b1c80f4c" \
    "soundfile" "kaldiio" "sounddevice"
uv pip install "${PIP_ARGS[@]}" \
    "ukrainian-tts @ git+https://github.com/robinhad/ukrainian-tts.git"

# ---------------------------------------------------------------- Whisper
say "Встановлюю faster-whisper (large-v3-turbo)"
uv pip install "${PIP_ARGS[@]}" "faster-whisper"

# ---------------------------------------------------------------- моделі
say "Скачую ваги моделей (один раз, потім працює офлайн)"
mkdir -p "$HERE/models" "$HERE/whisper"
BASE="https://github.com/robinhad/ukrainian-tts/releases/download/v6.0.0"
for f in config.yaml feats_stats.npz spk_xvector.ark model.pth; do
    [ -s "$HERE/models/$f" ] || curl -sSL -C - --retry 10 --retry-delay 5 \
        -o "$HERE/models/$f" "$BASE/$f"
done

WBASE="https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/main"
for f in config.json preprocessor_config.json vocabulary.json tokenizer.json model.bin; do
    [ -s "$HERE/whisper/$f" ] || curl -sSL -C - --retry 10 --retry-delay 5 \
        -o "$HERE/whisper/$f" "$WBASE/$f"
done

# Маленька модель лише для слова-активатора: «Алекс» вона перевіряє
# за ~0.6 с замість ~3.5 с на turbo. Без неї все працює, тільки
# сигнал лунає помітно пізніше.
say "Скачую маленьку модель для тригера «Алекс» (faster-whisper-base)"
mkdir -p "$HERE/whisper_wake"
KWAKE="https://huggingface.co/Systran/faster-whisper-base/resolve/main"
for f in config.json tokenizer.json vocabulary.txt model.bin; do
    [ -s "$HERE/whisper_wake/$f" ] || curl -sSL -C - --retry 10 --retry-delay 5 \
        -o "$HERE/whisper_wake/$f" "$KWAKE/$f"
done
echo "    (хочеш точніше — заміни вручну каталог voice/whisper_wake на"
echo "     faster-whisper-small; тригер трохи повільший, але розумніший)"

# ---------------------------------------------------------------- перевірка
say "Перевіряю встановлення"
"$VENV/bin/python" - <<'PY'
import importlib
ok = True
for mod in ("numpy", "scipy", "torch", "torchaudio", "espnet2", "kaldiio",
            "soundfile", "sounddevice", "ukrainian_tts", "faster_whisper"):
    try:
        importlib.import_module(mod)
        print("  OK  ", mod)
    except Exception as exc:
        ok = False
        print("  FAIL", mod, exc)
from ukrainian_tts.tts import Voices, Stress
print("  голос Дмитра:", Voices.Dmytro.value, "| наголоси:", Stress.Dictionary.value)
raise SystemExit(0 if ok else 1)
PY

say "Готово. Тест повного циклу: bash voice/test_cycle.sh"
echo "Перевірка тригера на живому мікрофоні: bash voice/test_wake_word.sh"