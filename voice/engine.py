#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Голосовий рушій Алекса — окремий процес.

Живє у віртуальному середовищі .venv-voice (Python 3.10 + torch + espnet +
faster-whisper). Запускається app.py як дочірній процес і спілкується
JSON-повідомленнями через stdin/stdout.

Протокол (один JSON на рядок):

    -> {"id": 1, "cmd": "load_asr",  "model": "...", "device": "cpu", ...}
    <- {"id": 1, "ok": true, "result": {...}}

    -> {"id": 2, "cmd": "load_tts",  "model_dir": "...", "voice": "dmytro"}
    -> {"id": 3, "cmd": "asr", "wav": "/tmp/x.wav"}
    <- {"id": 3, "ok": true, "result": {"text": "..."}}

    -> {"id": 4, "cmd": "tts", "text": "...", "out": "/tmp/y.wav"}
    <- {"id": 4, "ok": true, "result": {"accented": "...", "seconds": 3.1}}

    -> {"id": 8, "cmd": "say", "text": "..."}   # озвучити частинами
    <- {"event": "speech_start", "chunks": 3}
    <- {"event": "speech_done",  "chunks": 3, "seconds": 7.2}

    -> {"id": 5, "cmd": "play", "wav": "/tmp/y.wav"}
    <- {"id": 5, "ok": true}
    <- {"event": "playback_done"}          (без id — подія)

    -> {"id": 6, "cmd": "wake_start", "word": "алекс", "beep": true}
    <- {"event": "wake_state", "state": "listening", "word": "алекс"}
    <- {"event": "wake_state", "state": "armed",    "word": "алекс"}
    <- {"event": "wake_command", "text": "що нового"}   ( команда після слова)
    -> {"id": 7, "cmd": "wake_stop"}

    -> {"id": 0, "cmd": "stop"}             (зупинити відтворення)
    -> {"id": 0, "cmd": "quit"}

