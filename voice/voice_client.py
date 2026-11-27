#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Клієнт голосового рушія для Алекса.

Тримає дочірній процес voice/engine.py (Python 3.10 у .venv-voice)
і спілкується з ним JSON-повідомленнями через stdin/stdout.
Натискання кнопок, запис з мікрофона і відтворення — теж тут,
щоб у app.py залишитися мінімальні зміни.

Жодного хмарного API: все локально.
"""

import os
import json
import time
import wave
import struct
import tempfile
import subprocess

from PyQt5.QtCore import (QObject, QProcess, QProcessEnvironment, QTimer,
                          pyqtSignal)

from chat_log import get_logger

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
ENGINE_PY = os.path.join(HERE, "engine.py")
VENV_PY = os.path.join(APP_DIR, ".venv-voice", "bin", "python")

log = get_logger("shitchat.voice")

# Спільний zero-point із app.py (див. SHITCHAT_START_MS).
START_MS = int(os.environ.get("SHITCHAT_START_MS")
               or int(time.time() * 1000))


def startup_log(stage, detail=""):
    log.info("startup %s elapsed_ms=%d %s",
             stage, int(time.time() * 1000) - START_MS, detail)


def greeting_wav_path(voice="oleksa"):
    """Готовий WAV стартового привітання для обраного голосу.

    Файли лежать поруч із моделлю TTS і генеруються один раз заздалегідь,
    щоб стартове привітання не вимагало завантаження TTS при запуску.
    """
    return os.path.join(HERE, "models", "greeting_%s.wav" % voice)


# Частота, яку просить Whisper (sr=16000). Одне й те саме для обох моделей.
SAMPLE_RATE = 16000


def python_exe():
    """Інтерпретатор рушія. Fallback, якщо venv ще не створено."""
    if os.path.isfile(VENV_PY) and os.access(VENV_PY, os.X_OK):
        return VENV_PY
    import sys
    return sys.executable


def venv_ready():
    return os.path.isfile(VENV_PY) and os.access(VENV_PY, os.X_OK)


def raw_to_wav(raw_path, wav_path, rate=SAMPLE_RATE):
    """Обгорнути «голий» PCM від arecord у WAV-заголовок."""
    with open(raw_path, "rb") as src:
        data = src.read()
    with wave.open(wav_path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(data)
    return wav_path


def wav_duration(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0.0


# ============================================================
#  Запис з мікрофона через arecord (без зайвих залежностей)
# ============================================================
class MicRecorder(QObject):
    """Записує моно 16 кГц PCM через arecord у тимчасові файли."""

    started = pyqtSignal()
    stopped = pyqtSignal(str)          # шлях до готового .wav
    failed = pyqtSignal(str)
    tick = pyqtSignal(float)           # секунди від початку

    MAX_SECONDS = 120.0

    def __init__(self, parent=None, device=None, pulse_source=None):
        super().__init__(parent)
        # device — аргумент `arecord -D`; pulse_source — конкретне джерело
        # PulseAudio/PipeWire (через PULSE_SOURCE). Порожнє = "default".
        self.device = device or "default"
        self.pulse_source = pulse_source or None
        self._proc = None
        self._raw = None
        self._wav = None
        self._elapsed = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._on_tick)

    @property
    def is_recording(self):
        return self._proc is not None and self._proc.state() != QProcess.NotRunning

    @property
    def elapsed(self):
        return self._elapsed

    def start(self):
        if self.is_recording:
            return
        if not shutil_which("arecord"):
            log.warning("arecord не знайдено (встановіть alsa-utils)")
            self.failed.emit("arecord не знайдено (встановіть alsa-utils)")
            return
        fd, self._raw = tempfile.mkstemp(prefix="alex_voice_", suffix=".raw")
        os.close(fd)
        self._wav = os.path.splitext(self._raw)[0] + ".wav"
        self._elapsed = 0.0

        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.MergedChannels)
        self._proc.readyReadStandardError.connect(self._drain)
        self._proc.finished.connect(self._on_proc_finished)
        args = [
            "-q", "-D", self.device or "default", "-f", "S16_LE",
            "-r", str(SAMPLE_RATE), "-c", "1", "-t", "raw", self._raw,
        ]
        env = None
        if self.pulse_source:
            from PyQt5.QtCore import QProcessEnvironment
            env = QProcessEnvironment.systemEnvironment()
            env.insert("PULSE_SOURCE", self.pulse_source)
        if env is None:
            self._proc.start("arecord", args)
        else:
            self._proc.start("arecord", args, env)
        if not self._proc.waitForStarted(4000):
            err = "мікрофон не відкрився"
            if self._proc.errorString():
                err = self._proc.errorString()
            log.warning("мікрофон не відкрився: %s", err)
            custom = self.device != "default" or bool(self.pulse_source)
            self._cleanup()
            if custom:
                # Вибраний пристрій зник/зайнятий — тихо повертаємося
                # до системного за замовчуванням.
                log.warning("повторюю запис через мікрофон за замовчуванням")
                self.device = "default"
                self.pulse_source = None
                self.start()
                return
            self.failed.emit(err)
            return
        self._timer.start()
        self.started.emit()

    def stop(self):
        """Зупинити запис і віддати готовий .wav."""
        if not self.is_recording:
            return
        self._timer.stop()
        proc = self._proc
        self._proc = None
        try:
            proc.terminate()
            if not proc.waitForFinished(3000):
                proc.kill()
                proc.waitForFinished(1000)
        except Exception:
            pass
        self._finalize()

    def cancel(self):
        """Перервати запис, нічого не віддаючи (озвучення почалося)."""
        self._timer.stop()
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                proc.kill()
                proc.waitForFinished(1000)
            except Exception:
                pass
        self._remove(self._raw)
        self._raw = self._wav = None

    def _finalize(self):
        """Перетворити «голий» PCM на WAV і віддати його."""
        raw, wav = self._raw, self._wav
        self._raw = self._wav = None
        if not raw or not os.path.isfile(raw) or os.path.getsize(raw) == 0:
            self._remove(raw)
            log.warning("запис порожній — перевір мікрофон")
            self.failed.emit("запис порожній — перевір мікрофон")
            return
        try:
            raw_to_wav(raw, wav)
        except Exception as exc:
            self.failed.emit("не вдалося зберегти запис: %s" % exc)
            return
        finally:
            self._remove(raw)
        if wav_duration(wav) < 0.25:
            self._remove(wav)
            log.warning("запис надто короткий")
            self.failed.emit("запис надто короткий")
            return
        self.stopped.emit(wav)

    def _on_tick(self):
        self._elapsed += 0.1
        self.tick.emit(self._elapsed)
        if self._elapsed >= self.MAX_SECONDS:
            self.stop()

    def _on_proc_finished(self, *_):
        # arecord завершився сам (обрив пристрою тощо) — все одно
        # треба зберегти те, що вже записано.
        if self._proc is not None:
            self._proc = None
            self._timer.stop()
            self._finalize()

    def _drain(self):
        proc = self._proc
        if proc is None:
            return
        try:
            data = bytes(proc.readAllStandardError())
            if data:
                sys_stderr_write(data.decode("utf-8", "replace"))
        except Exception:
            pass

    def _remove(self, path):
        try:
            if path and os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass

    def _cleanup(self):
        """Прибрати процес і тимчасові файли після невдалого старту."""
        proc, self._proc = self._proc, None
        if proc is not None and proc.state() != QProcess.NotRunning:
            try:
                proc.kill()
                proc.waitForFinished(1000)
            except Exception:
                pass
        self._timer.stop()
        self._remove(self._raw)
        self._remove(self._wav)
        self._raw = self._wav = None
        self._elapsed = 0.0


def shutil_which(name):
    from shutil import which
    return which(name)


def sys_stderr_write(text):
    import sys
    sys.stderr.write(text)
    sys.stderr.flush()


# ============================================================
#  Клієнт рушія
# ============================================================
class VoiceEngineClient(QObject):
    """Керує процесом voice/engine.py."""

    ready = pyqtSignal()               # сумісність: ASR завантажено
    engine_started = pyqtSignal()      # процес рушія запущено
    asr_ready = pyqtSignal()
    tts_ready = pyqtSignal()
    died = pyqtSignal(str)
    note = pyqtSignal(str)             # службові повідомлення рушія
    engine_log = pyqtSignal(str)       # сирий stderr рушія (діагностика)

    asr_result = pyqtSignal(str)       # розпізнаний текст
    asr_failed = pyqtSignal(str)
    asr_busy = pyqtSignal(bool)

    tts_result = pyqtSignal(str)       # шлях до .wav
    tts_failed = pyqtSignal(str)
    tts_busy = pyqtSignal(bool)

    playback_done = pyqtSignal()
    playing_changed = pyqtSignal(bool)

    # --- режим «завжди слухаю» ---
    wake_state = pyqtSignal(str)        # listening / armed / off
    wake_command = pyqtSignal(str)      # команда після слова-активатора
    wake_failed = pyqtSignal(str)
    wake_timeout = pyqtSignal()         # час на команду після слова вийшов
    wake_interrupt = pyqtSignal(str)    # голосовий Stop під час мовлення
    beep_played = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = None
        self._next_id = 1
        self._pending = {}
        self._buf = b""
        self._asr_loaded = False
        self._tts_loaded = False
        self._playing = False
        self._speaking = False      # озвучення йде частинами (say)
        self._listening = False
        self._wake_word = "алекс"
        self._tmpdir = tempfile.mkdtemp(prefix="alex_voice_")

    # ------------------------------------------------------------------
    @property
    def alive(self):
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    @property
    def listening(self):
        """Чи увімкнено режим «завжди слухаю»."""
        return self._listening

    @property
    def wake_word(self):
        return self._wake_word

    def start(self):
        if self.alive:
            return True
        if not os.path.isfile(ENGINE_PY):
            self.died.emit("не знайдено voice/engine.py")
            return False
        exe = python_exe()
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(self._read_stdout)
        self.proc.readyReadStandardError.connect(self._read_stderr)
        self.proc.finished.connect(self._on_finished)
        self.proc.errorOccurred.connect(self._on_error)

        # Дочірній процес має бачити той самий zero-point, що й app.py,
        # інакше elapsed_ms у логах рушія не порівняти з UI.
        env = QProcessEnvironment.systemEnvironment()
        env.insert("SHITCHAT_START_MS", str(START_MS))
        self.proc.setProcessEnvironment(env)

        self.proc.start(exe, [ENGINE_PY])
        if not self.proc.waitForStarted(8000):
            self.died.emit(self.proc.errorString() or "рушій не запустився")
            return False
        startup_log("engine_started")
        self.engine_started.emit()
        return True

    def shutdown(self):
        if self.alive:
            self.send({"cmd": "wake_stop"}, wait=False)
            self.send({"cmd": "quit"}, wait=False)
            self.proc.terminate()
            if not self.proc.waitForFinished(2500):
                self.proc.kill()
        self._listening = False
        try:
            import shutil
            shutil.rmtree(self._tmpdir, ignore_errors=True)
        except Exception:
            pass

    # ------------------------------------------------------------------
    def send(self, payload, callback=None, wait=False):
        """Надіслати команду рушію. Повертає id запиту."""
        if not self.alive:
            self.died.emit("рушій не запущено")
            return None
        req_id = self._next_id
        self._next_id += 1
        msg = dict(payload)
        msg["id"] = req_id
        if callback is not None:
            self._pending[req_id] = callback
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        self.proc.write(data)
        if wait:
            return req_id
        return req_id

    def _read_stdout(self):
        if self.proc is None:
            return
        chunk = bytes(self.proc.readAllStandardOutput())
        if not chunk:
            return
        self._buf += chunk
        while b"\n" in self._buf:
            line, self._buf = self._buf.split(b"\n", 1)
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line.decode("utf-8"))
            except ValueError:
                continue
            self._dispatch(msg)

    def _read_stderr(self):
        if self.proc is None:
            return
        try:
            chunk = bytes(self.proc.readAllStandardError())
        except Exception:
            return
        if chunk:
            text = chunk.decode("utf-8", "replace")
            sys_stderr_write(text)
            # те саме й у лог: застосунок часто запускають без консолі
            for line in text.splitlines():
                line = line.strip()
                if line:
                    self.engine_log.emit(line)

    def _dispatch(self, msg):
        if msg.get("event"):
            event = msg["event"]
            if event == "playback_done":
                self._playing = False
                self.playing_changed.emit(False)
                self.playback_done.emit()
            elif event == "speech_start":
                # озвучення частинами: голос уже пішов
                self._playing = True
                self._speaking = True
                self.playing_changed.emit(True)
            elif event == "speech_done":
                # мовлення скінчилося або його перервали: busy знімаємо
                # в будь-якому разі, інакше кнопки лишаються мертвими
                self.tts_busy.emit(False)
                self._playing = False
                self._speaking = False
                self.playing_changed.emit(False)
                self.playback_done.emit()
                if msg.get("error"):
                    self.tts_failed.emit(msg["error"])
            elif event == "log":
                self.note.emit(msg.get("message", ""))
            elif event == "wake_state":
                self._wake_word = msg.get("word") or self._wake_word
                state = msg.get("state", "")
                if state != "hearing" and state != "off":
                    self._listening = state in ("listening", "armed")
                elif state == "off":
                    self._listening = False
                self.wake_state.emit(state)
            elif event == "wake_command":
                self.wake_command.emit(msg.get("text", ""))
            elif event == "wake_interrupt":
                self.wake_interrupt.emit(msg.get("word") or self._wake_word)
            elif event == "wake_timeout":
                self.wake_timeout.emit()
            elif event == "beep":
                self.beep_played.emit()
            return
        req_id = msg.get("id")
        cb = self._pending.pop(req_id, None)
        if cb is None:
            return
        try:
            cb(msg)
        except Exception:
            import traceback
            traceback.print_exc()

    def _on_finished(self, code, _status):
        self.proc = None
        self._pending.clear()
        was_playing, self._playing = self._playing, False
        # рушій помер — скидаємо прапорці, щоб кнопки не лишились мертвими
        self._asr_loaded = self._tts_loaded = self._listening = False
        self.asr_busy.emit(False)
        self.tts_busy.emit(False)
        if was_playing:
            self.playing_changed.emit(False)
        if code not in (0, 15):
            self.died.emit("рухій завершився (код %s)" % code)

    def _on_error(self, _err):
        if self.proc is None:
            return
        if self.proc.error() == QProcess.FailedToStart:
            self.proc = None
            self.asr_busy.emit(False)
            self.tts_busy.emit(False)
            self._listening = False
            self.died.emit("не вдалося запустити рухій (встановіть залежники)")

    # ------------------------------------------------------------------
    #  Команди високого рівня
    # ------------------------------------------------------------------
    def load_asr(self, asr_device="cpu", compute_type="int8"):
        """Завантажити Whisper. Успіх -> asr_ready / ready."""
        if not self.start():
            return
        self.send({"cmd": "load_asr", "device": asr_device,
                   "compute_type": compute_type},
                  callback=self._on_asr_loaded)

    def load_tts(self, voice="dmytro"):
        """Завантажити TTS. Успіх -> tts_ready."""
        if not self.start():
            return
        self.send({"cmd": "load_tts", "voice": voice},
                  callback=self._on_tts_loaded)

    def warm_up(self, voice="dmytro", asr_device="cpu", compute_type="int8"):
        """Сумісність: підняти рухій і завантажити обидві моделі.

        Рушій обробляє команди послідовно, тому тут завантаження не
        паралельне. Поетапний старт використовує load_asr/load_tts окремо.
        """
        self.load_asr(asr_device, compute_type)
        self.load_tts(voice)

    def _on_asr_loaded(self, msg):
        self._asr_loaded = bool(msg.get("ok"))
        if self._asr_loaded:
            startup_log("asr_ready")
            self.asr_ready.emit()
            self.ready.emit()
        else:
            self.asr_failed.emit(msg.get("error", "Whisper не завантажився"))

    def _on_tts_loaded(self, msg):
        self._tts_loaded = bool(msg.get("ok"))
        if self._tts_loaded:
            startup_log("tts_ready")
            self.tts_ready.emit()
        else:
            self.tts_failed.emit(msg.get("error", "TTS не завантажився"))

    def set_voice(self, voice="oleksa"):
        """Змінити голос TTS на ходу (без перезавантаження Whisper)."""
        if not self.start():
            return
        self.send({"cmd": "load_tts", "voice": voice},
                  callback=self._on_tts_loaded)

    def transcribe(self, wav_path):
        """Розпізнати wav. Результат -> asr_result."""
        self.asr_busy.emit(True)

        def done(msg):
            self.asr_busy.emit(False)
            if not msg.get("ok"):
                self.asr_failed.emit(msg.get("error", "помилка розпізнавання"))
                return
            text = (msg.get("result") or {}).get("text", "").strip()
            self.asr_result.emit(text)

        if self.send({"cmd": "asr", "wav": wav_path}, callback=done) is None:
            self.asr_busy.emit(False)   # рушій не alive — не залишаємо busy

    def synthesize(self, text, voice="dmytro", speed=1.0):
        """Синтезувати мову. Результат -> tts_result (шлях до .wav)."""
        text = (text or "").strip()
        if not text:
            # порожній текст — не синтезуємо й нічого не сигналимо,
            # щоб виклик не виглядав як відтворення
            return
        self.tts_busy.emit(True)
        out = os.path.join(self._tmpdir, "tts_%d.wav" % self._next_id)

        def done(msg):
            self.tts_busy.emit(False)
            if not msg.get("ok"):
                self.tts_failed.emit(msg.get("error", "помилка синтезу"))
                return
            self.tts_result.emit((msg.get("result") or {}).get("path", out))

        if self.send({"cmd": "tts", "text": text, "out": out, "voice": voice,
                      "speed": speed}, callback=done) is None:
            self.tts_busy.emit(False)   # рушій не alive — не залишаємо busy

    def speak(self, text, voice="dmytro", speed=1.0):
        """Проговорити відповідь: синтез частинами, голос — за ~1 с.

        Рушій сам синтезує наступну частину під час відтворення
        попередньої, тож мовлення не чекає синтезу всієї відповіді.
        """
        text = (text or "").strip()
        if not text:
            return
        self.tts_busy.emit(True)

        def done(msg):
            if not msg.get("ok"):
                self.tts_busy.emit(False)
                self.tts_failed.emit(msg.get("error") or "помилка озвучення")

        if self.send({"cmd": "say", "text": text, "voice": voice,
                      "speed": speed}, callback=done) is None:
            self.tts_busy.emit(False)   # рушій не alive — не лишаємо busy
        else:
            self._speaking = True

    def play(self, wav_path):
        if not wav_path:
            return

        def done(_msg):
            pass

        self._playing = True
        self.playing_changed.emit(True)
        self.send({"cmd": "play", "wav": wav_path}, callback=done)

    def stop_playback(self):
        """Перервати озвучення. Прапорці скидаємо одразу, не чекаючи рушій."""
        if not self._playing and not self._speaking:
            return
        self._playing = False
        self._speaking = False
        self.tts_busy.emit(False)
        self.playing_changed.emit(False)
        self.send({"cmd": "stop"})

    # ------------------------------------------------------------------
    #  Режим «завжди слухаю»
    # ------------------------------------------------------------------
    def start_wake(self, word="алекс", beep=True, timeout=10.0, device=None,
                   interrupt=True):
        """Слухати мікрофон постійно, реагувати лише на слово-активатор.

        `interrupt` дозволяє слову-активатору перервати поточне мовлення.
        """
        if not self.alive:
            self._listening = False
            self.wake_failed.emit("рушій не запущено")
            return
        self._wake_word = word or "алекс"
        self._listening = True

        def done(msg):
            if not msg.get("ok"):
                self._listening = False
                self.wake_failed.emit(msg.get("error", "не вдалося слухати"))
                return
            info = msg.get("result") or {}
            self._wake_word = info.get("word") or self._wake_word
            self.wake_state.emit("listening")

        self.send({"cmd": "wake_start", "word": self._wake_word,
                   "beep": bool(beep), "timeout": float(timeout),
                   "device": device, "interrupt": bool(interrupt)},
                  callback=done)

    def stop_wake(self):
        """Вимкнути постійне слухання."""
        self._listening = False
        if self.alive:
            self.send({"cmd": "wake_stop"})

    def beep(self, volume=0.4):
        """Програти сигнал-відгук (перевірка звуку)."""
        self.send({"cmd": "beep", "volume": volume})

    def status(self):
        return {"alive": self.alive, "asr": self._asr_loaded,
                "tts": self._tts_loaded, "playing": self._playing,
                "listening": self._listening}