Усі бібліотечні print() перенаправлено у stderr, щоб не псути протокол.
"""

import os
import re
import sys
import json
import math
import time
import array
import wave
import queue
import difflib
import tempfile
import threading
import traceback
import collections

# engine.py живе у voice/ і запускається як дочірній процес —
# додаємо батьківську теку у sys.path, щоб знайти chat_log.py
_HERE = os.path.dirname(os.path.abspath(__file__))
_APP_ROOT = os.path.dirname(_HERE)
if _APP_ROOT not in sys.path:
    sys.path.insert(0, _APP_ROOT)

from chat_log import get_logger, setup_logging

# --- протоколний stdout (справжній), бібліотеки пишуть у stderr -------------
_PROTO = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8",
                   buffering=1)
sys.stdout = sys.stderr

log = get_logger("shitchat.engine")

# Єдиний zero-point для всього застосунку: app.py кладе його в оточення,
# дочірній рушій читає тут. perf_counter у кожному процесі свій, тому
# для логів беремо саме epoch-мілісекунди.
START_MS = int(os.environ.get("SHITCHAT_START_MS")
               or int(time.time() * 1000))


def startup_log(stage, detail=""):
    log.info("startup %s elapsed_ms=%d pid=%d %s",
             stage, int(time.time() * 1000) - START_MS, os.getpid(), detail)


_EMIT_LOCK = threading.Lock()

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(HERE, "models")
WHISPER_DIR = os.path.join(HERE, "whisper")

# Голос за замовчуванням — Олекса (найкраще підходить імені Алекс)
DEFAULT_VOICE = "oleksa"


def emit(obj):
    """Надіслати один JSON-рядок у протокольний канал."""
    line = json.dumps(obj, ensure_ascii=False)
    with _EMIT_LOCK:
        try:
            _PROTO.write(line + "\n")
            _PROTO.flush()
        except (BrokenPipeError, ValueError):
            pass


def reply(req_id, ok, result=None, error=None):
    msg = {"id": req_id, "ok": bool(ok)}
    if result is not None:
        msg["result"] = result
    if error is not None:
        msg["error"] = str(error)
    emit(msg)


def note(text):
    """Службове повідомлення (не відповідь на запит) — у лог + протокол."""
    log.info("%s", text)
    emit({"event": "log", "message": str(text)})


# ============================================================
#  Відтворення (окремий потік, щоб команда "stop" завжди проходила)
# ============================================================
class Player:
    """Відтворення через власний потік PortAudio.

    Потік відтворення живу окремо, тому команда «stop» проходить
    завжди. Зупинка — це прапорець, який потік перевіряє між
    шматками; сам потік і його закриття робить тільки він, бо
    PortAudio не терпить закриття з іншого потоку.
    """

    CHUNK = 2048

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._stop_flag = False
        self._active = False
        self._sd = None
        self._done = threading.Event()   # виставляється, коли відтворення
        self._done.set()                 # завершилося (для озвучення частинами)

    def _sounddevice(self):
        if self._sd is None:
            import sounddevice as sd
            self._sd = sd
        return self._sd

    def is_active(self):
        with self._lock:
            return self._active

    def play(self, path, quiet=False):
        # Готовий WAV (наприклад, стартове привітання) не має тексту,
        # який можна було б відняти від луни. Частини озвучення не
        # чистять текст — Speaker.say виставляє його перед кожною з них.
        if not quiet:
            SPEECH_TEXT["text"] = ""
        import numpy as np
        import soundfile as sf
        data, fs = sf.read(path, dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        data = np.ascontiguousarray(data, dtype="float32")
        if data.size == 0:
            raise RuntimeError("порожнє аудіо для відтворення")

        # рухій працює у каталозі моделі, тож шлях відносний небезпечний
        path = os.path.abspath(path)
        try:
            self.stop()      # попереднє має добігти кінця
        except Exception as exc:
            log.warning("stop before play: %s", exc)
        sd = self._sounddevice()

        with self._lock:
            self._stop_flag = False
            self._active = True
        self._done.clear()

        def _run():
            stream = None
            try:
                stream = sd.OutputStream(samplerate=fs, channels=1,
                                         dtype="float32")
                stream.start()
                for pos in range(0, len(data), self.CHUNK):
                    with self._lock:
                        if self._stop_flag:
                            break
                    stream.write(data[pos:pos + self.CHUNK])
            except Exception as exc:              # пристрій зникнув тощо
                log.warning("play error: %s", exc)
            finally:
                # потік закриває лише той потік, що його відкрив
                if stream is not None:
                    try:
                        stream.stop()
                        stream.close()
                    except Exception:
                        pass
                with self._lock:
                    self._active = False
                    self._thread = None
                self._done.set()
                # під час озвучення частинами «playback_done» не потрібно:
                # кінець мовлення оголошує сам Speaker однією подією
                if not quiet:
                    emit({"event": "playback_done"})

        thread = threading.Thread(target=_run, daemon=True)
        with self._lock:
            self._thread = thread
        thread.start()

    def wait_done(self, timeout=None):
        """Чекати, доки поточне відтворення добіжить кінця."""
        return self._done.wait(timeout)

    def stop(self):
        with self._lock:
            self._stop_flag = True
            thread = self._thread
        if thread is not None and thread.is_alive():
            # дочекаємось, поки потік сам закриє потік відтворення
            thread.join(timeout=3.0)


PLAYER = Player()


# ============================================================
#  Озвучення відповіді частинами
#
#  Синтез на CPU йде приблизно з половиною швидкості відтворення
#  (10 с аудіо — 5 с синтезу). Якщо спершу синтезувати всю
#  відповідь, перше слово лунає через півхвилини мовчання.
#  Тому текст ділиться на частини: наступна синтезується під час
#  відтворення попередньої, і мовлення починається за ~1 с.
# ============================================================
SPEECH_TMP = tempfile.mkdtemp(prefix="alex_say_")

_CHUNK_MAX = 150       # решта частин: синтез іде під час відтворення
_CHUNK_MIN = 40        # менше — надто часті переходи між частинами
# Першу частину ріжемо коротко: поки вона синтезується, користувач
# бачить текст у чаті, але не чує жодного звуку. 150 символів = ~9 с
# тиші на CPU; ~30 символів дає перший звук за ~1–2 с.
_FIRST_CHUNK = 32
_FIRST_CHUNK_MIN = 18  # менший залишок знову зробить паузу між частинами

_SENT_SPLIT = re.compile(r"(?<=[.!?…])\s+|[;:]\s+|\s*\n+\s*")


def _hard_split(text, limit):
    """Довге речення без крапок — ріжемо за найближчим пробілом."""
    out, rest = [], text
    while len(rest) > limit:
        cut = rest.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        out.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        out.append(rest)
    return out


def _cut_first(text, limit, minimum):
    """Відрізати короткий початок по межі слова: (початок, залишок)."""
    if len(text) <= limit:
        return None
    cut = text.rfind(" ", 0, limit + 1)
    if cut < minimum:
        cut = text.find(" ", minimum, limit + 1)
    if cut <= 0 or cut >= len(text) or len(text) - cut < minimum:
        return None
    return text[:cut].strip(), text[cut:].strip()


def split_speech(text):
    """Відповідь -> частини для синтезу (по реченню, але не дрібно)."""
    text = " ".join(str(text or "").split())
    if not text:
        return []
    chunks = []
    for sent in _SENT_SPLIT.split(text):
        sent = (sent or "").strip()
        if not sent:
            continue
        for piece in _hard_split(sent, _CHUNK_MAX):
            # крихі частини приєднуємо до попередньої, щоб не смикатися
            if (chunks and len(chunks[-1]) < _CHUNK_MIN
                    and len(chunks[-1]) + len(piece) + 1 <= _CHUNK_MAX * 1.4):
                chunks[-1] = chunks[-1] + " " + piece
            else:
                chunks.append(piece)
    if chunks:
        cut = _cut_first(chunks[0], _FIRST_CHUNK, _FIRST_CHUNK_MIN)
        if cut:
            first, rest = cut
            chunks = [first, rest] + chunks[1:]
    return chunks


# Текст, який зараз звучить. Потрібен, щоб відрізнити луну власної
# відповіді від слова «Алекс», сказаного користувачем поверх неї.
SPEECH_TEXT = {"text": ""}


class Speaker:
    """Проговорити текст: синтез частинами + відтворення без пауз."""

    def __init__(self):
        self._cancel = threading.Event()
        self._lock = threading.Lock()
        self._active = False

    def cancel(self):
        """Перервати мовлення. Прапорці негайно — мікрофон звільняється."""
        self._cancel.set()
        with self._lock:
            self._active = False

    def is_active(self):
        with self._lock:
            return self._active

    def say(self, text, voice=None, speed=1.0):
        """Синтезувати й озвучити текст. Повертає кількість частин."""
        t0 = time.time()
        SPEECH_TEXT["text"] = text or ""
        chunks = split_speech(text)
        if not chunks or TTS["engine"] is None:
            # нічого озвучувати — але клієнт чекає speech_done,
            # тож повідомляємо про завершення, інакше він зависне
            emit({"event": "speech_done", "chunks": 0, "seconds": 0.0})
            return {"chunks": 0, "seconds": 0.0}
        self._cancel.clear()
        with self._lock:
            self._active = True
        tag = int(t0 * 1000) % 1000000
        ready = queue.Queue()            # без межі: синтез має випереджати
        error = []

        def produce():
            try:
                for i, chunk in enumerate(chunks):
                    if self._cancel.is_set():
                        break
                    out = os.path.join(SPEECH_TMP, "say_%d_%d.wav" % (tag, i))
                    info = run_tts(chunk, out, voice, speed)
                    log.debug("TTS: частина %d/%d синтезована %.2f с, "
                              "симв.=%d", i + 1, len(chunks),
                              info.get("elapsed", 0.0), len(chunk))
                    ready.put(out)
            except Exception as exc:
                error.append(exc)
            ready.put(None)              # сигнал «синтез завершено»

        thread = threading.Thread(target=produce, daemon=True)
        thread.start()

        spoken = 0
        try:
            while not self._cancel.is_set():
                # чекаємо наступну частину, але не надовго: поки
                # синтез триває, маємо помічати «stop» і виходити
                try:
                    wav = ready.get(timeout=0.1)
                except queue.Empty:
                    continue
                if wav is None:
                    break
                # кожна частина чує власний текст у SPEECH_TEXT: інакше
                # Stop поверх другої й наступних частин втрачає луну.
                SPEECH_TEXT["text"] = text
                PLAYER.play(wav, quiet=True)
                if spoken == 0:
                    emit({"event": "speech_start", "chunks": len(chunks)})
                    log.info("TTS: перший звук за %.2f с (симв.=%d)",
                             time.time() - t0, len(chunks[0]))
                spoken += 1
                # чекаємо кінця звуку, але стежимо за скасуванням
                while not PLAYER.wait_done(0.1):
                    if self._cancel.is_set():
                        break
                try:
                    os.remove(wav)
                except OSError:
                    pass
        finally:
            if self._cancel.is_set():
                PLAYER.stop()
            SPEECH_TEXT["text"] = ""
            with self._lock:
                self._active = False
            # клієнт чекає на speech_done в будь-якому разі — інакше
            # кнопки в чаті лишаються заблоковані назавжди
            done = {"event": "speech_done", "chunks": spoken,
                    "seconds": round(time.time() - t0, 2)}
            if error and not spoken:
                done["error"] = str(error[0])
            emit(done)
        if error and not spoken:
            raise error[0]
        return {"chunks": spoken, "seconds": round(time.time() - t0, 2)}


SPEAKER = Speaker()


# ============================================================
#  Мовленнєве розпізнавання (Whisper large-v3-turbo, faster-whisper)
# ============================================================
ASR = {"model": None, "name": None, "path": None}

# Окрема маленька модель лише для перевірки слова-активатора.
# Справжній текст команди вона не розбирає — їй треба лише відповісти
# «так/ні» на одне слово, а на turbo така перевірка коштує ~3.5 с.
# На маленькій — близько 0.6 с, тобто тригер спрацьовує відчутно
# раніше. Якщо моделі немає — працюємо тим самим Whisper, що й раніше.
WAKE_DIR = os.path.join(HERE, "whisper_wake")
WAKE_ASR = {"model": None, "name": None, "loading": False}


# Підказка схиляє модель до правильної української орфографії: числа
# словами, все кирилицею, побутова розмовна мова.
ASR_PROMPT = (
    "Це розмова українською мовою з персональним помічником Алексом. "
    "Пиши числа словами: «п'ять», «десять», «двадцять». "
    "Усе пиши українською абеткою, без латинки. "
    "Вживай слова: ШІ, Алекс, нагадування, закладки, програми, "
    "файл, тека, пан, зараз, сьогодні."
)

# Для перевірки слова-активатора підказка навмисно нейтральна: якщо
# підказати «Алекс», Whisper почне вигадувати його там, де його не було.
WAKE_PROMPT = (
    "Це коротка розмовна фраза українською мовою. "
    "Пиши рівно те, що почув, без виправлень і без додавання слів."
)

# Розпізнавання може йти з рушія (кнопка) і з режиму «завжди слухаю»
# одночасно — модель до одного потоку не терпить.
ASR_LOCK = threading.Lock()
WAKE_LOCK = threading.Lock()


def _norm_letters(text):
    """Тільки літери й пробіли, для порівняння без пунктуації."""
    text = re.sub(r"[^\w\s]", " ", (text or "").lower(), flags=re.U)
    return re.sub(r"\s+", " ", text).strip()


def _drop_prompt_echo(text, prompt):
    """Прибрати «вигадання» Whisper-а на шумі.

    Модель на тиші або шумі іноді повертає саму підказку. Для чату це
    не мовлення: такий текст не має йти ні в команду, ні в чат.
    """
    heard = _norm_letters(text)
    if len(heard) < 2:
        return ""
    told = _norm_letters(prompt)
    if told and (heard in told or told in heard):
        log.debug("wake: ехо підказки, це не мовлення")
        return ""
    return text


def load_asr(model_path=None, device="cpu", compute_type="int8"):
    from faster_whisper import WhisperModel
    path = model_path or WHISPER_DIR
    if not os.path.isdir(path):
        raise RuntimeError("каталог моделі Whisper не знайдено: %s" % path)
    t0 = time.time()
    note("завантажую Whisper (%s, %s)…" % (device, compute_type))
    ASR["model"] = WhisperModel(path, device=device,
                               compute_type=compute_type)
    ASR["name"] = os.path.basename(path.rstrip("/"))
    ASR["path"] = path
    note("Whisper готовий за %.1f с" % (time.time() - t0))
    startup_log("asr_ready", "за %.1f с" % (time.time() - t0))
    _start_wake_asr(device)
    # TTS потрібен для відповідей, а не для стартового привітання (воно
    # грається з готового WAV). Вантажимо фоном після ASR, щоб не гальмувати
    # імпорт Whisper і не блокувати чергу команд.
    preload_tts()
    return {"name": ASR["name"], "path": path, "device": device,
            "compute_type": compute_type}


def load_wake_asr(model_path=None, device="cpu", compute_type="int8"):
    """Завантажити маленьку модель для перевірки слова-активатора."""
    from faster_whisper import WhisperModel
    path = model_path or WAKE_DIR
    if not os.path.isdir(path) or not os.path.isfile(
            os.path.join(path, "model.bin")):
        raise RuntimeError("каталог моделі тригера не знайдено: %s" % path)
    t0 = time.time()
    WAKE_ASR["model"] = WhisperModel(path, device=device,
                                     compute_type=compute_type)
    WAKE_ASR["name"] = os.path.basename(path.rstrip("/"))
    note("модель тригера «%s» готова за %.1f с"
         % (WAKE_ASR["name"], time.time() - t0))
    return {"name": WAKE_ASR["name"], "path": path}


def _start_wake_asr(device="cpu"):
    """Підняти модель тригера у фоні, щоб не затримувати старт."""
    if WAKE_ASR["loading"] or WAKE_ASR["model"] is not None:
        return
    if not os.path.isdir(WAKE_DIR):
        note("моделі тригера немає (%s) — перевірка слова йтиме тим самим "
             "Whisper" % WAKE_DIR)
        return
    WAKE_ASR["loading"] = True

    def _load():
        try:
            load_wake_asr(device=device)
        except Exception as exc:
            log.warning("wake asr: %s", exc)
            note("модель тригера не завантажилась: %s" % exc)
        finally:
            WAKE_ASR["loading"] = False

    threading.Thread(target=_load, daemon=True).start()


def wake_asr():
    """Модель для перевірки слова: маленька, якщо є, інакше основна."""
    if WAKE_ASR["model"] is not None:
        return WAKE_ASR["model"]
    return ASR["model"]


def run_asr(wav_path, language="uk", beam_size=5, vad=True, prompt=None,
            model=None):
    model = model or ASR["model"]
    if model is None:
        raise RuntimeError("Whisper не завантажено")
    lock = WAKE_LOCK if model is WAKE_ASR.get("model") else ASR_LOCK
    with lock:
        t0 = time.time()
        segments, info = model.transcribe(
            wav_path,
            language=language,
            beam_size=beam_size,
            vad_filter=vad,
            # підказка схиляє модель до правильної української орфографії:
            # числа словами, все кирилицею, побутова розмовна мова
            initial_prompt=ASR_PROMPT if prompt is None else prompt,
            condition_on_previous_text=False,
        )
        parts = []
        for seg in segments:
            text = (seg.text or "").strip()
            if text:
                parts.append(text)
        text = _postprocess_text(" ".join(parts).strip())
        text = _drop_prompt_echo(text, ASR_PROMPT if prompt is None else prompt)
        return {
            "text": text,
            "language": getattr(info, "language", language),
            "duration": round(getattr(info, "duration", 0.0), 2),
            "seconds": round(time.time() - t0, 2),
        }


# Whisper часто пише цифрами там, де користувач сказав словами.
# Числа в командах («завтра о 14:30») лишаємо як є — там цифра потрібна.
_NUM_WORDS = {
    "0": "нуль", "1": "один", "2": "два", "3": "три", "4": "чотири",
    "5": "п'ять", "6": "шість", "7": "сім", "8": "вісім", "9": "дев'ять",
    "10": "десять", "11": "одинадцять", "12": "дванадцять",
    "13": "тринадцять", "14": "чотирнадцять", "15": "п'ятнадцять",
    "16": "шістнадцять", "17": "сімнадцять", "18": "вісімнадцять",
    "19": "дев'ятнадцять", "20": "двадцять", "30": "тридцять",
    "40": "сорок", "50": "п'ятдесят", "60": "шістдесят",
}

# час у форматі 14:30 лишаємо цифрами
_TIME_RE = re.compile(r"\b\d{1,2}\s*[:.]\s*\d{2}\b")
_NUM_RE = re.compile(r"\b(\d{1,2})\b")


def _num_to_words(match):
    digits = match.group(1)
    return _NUM_WORDS.get(digits, digits)


def _postprocess_text(text):
    """Цифри -> слова. Час («о 14:30») лишаємо цифрами."""
    if not text:
        return text
    # розбиваємо за часовими мітками й перекладаємо лише решту —
    # так цифри всередині «14:30» не зачіпаються
    out = []
    last = 0
    for m in _TIME_RE.finditer(text):
        out.append(_NUM_RE.sub(_num_to_words, text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(_NUM_RE.sub(_num_to_words, text[last:]))
    return re.sub(r"[ \t]{2,}", " ", "".join(out)).strip()


# ============================================================
#  Озвучення (robinhad/ukrainian-tts, ESPNET VITS)
# ============================================================
TTS = {"engine": None, "voice": None, "stress": None, "path": None,
       "name": None, "ready": False}
_TTS_LOAD_LOCK = threading.Lock()
_TTS_LOAD_DONE = threading.Event()
_TTS_LOAD_ERROR = [None]

VOWELS = "аеєиіїоуюя"


def _ensure_accentor():
    """ukrainian_accentor пакує модель через torch.package — на деяких
    збірках torch він не відкривається. Модуль потрібен лише для
    наголосів у словах, яких немає у словнику; якщо він здох, підміняємо
    простим наближенням (наголос на першій голосній), щоб озвучення
    працювало далі, а не падало.
    """
    try:
        import ukrainian_accentor  # noqa: F401
        return True
    except Exception as exc:
        log.warning("ukrainian_accentor недоступний (%s) — "
                    "використаю простий наголос", exc)

    import types

    def process(text, mode="plus"):
        symbol = "+" if mode == "plus" else "́"

        def mark(word):
            for i, ch in enumerate(word.lower()):
                if ch in VOWELS:
                    return word[:i] + symbol + word[i:]
            return word

        return " ".join(mark(w) if any(c in VOWELS for c in w.lower()) else w
                        for w in text.split(" "))

    stub = types.ModuleType("ukrainian_accentor")
    stub.process = process
    sys.modules["ukrainian_accentor"] = stub
    return False


def load_tts(model_dir=None, voice=DEFAULT_VOICE):
    """Завантажити (або лише перемкнути голос) Ukrainian TTS.

    Модель може вже бути підвантажена фоном на старті рушія — тоді
    повторно її не створюємо, це лише дешева зміна голосу.
    """
    global TTS
    requested = voice or DEFAULT_VOICE

    if TTS["ready"]:
        if requested != TTS["name"]:
            from ukrainian_tts.tts import Voices
            TTS["voice"] = getattr(
                Voices, requested.capitalize(), Voices.Dmytro).value
            TTS["name"] = requested
            note("голос TTS змінено на %s" % requested)
        return {"voice": TTS["voice"], "path": TTS["path"]}

    # Фонове підвантаження й команда load_tts можуть прийти одночасно.
    # Хто перший узяв lock — той і створює модель; інший чекає результату.
    if not _TTS_LOAD_LOCK.acquire(blocking=False):
        _TTS_LOAD_DONE.wait(timeout=30)
        if TTS["ready"]:
            return {"voice": TTS["voice"], "path": TTS["path"]}
        raise RuntimeError(_TTS_LOAD_ERROR[0] or "TTS ще завантажується")

    try:
        if TTS["ready"]:
            return {"voice": TTS["voice"], "path": TTS["path"]}

        _ensure_accentor()
        from ukrainian_tts.tts import TTS as UkrainianTTS, Voices, Stress
        path = os.path.abspath(model_dir or MODELS_DIR)
        if not os.path.isfile(os.path.join(path, "model.pth")):
            raise RuntimeError("модель TTS не знайдено у %s" % path)

        # config.yaml посилається на feats_stats.npz за відносним шляхом,
        # тому ESPNET читає його відносно поточного каталогу — переходимо
        # у теку моделі й лишаємося там на весь час роботи рушія.
        t0 = time.time()
        note("завантажую Ukrainian TTS…")
        try:
            os.chdir(path)
        except OSError as exc:
            raise RuntimeError("не вдалося перейти у %s: %s" % (path, exc))

        engine = UkrainianTTS(cache_folder=path, device="cpu")
        voice_value = getattr(
            Voices, requested.capitalize(), Voices.Dmytro).value
        stress = Stress.Dictionary.value
        # ready — останнім, щоб основний потік не побачив напівініціалізований
        # стан під час фонового підвантаження.
        TTS["engine"] = engine
        TTS["voice"] = voice_value
        TTS["stress"] = stress
        TTS["path"] = path
        TTS["name"] = requested
        TTS["ready"] = True
        note("TTS готовий (голос %s) за %.1f с"
             % (voice_value, time.time() - t0))
        startup_log("tts_ready", "за %.1f с" % (time.time() - t0))
        _TTS_LOAD_ERROR[0] = None
        return {"voice": voice_value, "path": path}
    except Exception as exc:
        _TTS_LOAD_ERROR[0] = str(exc)
        raise
    finally:
        _TTS_LOAD_DONE.set()
        _TTS_LOAD_LOCK.release()


def preload_tts(voice=DEFAULT_VOICE):
    """Підвантажити TTS у фоні, поки вантажиться Whisper.

    Імпорт ukrainian_tts і створення моделі разом забирають ~6 с.
    Робимо це окремим daemon-потоком одразу після старту процесу, щоб
    до моменту готовності wake привітання вже було готове.
    """
    if TTS["ready"] or TTS["engine"] is not None:
        return

    def _run():
        try:
            # Стартуємо одразу: імпорт TTS (~5 с) має накластися на
            # завантаження Whisper, а не йти після нього.
            load_tts(voice=voice)
            log.info("TTS підвантажено фоном")
        except Exception as exc:
            # Не ламаємо старт: пізніший load_tts() спробує ще раз і
            # поверне помилку клієнту зі звичайним шляхом.
            log.warning("фонове підвантаження TTS: %s", exc)

    threading.Thread(target=_run, daemon=True, name="tts-preload").start()


def _prepare_text(raw):
    """Підготовка тексту до синтезу: чистка + наголоси.

    upstream-функція може впасти (словник, акцентор), тоді йдемо
    з мінімальною обробкою — модель все одно синтезує.
    """
    from ukrainian_tts.formatter import preprocess_text
    try:
        from ukrainian_tts.stress import sentence_to_stress, stress_dict
    except Exception:
        sentence_to_stress = None
    text = preprocess_text(raw)
    if sentence_to_stress is not None:
        try:
            return sentence_to_stress(text, stress_dict)
        except Exception as exc:
            log.warning("accent fallback: %s", exc)
    return text


def run_tts(text, out_path, voice=None, speed=1.0):
    import io
    import soundfile as sf
    if TTS["engine"] is None:
        raise RuntimeError("TTS не завантажено")
    engine = TTS["engine"]
    voice = voice or TTS["voice"]
    accented = _prepare_text(text)
    t0 = time.time()
    wav, accented2 = engine.tts(accented, voice, TTS["stress"], io.BytesIO())
    data, fs = sf.read(wav)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if speed and abs(speed - 1.0) > 0.01:
        import numpy as np
        n = int(len(data) / speed)
        if n > 1:
            idx = np.linspace(0, len(data) - 1, n)
            data = np.interp(idx, np.arange(len(data)), data).astype("float32")
    out_path = os.path.abspath(out_path)   # ми вже у каталозі моделі
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    sf.write(out_path, data, fs, "PCM_16", format="wav")
    return {
        "accented": accented2,
        "seconds": round(len(data) / fs, 2),
        "sample_rate": fs,
        "path": out_path,
        "elapsed": round(time.time() - t0, 2),
    }


# ============================================================
#  РЕЖИМ «ЗАВЖДИ СЛУХАЮ» — активація словом
#
#  мікрофон -> детектор гучності (без сторонніх залежностей) ->
#  короткі фрази -> Whisper -> пошук слова «алекс» ->
#  сигнал + команда в чат. Без слова — мовчки ігноруємо.
# ============================================================
WAKE_TMP = tempfile.mkdtemp(prefix="alex_wake_")
_BEEP_PATH = os.path.join(WAKE_TMP, "beep.wav")
_BEEP_DONE = False


# ---------------------------------------------------------------- сигнал
def make_beep(path, tones=((784.0, 0.07), (1175.0, 0.13)), volume=0.4,
              rate=44100):
    """Короткий відгук «я тебе почув»: два тони вгору.

    Пишемо wav стандартною бібліотекою — жодних залежностей.
    """
    frames = array.array("h")
    for freq, dur in tones:
        n = int(rate * dur)
        for i in range(n):
            t = i / float(rate)
            # коротка наростаюча й згасаюча обвідка — без клацання
            env = min(1.0, i / (0.004 * rate), (n - i) / (0.012 * rate))
            value = math.sin(2 * math.pi * freq * t) * volume * env
            frames.append(int(max(-1.0, min(1.0, value)) * 32767))
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(frames.tobytes())
    return path


def beep(volume=0.4):
    """Повернути шлях до готового сигналу (створити раз)."""
    global _BEEP_DONE
    if not _BEEP_DONE or not os.path.isfile(_BEEP_PATH):
        make_beep(_BEEP_PATH, volume=volume)
        _BEEP_DONE = True
    return _BEEP_PATH


def play_beep(volume=0.4):
    try:
        PLAYER.play(beep(volume))
        emit({"event": "beep"})
        return True
    except Exception as exc:
        log.warning("beep: %s", exc)
        return False


# ---------------------------------------------------------------- пошук слова
# Whisper теж чує не завжди: «Алекс» приходить як «Аликс», «Олекс»,
# «алексе», а іноді навіть латинкою «alex». Тому звіряємо слова з
# мінімальною схожістю, але з мінімальною довжиною — щоб випадкове
# коротке слово не вмикало Алекса.
_FUZZY_MIN = 0.8
_FUZZY_MIN_LEN = 4
# Поріг для «майже Алекс»: нижчий за _FUZZY_MIN, бо інакше near-miss
# збігається з самим _same_token — той уже використовує split_wake.
_NEAR_RATIO_MIN = 0.7

_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e",
    "є": "ye", "ж": "zh", "з": "z", "и": "i", "і": "i", "ї": "yi", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "shch", "ь": "", "ю": "yu", "я": "ya",
}
_VOWELS_LAT = "aeiouy"


def _tokens(text):
    """Текст -> список слів у нижньому регістрі, без пунктуації."""
    text = (text or "").lower().replace("’", "'").replace("ʼ", "'")
    text = re.sub(r"[^\w\s']", " ", text, flags=re.U)
    return [t for t in text.split() if t]


def _latin_form(token):
    """Кирилиця -> латинка; «x» -> «ks», щоб «alex» став «aleks»."""
    lat = "".join(_LATIN.get(ch, ch) for ch in token)
    return lat.replace("x", "ks")


def _first_consonant(form):
    for ch in form:
        if ch not in _VOWELS_LAT:
            return ch
    return ""


def _fuzzy(token, wake):
    ratio = difflib.SequenceMatcher(None, token, wake).ratio()
    return ratio >= _FUZZY_MIN and abs(len(token) - len(wake)) <= 2


# «Алекс» Whisper пише як «Аликс», «Олекс», «Олексе», іноді навіть
# «алексе». Схожі голосні згортаємо в одну — інакше порівняння за
# схожістю їх не бере (0.4 від потрібних 0.8) і Алекс не почуває
# власного імені.
_CONFUSE = str.maketrans("иіеєё", "eeeee")


def _fold(word):
    """«Аликс» -> «алекс», «Олексе» -> «алексе»."""
    word = word.translate(_CONFUSE)
    if word[:1] in "аеєиіїяою":
        word = "а" + word[1:]        # перша голосна не робить слова іншим
    return word


def _same_token(token, wake):
    """«Алекс» ~= «алексе», «Олекс», «Аликс», «алекса», «alex»."""
    if token == wake:
        return True
    if len(wake) >= 3 and token.startswith(wake):
        return True
    if len(token) >= 4 and wake.startswith(token):
        return True
    if len(token) >= 4 and len(wake) >= 4 and token[1:] == wake[1:]:
        return True
    if len(token) < _FUZZY_MIN_LEN or len(wake) < _FUZZY_MIN_LEN:
        return False
    if _fuzzy(token, wake):
        return True
    # те саме, але після згортання схожих голосних: «Аликс» == «Алекс»
    flat_token = _fold(token)
    flat_wake = _fold(wake)
    if flat_token != flat_wake and _fuzzy(flat_token, flat_wake):
        return True
    # Whisper іноді пише латинкою — звіряємо ще й у транслітерації,
    # але перша приголосна має збігатися, щоб не зловити «relax»
    lat_token, lat_wake = _latin_form(flat_token), _latin_form(flat_wake)
    if not lat_token.isascii() or not lat_wake.isascii():
        return False               # мікс шрифтів, схожість не має сенсу
    if (_first_consonant(lat_token) == _first_consonant(lat_wake)
            and lat_token != lat_wake and _fuzzy(lat_token, lat_wake)):
        return True
    return lat_token == lat_wake


def _near_wake_token(token, wake):
    """Слово «майже Алекс», яке ще не проходить _same_token/split_wake.

    Поріг нижчий за _FUZZY_MIN, але перша приголосна й довжина мають
    збігатися — інакше основну Whisper викликав би будь-який шум.
    """
    if len(token) < _FUZZY_MIN_LEN or len(wake) < _FUZZY_MIN_LEN:
        return False
    if abs(len(token) - len(wake)) > 2:
        return False
    lat_token = _latin_form(_fold(token))
    lat_wake = _latin_form(_fold(wake))
    if not lat_token.isascii() or not lat_wake.isascii():
        return False
    if _first_consonant(lat_token) != _first_consonant(lat_wake):
        return False
    ratio = difflib.SequenceMatcher(None, lat_token, lat_wake).ratio()
    return _NEAR_RATIO_MIN <= ratio < _FUZZY_MIN


def _near_wake(text, word):
    """Чи є в тексті схоже на тригер слово, яке split_wake не знайшов."""
    wake = _tokens(word)
    return any(_near_wake_token(token, wake_word)
               for token in _tokens(text) for wake_word in wake)


def split_wake(text, word):
    """Знайти слово-активатор у фразі -> (знайдено, решта фрази)."""
    tokens = _tokens(text)
    wake = _tokens(word)
    if not tokens or not wake:
        return False, (text or "").strip()
    n = len(wake)
    for i in range(len(tokens) - n + 1):
        if all(_same_token(t, w) for t, w in zip(tokens[i:i + n], wake)):
            rest = " ".join(tokens[:i] + tokens[i + n:])
            return True, rest
    return False, (text or "").strip()


def is_wake_only(text, word):
    """Чи сказано саме слово-активатор, без жодних інших слів."""
    hit, rest = split_wake(text, word)
    return bool(hit and not _tokens(rest))


def rest_is_echo(rest, echo_text):
    """Чи все, що оточує тригер, належить до тексту власної відповіді.

    Під час TTS мікрофон чує і динамік, і користувача. Якщо перед
    «Алекс» розпізнано слова з того, що зараз говорить Алекс, це луна,
    а не додаткова команда — такий Stop має спрацювати.
    """
    tokens = _tokens(rest)
    if not tokens:
        return True
    echo = _tokens(echo_text)
    used = set()
    for token in tokens:
        for idx, word in enumerate(echo):
            if idx in used:
                continue
            if _same_token(token, word) or _fold(token) == _fold(word):
                used.add(idx)
                break
        else:
            return False
    return True


def _write_wav(path, data):
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes((data.clip(-1.0, 1.0) * 32767).astype("<i2").tobytes())
    return path


def _cleanup_tmp():
    """Прибрати тимчасові wav-и режиму слухання та озвучення."""
    import shutil
    for path in (WAKE_TMP, SPEECH_TMP):
        try:
            shutil.rmtree(path, ignore_errors=True)
        except Exception:
            pass


# ---------------------------------------------------------------- слухач
class WakeListener:
    """Постійно слухає мікрофон і реагує лише на слово-активатор.

    Запис безперервний, але Whisper запускається тільки коли
    детектор гучності вирішив, що хтось заговорив. Стан:

        тиша -> мовлення -> фраза в чергу -> Whisper -> ?
        без слова-активатора  -> ігноруємо, слухаємо далі
        з словом              -> сигнал, чекаємо команду

    Під час озвучення Алекс не слухає (PLAYER.is_active()), щоб не
    почути самого себе.
    """

    SAMPLE_RATE = 16000
    BLOCK = 320                 # 20 мс
    START_RUN = 2               # ~40 мс гучності — фраза почалася
    END_SILENCE = 30            # ~600 мс тиші — фраза скінчилася
    END_SILENCE_WAKE = 12       # ~240 мс — поки шукаємо слово-активатор
    MIN_FRAMES = int(0.3 * SAMPLE_RATE)
    MAX_FRAMES = int(14.0 * SAMPLE_RATE)
    # Пошук слова-активатора не має чекати 14 с: основна Whisper на такому
    # шматку йде ~хвилину і блокує worker. Команда після «Алекс» лишається
    # з попереднім лімітом.
    MAX_WAKE_FRAMES = int(3.0 * SAMPLE_RATE)
    PRE_ROLL = 8                # блоків перед тригером, щоб не зрізати склад
    # Stop під час TTS перевіряємо рідше: раз на ~0.8 с замість 0.4 с.
    INTERRUPT_TICK = 40         # блоків між перевірками
    INTERRUPT_WINDOW = 48       # ~0.96 с, сусідні вікна трохи перекриваються

    def __init__(self):
        self.word = "алекс"
        self.beep_on = True
        self.timeout = 10.0
        self._np = None
        self._stream = None
        self._thread = None
        # Пошук слова: старі фрагменти можна викидати. Команди після
        # «Алекс» — окрема черга, щоб не втратити активну команду.
        self._queue = queue.Queue(maxsize=8)
        self._cmd_queue = queue.Queue()
        # Stop під час мовлення йде окремим шляхом: він не торкається
        # основного VAD і шумового підлоги, бо луна з динаміків псувала б
        # звичайне розпізнавання слова «Алекс».
        self._interrupt_queue = queue.Queue(maxsize=2)
        self._interrupt_buf = collections.deque(
            maxlen=self.INTERRUPT_WINDOW)
        self._interrupt_tick = 0
        self._interrupt_emitted = False
        self._speaking_now = False
        self._speech_ended_at = 0.0
        self._stop_evt = threading.Event()
        self._lock = threading.RLock()
        self._enabled = False
        self._noise = 0.004
        self._speech_run = 0
        self._silence_run = 0
        self._in_speech = False
        self._buf = []
        self._n = 0
        self._pre = collections.deque(maxlen=self.PRE_ROLL)
        self._armed = False
        self._deadline = 0.0
        self._gen = 0
        # Слово-активатор може перервати мовлення: слухаємо навіть тоді,
        # коли зараз говорить Алекс, але реагуємо лише на саме слово.
        self.interrupt_enabled = False
        self._during_speech = False
        # Мінімальний рівень сигналу, нижче якого мікрофон считається «тихим»
        # (може означати, що пристрій зайнятий іншою програмою, napр. Discord)
        self._mic_floor = 0.0003

    # -------------------------------------------------- стан ----------
    @property
    def enabled(self):
        return self._enabled

    def is_armed(self):
        return self._armed

    def info(self):
        return {"listening": self._enabled, "word": self.word,
                "beep": self.beep_on, "timeout": self.timeout,
                "armed": self._armed,
                "interrupt": self.interrupt_enabled}

    def _emit_wake(self, state, gen=None):
        """Подія стану — тільки поки цей сеанс слухача живий.

        Інакше працівник встигне віддати подію вже після зупинки (або
        після повторного ввімкнення), і чат знову покаже, що Алекс
        слухає.
        """
        with self._lock:
            if not self._enabled or (gen is not None and gen != self._gen):
                return
            emit({"event": "wake_state", "state": state, "word": self.word})

    def _emit_command(self, text, gen=None):
        with self._lock:
            if not self._enabled or (gen is not None and gen != self._gen):
                return
            emit({"event": "wake_command", "text": text})

    def _emit_interrupt(self, gen=None):
        """Голосовий Stop — окрема подія, бо вона не міняє стан слухача."""
        with self._lock:
            if not self._enabled or (gen is not None and gen != self._gen):
                return
            emit({"event": "wake_interrupt", "word": self.word})

    # -------------------------------------------------- керування -----
    def _shared_input_candidates(self, sd, requested):
        """Повернути список пристроїв для спроби відкриття.

        Перевага віддається спільним (Pulse/PipeWire) пристроям, щоб
        мікрофон можна було використовувати разом з іншими програмами
        (Discord, Telegram тощо) без помилки «зайнятий».
        """
        candidates = []
        seen = set()

        def add(dev):
            key = dev if dev is not None else "__default__"
            if key in seen:
                return
            seen.add(key)
            candidates.append(dev)

        # Спершу те, що просив користувач/конфіг.
        add(requested)

        # Потім системний default — він часто мапиться на PipeWire/Pulse.
        add(None)

        try:
            devices = sd.query_devices()
            hostapis = sd.query_hostapis()
        except Exception:
            return candidates

        # Пріоритет: PipeWire/Pulse hostapi (спільний доступ), потім інші.
        shared = []
        others = []
        for i, dev in enumerate(devices):
            try:
                if int(dev.get("max_input_channels", 0)) <= 0:
                    continue
                hostapi_idx = int(dev.get("hostapi", 0))
                hostapi_name = str(
                    (hostapis[hostapi_idx] or {}).get("name", "")).lower()
                name = str(dev.get("name", "")).lower()
                is_shared = any(k in hostapi_name or k in name
                                for k in ("pulse", "pipewire"))
                target = shared if is_shared else others
                target.append(i)
            except Exception:
                continue

        for i in shared + others:
            add(i)
        return candidates

    def _open_input_stream(self, sd, device):
        return sd.RawInputStream(
            samplerate=self.SAMPLE_RATE, blocksize=self.BLOCK,
            channels=1, dtype="float32", callback=self._callback,
            device=device)

    def start(self, word=None, beep_on=None, timeout=None, device=None,
              interrupt=None):
        with self._lock:
            if word is not None:
                self.word = str(word).strip() or "алекс"
            if beep_on is not None:
                self.beep_on = bool(beep_on)
            if timeout:
                self.timeout = max(2.0, float(timeout))
            if interrupt is not None:
                # Ставимо до early return: повторний start() під час роботи
                # слухача тепер теж оновлює режим переривання.
                self.interrupt_enabled = bool(interrupt)
            if self._enabled:
                return self.info()
            try:
                import numpy as np
                import sounddevice as sd
            except Exception as exc:
                raise RuntimeError(
                    "не вдалося імпортувати sounddevice: %s" % exc)
            self._np = np
            self._reset_vad()
            # Модель тригера вантажиться у фоні. Не блокуємо старт слухання:
            # якщо вона ще не готова, wake_asr() тимчасово використає основну
            # модель, а після завантаження перемкнеться на швидку.
            if WAKE_ASR["model"] is None and WAKE_ASR["loading"]:
                log.info("модель тригера ще вантажиться — стартуємо без очікування")
            errors = []
            stream = None
            for candidate in self._shared_input_candidates(sd, device):
                try:
                    attempt = self._open_input_stream(sd, candidate)
                    attempt.start()
                    stream = attempt
                    if candidate != device:
                        log.info("мікрофон: відкрито пристрій %r (запит був %r)",
                                 candidate, device)
                    break
                except Exception as exc:
                    errors.append("%r: %s" % (candidate, exc))
                    log.warning("мікрофон %r недоступний: %s", candidate, exc)
                    try:
                        attempt.close()
                    except Exception:
                        pass
            if stream is None:
                detail = "; ".join(errors[-3:]) if errors else "невідома помилка"
                raise RuntimeError(
                    "мікрофон зайнятий або недоступний: %s. "
                    "Перевірте, чи мікрофон не захоплено ексклюзивно іншою "
                    "програмою, або оберіть інший пристрій у налаштуваннях."
                    % detail)
            # Калібруємо шумовий підлога на перших 0.5 с, щоб поріг
            # підлаштувався під реальне середовище (в т.ч. коли Discord
            # відкритий і мікрофон працює через нього).
            import time as _time
            _t0 = _time.time()
            _samples = []
            # Потік відкрито з callback — читаємо рівень з callback/VAD,
            # тому тут просто даємо трохи часу на збір шуму.
            while _time.time() - _t0 < 0.5:
                _time.sleep(0.05)
            with self._lock:
                self._noise = max(self._noise, self._mic_floor)
            log.info("мікрофон відкрито, шумовий підлога: %.4f", self._noise)
            self._stream = stream
            self._stop_evt.clear()
            self._enabled = True
            self._gen += 1
            gen = self._gen
            self._thread = threading.Thread(target=self._worker, args=(gen,),
                                            daemon=True)
            self._thread.start()
        note("слухаю завжди, слово-активатор: «%s»" % self.word)
        self._emit_wake("listening")
        return self.info()

    def stop(self):
        with self._lock:
            was = self._enabled
            self._enabled = False
            stream, self._stream = self._stream, None
            thread, self._thread = self._thread, None
            self._stop_evt.set()
            self._reset_vad()
            self._armed = False
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                log.warning("wake stream: %s", exc)
        if thread is not None and thread.is_alive():
            if thread is not threading.current_thread():
                thread.join(timeout=3.0)
        self._clear_queues()
        if was:
            note("режим «завжди слухаю» вимкнено")
            emit({"event": "wake_state", "state": "off", "word": self.word})
        return self.info()

    # -------------------------------------------------- мікрофон -------
    def _reset_vad(self):
        self._buf = []
        self._n = 0
        self._in_speech = False
        self._speech_run = 0
        self._silence_run = 0
        self._during_speech = False
        self._pre.clear()

    def _clear_queues(self):
        """Очистити черги без блокування."""
        for q in (self._queue, self._cmd_queue, self._interrupt_queue):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

    def _clear_interrupt_queue(self):
        """Викинути неактуальні перевірки Stop після закінчення TTS."""
        while True:
            try:
                self._interrupt_queue.get_nowait()
            except queue.Empty:
                break

    def _callback(self, indata, frames, time_info, status):
        """PortAudio знімає блок по 20 мс — тут лише детектор гучності."""
        if status:
            log.warning("wake stream: %s", status)
        np = self._np
        block = np.frombuffer(bytes(indata), dtype="float32").copy()
        with self._lock:
            if not self._enabled:
                return
            speaking = bool(PLAYER.is_active() or SPEAKER.is_active())
            if speaking != self._speaking_now:
                # Межа мовлення: старий VAD і черга Stop більше не актуальні.
                self._speaking_now = speaking
                self._reset_vad()
                self._interrupt_buf.clear()
                self._interrupt_tick = 0
                self._interrupt_emitted = False
                if speaking:
                    self._speech_ended_at = 0.0
                else:
                    # Поки ASR думав, мовлення могло закінчитися:
                    # не губити вже знайдений Stop протягом кількох секунд.
                    self._speech_ended_at = time.time()
                    # Після TTS звичайне «Алекс» працює як раніше.
                    self._during_speech = False
                    self._clear_interrupt_queue()
            if speaking:
                # Як і раніше: під час TTS основний VAD не слухає динамік.
                # Інакше луна піднімала б шумовий поріг і «Алекс» після
                # відповіді перестав би розпізнаватися.
                self._reset_vad()
                if not self.interrupt_enabled:
                    return
                # Окремий короткий буфер для Stop: не торкаємо _noise/_pre.
                self._during_speech = True
                self._interrupt_buf.append(block)
                self._interrupt_tick += 1
                if self._interrupt_tick >= self.INTERRUPT_TICK:
                    self._interrupt_tick = 0
                    chunk = self._np.concatenate(
                        list(self._interrupt_buf)).astype("float32")
                    try:
                        self._interrupt_queue.put_nowait(chunk)
                    except queue.Full:
                        # Не чекаємо рухій із застарілим фрагментом —
                        # лишаємо найсвіжіше вікно.
                        try:
                            self._interrupt_queue.get_nowait()
                        except queue.Empty:
                            pass
                        try:
                            self._interrupt_queue.put_nowait(chunk)
                        except queue.Full:
                            pass
                return
            self._during_speech = False
            rms = float(np.sqrt(np.mean(np.square(block)) + 1e-12))
            if not self._in_speech:
                # шумове підлога: при тиші падаємо швидко, при шумі зростаємо
                # повільно — щоб тло не «захопило» мікрофон і не приховало
                # голос користувача (повідомлення «мене не чує»).
                if rms < self._noise:
                    self._noise = 0.85 * self._noise + 0.15 * rms
                else:
                    self._noise = 0.995 * self._noise + 0.005 * rms
            thr = min(max(self._noise * 1.6, 0.0015), 0.04)
            self._pre.append(block)
            self._rms_samples = getattr(self, "_rms_samples", 0) + 1
            if self._rms_samples % 50 == 0:  # раз на ~1 с логувати рівень звуку
                log.debug("wake VAD: rms=%.4f шум=%.4f поріг=%.4f в_мовленні=%s",
                          rms, self._noise, thr, self._in_speech)
                # Якщо мікрофон практично не дає сигналу — можливо, пристрій
                # зайнятий іншою програмою (наприклад, Discord у голосовому чаті).
                if rms < self._mic_floor and not self._in_speech:
                    self._mic_quiet_count = getattr(self, "_mic_quiet_count", 0) + 1
                    if self._mic_quiet_count == 1:
                        log.warning("мікрофон не подає сигналу (rms=%.4f < %.4f) — "
                                    "можливо, пристрій зайнятий іншою програмою (Discord тощо)",
                                    rms, self._mic_floor)

            if not self._in_speech:
                if rms > thr:
                    self._speech_run += 1
                    if self._speech_run >= self.START_RUN:
                        self._in_speech = True
                        self._silence_run = 0
                        self._buf = list(self._pre)
                        self._n = sum(len(b) for b in self._buf)
                        self._pre.clear()
                        log.debug("wake: мовлення розпочато, rms=%.4f шум=%.4f поріг=%.4f",
                                  rms, self._noise, thr)
                        # хтось заговорив — показуємо це одразу, не
                        # чекаючи поки Whisper розпізнає фразу
                        self._emit_wake("hearing")
                else:
                    self._speech_run = 0
                return

            self._buf.append(block)
            self._n += len(block)
            self._silence_run = 0 if rms > thr * 0.8 else self._silence_run + 1
            # Чекаємо тиші, але не однаково: команду після «Алекс» треба
            # дослухати до кінця, а під час пошуку слова-активатор довге
            # паузування не потрібне — кожні 100 мс ожидають тут чистого
            # часу до сигналу.
            need = self.END_SILENCE if self._armed else self.END_SILENCE_WAKE
            limit = self.MAX_FRAMES if self._armed else self.MAX_WAKE_FRAMES
            if self._silence_run >= need or self._n >= limit:
                self._flush()

    def _flush(self):
        blocks, self._buf = self._buf, []
        total = self._n
        # _reset_vad() скидає цей прапорець — зчитуємо до скиду.
        during_speech = bool(self._during_speech)
        self._reset_vad()
        if total < self.MIN_FRAMES:
            return                      # шурхіт, не фраза
        log.debug("wake VAD: фраза скінчилася, блоків=%d зразків=%d", len(blocks), total)
        chunk = self._np.concatenate(blocks).astype("float32")
        # Фрагмент, сказаний після активації, є командою — він не має
        # загубитися, навіть якщо пошук слова перевантажений.
        armed = bool(self._armed)
        if armed:
            self._cmd_queue.put_nowait((True, chunk, during_speech))
            return
        drop = 0
        while self._queue.full():
            try:
                self._queue.get_nowait()   # викидаємо найстаріший пошук слова
                drop += 1
            except queue.Empty:
                break
        if drop:
            log.debug("wake: викинуто %d застарілих фрагментів", drop)
        try:
            self._queue.put_nowait((False, chunk, during_speech))
        except queue.Full:
            log.debug("wake: фрагмент не додано — черга зайнята")

    # -------------------------------------------------- розпізнавання --
    def _worker(self, gen):
        while not self._stop_evt.is_set() and gen == self._gen:
            # Stop під час TTS: окрема перевірка, вона не торкається
            # звичайного пошуку слова й не псує шумовий поріг.
            try:
                int_chunk = self._interrupt_queue.get_nowait()
            except queue.Empty:
                int_chunk = None
            if int_chunk is not None:
                try:
                    self._handle_interrupt(int_chunk, gen)
                except Exception as exc:
                    log.exception("wake interrupt: %s", exc)
                continue

            item = None
            # Команди мають пріоритет над пошуком слова.
            try:
                item = self._cmd_queue.get_nowait()
            except queue.Empty:
                pass
            if item is None:
                try:
                    item = self._queue.get(timeout=0.1)
                except queue.Empty:
                    self._check_deadline(gen)
                    continue
            armed, chunk, during_speech = item
            try:
                self._handle(chunk, gen, armed=armed,
                             during_speech=during_speech)
            except Exception as exc:
                log.exception("wake: %s", exc)

    def _wake_text(self, path):
        """Розпізнати слово-активатор: швидка модель, основна — рідко.

        Мала whisper_wake часто вигадує інше слово замість «Алекс».
        Основну Whisper викликаємо лише на near-miss: коли швидка почула
        слово, схоже на ім'я, але split_wake його не прийняв. Звичайний
        фон і сторонні фрази більше не витрачають хвилину на CPU.
        """
        model = wake_asr()
        t0 = time.time()
        text = run_asr(path, beam_size=1, prompt=WAKE_PROMPT,
                       model=model, vad=False).get("text", "")
        log.debug("wake ASR: швидка %.2f с, текст=%r", time.time() - t0, text)
        primary = ASR["model"]
        if (model is not primary and primary is not None
                and not split_wake(text, self.word)[0]
                and _near_wake(text, self.word)):
            t0 = time.time()
            text = run_asr(path, beam_size=1, prompt=WAKE_PROMPT,
                           model=primary, vad=False).get("text", "")
            log.debug("wake ASR: основна %.2f с, текст=%r",
                      time.time() - t0, text)
        return text

    def _interrupt_window_open(self):
        """Чи ще актуальна перевірка Stop (з невеликим хвостом після TTS)."""
        if not self._enabled:
            return False
        if self._during_speech:
            return True
        return bool(self._speech_ended_at
                    and time.time() - self._speech_ended_at < 5.0)

    def _handle_interrupt(self, chunk, gen=None):
        """Перевірити фрагмент, сказаний поверх мовлення Алекса."""
        with self._lock:
            if not self._enabled or (gen is not None and gen != self._gen):
                return
            if not self._interrupt_window_open() or self._interrupt_emitted:
                return
        path = os.path.join(
            WAKE_TMP,
            "wake_int_%d.wav" % (int(time.time() * 1000) % 1000000))
        try:
            _write_wav(path, chunk)
            text = self._wake_text(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        if not text:
            return
        log.info("wake interrupt ASR: текст=%r", text)
        echo = SPEECH_TEXT.get("text") or ""
        if not is_wake_only(text, self.word):
            # Алекс у власній відповіді міг згадати своє ім'я — не стопимося.
            # Інакше все інше перед тригером має бути луною цієї ж відповіді.
            if not echo or split_wake(echo, self.word)[0]:
                return
            hit, rest = split_wake(text, self.word)
            if not hit or not rest_is_echo(rest, echo):
                return
        with self._lock:
            # TTS міг закінчитися, поки йшов ASR; хвіст ще діє.
            if not self._interrupt_window_open() or self._interrupt_emitted:
                return
            self._interrupt_emitted = True
        log.info("wake interrupt: Stop розпізнано")
        self._emit_interrupt(gen=gen)

    def _handle(self, chunk, gen=None, armed=None, during_speech=False):
        with self._lock:
            if not self._enabled or (gen is not None and gen != self._gen):
                return
            if armed is None:
                armed = self._armed
            elif not armed and self._armed:
                # Поки фрагмент черговив, слово вже спрацювало —
                # старий пошук слова більше не потрібен.
                return
        path = os.path.join(WAKE_TMP,
                            "wake_%d.wav" % (int(time.time() * 1000) % 1000000))
        try:
            _write_wav(path, chunk)
            if armed:
                # команда — розпізнаємо точно, великою моделлю (VAD залишаємо,
                # щоб не писати шум у чат)
                t0 = time.time()
                text = run_asr(path, beam_size=5,
                               prompt=WAKE_PROMPT).get("text", "")
                log.debug("wake ASR: команда %.2f с, текст=%r",
                          time.time() - t0, text)
            else:
                # Спершу швидка модель; основна — лише на near-miss
                # (див. _wake_text).
                text = self._wake_text(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        if not text:
            log.debug("wake ASR: порожній текст (arme=%s)", armed)
            if armed:
                self._disarm(gen)       # не розпізнали — чекатимемо знову
            return

        log.debug("wake ASR: текст=%r (arme=%s)", text, armed)

        if during_speech and not armed:
            # Поки Алекс говорить, спрацьовує лише саме слово «Алекс».
            # Решта фраз (зокрема луна з динаміків) тихо відкидається:
            # без сигналу, без armed і без очікування команди.
            if not is_wake_only(text, self.word):
                log.debug("wake: під час мовлення проігноровано «%s»", text)
                return
            log.debug("wake: голосовий Stop під час мовлення")
            self._emit_interrupt(gen=gen)
            return

        if armed:
            # це вже команда після слова-активатора
            self._disarm(gen)
            self._emit_command(text, gen)
            return

        hit, rest = split_wake(text, self.word)
        if not hit:
            log.debug("wake: тригер не знайдено в «%s»", text)
            return
        log.debug("wake: тригер знайдено, решта=«%s»", rest)

        # Активація: короткий сигнал «я тебе почув».
        if self.beep_on:
            play_beep()
        self._emit_wake("armed", gen)
        # Далі — тільки команда, окремою фразою після сигналу.
        # Те, що сказано в тому ж подиху («Алекс, покажи час»), не береться:
        # спочатку сигнал, потім команда.
        rest = rest.strip(" ,.;:—-«»\"'")
        if _tokens(rest):
            log.debug("wake: %r проігноровано — "
                      "скажіть команду після сигналу", rest)
        self._arm()

    # -------------------------------------------------- активація ------
    def _arm(self):
        with self._lock:
            self._armed = True
            self._deadline = time.time() + self.timeout

    def _disarm(self, gen=None, silent=False):
        with self._lock:
            was = self._armed
            self._armed = False
        if was and not silent:
            self._emit_wake("listening", gen)

    def _check_deadline(self, gen=None):
        with self._lock:
            if not (self._enabled and self._armed):
                return
            if time.time() < self._deadline:
                return
            self._armed = False
        self._emit_wake("listening", gen)
        emit({"event": "wake_timeout"})


LISTENER = WakeListener()


def list_input_devices():

    """Повернути список аудіо-пристроїв входу (мікрофонів).

    Кожен елемент: {"index": int, "name": str, "channels": int}.

    Потрібно, щоб користувач міг вибрати правильний мікрофон, коли
    стандартний пристрій зайнятий іншою програмою (наприклад, Discord
    у голосовому чаті).
    """

    try:

        import sounddevice as sd

        devices = []

        for dev in sd.query_devices():

            if dev.get("max_input_channels", 0) > 0:

                devices.append({

                    "index": dev["index"],

                    "name": dev["name"],

                    "channels": dev["max_input_channels"],

                })

        return devices

    except ImportError as exc:

        log.debug("sounddevice недоступний у цьому інтерпретаторі: %s", exc)

        return []

    except Exception as exc:

        log.debug("не вдалося отримати список пристроїв входу: %s", exc)

        return []


# ============================================================
#  Обробка команд
# ============================================================
def handle(req):
    cmd = req.get("cmd", "")
    req_id = req.get("id")

    if cmd == "ping":
        reply(req_id, True, {"pong": True,
                             "asr": ASR["model"] is not None,
                             "tts": TTS["engine"] is not None})

    elif cmd == "load_asr":
        reply(req_id, True, load_asr(
            req.get("model"), req.get("device", "cpu"),
            req.get("compute_type", "int8")))

    elif cmd == "load_tts":
        reply(req_id, True, load_tts(req.get("model_dir"),
                                     req.get("voice", DEFAULT_VOICE)))

    elif cmd == "asr":
        reply(req_id, True, run_asr(
            req["wav"], req.get("language", "uk"),
            int(req.get("beam_size", 5)), bool(req.get("vad", True))))

    elif cmd == "ping_models":
        reply(req_id, True, {"asr": ASR["model"] is not None,
                             "wake_asr": WAKE_ASR["name"],
                             "tts": TTS["engine"] is not None,
                             "playing": PLAYER.is_active(),
                             "speaking": SPEAKER.is_active(),
                             "listening": LISTENER.enabled,
                             "voice": TTS["voice"]})

    elif cmd == "load_wake_asr":
        reply(req_id, True, load_wake_asr(
            req.get("model"), req.get("device", "cpu"),
            req.get("compute_type", "int8")))

    elif cmd == "wake_start":
        if ASR["model"] is None:
            raise RuntimeError("спершу завантажте Whisper (load_asr)")
        reply(req_id, True, LISTENER.start(
            req.get("word"), req.get("beep", True),
            req.get("timeout"), req.get("device"),
            req.get("interrupt", False)))

    elif cmd == "wake_stop":
        reply(req_id, True, LISTENER.stop())

    elif cmd == "beep":
        reply(req_id, play_beep(float(req.get("volume", 0.4))))

    elif cmd == "tts":
        reply(req_id, True, run_tts(
            req["text"], req["out"], req.get("voice"),
            float(req.get("speed", 1.0))))

    elif cmd == "say":
        # Озвучити відповідь частинами: голос починається за ~1 с,
        # а не після синтезу всієї відповіді. Йдемо в окремий потік,
        # щоб команда «stop» проходила завжди.
        if TTS["engine"] is None:
            raise RuntimeError("спершу завантажте TTS (load_tts)")
        text = req.get("text") or ""
        voice = req.get("voice")
        speed = float(req.get("speed", 1.0))
        if not split_speech(text):
            reply(req_id, True, {"chunks": 0})
            emit({"event": "speech_done", "chunks": 0, "seconds": 0.0})
            return

        def _say():
            try:
                SPEAKER.say(text, voice, speed)
            except Exception as exc:
                # speech_done вже висланий самим Speaker
                log.exception("say: %s", exc)

        threading.Thread(target=_say, daemon=True).start()
        reply(req_id, True, {"started": True})

    elif cmd == "play":
        PLAYER.play(req["wav"])
        reply(req_id, True, {"playing": True})

    elif cmd == "stop":
        SPEAKER.cancel()
        PLAYER.stop()
        reply(req_id, True, {"playing": False})

    elif cmd == "status":
        reply(req_id, True, {
            "asr": ASR["model"] is not None,
            "wake_asr": WAKE_ASR["name"],
            "tts": TTS["engine"] is not None,
            "playing": PLAYER.is_active(),
            "speaking": SPEAKER.is_active(),
            "listening": LISTENER.enabled,
            "voice": TTS["voice"],
        })

    elif cmd == "quit":
        reply(req_id, True, {"bye": True})
        SPEAKER.cancel()
        LISTENER.stop()
        PLAYER.stop()
        _cleanup_tmp()
        os._exit(0)

    else:
        reply(req_id, False, error="невідома команда: %r" % cmd)


def main():
    # у дочірньому процесі logging ще не налаштований (setup_logging викликали
    # лише в батьківському app.py) — наданиюємо тут, інакше log.debug/info
    # з何も не виводять і ми не побачимо діагностику тригера
    setup_logging("shitchat.engine")
    startup_log("engine_process_start")
    note("рушій запущено (pid %d)" % os.getpid())
    try:
        for raw in sys.stdin:
            raw = raw.strip()
            if not raw:
                continue
            try:
                req = json.loads(raw)
            except ValueError as exc:
                emit({"id": None, "ok": False, "error": "поганий JSON: %s" % exc})
                continue
            try:
                handle(req)
            except Exception as exc:
                log.exception("помилка обробки команди")
                reply(req.get("id"), False, error=exc)
    except KeyboardInterrupt:
        note("рушій перервано (KeyboardInterrupt)")
    PLAYER.stop()
    LISTENER.stop()
    _cleanup_tmp()
    os._exit(0)


# ============================================================
#  Самоперевірка без GUI:  python engine.py --selftest
# ============================================================
def selftest():
    import tempfile
    ok = True
    print("--- 1. завантаження Whisper ---", flush=True)
    try:
        print(load_asr(), flush=True)
    except Exception as exc:
        print("FAIL whisper: %s" % exc)
        ok = False
    print("--- 2. завантаження TTS ---", flush=True)
    try:
        print(load_tts(), flush=True)
    except Exception as exc:
        print("FAIL tts: %s" % exc)
        ok = False
    out = os.path.join(tempfile.gettempdir(), "engine_selftest.wav")
    if TTS["engine"] is not None:
        print("--- 3. синтез ---", flush=True)
        try:
            info = run_tts("Привіт, пане Харісоне! Це тест озвучення.",
                           out, speed=1.0)
            print(info, flush=True)
        except Exception as exc:
            traceback.print_exc()
            print("FAIL synth: %s" % exc)
            ok = False
    if ASR["model"] is not None:
        print("--- 4. розпізнавання озвученого ---", flush=True)
        try:
            print(run_asr(out), flush=True)
        except Exception as exc:
            traceback.print_exc()
            print("FAIL asr: %s" % exc)
            ok = False
    print("--- 5. слово-активатор ---", flush=True)
    for phrase, want in (("Алекс, що нового?", True),
                         ("Олекс покажи час", True),
                         ("алексе зупини", True),
                         ("Аликс", True),          # так пише Whisper
                         ("Олексе, слухай", True),
                         ("привіт, як справи", False),
                         ("покласи музику", False)):
        got, rest = split_wake(phrase, "алекс")
        mark = "OK  " if got == want else "FAIL"
        if got != want:
            ok = False
        print("  %s %-22r -> %-5s решта=%r" % (mark, phrase, got, rest))
    print("--- 6. поділ відповіді на частини ---", flush=True)
    try:
        parts = split_speech(
            "Так, пане Харісоне. Зараз дев'ята тридцята, пан. "
            "У вас сьогодні три нагадування: о десятій перерву, "
            "о п'ятнадцятій подзвонити мамі та о сімнадцятій "
            "вимкнути світло.")
        for part in parts:
            print("  %3d симв. | %s" % (len(part), part))
        # текст не має загубитися, а частин має бути кілька —
        # інакше немає сенсу в озвученні частинами
        if len(parts) < 2 or "три нагадування" not in " ".join(parts):
            ok = False
            print("FAIL поділ: %r" % (parts,))
    except Exception as exc:
        traceback.print_exc()
        print("FAIL split_speech: %s" % exc)
        ok = False
    try:
        print("  сигнал:", beep(), flush=True)
    except Exception as exc:
        print("FAIL beep: %s" % exc)
        ok = False
    print("SELFTEST", "OK" if ok else "FAILED", flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main()