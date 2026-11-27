#!/usr/bin/env python3

# -*- coding: utf-8 -*-

"""

ШІТ ЧАТ — Python/PyQt5 інтерфейс

Для Linux Mint

"""



import sys

import os

import re

import json

import math

import time

import calendar

import fcntl

import hashlib

import uuid

import shlex

import shutil

import signal

import socket

import fnmatch

import difflib

import subprocess

import tempfile

import urllib.request

import webbrowser

from datetime import datetime, timedelta

from PyQt5.QtCore import (

    QThread, pyqtSignal, QTimer, QRectF, QPointF, QLineF, QMimeData,

    QDate, QEvent, QTime, QUrl

)

from PyQt5.QtWidgets import (

    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,

    QLabel, QPushButton, QLineEdit, QTextEdit, QPlainTextEdit, QGroupBox,

    QComboBox, QCheckBox, QTabWidget, QMenuBar, QAction, QSpinBox,

    QListWidget, QListWidgetItem, QDialog, QFormLayout, QDialogButtonBox,

    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsObject,

    QGraphicsRectItem, QGraphicsTextItem, QGraphicsLineItem,

    QGraphicsEllipseItem, QGraphicsPathItem, QAbstractItemView,

    QMenu, QInputDialog, QMessageBox, QScrollArea, QFrame, QSizePolicy,

    QCalendarWidget, QToolTip, QDateEdit, QTimeEdit, QSystemTrayIcon,

    QFileDialog, QProgressBar

)

from PyQt5.QtGui import (

    QFont, QPainter, QPen, QBrush, QColor, QPainterPath, QPolygonF, QDrag,

    QTextCharFormat, QIcon, QPixmap,

    QClipboard
)

from PyQt5.QtCore import Qt, QSettings, QObject
from PyQt5.QtNetwork import QLocalServer, QLocalSocket

# --- централізоване логування (один файл + stderr для усього застосунку) ---
from chat_log import setup_logging, get_logger, LOG_FILE

log = get_logger("shitchat.app")

# Єдиний zero-point для всього запуску: від імпорту app.py до першого
# кадру й подальших етапів ініціалізації. Дочірній рушій читає його з
# оточення (див. voice_client.py / engine.py), щоб логи були порівнянні.
START_MS = int(time.time() * 1000)
os.environ.setdefault("SHITCHAT_START_MS", str(START_MS))


def elapsed_ms():
    """Мілісекунд від початку процесу."""
    return int(time.time() * 1000) - START_MS


def startup_log(stage, detail=""):
    """Одна точка для таймстемпів старту."""
    log.info("startup %s elapsed_ms=%d %s", stage, elapsed_ms(), detail)



# ============================================================

#  ЧОРНО-ЧЕРВОНА ТЕМА ДЛЯ ВСІХ ВІКОН І СПЛИВАЮЧИХ ПОВІДОМЛЕНЬ

# ============================================================

# Стиль навішується безпосередньо на саме вікно/попап,

# щоб системні стилі не перебивали чорно-червоне оформлення.

POPUP_STYLE = """

    QDialog, QMessageBox, QInputDialog, QFileDialog, QMenu, QToolTip, QWidget {

        background: #0a0000; color: #ff0000;

    }

    QDialog QLabel, QMessageBox QLabel, QInputDialog QLabel,

    QFileDialog QLabel, QMenu QLabel, QToolTip QLabel {

        color: #ff0000; background: transparent;

    }

    QPushButton, QToolButton {

        background: #1a0505; color: #ff0000;

        border: 1px solid #ff0000; border-radius: 6px;

        padding: 6px 14px; font-weight: bold;

    }

    QPushButton:hover, QToolButton:hover {

        background: #ff0000; color: #000000; border: 1px solid #ff0000;

    }

    QPushButton:pressed, QToolButton:pressed {

        background: #000000; color: #ff0000; border: 1px solid #ff0000;

    }

    QPushButton:disabled { background: #330000; color: #771111; border: 1px solid #660000; }

    QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDateEdit, QTimeEdit, QComboBox {

        background: #1a0505; color: #ff0000;

        border: 1px solid #ff0000; border-radius: 6px; padding: 6px;

        selection-background-color: #ff0000; selection-color: #000000;

    }

    QComboBox QAbstractItemView, QAbstractItemView {

        background: #1a0505; color: #ff0000;

        border: 1px solid #ff0000;

        selection-background-color: #ff0000; selection-color: #000000;

    }

    QAbstractItemView::item { padding: 4px; }

    QCheckBox, QRadioButton { color: #ff0000; background: transparent; }

    QCheckBox::indicator, QRadioButton::indicator {

        background: #050000; border: 1px solid #ff0000;

    }

    QCheckBox::indicator:checked { background: #ff0000; border: 1px solid #ff0000; }

    QFrame, QScrollArea, QGroupBox {

        background: #0a0000; color: #ff0000; border: 1px solid #8b0000;

    }

    QGroupBox::title { color: #ff0000; }

    QMenu { background: #0a0000; color: #ff0000; border: 1px solid #ff0000; }

    QMenu::item { background: #0a0000; color: #ff0000; padding: 6px 24px; }

    QMenu::item:selected { background: #ff0000; color: #000000; }

    QMenu::item:pressed { background: #000000; color: #ff0000; }

    QMenu::separator { height: 1px; background: #8b0000; margin: 4px 8px; }

    QToolTip { background: #0a0000; color: #ff0000; border: 1px solid #ff0000; padding: 4px 6px; }

    QHeaderView::section { background: #1a0505; color: #ff0000; border: 1px solid #8b0000; }

    QCalendarWidget { background: #0a0000; color: #ff0000; }

    QCalendarWidget QWidget { background: #0a0000; color: #ff0000; }

    QCalendarWidget QAbstractItemView:enabled {

        background: #1a0505; color: #ff0000;

        selection-background-color: #ff0000; selection-color: #000000;

    }

    QCalendarWidget QToolButton { background: #1a0505; color: #ff0000; border: 1px solid #ff0000; }

    QCalendarWidget QToolButton:hover { background: #ff0000; color: #000000; }

    QScrollBar:vertical { background: #0a0000; width: 12px; }

    QScrollBar:horizontal { background: #0a0000; height: 12px; }

    QScrollBar::handle { background: #8b0000; border: 1px solid #ff0000; }

    QScrollBar::handle:hover { background: #ff0000; }

"""



# Загальний (application-level) стиль: працює навіть для вікон,

# які створюються статичними методами типу QMessageBox.question().

POPUP_APP_STYLE = """

    QDialog, QMessageBox, QInputDialog, QFileDialog, QMenu, QToolTip,

    QComboBox QAbstractItemView, QCompleter QAbstractItemView {

        background: #0a0000; color: #ff0000;

    }

    QDialog QLabel, QMessageBox QLabel, QInputDialog QLabel,

    QFileDialog QLabel, QMenu QLabel, QToolTip QLabel { color: #ff0000; }

    QMenu::item { background: #0a0000; color: #ff0000; }

    QMenu::item:selected { background: #ff0000; color: #000000; }

    QMenu::item:pressed { background: #000000; color: #ff0000; }

    QToolTip { background: #0a0000; color: #ff0000; border: 1px solid #ff0000; }

    QComboBox QAbstractItemView::item:selected,

    QCompleter QAbstractItemView::item:selected {

        background: #ff0000; color: #000000;

    }

"""



def _is_popup_widget(widget):

    """Чи треба фарбувати цей віджет як спливаюче вікно."""

    if isinstance(widget, QMainWindow):

        return False

    if isinstance(widget, (QDialog, QMenu, QToolTip, QMessageBox,

                           QInputDialog, QFileDialog)):

        return True

    # Окремі frameless-вікна (наприклад, список завдань) теж є попапами.

    if isinstance(widget, QWidget) and widget.isWindow():

        return True

    return False



class _PopupThemeFilter(QObject):

    """Гарантує чорно-червоне оформлення кожного вікна і повідомлення."""

    def eventFilter(self, obj, event):

        if event.type() == QEvent.Show and isinstance(obj, QWidget):

            if _is_popup_widget(obj):

                if obj.windowType() == Qt.ToolTip:

                    # QToolTip.showText() створює приватний QTipLabel,

                    # тому стиль під QToolTip тут не спрацює — задаємо напряму.

                    obj.setStyleSheet(

                        "QWidget { background: #0a0000; color: #ff0000;"

                        " border: 1px solid #ff0000; padding: 4px 6px; }")

                else:

                    obj.setStyleSheet(POPUP_STYLE)

        return False



# --- голосовий модуль (лежить поруч з app.py) -------------------------------

_APP_DIR = os.path.dirname(os.path.abspath(__file__))

if _APP_DIR not in sys.path:

    sys.path.insert(0, _APP_DIR)



try:

    from voice.voice_client import (VoiceEngineClient, MicRecorder, venv_ready,
                                    greeting_wav_path)

    VOICE_AVAILABLE = True

except Exception as _voice_exc:      # голос — необов'язковий, чат має жити далі

    VoiceEngineClient = MicRecorder = None

    venv_ready = lambda: False

    VOICE_AVAILABLE = False

    _VOICE_IMPORT_ERROR = _voice_exc



# --- агент: ШІ з реальним доступом до системи -------------------------------

# Регулярні вирази нижче НЕ маршрутизують повідомлення — вони живуть в

# agent_tools як інструменти, і викликає їх сама модель. Чому так, розказано

# на початку agent_tools.py; коротко: поки розсилки перехоплювали текст

# до запиту в Ollama, ШІ залишалася запасним варіантом, а не головною.

from agent import (AgentWorker, LANGUAGE_RULE, PERSONA_RULE,
                   english_tool_catalog, build_chat_messages, wants_tools)

import agent_tools as at_tools





# ============================================================

#  КОМАНДИ — візуальний редактор у стилі draw.io

# ============================================================



# Активні фонові потоки. Покликання тримає їх, інакше Qt знищує

# QThread під час виконання і програма падає.

_LIVE_THREADS = []





def _track(thread):

    """Зберегти посилання на потік, щоб він не був зібраний GC під час роботи."""

    _LIVE_THREADS.append(thread)

    return thread





def _prune_threads():

    """Прибрати з списку потоки, які вже завершилися."""

    _LIVE_THREADS[:] = [t for t in _LIVE_THREADS if t.isRunning()]


class MicScanWorker(QThread):
    """Фонове опитування sounddevice/pactl — без блокування UI."""

    result = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, force=False, parent=None):
        super().__init__(parent)
        self.force = force

    def run(self):
        try:
            devices = list_microphones(force=self.force, use_cache=False)
            self.result.emit(devices)
        except Exception as exc:
            log.warning("сканування мікрофонів: %s", exc)
            self.failed.emit(str(exc))





# Куди пишемо голосові події: застосунок часто запускають без консолі,

# тож помилки рушія інакше нікуди не потрапляють.

VOICE_LOG = os.path.expanduser("~/.config/ShitChat/voice.log")





def voice_log(message):

    """Дописати рядок у голосовий лог через централізоване логування."""

    log.info("voice: %s", message)



# ============================================================

#  ВИБІР МІКРОФОНА

# ============================================================

# Пристрій зберігається у QSettings як JSON. Для кожного знаходимо:

#   wake  — індекс/ім'я для sounddevice (режим «завжди слухаю»);

#   alsa  — аргумент `arecord -D` (запис кнопкою 🎤);

#   pulse — ім'я джерела PulseAudio, якщо воно є.

_VOICE_VENV_PYTHON = os.path.join(_APP_DIR, ".venv-voice", "bin", "python")



# Технічні записи, які не є живими мікрофонами: монітори виводу,

# loopback/dummy/null, ALSA-плагіни на кшталт front:, plughw: тощо.

_MIC_TECHNICAL_WORD_RE = re.compile(

    r"(?i)(?:^|[\s._\-])(?:monitor|loopback|dummy|null|suspended|inactive|"

    r"module-[a-z0-9_-]+)(?:$|[\s._\-])")



_MIC_TECHNICAL_PREFIX_RE = re.compile(

    r"(?i)^(?:default|sysdefault|plughw|hw|front|rear|center|lfe|side|"

    r"surround\d*|dmix|dsnoop|pulse|null|lavrate|speexrate|rate|upmix|"

    r"vdownmix|plug)(?::|\(|\[|\s|$)")



_MIC_TECHNICAL_DRIVER_RE = re.compile(r"(?i)dummy|null|loopback|remap")



def _is_technical_mic(text):

    """Чи схожий рядок на технічний/неактивний запис, а не мікрофон."""

    value = str(text or "").strip()

    if not value:

        return True

    low = value.lower()

    if "monitor" in low:          # і ".monitor", і "Monitor of …"

        return True

    return bool(_MIC_TECHNICAL_WORD_RE.search(low)

                or _MIC_TECHNICAL_PREFIX_RE.match(low))



def _active_pulse_source(state, driver):

    """Відсіяти SUSPENDED/неактивні та штучні джерела PulseAudio."""

    value = str(state or "").strip().lower()

    if value and value not in ("running", "idle"):

        return False

    return not _MIC_TECHNICAL_DRIVER_RE.search(str(driver or ""))



def _clean_mic_label(text):

    """Людсько читаєма назва: без `(hw:0,0)` і зайвих пробілів."""

    value = str(text or "").strip()

    value = re.sub(r"\s*\([^)]*\)\s*$", "", value).strip()

    return re.sub(r"\s+", " ", value)



def _mic_key(text):

    """Ключ для знедублення однойменних записів різних бекендів."""

    value = re.sub(r"\s*\([^)]*\)\s*$", "", str(text or "")).strip().lower()

    value = re.sub(r"[^a-z0-9а-яіїєґ]+", " ", value)

    return re.sub(r"\s+", " ", value).strip()



def _label_from_source_name(name):

    """Запасна назва з `alsa_input.usb-...` без grep-подібного сміття."""

    value = re.sub(r"^alsa_input\.", "", str(name or ""), flags=re.I)

    return _clean_mic_label(value.replace("_", " ")) or str(name or "")



_SD_SCAN_CODE = r"""

import json, re
try:
    import sounddevice as sd
except Exception:
    # Чистий fallback: список мікрофонів буде взято з pactl.
    print("[]")
    raise SystemExit(0)

out = []

for dev in sd.query_devices():

    if int(dev.get("max_input_channels", 0)) <= 0:

        continue

    name = str(dev.get("name", ""))

    low = name.lower()

    # Монітори виводу — це не мікрофони, а наш «за замовчуванням»

    # додається окремим пунктом нижче.

    if "monitor" in low or low == "default" or low.startswith("default "):

        continue

    hostapi = ""

    try:

        hostapi = str(sd.query_hostapis(
            int(dev.get("hostapi", 0))).get("name", ""))

    except Exception:

        pass

    hw = re.search(r"\(hw:(\d+),\s*(\d+)\)", name)

    out.append({

        "id": "sd:%d" % int(dev["index"]),

        "label": "%s (ch %d)" % (name, int(dev["max_input_channels"])),

        "wake": int(dev["index"]),

        "alsa": ("plughw:%s,%s" % (hw.group(1), hw.group(2))
                 if hw else "default"),

        "pulse": None,

        "name": name,

        "hostapi": hostapi,

    })

print(json.dumps(out, ensure_ascii=False))

"""





def _voice_python():

    """Python із sounddevice; None, якщо жоден інтерпретатор його не має."""

    candidates = []

    if (os.path.isfile(_VOICE_VENV_PYTHON)
            and os.access(_VOICE_VENV_PYTHON, os.X_OK)):

        candidates.append(_VOICE_VENV_PYTHON)

    if sys.executable and sys.executable not in candidates:

        candidates.append(sys.executable)

    # Перевіряємо тихо: stderr у DEVNULL, щоб ModuleNotFoundError не
    # потрапляв у лог із shitchat.app, коли venv ще не створено.
    for python in candidates:

        try:

            probe = subprocess.run(
                [python, "-c", "import sounddevice"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=5)

            if probe.returncode == 0:

                return python

        except (OSError, subprocess.SubprocessError):

            continue

    return None





def _run_output(args, timeout=8):

    """Безпечно дістати stdout з зовнішньої програми."""

    try:

        proc = subprocess.run(args, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,
                              universal_newlines=True, timeout=timeout)

        if proc.returncode == 0:

            return proc.stdout or ""

    except (OSError, subprocess.SubprocessError) as exc:

        log.debug("audio scan: %s: %s", args[:1], exc)

    return ""


def _run_ok(args, timeout=5):
    """True, якщо зовнішня команда завершилася успішно."""
    try:
        proc = subprocess.run(args, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError) as exc:
        log.debug("external command: %s: %s", args[:1], exc)
        return False




def _pactl_sources():

    """Тільки активні, нетехнічні джерела вводу PulseAudio/PipeWire."""

    sources = []

    seen = set()

    def add(name, description, state="", driver=""):

        name = str(name or "").strip()

        if not name or _is_technical_mic(name):

            return

        description = str(description or "").strip()

        if description and _is_technical_mic(description):

            return

        if not _active_pulse_source(state, driver):

            return

        label = _clean_mic_label(description or _label_from_source_name(name))

        key = _mic_key(label) or name.lower()

        if not label or key in seen:

            return

        seen.add(key)

        sources.append({"name": name, "description": label})

    text = _run_output(["pactl", "list", "sources"], timeout=5)

    if text:

        for block in re.split(r"(?m)^Source #\d+.*$", text)[1:]:

            found_name = re.search(r"(?m)^\s*Name:\s*(.+)$", block)

            if not found_name:

                continue

            found_desc = re.search(r"(?m)^\s*Description:\s*(.+)$", block)

            found_state = re.search(r"(?m)^\s*State:\s*(.+)$", block)

            found_driver = re.search(r"(?m)^\s*Driver:\s*(.+)$", block)

            add(found_name.group(1),
                found_desc.group(1) if found_desc else "",
                found_state.group(1) if found_state else "",
                found_driver.group(1) if found_driver else "")

    if not sources:

        # Запасний варіант: short-список теж має стан і драйвер.

        text = _run_output(["pactl", "list", "short", "sources"], timeout=5)

        for line in text.splitlines():

            parts = [part.strip() for part in line.split("\t")]

            if len(parts) < 2:

                continue

            add(parts[1], _label_from_source_name(parts[1]),
                parts[3] if len(parts) > 3 else "",
                parts[2] if len(parts) > 2 else "")

    return sources





_MIC_CACHE_KEY = "mic_scan_cache"
_MIC_CACHE_TTL = 300          # секунд; свіжий результат не скануємо знову


def load_mic_cache(max_age=None):
    """Кеш списку мікрофонів із QSettings.

    max_age=None — прийняти навіть застарілий кеш (для першого кадру),
    інакше — тільки результат не старший за max_age секунд.
    """
    try:
        raw = QSettings("ShitChat", "Voice").value(_MIC_CACHE_KEY, None)
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode("utf-8")
        if not raw:
            return None
        data = json.loads(raw)
        devices = data.get("devices")
        ts = float(data.get("ts", 0))
        if not isinstance(devices, list):
            return None
        if max_age is not None and time.time() - ts > max_age:
            return None
        return devices
    except (TypeError, ValueError, AttributeError, OSError) as exc:
        log.debug("mic cache: %s", exc)
        return None


def save_mic_cache(devices):
    """Зберегти результат фонового сканування."""
    try:
        settings = QSettings("ShitChat", "Voice")
        settings.setValue(_MIC_CACHE_KEY, json.dumps(
            {"devices": devices, "ts": time.time()}, ensure_ascii=False))
        settings.sync()
    except (TypeError, ValueError, OSError) as exc:
        log.debug("mic cache: %s", exc)


def list_microphones(force=False, use_cache=True):
    """Список мікрофонів, за можливості з кешу.

    Важке сканування (sounddevice + pactl) ніколи не має виконуватися
    в UI-потоці: викличники з вікна передають devices або користуються
    кешем, а свіжий список дістає MicScanWorker у фоні.
    """
    if not force and use_cache:
        cached = load_mic_cache(_MIC_CACHE_TTL)
        if cached is not None:
            return cached
    devices = _scan_microphones()
    save_mic_cache(devices)
    return devices


def _scan_microphones():
    """Доступні мікрофони: [{"id", "label", "wake", "alsa", "pulse"}].

    Спочатку опитуємо sounddevice у .venv-voice (отримуємо індекси для

    режиму «завжди слухаю»), потім PulseAudio (отримуємо імена джерел

    для arecord). Джерела, що збігаються, об'єднується в один пункт.

    """

    sd_devices = []

    python = _voice_python()

    if python is not None:

        raw = _run_output([python, "-c", _SD_SCAN_CODE], timeout=10)

        if raw.strip():

            try:

                sd_devices = json.loads(raw.strip().splitlines()[-1])

            except (ValueError, IndexError, TypeError) as exc:

                log.debug("sounddevice scan: %s", exc)

    else:

        log.debug("sounddevice недоступний — мікрофони беремо з pactl")

    # ALSA-плагіни й монітори не є живими мікрофонами.

    sd_devices = [dev for dev in sd_devices
                  if not _is_technical_mic(dev.get("name"))]

    used = set()

    devices = []

    seen_labels = set()

    def add_device(dev):

        key = _mic_key(dev.get("label") or dev.get("name") or dev.get("id"))

        if not key or key in seen_labels:

            return

        seen_labels.add(key)

        devices.append(dev)

    for src in _pactl_sources():

        match = None

        for dev in sd_devices:

            if dev.get("id") in used:

                continue

            hay = (str(dev.get("name", "")) + " "
                   + str(dev.get("hostapi", ""))).lower()

            desc = str(src.get("description", "")).lower()

            name = str(src.get("name", "")).lower()

            if ((desc and desc in hay) or (name and name in hay)
                    or (desc and _mic_key(desc) == _mic_key(
                        dev.get("name")))):

                match = dev

                break

        if match is not None:

            used.add(match.get("id"))

        hw_alsa = (match or {}).get("alsa") or "default"
        direct_alsa = hw_alsa != "default"

        add_device({

            "id": "pulse:" + src["name"],

            "label": src.get("description") or src["name"],

            "wake": match.get("wake") if match else None,

            "alsa": hw_alsa if direct_alsa else "pulse",

            "pulse": None if direct_alsa else src["name"],

        })

    for dev in sd_devices:

        if dev.get("id") in used:

            continue

        add_device({

            "id": dev.get("id"),

            "label": _clean_mic_label(dev.get("label") or dev.get("name")),

            "wake": dev.get("wake"),

            "alsa": dev.get("alsa"),

            "pulse": dev.get("pulse"),

        })

    return devices





def mic_data(device):

    """Серіалізація вибраного мікрофона для QSettings/combo."""

    if not isinstance(device, dict):

        return None

    return json.dumps(device, ensure_ascii=False, sort_keys=True)



def preferred_mic_value(settings):

    """Збережена перевага мікрофона (новий ключ + старий для сумісності)."""

    value = settings.value("preferred_mic", None)

    if value is None:

        value = settings.value("wake_mic_device", None)

    return value





def resolve_microphone(saved, devices=None):
    """Знайти збережений мікрофон серед поточних; інакше — default."""
    if saved is None or saved == "":
        return None
    if isinstance(saved, (bytes, bytearray)):
        try:
            saved = saved.decode("utf-8")
        except UnicodeDecodeError:
            return None
    if isinstance(saved, dict):
        wanted_id = saved.get("id")
    else:
        text = str(saved).strip()
        try:
            wanted_id = json.loads(text).get("id")
        except (ValueError, AttributeError):
            # старий формат: просто числовий індекс sounddevice
            try:
                wanted_id = "sd:%d" % int(text)
            except ValueError:
                return None
    if not wanted_id:
        return None
    if devices is None:
        devices = list_microphones()
    for dev in devices:
        if dev.get("id") == wanted_id:
            return dev
    return None



def selected_mic_device(value):

    """Поточний вибір у вигляді словника (або None = за замовчуванням)."""

    return resolve_microphone(value)



def autostart_dir():

    """Тека автозапуску Cinnamon/GNOME."""

    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")

    return os.path.join(base, "autostart")





def autostart_file():

    """Файл, який відповідає за запуск разом із системою."""

    return os.path.join(autostart_dir(), "shit-chat.desktop")





def autostart_enabled():

    """Чи вже налаштований автозапуск."""

    return os.path.isfile(autostart_file())





def set_autostart(enabled):

    """Увімкнути або вимкнути запуск разом із системою.



    Пишемо власний .desktop у ~/.config/autostart — так Cinnamon

    запускає застосунок навіть без пароля на екрані блокування.

    """

    path = autostart_file()

    try:

        if not enabled:

            if os.path.isfile(path):

                os.remove(path)

            return True

        os.makedirs(autostart_dir(), exist_ok=True)

        # sys.executable, а не /usr/bin/python3: застосунок можуть запускати

        # іншим інтерпретатором, і тоді старий шлях просто не знайде Qt.

        python = sys.executable or "/usr/bin/python3"

        desktop = (

            "[Desktop Entry]\n"

            "Type=Application\n"

            "Version=1.0\n"

            "Name=ШІТ ЧАТ — Алекс\n"

            "Comment=Чат із ШІ та помічник системи\n"

            "Exec=%s %s\n"

            "Path=%s\n"

            "Icon=%s\n"

            "Terminal=false\n"

            "NoDisplay=true\n"

            "X-GNOME-Autostart-enabled=true\n"

            % (python, os.path.abspath(__file__), _APP_DIR,

               os.path.join(_APP_DIR, "shit-chat-icon.png"))

        )

        with open(path, "w", encoding="utf-8") as fh:

            fh.write(desktop)

        return True

    except OSError as exc:

        voice_log("автозапуск не змінився: %s" % exc)

        return False





def clean_wake_word(text):

    """Слово-активатор із налаштувань, без сміття.



    QSettings читає .conf як Latin-1, тому кирилиця, записана вручну

    у UTF-8, приходить як «Ð°ð» — повертаємо її назад.

    """

    text = str(text or "").strip()

    try:

        fixed = text.encode("latin-1").decode("utf-8")

    except (UnicodeEncodeError, UnicodeDecodeError):

        fixed = text

    text = fixed.strip()

    return text or "алекс"





# Ключові слова для розпізнавання нагадувань у чаті

REMINDER_KEYWORDS = ("нагад", "remind", "напомн")

REMINDER_LIST_RE = re.compile(

    r"(покажи|показати|список|перелік|які|скільки)[^.!?]{0,30}нагадув", re.I

)

REMINDER_CANCEL_RE = re.compile(

    r"(скасуй|скасувати|видали|видаліть|прибери|відміни|знеси|видай)"

    r"[^.!?]{0,30}нагадув", re.I

)

REMINDER_ALL_RE = re.compile(r"(всі|усі|all)", re.I)

# «прибери спрацьовані нагадування» — окрема команда, не всі підряд

REMINDER_CLEAR_DONE_RE = re.compile(

    r"(спрацьован|виконані|застарілі|минулі|старі|виконані|done)"

    r"[^.!?]{0,20}нагадув", re.I

)

# Запит саме на СТВОРЕННЯ нагадування — на відміну від перегляду,
# скасування або питання про нагадування. Використовується, щоб створити
# нагадування кодом, не доручаючи це моделі (інакше вона може доповісти
# «додав», нічого не зробивши).
_REMINDER_CREATE_RE = re.compile(
    r"(нагада(?:й|ти|йте|ймо|в|ла|ли|но|є|ємо)|нагадуванн\w*|"
    r"напомн\w*|remind\w*)", re.I)

_REMINDER_QUESTION_RE = re.compile(
    r"(?:^|\s)(що|як|чи|де|які|скільки|покажи|показати|список|перелік)\b",
    re.I)



TIME_UNITS = {

    "секунди": 1, "секунд": 1, "секунда": 1, "секунку": 1, "сек": 1,

    "хвилинку": 60, "хвилини": 60, "хвилина": 60, "хвилин": 60,

    "хвилину": 60, "хв": 60, "хвилин": 60,

    "годину": 3600, "години": 3600, "година": 3600, "годин": 3600, "год": 3600,

    "днів": 86400, "дня": 86400, "день": 86400, "добу": 86400, "дні": 86400,

    "тижня": 604800, "тижні": 604800, "тиждень": 604800, "тижнів": 604800,

}



# Слова, що означають зсув дня

DAY_OFFSETS = (

    ("післязавтра", 2),

    ("завтра", 1),

    ("сьогодні", 0),

    ("сьогодн", 0),

)



# Частини доби -> година

# «обід» — це полудень (12:00), а не «середина дня» 13:00: «в обід» і «опівдні»

# для людини означають одне й те саме. «вдень» лишається 13:00 — це ширше за

# «обід» і не має одного конкретного моменту.

DAY_PARTS = (

    ("опівдні", 12), ("опівночі", 0),

    ("вранці", 9), ("вранц", 9), ("зранку", 8), ("ранку", 8), ("ранок", 9),

    ("вдень", 13), ("днем", 13), ("дня", 13), ("обід", 12),

    ("ввечері", 19), ("ввечер", 19), ("вечером", 19), ("вечір", 19),

    ("ввечора", 19), ("вечора", 19),

    ("вночі", 23), ("ніч", 23), ("ночі", 23),

)



_TIME_PART_RE = re.compile(

    r"(?<!\d\s)(?<!\w)(опівдні|опівночі|вранці|вранц|зранку|ранок|вдень|днем|обід\w*|"

    r"ввечері|ввечером|вечером|ввечора|ввечер|вечір|вночі|ніч)", re.I)

# те саме, але з прийменником: «в обід», «о вдень» — прибираємо разом

_TIME_PART_CLEAN_RE = re.compile(

    r"(?:(?<!\w)(?:о|в|у|на|к)\s+)?(?<!\d\s)(?<!\w)"

    r"(опівдні|опівночі|вранці|вранц|зранку|ранок|вдень|днем|обід\w*|"

    r"ввечері|ввечером|вечером|ввечора|ввечер|вечір|вночі|ніч)", re.I)

_THROUGH_RE = re.compile(r"через\s+\d+(?:[.,]\d+)?\s*[а-яёіїєґ]+", re.I)

_THROUGH_BARE_RE = re.compile(

    r"через\s+(тижд\w*|місяц\w*|день|добу|[гґ]одину|[гґ]один|хвилину|хвилин|"

    r"секунду|секунд)", re.I)

_CLOCK_RE = re.compile(

    r"(?:(?<!\w)(?:о|в|у|на|к|від)\s+)?\d{1,2}\s*[:.]\s*[0-5]\d"

    r"(?!\s*[.:]?\d)\s*(?:час\w*|годин\w*)?", re.I)

# Час у фразі: «о 18:38», «на 18:38», «18:38», «18.38» — і НЕ дата

# типу «14.10.2026» та не «25:00».

_CLOCK_PARSE_RE = re.compile(

    r"(?<!\d)(?:(?<!\w)(?:о|в|у|на|к|від)\s+)?"

    r"([01]?\d|2[0-3])\s*[:.]\s*([0-5]\d)(?!\s*[.:]?\d)")

# Час без хвилин: «о 9 вечора», «о 7 ранку», «в 5 дня»

_VAGUE_HOUR_RE = re.compile(

    r"(?<!\d)([01]?\d|2[0-3])\s*(вечора|вечір\w*|ночі|ранку|дня|обід\w*)",

    re.I)

_VAGUE_TIME_RE = re.compile(

    r"(?:(?<!\w)(?:о|в|у|на|к)\s+)?(?<!\d)[01]?\d\s*"

    r"(?:вечора|вечір\w*|ночі|ранку|дня|обід\w*)", re.I)

# «о 9 годині» — прибираємо з тексту нагадування.

# «число» тут лишається: «на 18 число» треба вирізати з тексту повідомлення.

_HOUR_ONLY_CLEAN_RE = re.compile(

    r"(?<!\w)(?:о|в|у|на|к|від)\s+(?:[01]?\d|2[0-3])"

    r"\s*(?:числ[аоиу]?|годин\w*|год\w*)?(?!\w)", re.I)

_DAYWORD_RE = re.compile(r"(післязавтра|завтра|сьогодні|сьогодн)", re.I)

# «о 9 годині» — година без хвилин

_HOUR_ONLY_RE = re.compile(

    r"(?<![\d:.])(?:(?<!\w)(?:о|в|у|на|к)\s+)([01]?\d|2[0-3])\b(?![\s]*[:.])",

    re.I)

_HOUR_SUFFIX_RE = re.compile(r"^\s*(годин\w*|год\w*)(?!\w)", re.I)

# «на 18 число», «18 числа» — це 18-е ЧИСЛО МІСЯЦЯ, а не година 18:00.

# День місяця 1..31: «[12]?\d» дає 0..29, «3[01]» — 30 і 31.

_MONTH_DAY_RE = re.compile(

    r"(?<!\d)(?:(?<!\w)(?:на|до|від)\s+)?([12]?\d|3[01])\s*числ[аоиу]?(?!\w)",

    re.I)

_MONTH_DAY_SUFFIX_RE = re.compile(r"^\s*числ[аоиу]?(?!\w)", re.I)

# те саме для прибирання з тексту повідомлення («нагадай на 31 число посилку»

# -> «посилку»); збігається з _MONTH_DAY_RE, але без групи

_MONTH_DAY_CLEAN_RE = re.compile(

    r"(?<!\w)(?:(?:на|до|від)\s+)?(?:[12]?\d|3[01])\s*числ[аоиу]?(?!\w)", re.I)

# Час за замовчуванням, коли вказано дату місяця, але не вказано годину

_DEFAULT_DAY_HOUR = 9



# --- ЯВНІ ДАТИ: «20 листопада», «14 жовтня», «5 травня 2027», «20.11.2026» ---

# Раніше такі фрази віддавалися ШІ («локально не розберемо — віддаємо ШІ»).

# Це була відмова робити те, що вміє зробити сам код, і виходило зловісно:

# модель рахувала місяці сама і губилася. Тепер дата розбирається тут.

_MONTH_NUMBERS = {

    "січ": 1, "лют": 2, "берез": 3, "квіт": 4, "трав": 5, "черв": 6,

    "лип": 7, "серп": 8, "верес": 9, "жовт": 10, "листоп": 11, "груд": 12,

    # іншомовні варіанти: користувачі пишуть так дуже часто

    "январ": 1, "феврал": 2, "март": 3, "апрел": 4, "май": 5, "июн": 6,

    "июл": 7, "август": 8, "сентябр": 9, "октябр": 10, "ноябр": 11,

    "декабр": 12,

}

_MONTH_ALT = "|".join(sorted(_MONTH_NUMBERS, key=len, reverse=True))

# місяць як СЛОВО: основа + закінчення. Без закінчень «20 листопада»

# обрізалося до «20 листоп», а в тексті нагадування лишалося «на ада».

_MONTH_WORD = r"(?:%s)[а-яёіїєґ]{0,5}" % _MONTH_ALT

# місяць як слово: «листопада», «жовтня» не змішується з випадковими

# збігами всередині інших слів

_MONTH_NAME_RE = re.compile(

    r"(?<![а-яёіїєґ])%s(?![а-яёіїєґ])" % _MONTH_WORD, re.I)

# «20 листопада», «20 листопада 2026»

_DAY_MONTH_RE = re.compile(

    r"(?<!\d)(\d{1,2})\s+(%s)(?:\s+(\d{4}))?(?!\d)" % _MONTH_WORD, re.I)

# «20.11», «20.11.2026», «20.11.26»

_DOTTED_DATE_RE = re.compile(

    r"(?<!\d)(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?(?!\d)")

# «листопада 20»

_MONTH_DAY_RE = re.compile(

    r"(%s)\s+(\d{1,2})(?:\s+(\d{4}))?(?!\d)" % _MONTH_WORD, re.I)

# прибираємо дату з тексту повідомлення — те саме, але без збереження груп

_DATE_CLEAN_RE = re.compile(

    r"(?:(?<!\d)\d{1,2}\s+%s(?:\s+\d{4})?"

    r"|%s\s+\d{1,2}(?:\s+\d{4})?"

    r"|(?<!\d)\d{1,2}\.\d{1,2}(?:\.\d{2,4})?)"

    % (_MONTH_WORD, _MONTH_WORD), re.I)

# одиниці тривалості — після них число це НЕ година («через 2 дні», «о 5 хвилин»)

_HOUR_UNIT_RE = re.compile(

    r"^\s*(секунд\w*|хвилин\w*|годин\w*|год\w*|день|дня|днів|добу|"

    r"тижн\w*|місяц\w*|раз\w*|кіл\w*|шт|грн|₴|рок\w*)\b", re.I)

# Слова, що обіцяють конкретний час: ШІ не має право на них відповісти «0 секунд»

_TIME_HINT_RE = re.compile(

    r"(?<!\w)(числ[аоиу]?|годин\w*|год\w*|хвилин\w*|секунд\w*|час\w*|"

    r"веч\w*|ранк\w*|обід\w*|сьогодні|сьогодн|завтра|післязавтра|"

    r"тижн\w*|місяц\w*|дня|днів|добу)(?!\w)", re.I)

_LEAD_RE = re.compile(

    r"^\s*(дай мені нагадування|дай нагадування|"
    r"створи нагадування|зроби нагадування|нагадай мені|нагадати|нагадай|"

    r"нагадування|напомни|створи|зроби|додай|постав|будь ласка|"

    r"мені|про|що|щоб|треба|потрібно|нагадай мені)\b[\s,.:;-]*", re.I)



# Тривалість без числа: "через тиждень", "через годину"

_BARE_UNITS = (

    ("тижд", 604800), ("місяц", 2592000), ("день", 86400), ("добу", 86400),

    ("годину", 3600), ("годин", 3600), ("хвилину", 60), ("хвилин", 60),

    ("секунду", 1), ("секунд", 1),

)



# ============================================================

#  ЧИСЛА СЛОВАМИ -> ЦИФРИ

#  Whisper пише час словами («на сімнадцять-вісімнадцять»), а розбір

#  дивиться на цифри. Без цього запит падає в ШІ, а та відповідає

#  «через 0 секунд» — нагадування спрацьовує миттєво.

# ============================================================



# Whisper може склеїти апостроф як U+0027, U+2019 або U+02BC.

_APOSTROPHES = "\u0027\u2018\u2019\u02bc"



_NUM_WORDS = {

    # українська

    "нуль": 0,

    "один": 1, "одна": 1, "одну": 1, "одне": 1,

    "два": 2, "дві": 2, "двоє": 2,

    "три": 3, "чотири": 4, "п'ять": 5, "шість": 6, "сім": 7,

    "вісім": 8, "дев'ять": 9, "десять": 10,

    "одинадцять": 11, "дванадцять": 12, "тринадцять": 13,

    "чотирнадцять": 14, "п'ятнадцять": 15, "шістнадцять": 16,

    "сімнадцять": 17, "вісімнадцять": 18, "дев'ятнадцять": 19,

    "двадцять": 20, "тридцять": 30, "сорок": 40, "п'ятдесят": 50,

    "шістдесят": 60, "сімдесят": 70, "вісімдесят": 80, "дев'яносто": 90,

    "сто": 100, "двісті": 200,

    # російська (Whisper іноді перемикається на неї)

    "ноль": 0, "одна": 1,

    "две": 2, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7,

    "восемь": 8, "девять": 9, "десять": 10,

    "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,

    "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16,

    "семнадцать": 17, "восемнадцать": 18, "девятнадцать": 19,

    "двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50,

    "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80,

    "девяносто": 90, "двести": 200,

}



# Токен = літери, можлива апострофна частина («п'ять»)

_NUM_TOKEN_RE = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*", re.UNICODE)



# Основи відмінкових форм: «о сімнадцятій» -> 17

_ORDINAL_STEMS = {

    "одинадцят": 11, "дванадцят": 12, "тринадцят": 13, "чотирнадцят": 14,

    "п'ятнадцят": 15, "шістнадцят": 16, "сімнадцят": 17, "вісімнадцят": 18,

    "дев'ятнадцят": 19, "двадцят": 20, "тридцят": 30,

    "п'ятдесят": 50, "шістдесят": 60, "сімдесят": 70, "вісімдесят": 80,

}



# «14 жовтня», «у листопаді» — місяці; дата підтверджується数字ами поруч

_MONTH_HINT_RE = re.compile(

    r"(?<!\w)(січн|лют|березн|квіт|трав|черв|лип|серп|верес|жовт|листоп|"

    r"груд|январ|феврал|март|апрел|ма|июн|июл|август|сентябр|октябр|ноябр|"

    r"декабр)[а-яєіїґ]{0,3}(?!\w)", re.I)

_YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")

_DOTTED_NUM_RE = re.compile(r"\d{1,2}\.\d{1,2}")





def _looks_like_date(low):

    """«14.10», «14 жовтня», «у листопаді на 5:00» — це дата, а не час."""

    if _YEAR_RE.search(low) or _DOTTED_NUM_RE.search(low):

        return True

    return bool(_MONTH_HINT_RE.search(low) and re.search(r"\d", low))





# ============================================================

#  СПОТВОРЕНІ СЛОВА ДОБИ

#  Whisper часом пише «в обід» як «в біт», «сьогодні» як «согодні».

#  Точні підміни діють усюди, дуже схожі — лише поруч із прийменником

#  («на рахунок» не має перетворитися на «на ранок»).

# ============================================================



_ASR_TIME_FIXES = {

    "біт": "обід", "бід": "обід", "піт": "обід", "бит": "обід",

    "абед": "обід", "абід": "обід",

    "вчора": "ввечора", "вчера": "ввечора", "вичера": "ввечора",

    "півночі": "опівночі", "півноч": "опівночі",

    "согодні": "сьогодні", "сьогодні": "сьогодні",

    "часло": "число", "числи": "число",

}



_ASR_DAY_WORDS = (

    "опівдні", "опівночі", "вранці", "зранку", "ранок", "вдень", "днем",

    "обід", "ввечері", "ввечером", "вечером", "ввечора", "ввечер", "вечір",

    "вночі", "ніч",

)



_ASR_FIX_RE = re.compile(

    r"(?<!\w)(?:%s)(?!\w)"

    % "|".join(sorted(_ASR_TIME_FIXES, key=len, reverse=True)), re.I)



# прийменник + слово: «в біт», «о вчора»

_ASR_AFTER_PREP_RE = re.compile(

    r"(?<!\w)(о|в|у|на|к|від)[\s]+([^\W\d_]{3,10})(?!\w)", re.I)





def fix_asr_time_words(text):

    """Полагодити слова доби, які голос розпізнав неправильно."""

    text = _ASR_FIX_RE.sub(

        lambda m: _ASR_TIME_FIXES[m.group(0).lower()], _normalize_apostrophes(text))



    def repl(m):

        prep, word = m.group(1), m.group(2)

        low = word.lower()

        if low in _ASR_DAY_WORDS:

            return m.group(0)

        near = difflib.get_close_matches(low, _ASR_DAY_WORDS, n=1, cutoff=0.9)

        return f"{prep} {near[0]}" if near else m.group(0)



    return _ASR_AFTER_PREP_RE.sub(repl, text)





def _normalize_apostrophes(text):

    """Єдиний апостроф, щоб «п'ять» з будь-якого розпізнавання збігалося."""

    for ch in _APOSTROPHES[1:]:

        text = text.replace(ch, _APOSTROPHES[0])

    return text





def spoken_to_digits(text):

    """«сімнадцять-вісімнадцять» -> «17:18», «через п'ять хвилин» -> «через 5 хвилин»."""

    if not text:

        return ""

    text = _normalize_apostrophes(text)



    def repl(m):

        word = m.group(0).lower()

        val = _NUM_WORDS.get(word)

        if val is None and word.endswith(("ій", "ий")):

            # відмінкова форма: «о сімнадцятій» -> 17

            val = _ORDINAL_STEMS.get(word[:-2])

        return m.group(0) if val is None else str(val)



    out = _NUM_TOKEN_RE.sub(repl, text)



    # «двадцять три» -> «23»

    out = re.sub(r"\b([2-9]\d)[\s,]+([1-9])\b",

                 lambda m: str(int(m.group(1)) + int(m.group(2))), out)



    # «17-18» або «17 18» -> «17:18» (година 0..23, хвилина 0..59)

    out = re.sub(r"(?<![\d:])([01]?\d|2[0-3])[\s]*[-–—][\s]*([0-5]\d)(?!\d)",

                 r"\1:\2", out)

    out = re.sub(r"(?<![\d:\-])([01]?\d|2[0-3])[ \t]+([0-5]\d)(?!\d)",

                 r"\1:\2", out)

    return out





def _bare_hour(low):

    """Година без хвилин: «о 9 годині».



    Без суфікса беремо лише правдоподібні години (5..23), щоб

    «у 2 дня» не перетворилося на 2:00.

    """

    m = _HOUR_ONLY_RE.search(low)

    if not m:

        return None

    tail = low[m.end(1):]

    hour = int(m.group(1))

    # «на 18 число» — це 18-е число МІСЯЦЯ, а не 18:00

    if _MONTH_DAY_SUFFIX_RE.match(tail):

        return None

    # «о 9 годині» — це час доби, а не тривалість

    if _HOUR_SUFFIX_RE.match(tail):

        return hour

    if _HOUR_UNIT_RE.match(tail):

        return None          # «о 5 хвилин» -> не година

    return hour if hour >= 5 else None   # без суфікса: «о 18»





def _month_day_target(now, day, hour, minute):

    """Найближча дата з вказаним числом місяця.



    «на 18 число» — це 18-е число, а не 18:00 сьогодні. Якщо 18-е вже

    минуло (разом із часом), беремо наступний місяць, у якому таке

    число є (у лютому 29-го немає).

    """

    year, month = now.year, now.month

    for _ in range(14):          # більше року не знадобиться

        if day <= calendar.monthrange(year, month)[1]:

            target = datetime(year, month, day, hour, minute)

            if target > now:

                return target

        month += 1

        if month > 12:

            month, year = 1, year + 1

    return None





_EVENING_RE = re.compile(r"(веч|ніч|ноч)", re.I)





def _apply_day_part(hour, part):

    """Частина доби уточнює половину дня: «о 9 вечора» -> 21.



    Раніше тут бралась година з DAY_PARTS, і «о 9 ранку» виходило 8:00 —

    явна година, яку користувач назвав, просто ігнорувалася.

    """

    if _EVENING_RE.search(part or ""):

        return (hour + 12) % 24      # 9 вечора -> 21, 12 ночі -> 0

    return hour





def _time_of_day(low):

    """Час доби з тексту як (година, хвилина) або None.



    Ті самі правила, що й для «о 18:30» без дати: точний час, потім

    «о 9 вечора», потім «о 18», потім «в обід».

    """

    clock = _CLOCK_PARSE_RE.search(low)

    if clock:

        return int(clock.group(1)), int(clock.group(2))

    vague = _VAGUE_HOUR_RE.search(low)

    if vague:

        # «о 9 вечора» -> 21:00, «о 7 ранку» -> 07:00

        return _apply_day_part(int(vague.group(1)) % 12, vague.group(2)), 0

    hour_only = _bare_hour(low)

    if hour_only is not None:

        return hour_only, 0

    part = _TIME_PART_RE.search(low)

    if part:

        for word, value in DAY_PARTS:

            if part.group(1).startswith(word):

                return value, 0

    return None





def _explicit_date(low, now, hour_min=None):

    """Явна дата з тексту -> (datetime, зсув_у_секундах) або (None, None).



    «20 листопада», «14 жовтня», «5 травня 2027», «20.11.2026», «листопада 20».



    Без року береться найближча така дата в майбутньому: «5 травня» у

    жовтні — це наступного року, а не торішнього. Час доби береться з

    того ж речення («20 листопада о 14:30»), інакше — 9:00.

    """

    day = month = year = None

    match = _DAY_MONTH_RE.search(low) or _MONTH_DAY_RE.search(low)

    if match is not None:

        if match.re is _DAY_MONTH_RE:

            day = int(match.group(1))

            month = _month_num(match.group(2))

        else:

            month = _month_num(match.group(1))

            day = int(match.group(2))

        if match.group(3):

            year = int(match.group(3))

    else:

        dotted = _DOTTED_DATE_RE.search(low)

        if dotted is not None:

            day, month = int(dotted.group(1)), int(dotted.group(2))

            if dotted.group(3):

                year = int(dotted.group(3))

                if year < 100:                 # «20.11.26»

                    year += 2000



    if day is None or not month or not 1 <= month <= 12:

        return None, None



    hour, minute = hour_min or (_DEFAULT_DAY_HOUR, 0)

    explicit_year = year is not None



    # Рік не вказано — перебираємо найближчі такі дати, поки не знайдемо

    # майбутню. Якщо вказано, вважаємо, що людина мала на увазі саме його.

    years = [year] if explicit_year else \
        [now.year, now.year + 1, now.year + 2, now.year + 3]

    for candidate_year in years:

        if day > calendar.monthrange(candidate_year, month)[1]:

            continue                        # 31 лютого не існує

        try:

            target = datetime(candidate_year, month, day, hour, minute)

        except ValueError:

            continue

        if target > now or explicit_year:

            return target, _wall_seconds(target)

    return None, None





def _month_num(word):

    """«листопада» -> 11 за збігом основи."""

    low = (word or "").lower()

    for prefix, num in _MONTH_NUMBERS.items():

        if low.startswith(prefix):

            return num

    return None





def _wall_seconds(target):

    """Скільки секунд від «зараз» до настінного часу `target`.



    Звичайний `target - now` дає різницю настінних годин. Але `time.time()`

    рахує абсолютні секунди, і зміна зони в розрахунок не потрапляє:

    нагадування на 20 листопада (UTC+2) просило б на годину раніше, бо

    сьогодні 17 жовтня (UTC+3). `mktime` перераховує зону для потрібної

    дати — саме це нам і треба.

    """

    try:

        return time.mktime(target.timetuple()) - time.time()

    except (OverflowError, ValueError):

        return (target - datetime.now()).total_seconds()





def parse_reminder_text(text):

    """Розбір нагадування без ШІ.



    Рахує час точно (без залежності від ШІ), повертає

    (секунди, текст_нагадування) або (None, None).

    """

    text = fix_asr_time_words(text or "")

    text = spoken_to_digits(text)

    # Голосове розпізнавання додає шум на початку фрази й перед часом:
    # «Нодай нагадування. У на 12.20…» має стати «Дай нагадування. на 12.20…».
    text = re.sub(r"^\s*(?:но)?н?дай\b", "Дай", text, flags=re.I)
    text = re.sub(r"\b(?:у|в)\s+(?=(?:на|о|к)\s+\d{1,2}[:.]\d{2}\b)",
                  "", text, flags=re.I)
    # «у 1147» — те саме, що «у 11:47»
    text = re.sub(r"\b(о|в|у|на|к)\s+([01]?\d|2[0-3])([0-5]\d)\b",
                  r"\1 \2:\3", text, flags=re.I)

    low = text.lower().replace("ґ", "г")   # «ґодину» -> «годину»

    now = datetime.now()

    seconds = None



    # 0) явна дата («20 листопада», «14.10.2026»). Раніше такі фрази

    # віддавалися ШІ — і вона плуталася в місяцях. Розбираємо тут.

    if _looks_like_date(low):

        _, explicit_seconds = _explicit_date(low, now, _time_of_day(low))

        if explicit_seconds is not None:

            seconds = explicit_seconds



    # 1) "через N хвилин / годин / днів"

    m = re.search(r"через\s+(\d+(?:[.,]\d+)?)\s*([а-яёіїєґ]+)", low)

    if m:

        unit = m.group(2)

        for key in sorted(TIME_UNITS, key=len, reverse=True):

            if unit.startswith(key):

                seconds = float(m.group(1).replace(",", ".")) * TIME_UNITS[key]

                break



    # 1б) "через тиждень / годину" — без числа

    if seconds is None:

        bare = re.search(r"через\s+([а-яёіїєґ]+)", low)

        if bare:

            for key, mult in _BARE_UNITS:

                if bare.group(1).startswith(key):

                    seconds = float(mult)

                    break



    # 2) конкретна дата/час доби

    if seconds is None:

        day_offset = 0

        for word, off in DAY_OFFSETS:

            if word in low:

                day_offset = off

                break



        target_hour = None

        target_min = None

        clock = _CLOCK_PARSE_RE.search(low)

        vague = None if clock else _VAGUE_HOUR_RE.search(low)

        hour_only = None if (clock or vague) else _bare_hour(low)

        if clock:

            target_hour = int(clock.group(1))

            target_min = int(clock.group(2))

        elif vague:

            # «о 9 вечора» -> 21:00, «о 7 ранку» -> 07:00

            target_hour = _apply_day_part(int(vague.group(1)) % 12,

                                          vague.group(2))

            target_min = 0

        elif hour_only is not None:

            # «о 18» -> 18:00

            target_hour = hour_only

            target_min = 0

        else:

            part = _TIME_PART_RE.search(low)

            if part:

                target_hour = 0

                for word, hour in DAY_PARTS:

                    if part.group(1).startswith(word):

                        target_hour = hour

                        break

                target_min = 0



        # «на 18 число» — це 18-е число МІСЯЦЯ. Час доби беремо з того ж

        # речення («на 18 число в обід» -> 18 числа, 12:00), а якщо

        # години там немає — беремо стандартну.

        month_day = _MONTH_DAY_RE.search(low)

        if month_day is not None:

            target_hour = _DEFAULT_DAY_HOUR if target_hour is None else target_hour

            target_min = target_min or 0

            target = _month_day_target(now, int(month_day.group(1)),

                                       target_hour, target_min)

            seconds = _wall_seconds(target) if target else None

        elif target_hour is not None:

            target = (now + timedelta(days=day_offset)).replace(

                hour=target_hour, minute=target_min or 0,

                second=0, microsecond=0)

            if target <= now:

                target += timedelta(days=1)

            seconds = _wall_seconds(target)



    if seconds is None:

        return None, None



    # Текст нагадування — прибираємо часову частину

    msg = _THROUGH_RE.sub(" ", text)

    msg = _THROUGH_BARE_RE.sub(" ", msg)

    msg = _DAYWORD_RE.sub(" ", msg)

    msg = _CLOCK_RE.sub(" ", msg)

    msg = _VAGUE_TIME_RE.sub(" ", msg)

    # дату місяця прибираємо перед годинами — інакше «на 31 число» лишиться

    msg = _MONTH_DAY_CLEAN_RE.sub(" ", msg)

    # явну дату («20 листопада», «20.11.2026») теж — інакше у тексті

    # нагадування залишиться «20 листопада подзвонити мамі»

    msg = _DATE_CLEAN_RE.sub(" ", msg)

    msg = _HOUR_ONLY_CLEAN_RE.sub(" ", msg)

    msg = _TIME_PART_CLEAN_RE.sub(" ", msg)

    # прибираємо службові слова з початку (можуть стояти підряд)

    for _ in range(3):

        cleaned = _LEAD_RE.sub("", msg).strip(" ,.:;-—")

        if cleaned == msg:

            break

        msg = cleaned

    msg = re.sub(r"\s+", " ", msg).strip(" ,.:;-—")

    # хвостові службові слова, що лишились від часу («… хліб до»)

    msg = re.sub(r"(?<!\w)(?:до|на|о|в|у|від|к|через|близько)\s*$", "", msg,

                 flags=re.I).strip(" ,.:;-—")

    if not msg:

        # часову частину вирізали, а тексту не лишилось («о 20:30»)

        msg = "Нагадування"

    return seconds, msg





# Опис доступних блоків (вузли діаграми)

STEP_TYPES = {

    "start": {

        "label": "▶ ПОЧАТОК",

        "color": "#00b33c",

        "fields": [],

        "desc": "Точка входу команди",

    },

    "open_url": {

        "label": "🌐 Відкрити сайт",

        "color": "#2979ff",

        "fields": [

            ("url", "URL", "https://google.com", "text"),

            ("browser", "Браузер (необов'язково)", "", "text"),

        ],

        "desc": "Відкрити веб-сайт у браузері",

    },

    "open_program": {

        "label": "🚀 Відкрити програму",

        "color": "#e91e63",

        "fields": [

            ("program", "Програма або шлях", "firefox", "text"),

            ("args", "Аргументи", "", "text"),

        ],

        "desc": "Запустити програму",

    },

    "hotkey": {

        "label": "⌨ Комбінація клавіш",

        "color": "#ff9100",

        "fields": [

            ("keys", "Клавіші (xdotool)", "ctrl+alt+t", "text"),

        ],

        "desc": "Натиснути гарячі клавіші (потрібен xdotool)",

    },

    "type_text": {

        "label": "📝 Ввести текст",

        "color": "#00bfa5",

        "fields": [

            ("text", "Текст", "", "text"),

        ],

        "desc": "Надрукувати текст у активному вікні (потрібен xdotool)",

    },

    "shell": {

        "label": "💻 Shell-команда",

        "color": "#8e8e8e",

        "fields": [

            ("command", "Команда", "echo Привіт", "text"),

        ],

        "desc": "Виконати команду в оболонці",

    },

    "wait": {

        "label": "⏱ Пауза",

        "color": "#c9a227",

        "fields": [

            ("seconds", "Секунди", "1", "text"),

        ],

        "desc": "Зачекати вказану кількість секунд",

    },

    "http": {

        "label": "🔗 HTTP запит",

        "color": "#7c4dff",

        "fields": [

            ("method", "Метод", "GET", "combo:GET,POST,PUT,DELETE"),

            ("url", "URL", "https://", "text"),

            ("data", "Тіло запиту", "", "text"),

        ],

        "desc": "Надіслати HTTP-запит",

    },

    "clipboard": {

        "label": "📋 Буфер обміну",

        "color": "#0091ea",

        "fields": [

            ("action", "Дія", "set", "combo:set,copy,paste"),

            ("text", "Текст (для set)", "", "text"),

        ],

        "desc": "Записати/скопіювати/вставити (потрібен xclip)",

    },

    "notify": {

        "label": "🔔 Повідомлення",

        "color": "#00acc1",

        "fields": [

            ("title", "Заголовок", "Алекс", "text"),

            ("text", "Текст", "Готово", "text"),

        ],

        "desc": "Показати системне повідомлення (notify-send)",

    },

    "reminder": {

        "label": "🤖 Нагадати (ШІ)",

        "color": "#d81b60",

        "fields": [

            ("text", "Запит природною мовою", "через 5 хвилин випити води", "text"),

        ],

        "desc": "Чистий час розбирається сам, решта — ШІ",

    },

    "sys_downloads": {

        "label": "📥 Активні завантаження",

        "color": "#1565c0",

        "fields": [

            ("folder", "Тека", "", "text"),

            ("patterns", "Розширення", ".part .crdownload .tmp .download .opdownload .filepart .!ut", "text"),

        ],

        "desc": "Незавершені файли завантажень (.part, .crdownload)",

    },

    "sys_path": {

        "label": "📁 Перевірити шлях",

        "color": "#2e7d32",

        "fields": [

            ("path", "Шлях", "~/Документи", "text"),

        ],

        "desc": "Чи існує шлях: тип, розмір, права, вміст",

    },

    "sys_info": {

        "label": "🖥 Стан системи",

        "color": "#37474f",

        "fields": [],

        "desc": "Система, навантаження, пам'ять, диск, час роботи",

    },

    "sys_disk": {

        "label": "💾 Диски",

        "color": "#00695c",

        "fields": [],

        "desc": "Зайняте місце на всіх розділах",

    },

    "sys_processes": {

        "label": "⚙ Процеси",

        "color": "#5e35b1",

        "fields": [

            ("count", "Скільки", "10", "text"),

            ("sort", "Сортувати за", "%mem", "combo:%mem,%cpu,name"),

        ],

        "desc": "Найнавантаженіші процеси",

    },

    "sys_ip": {

        "label": "🌐 Мережа",

        "color": "#0277bd",

        "fields": [],

        "desc": "IP-адреси комп'ютера",

    },

    "sys_search": {

        "label": "🔎 Знайти файл",

        "color": "#ef6c00",

        "fields": [

            ("pattern", "Що шукати", "*.pdf", "text"),

            ("folder", "Де шукати", "~", "text"),

        ],

        "desc": "Пошук файлів за іменем у теці",

    },

    "sys_apps": {

        "label": "📦 Встановлені програми",

        "color": "#455a64",

        "fields": [

            ("limit", "Скільки показати", "60", "text"),

        ],

        "desc": "Перелік встановлених графічних програм і пакетів",

    },

    "sys_read": {

        "label": "📄 Прочитати файл",

        "color": "#6d4c41",

        "fields": [

            ("path", "Шлях до файлу", "~/Завантаження/notes.txt", "text"),

            ("lines", "Скільки рядків", "200", "text"),

        ],

        "desc": "Показати текстовий вміст файлу",

    },

}



# Готові шаблони цілих команд (щоб не збирати щоразу вручну)

COMMAND_TEMPLATES = {

    "🌐 Відкрити сайт": [

        ("open_url", {"url": "https://google.com"}),

    ],

    "🚀 Запустити програму": [

        ("open_program", {"program": "firefox"}),

    ],

    "⌨ Комбінація клавіш": [

        ("hotkey", {"keys": "ctrl+alt+t"}),

    ],

    "📝 Набрати текст": [

        ("type_text", {"text": "Привіт, світ!"}),

    ],

    "💻 Shell-команда": [

        ("shell", {"command": "echo Привіт"}),

    ],

    "🔎 Сайт + пошук": [

        ("open_url", {"url": "https://google.com"}),

        ("wait", {"seconds": "2"}),

        ("type_text", {"text": "PyQt5"}),

        ("hotkey", {"keys": "Return"}),

    ],

    "📋 Копіювати → Вставити": [

        ("clipboard", {"action": "copy"}),

        ("wait", {"seconds": "0.3"}),

        ("clipboard", {"action": "paste"}),

    ],

    "🔔 Нагадування (ШІ)": [

        ("reminder", {"text": "через 5 хвилин випити води"}),

    ],

    "🖥 Стан системи": [

        ("sys_info", {}),

    ],

    "📥 Активні завантаження": [

        ("sys_downloads", {}),

    ],

    "📁 Перевірити шлях": [

        ("sys_path", {"path": "~/Документи"}),

    ],

    "⚙ Топ процесів": [

        ("sys_processes", {"count": "10", "sort": "%mem"}),

    ],

    "💾 Диски та 🌐 мережа": [

        ("sys_disk", {}),

        ("sys_ip", {}),

    ],

    "🔎 Знайти файл": [

        ("sys_search", {"pattern": "*.pdf", "folder": "~"}),

    ],

    "📦 Встановлені програми": [

        ("sys_apps", {"limit": "60"}),

    ],

    "📄 Прочитати файл": [

        ("sys_read", {"path": "~/Завантаження/notes.txt", "lines": "200"}),

    ],

}





class BlockItem(QGraphicsObject):

    """Блок команди на полотні (як фігура в draw.io)"""

    W = 210

    H = 74



    def __init__(self, step_type):

        super().__init__()

        self.step_type = step_type

        self.node_id = uuid.uuid4().hex

        spec = STEP_TYPES[step_type]

        self.params = {f[0]: f[2] for f in spec["fields"]}

        self.color = QColor(spec["color"])

        self.conn_out = []

        self.conn_in = []

        self.run_status = ""

        self.tab = None      # вкладка команд (для автозбереження)

        self.setFlags(

            QGraphicsItem.ItemIsMovable

            | QGraphicsItem.ItemIsSelectable

            | QGraphicsItem.ItemSendsGeometryChanges

        )



    # --- геометрія ---

    def boundingRect(self):

        return QRectF(-self.W / 2 - 10, -self.H / 2 - 10,

                      self.W + 20, self.H + 20)



    def output_pos(self):

        return self.mapToScene(QPointF(0, self.H / 2))



    def input_pos(self):

        return self.mapToScene(QPointF(0, -self.H / 2))



    def itemChange(self, change, value):

        if change in (QGraphicsItem.ItemPositionHasChanged,

                      QGraphicsItem.ItemPositionChange):

            for c in self.conn_out + self.conn_in:

                c.update_path()

            # перетягнули блок — збережимо положення (автозбереження)

            if change == QGraphicsItem.ItemPositionHasChanged and self.tab:

                self.tab.schedule_autosave()

        return super().itemChange(change, value)



    # --- малювання ---

    def paint(self, painter, option, widget=None):

        painter.setRenderHint(QPainter.Antialiasing, True)

        w, h = self.W, self.H

        body = QRectF(-w / 2, -h / 2, w, h)



        # рамка

        if self.run_status == "run":

            border = QColor("#ffff00")

        elif self.run_status == "ok":

            border = QColor("#00ff66")

        elif self.run_status == "err":

            border = QColor("#ff2222")

        else:

            border = self.color



        path = QPainterPath()

        path.addRoundedRect(body, 10, 10)

        painter.setBrush(QBrush(QColor("#140000")))

        painter.setPen(QPen(border, 3 if self.isSelected() or self.run_status else 2))

        painter.drawPath(path)



        # кольорова шапка

        head_h = 24

        head = QRectF(-w / 2, -h / 2, w, head_h)

        hp = QPainterPath()

        hp.addRoundedRect(head, 10, 10)

        sq = QPainterPath()

        sq.addRect(QRectF(-w / 2, -h / 2 + head_h - 10, w, 10))

        painter.setBrush(QBrush(self.color))

        painter.setPen(Qt.NoPen)

        painter.drawPath(hp.united(sq))



        # заголовок

        painter.setPen(QPen(QColor("#000000")))

        painter.setFont(QFont("Courier New", 8, QFont.Bold))

        painter.drawText(

            QRectF(-w / 2 + 8, -h / 2, w - 16, head_h),

            Qt.AlignVCenter | Qt.AlignLeft,

            STEP_TYPES[self.step_type]["label"],

        )



        # параметри

        painter.setPen(QPen(QColor("#ff8080")))

        painter.setFont(QFont("Courier New", 7))

        lines = [f"{k}: {v}" for k, v in self.params.items() if v]

        text = "\n".join(lines[:2]) if lines else STEP_TYPES[self.step_type]["desc"]

        painter.drawText(

            QRectF(-w / 2 + 8, -h / 2 + head_h + 4, w - 16, h - head_h - 8),

            Qt.AlignTop | Qt.AlignLeft | Qt.TextWordWrap,

            text,

        )



        # порти (вхід зверху, вихід знизу)

        painter.setBrush(QBrush(border))

        painter.setPen(QPen(QColor("#000000"), 1))

        if self.step_type != "start":

            painter.drawEllipse(QPointF(0, -h / 2), 5, 5)

        painter.drawEllipse(QPointF(0, h / 2), 5, 5)





class ConnectionItem(QGraphicsPathItem):

    """Стрілка між блоками"""

    def __init__(self, src, dst):

        super().__init__()

        self.src = src

        self.dst = dst

        self.setZValue(-1)

        self.setFlag(QGraphicsItem.ItemIsSelectable, True)

        self.setPen(QPen(QColor("#ff0000"), 2))

        src.conn_out.append(self)

        dst.conn_in.append(self)

        self.update_path()



    def update_path(self):

        p1 = self.src.output_pos()

        p2 = self.dst.input_pos()

        dy = max(30.0, abs(p2.y() - p1.y()) / 2.0)

        path = QPainterPath(p1)

        path.cubicTo(QPointF(p1.x(), p1.y() + dy),

                     QPointF(p2.x(), p2.y() - dy),

                     p2)

        self.setPath(path)



    def boundingRect(self):

        return super().boundingRect().adjusted(-8, -8, 8, 8)



    def paint(self, painter, option, widget=None):

        painter.setRenderHint(QPainter.Antialiasing, True)

        col = QColor("#ff5555") if self.isSelected() else QColor("#ff0000")

        painter.setPen(QPen(col, 3 if self.isSelected() else 2))

        painter.setBrush(Qt.NoBrush)

        painter.drawPath(self.path())



        # наконечник стрілки

        p2 = self.dst.input_pos()

        ang = self.path().angleAtPercent(1.0)

        rad = math.radians(ang)

        dx, dy = math.cos(rad), -math.sin(rad)

        size, wdt = 11.0, 5.0

        bx, by = p2.x() - dx * size, p2.y() - dy * size

        px, py = -dy, dx

        tri = QPolygonF([

            p2,

            QPointF(bx + px * wdt, by + py * wdt),

            QPointF(bx - px * wdt, by - py * wdt),

        ])

        painter.setBrush(QBrush(col))

        painter.setPen(Qt.NoPen)

        painter.drawPolygon(tri)





class PaletteListWidget(QListWidget):

    """Список блоків, які можна перетягувати на полотно"""

    def startDrag(self, actions):

        item = self.currentItem()

        if not item:

            return

        step_type = item.data(Qt.UserRole)

        mime = QMimeData()

        mime.setData("application/x-step-type", step_type.encode("utf-8"))

        drag = QDrag(self)

        drag.setMimeData(mime)

        drag.exec_(Qt.CopyAction)





class CanvasView(QGraphicsView):

    """Полотно діаграми (перетягування, з'єднання, масштаб)"""

    def __init__(self, scene, tab):

        super().__init__(scene)

        self.tab = tab

        self.setAcceptDrops(True)

        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        self.setDragMode(QGraphicsView.RubberBandDrag)

        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

        self.setBackgroundBrush(QBrush(QColor("#050000")))

        self.setStyleSheet("border: 2px solid #ff0000; border-radius: 8px;")

        self.setMinimumSize(360, 300)

        self._temp_line = None

        self._src_block = None

        self._panning = False

        self._pan_start = None



    # --- перетягування блоків з панелі ---

    def dragEnterEvent(self, e):

        if e.mimeData().hasFormat("application/x-step-type"):

            e.acceptProposedAction()

        else:

            super().dragEnterEvent(e)



    def dragMoveEvent(self, e):

        if e.mimeData().hasFormat("application/x-step-type"):

            e.acceptProposedAction()

        else:

            super().dragMoveEvent(e)



    def dropEvent(self, e):

        if e.mimeData().hasFormat("application/x-step-type"):

            step_type = bytes(e.mimeData().data("application/x-step-type")).decode("utf-8")

            self.tab.add_block(step_type, self.mapToScene(e.pos()))

            e.acceptProposedAction()

            self.tab.status_label.setText(f"Додано блок: {STEP_TYPES[step_type]['label']}")

        else:

            super().dropEvent(e)



    # --- зум ---

    def wheelEvent(self, e):

        if e.modifiers() & Qt.ControlModifier:

            factor = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15

            self.scale(factor, factor)

            e.accept()

        else:

            super().wheelEvent(e)



    # --- порти ---

    def _port_at(self, pos):

        sp = self.mapToScene(pos)

        for item in self.scene().items():

            if isinstance(item, BlockItem):

                if QLineF(item.output_pos(), sp).length() <= 14:

                    return item, "out"

                if item.step_type != "start" and \
                        QLineF(item.input_pos(), sp).length() <= 14:

                    return item, "in"

        return None, None



    # --- миша ---

    def mousePressEvent(self, e):

        if e.button() == Qt.MiddleButton:

            self._panning = True

            self._pan_start = e.pos()

            self.setCursor(Qt.ClosedHandCursor)

            e.accept()

            return

        if e.button() == Qt.LeftButton:

            block, port = self._port_at(e.pos())

            if block is not None and port == "out":

                self._src_block = block

                p = block.output_pos()

                self._temp_line = QGraphicsLineItem(QLineF(p, p))

                self._temp_line.setPen(QPen(QColor("#ff0000"), 2, Qt.DashLine))

                self.scene().addItem(self._temp_line)

                e.accept()

                return

        super().mousePressEvent(e)



    def mouseMoveEvent(self, e):

        if self._panning:

            delta = e.pos() - self._pan_start

            self._pan_start = e.pos()

            self.horizontalScrollBar().setValue(

                self.horizontalScrollBar().value() - delta.x())

            self.verticalScrollBar().setValue(

                self.verticalScrollBar().value() - delta.y())

            e.accept()

            return

        if self._temp_line is not None:

            p = self._src_block.output_pos()

            self._temp_line.setLine(QLineF(p, self.mapToScene(e.pos())))

            e.accept()

            return

        super().mouseMoveEvent(e)



    def mouseReleaseEvent(self, e):

        if self._panning:

            self._panning = False

            self.setCursor(Qt.ArrowCursor)

            e.accept()

            return

        if self._temp_line is not None:

            target, _ = self._port_at(e.pos())

            if target is None:

                it = self.itemAt(e.pos())

                if isinstance(it, BlockItem):

                    target = it

            if (target is not None and target is not self._src_block

                    and target.step_type != "start"):

                con = ConnectionItem(self._src_block, target)

                self.scene().addItem(con)

                self.tab.status_label.setText("З'єднано блоки")

            self.scene().removeItem(self._temp_line)

            self._temp_line = None

            self._src_block = None

            e.accept()

            return

        super().mouseReleaseEvent(e)



    def mouseDoubleClickEvent(self, e):

        item = self.itemAt(e.pos())

        if isinstance(item, BlockItem):

            self.tab.edit_block(item)

            return

        super().mouseDoubleClickEvent(e)



    def keyPressEvent(self, e):

        if e.key() == Qt.Key_Delete:

            self.tab.delete_selected()

            e.accept()

            return

        super().keyPressEvent(e)





class BlockEditDialog(QDialog):

    """Діалог редагування параметрів блоку"""

    def __init__(self, step_type, params, parent=None):

        super().__init__(parent)

        self.step_type = step_type

        self.widgets = {}

        self.setWindowTitle(STEP_TYPES[step_type]["label"])

        self.setMinimumWidth(420)

        self.setStyleSheet(POPUP_STYLE)



        form = QFormLayout(self)

        fields = STEP_TYPES[step_type]["fields"]

        if not fields:

            lbl = QLabel(STEP_TYPES[step_type]["desc"])

            lbl.setWordWrap(True)

            form.addRow(lbl)

        for key, label, default, kind in fields:

            if kind.startswith("combo:"):

                wdg = QComboBox()

                wdg.addItems(kind.split(":", 1)[1].split(","))

                wdg.setCurrentText(params.get(key, default))

            else:

                wdg = QLineEdit()

                wdg.setText(params.get(key, default))

                wdg.setPlaceholderText(default)

            self.widgets[key] = wdg

            form.addRow(label + ":", wdg)



        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)

        bb.accepted.connect(self.accept)

        bb.rejected.connect(self.reject)

        form.addRow(bb)



    def get_params(self):

        out = {}

        for k, wdg in self.widgets.items():

            if isinstance(wdg, QComboBox):

                out[k] = wdg.currentText()

            else:

                out[k] = wdg.text().strip()

        return out





class CommandRunner(QThread):

    """Виконує команду, рухаючись по стрілках діаграми"""

    log = pyqtSignal(str)

    step_status = pyqtSignal(str, str)   # node_id, статус

    done = pyqtSignal(bool, str)

    reminder_request = pyqtSignal(str)   # запит на створення нагадування через ШІ



    def __init__(self, nodes, edges):

        super().__init__()

        self.nodes = {n["id"]: n for n in nodes}

        self.edges = edges

        self._stop = False



    def stop(self):

        self._stop = True



    def run(self):

        adj = {}

        for e in self.edges:

            if e.get("src") and e.get("dst"):

                adj.setdefault(e["src"], []).append(e["dst"])



        # Команда може бути збережена без стрілок (зі старих версій або

        # якщо її створювали голосом) — тоді ланцюжка немає і виконувався

        # лише блок «ПОЧАТОК». У такому разі йдемо по блоках у тому ж

        # порядку, в якому вони лежать у списку.

        order = list(self.nodes)

        done = set()



        start = None

        for n in self.nodes.values():

            if n["type"] == "start":

                start = n["id"]

                break

        if start is None and self.nodes:

            start = next(iter(self.nodes))



        current = start

        steps = 0

        while current and not self._stop:

            node = self.nodes.get(current)

            if not node:

                break

            done.add(current)

            label = STEP_TYPES.get(node["type"], {}).get("label", node["type"])

            self.log.emit(f"▸ {label}")

            self.step_status.emit(current, "run")



            if node["type"] != "start":

                try:

                    self.execute(node)

                    self.step_status.emit(current, "ok")

                except Exception as ex:

                    self.step_status.emit(current, "err")

                    self.log.emit(f"✖ Помилка: {ex}")

                    self.done.emit(False, str(ex))

                    return



            if self.edges:

                nxt = adj.get(current)

                current = nxt[0] if nxt else None

            else:

                current = next((nid for nid in order if nid not in done), None)

            steps += 1

            if steps > 1000:

                self.log.emit("⚠ Забагато кроків — зупинено")

                break



        self.done.emit(True, "Команду виконано")



    # --- виконання окремих блоків ---

    def execute(self, node):

        t = node["type"]

        p = node.get("params", {})



        if t == "open_url":

            url = (p.get("url") or "").strip() or "https://"

            br = (p.get("browser") or "").strip()

            if br:

                subprocess.Popen([br, url])

            else:

                webbrowser.open(url)

            self.log.emit(f"   🌐 {url}")



        elif t == "open_program":

            prog = (p.get("program") or "").strip()

            if not prog:

                raise RuntimeError("не вказано програму")

            args = shlex.split(p.get("args") or "")

            # Програма вже працює, але схована в трей (Discord, Steam,

            # Telegram): нового вікна не буде. Спершу піднімаємо наявне

            # вікно, потім натискаємо іконку в треї, а вже потім

            # перезапускаємо — останнє лише як крайній випадок.

            if _find_running([prog]):

                if _raise_window([prog]):

                    self.log.emit(f"   🔄 {prog} — підняв вікно на екран")

                    return

                if _activate_tray_icon([prog]):

                    self.log.emit(f"   🔄 {prog} — натиснув іконку в треї")

                    return

            subprocess.Popen([prog] + args)

            self.log.emit(f"   🚀 {prog}")



        elif t == "shell":

            cmd = (p.get("command") or "").strip()

            if not cmd:

                raise RuntimeError("порожня команда")

            subprocess.run(cmd, shell=True, check=False)

            self.log.emit(f"   💻 {cmd}")



        elif t == "hotkey":

            self._xdotool(["key", (p.get("keys") or "").strip()])



        elif t == "type_text":

            time.sleep(0.25)

            self._xdotool(["type", "--", p.get("text") or ""])



        elif t == "wait":

            try:

                sec = float(p.get("seconds") or 1)

            except ValueError:

                sec = 1.0

            self.log.emit(f"   ⏱ {sec} с")

            time.sleep(max(0.0, sec))



        elif t == "http":

            method = (p.get("method") or "GET").upper()

            url = (p.get("url") or "").strip()

            if not url:

                raise RuntimeError("не вказано URL")

            body = (p.get("data") or "").encode("utf-8") or None

            req = urllib.request.Request(url, data=body, method=method)

            with urllib.request.urlopen(req, timeout=30) as r:

                code = r.status

            self.log.emit(f"   🔗 {method} {url} → {code}")



        elif t == "clipboard":

            self._clipboard(p)



        elif t == "notify":

            subprocess.Popen(["notify-send",

                              p.get("title") or "Алекс",

                              p.get("text") or ""])

            self.log.emit(f"   🔔 {p.get('text') or ''}")



        elif t == "reminder":

            text = (p.get("text") or "").strip()

            if not text:

                raise RuntimeError("порожній запит нагадування")

            self.reminder_request.emit(text)

            self.log.emit(f"   🤖 нагадування → ШІ: {text}")



        # --- взаємодія з ПК ---

        elif t == "sys_downloads":

            report = sys_downloads(p.get("folder", ""), p.get("patterns", ""))

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_path":

            report = sys_path_info(p.get("path", ""))

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_info":

            report = sys_info()

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_disk":

            report = sys_disk()

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_processes":

            report = sys_processes(p.get("count", "10"), p.get("sort", "%mem"))

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_ip":

            report = sys_ip()

            self.log.emit("   " + report)



        elif t == "sys_search":

            report = sys_search(p.get("pattern", ""), p.get("folder", "~"))

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_apps":

            report = sys_apps(p.get("limit", "60"))

            self.log.emit("\n   " + report.replace("\n", "\n   "))



        elif t == "sys_read":

            report = sys_read_file(p.get("path", ""), p.get("lines", "200"))

            self.log.emit("\n   " + report.replace("\n", "\n   "))



    def _xdotool(self, args):

        if shutil.which("xdotool") is None:

            raise RuntimeError("xdotool не встановлено — sudo apt install xdotool")

        subprocess.run(["xdotool"] + args, check=False)



    def _clipboard(self, p):

        action = p.get("action") or "set"

        if action == "set":

            if shutil.which("xclip") is None:

                raise RuntimeError("xclip не встановлено — sudo apt install xclip")

            proc = subprocess.Popen(["xclip", "-selection", "clipboard"],

                                    stdin=subprocess.PIPE)

            proc.communicate((p.get("text") or "").encode("utf-8"))

            self.log.emit("   📋 записано в буфер")

        else:

            if shutil.which("xdotool") is None:

                raise RuntimeError("xdotool не встановлено — sudo apt install xdotool")

            subprocess.run(["xdotool", "key",

                            "ctrl+c" if action == "copy" else "ctrl+v"])

            self.log.emit(f"   📋 {action}")





class CommandsTab(QWidget):

    """Вкладка команд: панель блоків + полотно + збережені команди"""

    def __init__(self, main_window=None):

        super().__init__()

        self.main_window = main_window

        self.commands = []

        self.current_index = -1

        self.runner = None

        self.setStyleSheet("""

            QWidget { background: #0a0000; }

            QLabel { color: #ff0000; font-family: 'Courier New'; }

            QPushButton {

                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8b0000, stop:1 #ff0000);

                color: black; border: none; border-radius: 6px; padding: 6px 14px; font-weight: bold;

            }

            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #aa0000, stop:1 #ff0000); }

            QPushButton:disabled { background: #330000; color: #771111; }

            QLineEdit { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; padding: 6px; }

            QListWidget { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; }

            QListWidget::item { padding: 5px; border-bottom: 1px solid #330000; }

            QListWidget::item:selected { background: #ff0000; color: #000; }

            QComboBox { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; padding: 5px; }

            QComboBox QAbstractItemView { background: #1a0505; color: #ff0000;

                selection-background-color: #ff0000; selection-color: #000; }

            QPlainTextEdit { background: #050000; color: #ff0000; border: 2px solid #8b0000; border-radius: 6px; }

        """)



        root = QVBoxLayout(self)

        root.setContentsMargins(8, 8, 8, 8)

        root.setSpacing(6)



        # --- верхня панель ---

        bar = QHBoxLayout()

        self.name_edit = QLineEdit()

        self.name_edit.setPlaceholderText("Назва команди...")

        bar.addWidget(self.name_edit, stretch=1)



        self.template_combo = QComboBox()

        self.template_combo.addItem("📐 Шаблон...")

        for name in COMMAND_TEMPLATES.keys():

            self.template_combo.addItem(name)

        self.template_combo.currentTextChanged.connect(self.on_template_changed)

        bar.addWidget(self.template_combo)



        self.new_btn = QPushButton("🆕 Нова")

        self.new_btn.clicked.connect(self.new_command)

        bar.addWidget(self.new_btn)



        self.save_btn = QPushButton("💾 Зберегти")

        self.save_btn.setToolTip(

            "Створити нову команду або зберегти під цією назвою.\n"

            "Зміни вже збереженої команди зберігаються самі.")

        self.save_btn.clicked.connect(self.save_command)

        bar.addWidget(self.save_btn)



        self.run_btn = QPushButton("▶ Запустити")

        self.run_btn.clicked.connect(self.run_command)

        bar.addWidget(self.run_btn)

        root.addLayout(bar)



        # --- основна зона ---

        main = QHBoxLayout()

        main.setSpacing(6)



        left = QVBoxLayout()

        left.setSpacing(4)



        left.addWidget(QLabel("📋 Збережені команди:"))

        self.commands_list = QListWidget()

        self.commands_list.setFixedWidth(220)

        self.commands_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.commands_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.commands_list.itemClicked.connect(self.on_command_clicked)

        left.addWidget(self.commands_list, stretch=1)



        left.addWidget(QLabel("🧩 Блоки (тягни на полотно):"))

        self.palette = PaletteListWidget()

        self.palette.setFixedWidth(220)

        self.palette.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.palette.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.palette.setDragEnabled(True)

        self.palette.setDragDropMode(QAbstractItemView.DragOnly)

        self.palette.setSelectionMode(QAbstractItemView.SingleSelection)

        for key, spec in STEP_TYPES.items():

            it = QListWidgetItem(spec["label"])

            it.setData(Qt.UserRole, key)

            it.setToolTip(spec["desc"])

            self.palette.addItem(it)

        self.palette.itemDoubleClicked.connect(self.on_palette_double)

        left.addWidget(self.palette, stretch=1)



        self.del_btn = QPushButton("🗑 Видалити команду")

        self.del_btn.clicked.connect(self.delete_command)

        left.addWidget(self.del_btn)



        main.addLayout(left)



        # --- полотно ---

        self.scene = QGraphicsScene()

        self.scene.setSceneRect(-3000, -3000, 6000, 6000)

        self.canvas = CanvasView(self.scene, self)

        self.canvas.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.canvas.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        main.addWidget(self.canvas, stretch=1)



        root.addLayout(main, stretch=1)



        # --- лог ---

        self.log_view = QPlainTextEdit()

        self.log_view.setReadOnly(True)

        self.log_view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.log_view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.log_view.setFixedHeight(80)

        root.addWidget(self.log_view)



        self.status_label = QLabel(

            "Готово. Створи нову команду та перетягни блоки на полотно.")

        self.status_label.setStyleSheet("color: #8b0000; font-size: 11px;")

        self.status_label.setWordWrap(True)

        root.addWidget(self.status_label)



        # --- автозбереження ---

        self._autosave_timer = QTimer(self)

        self._autosave_timer.setSingleShot(True)

        self._autosave_timer.setInterval(800)

        self._autosave_timer.timeout.connect(self.autosave_now)

        self._suspend_autosave = 0

        self.last_autosave = ""      # час останнього автозбереження



        # зміни на полотні (додавання/видалення блоків) — автозбереження

        self.name_edit.textChanged.connect(lambda *_: self.schedule_autosave())



        self.load_commands()



    # ---------- робота з полотном ----------

    def add_block(self, step_type, pos):

        if step_type not in STEP_TYPES:

            return None

        block = BlockItem(step_type)

        block.tab = self

        block.setPos(pos)

        self.scene.addItem(block)

        self.schedule_autosave()

        return block



    def edit_block(self, block):

        dlg = BlockEditDialog(block.step_type, block.params, self)

        if dlg.exec_() == QDialog.Accepted:

            block.params.update(dlg.get_params())

            block.update()

            self.schedule_autosave()

            self.status_label.setText("Параметри блоку оновлено")



    def delete_selected(self):

        for item in list(self.scene.selectedItems()):

            if isinstance(item, ConnectionItem):

                self.remove_connection(item)

            elif isinstance(item, BlockItem):

                self.remove_block(item)



    def remove_connection(self, con):

        if con in con.src.conn_out:

            con.src.conn_out.remove(con)

        if con in con.dst.conn_in:

            con.dst.conn_in.remove(con)

        self.scene.removeItem(con)

        self.schedule_autosave()



    def remove_block(self, block):

        for con in list(block.conn_out) + list(block.conn_in):

            self.remove_connection(con)

        self.scene.removeItem(block)

        self.schedule_autosave()



    def clear_canvas(self):

        self.scene.clear()

        self.log_view.clear()



    # ---------- автозбереження ----------

    def suspend_autosave(self):

        """Тимчасово вимкнути автозбереження (відкриття/очищення полотна)."""

        self._suspend_autosave += 1



    def resume_autosave(self):

        if self._suspend_autosave > 0:

            self._suspend_autosave -= 1



    def schedule_autosave(self):

        """Запланувати автозбереження через 0.8 с після останньої зміни."""

        if self._suspend_autosave:

            return

        self._autosave_timer.start()



    def autosave_now(self):

        """Зберегти поточну команду одразу. True — було збережено."""

        self._autosave_timer.stop()

        if self._suspend_autosave:

            return False

        if not (0 <= self.current_index < len(self.commands)):

            # нова/незбережена команда — без «💾 Зберегти» їй не існує

            return False

        data = self.serialize()

        if not data["nodes"]:

            # порожнє полотно не перезаписує вже збережену команду

            return False

        self.commands[self.current_index] = data

        self.persist()

        self.refresh_command_item(self.current_index, data)

        self.last_autosave = time.strftime("%H:%M:%S")

        if not (self.runner is not None and self.runner.isRunning()):

            self.status_label.setText(

                f"💾 Автозбережено ({self.last_autosave}): {data['name']}")

        return True



    def flush_autosave(self):

        """Зберегти негайно перед закриттям програми."""

        if self._autosave_timer.isActive():

            self.autosave_now()



    # ---------- панель блоків ----------

    def on_palette_double(self, item):

        step_type = item.data(Qt.UserRole)

        # ставимо з невеликим зсувом, щоб блоки не накладались

        n = len([i for i in self.scene.items() if isinstance(i, BlockItem)])

        x = (n % 3) * 240 - 240

        y = (n // 3) * 120 - 120

        self.add_block(step_type, QPointF(x, y))



    # ---------- шаблони ----------

    def on_template_changed(self, text):

        if text in COMMAND_TEMPLATES:

            self.load_template(text, reset_combo=True)



    # ---------- створення з чату ----------

    def create_open_program(self, program, args=None, title=None):

        """Створити команду «Відкрити програму» і зберегти її."""

        args = list(args or [])

        name = f"Відкрити {title or program}"



        self.suspend_autosave()

        self.clear_canvas()

        self.current_index = -1

        self.name_edit.setText(name)



        start = self.add_block("start", QPointF(0, -110))

        block = self.add_block("open_program", QPointF(0, 0))

        block.params["program"] = program

        block.params["args"] = " ".join(shlex.quote(a) for a in args)

        block.update()

        self.scene.addItem(ConnectionItem(start, block))

        self.resume_autosave()



        self.save_command()

        self.refresh_commands_list()

        return name



    def load_template(self, name, reset_combo=False):

        steps = COMMAND_TEMPLATES.get(name)

        if not steps:

            return

        self.suspend_autosave()

        self.clear_canvas()

        self.current_index = -1

        self.name_edit.setText(name)

        prev = self.add_block("start", QPointF(0, -160))

        y = -60

        for step_type, params in steps:

            block = self.add_block(step_type, QPointF(0, y))

            if block is None:

                continue

            block.params.update(params)

            con = ConnectionItem(prev, block)

            self.scene.addItem(con)

            prev = block

            y += 120

        self.resume_autosave()

        self.status_label.setText(

            f"Шаблон «{name}» завантажено. Натисни 💾 Зберегти, щоб зберегти як команду.")

        if reset_combo:

            self.template_combo.setCurrentIndex(0)



    # ---------- команди ----------

    def new_command(self):

        self.suspend_autosave()

        self.clear_canvas()

        self.current_index = -1

        self.name_edit.clear()

        self.commands_list.clearSelection()

        self.resume_autosave()

        self.status_label.setText("Нова команда. Перетягни блоки на полотно.")



    def serialize(self):

        blocks = [i for i in self.scene.items() if isinstance(i, BlockItem)]

        nodes = [{

            "id": b.node_id,

            "type": b.step_type,

            "params": b.params,

            "x": b.pos().x(),

            "y": b.pos().y(),

        } for b in blocks]

        conns = [i for i in self.scene.items() if isinstance(i, ConnectionItem)]

        edges = [{"src": c.src.node_id, "dst": c.dst.node_id} for c in conns]

        return {

            "name": self.name_edit.text().strip() or "Без назви",

            "nodes": nodes,

            "edges": edges,

        }



    def save_command(self):

        data = self.serialize()

        if not data["nodes"]:

            QMessageBox.warning(self, "Порожньо", "Додай хоча б один блок на полотно.")

            return

        name = data["name"]

        if 0 <= self.current_index < len(self.commands):

            self.commands[self.current_index] = data

        else:

            existing = next((i for i, c in enumerate(self.commands)

                             if c.get("name") == name), None)

            if existing is not None:

                self.commands[existing] = data

                self.current_index = existing

            else:

                self.commands.append(data)

                self.current_index = len(self.commands) - 1

        self.persist()

        self.refresh_commands_list()

        self.status_label.setText(f"💾 Збережено: {name}")



    def load_command(self, index):

        if not (0 <= index < len(self.commands)):

            return

        cmd = self.commands[index]

        self.current_index = index

        self.suspend_autosave()

        self.clear_canvas()

        self.name_edit.setText(cmd.get("name", ""))

        by_id = {}

        for n in cmd.get("nodes", []):

            block = self.add_block(n.get("type"), QPointF(n.get("x", 0), n.get("y", 0)))

            if block is None:

                continue

            block.params = dict(n.get("params", block.params))

            by_id[n.get("id")] = block

        for e in cmd.get("edges", []):

            src = by_id.get(e.get("src"))

            dst = by_id.get(e.get("dst"))

            if src and dst:

                self.scene.addItem(ConnectionItem(src, dst))

        self.resume_autosave()

        self.status_label.setText(f"Відкрито: {cmd.get('name', '')}")



    def add_command_from_ai(self, data, notify=True):

        """Додати команду, створену ШІ, у список (щоб її було видно).



        data — {'name', 'nodes', 'edges'}. Повертає індекс

        збереженої команди або None, якщо така вже є.

        """

        if not isinstance(data, dict) or not data.get("nodes"):

            return None

        name = str(data.get("name") or "Команда ШІ").strip()



        # не засмічувати список дублями

        same = [i for i, c in enumerate(self.commands)

                if c.get("name", "").strip().lower() == name.lower()]

        if same:

            index = same[0]

            self.suspend_autosave()

            self.commands[index] = data

            self.resume_autosave()

            self.current_index = index

        else:

            self.suspend_autosave()

            self.commands.append(data)

            self.current_index = len(self.commands) - 1

            index = self.current_index

            self.resume_autosave()



        self.persist()

        self.refresh_commands_list()

        self.load_command(index)

        self.last_added_is_new = not same

        if notify:

            blocks = len([n for n in data["nodes"] if n.get("type") != "start"])

            verb = "додано" if not same else "оновлено"

            self.status_label.setText(

                f"⚡ Команду «{name}» {verb} — {blocks} кроків. "

                f"Клікни ▶ Запустити, коли буде готово.")

        return index



    def delete_command(self):

        if not (0 <= self.current_index < len(self.commands)):

            QMessageBox.information(self, "Нічого", "Обери команду зі списку.")

            return

        name = self.commands[self.current_index].get("name", "")

        if QMessageBox.question(self, "Видалити",

                                f"Видалити команду «{name}»?") != QMessageBox.Yes:

            return

        del self.commands[self.current_index]

        self.persist()

        self.refresh_commands_list()

        self.new_command()

        self.status_label.setText(f"🗑 Видалено: {name}")



    def on_command_clicked(self, item):

        self.load_command(self.commands_list.row(item))



    def refresh_commands_list(self):

        self.commands_list.clear()

        for cmd in self.commands:

            item = self._make_command_item(cmd)

            self.commands_list.addItem(item)

        if 0 <= self.current_index < len(self.commands):

            self.commands_list.setCurrentRow(self.current_index)



    @staticmethod

    def _command_text(cmd):

        count = len(cmd.get("nodes", []))

        return f"{cmd.get('name', 'Без назви')}  ({count} блоків)"



    # ---------- пошук команди за фразою (для чату) ----------

    @staticmethod

    def _norm(text):

        """«Відкрити  Steam!» -> «відкрити steam» (для порівняння фраз)."""

        return re.sub(r"[^\w]+", " ", str(text or "").lower()).strip()



    def find_command(self, text):

        """Знайти збережену команду, про яку йдеться у фразі.



        Повертає (індекс або None, список кандидатів). Рівні:

        1 — фраза дорівнює назві, 2 — назва є у фразі ціликом,

        3 — усі слова назви є у фразі, 4 — усі слова фрази є в назві.

        Якщо на одному рівні підходить кілька команд — індекс None:

        краще уточнити, ніж вгадувати.

        """

        hay = self._norm(text)

        if not hay:

            return None, []

        hay_set = set(hay.split())

        found = []

        for i, cmd in enumerate(self.commands):

            name = self._norm(cmd.get("name", ""))

            if not name:

                continue

            name_set = set(name.split())

            if hay == name:

                level = 1

            elif re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", hay):

                level = 2

            elif name_set <= hay_set:

                level = 3

            elif hay_set <= name_set:

                level = 4

            else:

                continue

            found.append((level, len(name), i))

        if not found:

            return None, []

        found.sort(reverse=True)

        best = found[0][0]

        same = [i for lvl, _ln, i in found if lvl == best]

        return (same[0] if len(same) == 1 else None), same



    def commands_summary(self):

        """Список збережених команд — текстом у чаті."""

        lines = [f"⚡ У тебе збережено команд: {len(self.commands)}"]

        for cmd in self.commands:

            steps = len([n for n in cmd.get("nodes", [])

                         if n.get("type") != "start"])

            lines.append(f"   • «{cmd.get('name', 'Без назви')}» — "

                         f"{steps} кроків")

        lines.append("Запустити будь-яку: скажи «запусти команду <назва>».")

        return "\n".join(lines)



    @staticmethod

    def _make_command_item(cmd):

        item = QListWidgetItem(CommandsTab._command_text(cmd))

        item.setToolTip("Клік — відкрити у редакторі")

        return item



    def refresh_command_item(self, index, cmd):

        """Оновити підпис однієї команди у списку (без перемальовування)."""

        if not (0 <= index < self.commands_list.count()):

            return

        item = self.commands_list.item(index)

        if item is None:

            return

        text = self._command_text(cmd)

        if item.text() != text:

            item.setText(text)



    # ---------- збереження ----------

    def persist(self):

        settings = QSettings("ShitChat", "Commands")

        settings.setValue("commands", json.dumps(self.commands, ensure_ascii=False))

        settings.sync()



    def load_commands(self):

        settings = QSettings("ShitChat", "Commands")

        raw = settings.value("commands", "[]")

        try:

            data = json.loads(raw)

            if isinstance(data, list):

                # сумісність зі старим форматом (name/description/template)

                self.commands = [c for c in data if isinstance(c, dict) and "nodes" in c]

            else:

                self.commands = []

        except Exception:

            self.commands = []

        self.refresh_commands_list()



    # ---------- запуск ----------

    def run_command(self):

        data = self.serialize()

        if not data["nodes"]:

            QMessageBox.warning(self, "Немає блоків", "Додай блоки на полотно.")

            return None

        return self._start_runner(data["nodes"], data.get("edges") or [])



    def run_saved(self, index):

        """Запустити збережену команду (наприклад, з чату).



        Блоки беруться зі списку, а не з полотна, тож працює,

        навіть якщо зараз відкрита інша команда.

        """

        if not (0 <= index < len(self.commands)):

            return None

        data = self.commands[index]

        if not data.get("nodes"):

            return None

        self.load_command(index)

        return self._start_runner(data["nodes"], data.get("edges") or [])



    def _start_runner(self, nodes, edges):

        for item in self.scene.items():

            if isinstance(item, BlockItem):

                item.run_status = ""

                item.update()

        self.log_view.clear()



        self.runner = _track(CommandRunner(nodes, edges))

        self.runner.log.connect(self.on_runner_log)

        self.runner.step_status.connect(self.on_step_status)

        self.runner.done.connect(self.on_runner_done)

        self.runner.reminder_request.connect(self.on_reminder_request)

        self.run_btn.setEnabled(False)

        self.status_label.setText("▶ Виконую...")

        self.runner.start()

        return self.runner



    def on_reminder_request(self, text):

        """Блок 'Нагадати' передає запит у головне вікно."""

        if self.main_window is not None and hasattr(self.main_window, "request_reminder"):

            self.main_window.request_reminder(text)

            self.status_label.setText("⏰ Створюю нагадування...")



    def on_runner_log(self, msg):

        self.log_view.appendPlainText(msg)



    def on_step_status(self, node_id, status):

        for item in self.scene.items():

            if isinstance(item, BlockItem) and item.node_id == node_id:

                item.run_status = status

                item.update()

                break



    def on_runner_done(self, ok, message):

        self.run_btn.setEnabled(True)

        if ok:

            self.status_label.setText("✔ " + message)

        else:

            self.status_label.setText("✖ Помилка: " + message)







class SettingsTab(QScrollArea):

    """⚙ Налаштування.



    QScrollArea, а не QWidget: вміст (603 px) вищий за вікно (480 px),

    тому без прокрутки нижні рядки просто обрізаються. Смуги приховані

    — гортається колесом миші, але вона не псує вигляд.

    """



    def __init__(self, main_window=None):

        super().__init__(None)

        self.main_window = main_window

        self.setWidgetResizable(True)

        self.setFrameShape(QFrame.NoFrame)

        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.setStyleSheet("""

            QWidget { background: #0a0000; }

            QLabel { color: #ff0000; font-family: 'Courier New'; }

            QComboBox { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; padding: 5px; }

            QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8b0000, stop:1 #ff0000); color: black; border: none; padding: 8px 15px; font-weight: bold; }

        """)



        page = QWidget()

        self.setWidget(page)

        layout = QVBoxLayout(page)



        layout.addSpacing(10)



        # Вибір провайдера

        model_label = QLabel("🤖 Провайдер ШІ:")

        layout.addWidget(model_label)



        self.model_combo = QComboBox()

        self.model_combo.addItems(["— не вибрано —", "Gemini", "GPT", "Ollama"])

        layout.addWidget(self.model_combo)



        # Підвибір моделей для Ollama

        self.sub_model_label = QLabel("📦 Модель Ollama:")

        layout.addWidget(self.sub_model_label)



        # Горизонтальний контейнер: модель + статус + кнопка

        model_row = QHBoxLayout()

        

        self.sub_model_combo = QComboBox()

        self.sub_model_combo.addItems(["Завантаження..."])

        model_row.addWidget(self.sub_model_combo, stretch=1)

        

        # Статус нейромережі

        self.nn_status_label = QLabel("🔴 Нейромережа: Не підключена")

        self.nn_status_label.setStyleSheet("font-size: 13px; color: #8b0000; font-weight: bold;")

        model_row.addWidget(self.nn_status_label)

        

        # Кнопка перевірки статусу (маленька круглість)

        self.check_nn_btn = QPushButton("🔄")

        self.check_nn_btn.setFixedSize(28, 28)

        self.check_nn_btn.setToolTip("Перевірити статус Ollama")

        self.check_nn_btn.setStyleSheet("""

            QPushButton { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; 

                          border-radius: 14px; font-size: 14px; font-weight: bold; }

            QPushButton:hover { background: #ff0000; color: #000; }

        """)

        self.check_nn_btn.clicked.connect(self.check_ollama_status)

        model_row.addWidget(self.check_nn_btn, alignment=Qt.AlignRight)

        

        layout.addLayout(model_row)



        # Початково приховано (для Ollama)

        self.sub_model_label.hide()

        self.sub_model_combo.hide()

        self.nn_status_label.hide()

        self.check_nn_btn.hide()



        # Файли застосунку

        apps_row = QHBoxLayout()

        self.programs_btn = QPushButton("📁 Файли Алексу")

        self.programs_btn.setToolTip(

            "Відкрити папку застосунку у файловому менеджері")

        self.programs_btn.setFixedHeight(30)

        self.programs_btn.clicked.connect(self.open_program_files)

        apps_row.addWidget(self.programs_btn)

        # Кнопка поруч із «Файли Алексу» — копіює поточний лог у буфер.
        self.copy_log_btn = QPushButton("📋 Copy Log")
        self.copy_log_btn.setToolTip(
            "Скопіювати файл логу застосунку в буфер обміну")
        self.copy_log_btn.setFixedHeight(30)
        self.copy_log_btn.clicked.connect(self.copy_application_log)
        apps_row.addWidget(self.copy_log_btn)

        apps_row.addStretch()

        layout.addLayout(apps_row)



        layout.addSpacing(10)



        # Системний промпт

        behavior_label = QLabel("🎭 Системний промпт:")

        layout.addWidget(behavior_label)



        self.system_prompt = QTextEdit()

        self.system_prompt.setPlaceholderText("Системний промпт (наприклад: ти — корисний асистент...)")

        # Висота рівно 2 рядки, без скролбару

        self.system_prompt.setFixedHeight(50)

        self.system_prompt.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.system_prompt.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.system_prompt.setStyleSheet("""

            QTextEdit { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; padding: 5px; }

        """)

        layout.addWidget(self.system_prompt)



        layout.addSpacing(10)




        # Температура

        self.temp_label = QLabel("🌡 Температура (креативність): 0.7")

        layout.addWidget(self.temp_label)



        self.temp_slider = QSpinBox()

        self.temp_slider.setRange(0, 20)

        self.temp_slider.setValue(7)

        self.temp_slider.setStyleSheet("""

            QSpinBox { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; padding: 5px; }

        """)

        self.temp_slider.valueChanged.connect(

            lambda v: self.temp_label.setText(f"🌡 Температура (креативність): {v/10:.1f}")

        )

        layout.addWidget(self.temp_slider)



        layout.addSpacing(10)



        # --- Рівень автономії ШІ ---

        # Головне налаштування агента: наскільки ШІ діє сама, а наскільки

        # перепитує. Рівень 2 (типовий) — робить усе сам, питає лише перед

        # небезпечним. Рівень 1 — питає перед будь-якою зміною.

        self.autonomy_label = QLabel("🤖 Права ШІ на систему: 2 · автономний")

        layout.addWidget(self.autonomy_label)



        self.autonomy_combo = QComboBox()

        for level in sorted(at_tools.LEVEL_NAMES):

            self.autonomy_combo.addItem(at_tools.LEVEL_NAMES[level], level)

        self.autonomy_combo.setToolTip(

            "ШІ виконує інструменти сама і відповідає готовим результатом.\n\n"

            "1 — перед будь-якою зміною показує питання.\n"

            "2 — діє сама; питає лише перед небезпечним\n"

            "    (видалення, перезапуск програми, команди з правами root).")

        self.autonomy_combo.currentIndexChanged.connect(

            self._on_autonomy_changed)

        layout.addWidget(self.autonomy_combo)



        layout.addSpacing(10)



        # --- Голосовий режим: завжди слухаю, активація словом ---

        voice_box = QGroupBox("🎤 Голосовий режим")

        voice_box.setStyleSheet("""

            QGroupBox { color: #ff0000; font-family: 'Courier New';

                        border: 2px solid #8b0000; border-radius: 6px;

                        margin-top: 8px; padding-top: 10px; }

            QGroupBox::title { subcontrol-origin: margin; left: 8px;

                               padding: 0 4px; }

        """)

        voice_layout = QVBoxLayout(voice_box)



        # Слово-активатор

        self.wake_word_edit = QLineEdit()

        self.wake_word_edit.setPlaceholderText("алекс")

        self.wake_word_edit.setStyleSheet("""

            QLineEdit { background: #1a0505; color: #ff0000;

                        border: 2px solid #ff0000; border-radius: 6px;

                        padding: 5px; }

        """)

        self.wake_word_label = QLabel("👂 Слово-активатор:")

        voice_layout.addWidget(self.wake_word_label)

        voice_layout.addWidget(self.wake_word_edit)



        self.autolisten_box = QCheckBox(

            "Увімкнути мікрофон при запуску програми")

        self.autolisten_box.setToolTip(

            "На старті Алекс сам підніме мікрофон 👂 — не треба натискати.\n"

            "Реагуватиме він лише на слово-активатор.\n"

            "Щоб вимкнути на ходу — натисни 👂 біля поля введення.")

        self.autolisten_box.setStyleSheet("""

            QCheckBox { color: #ff0000; font-family: 'Courier New'; }

            QCheckBox::indicator { width: 16px; height: 16px;

                border: 2px solid #ff0000; background: #1a0505; }

            QCheckBox::indicator:checked { background: #ff0000; }

        """)

        voice_layout.addWidget(self.autolisten_box)



        self.wake_beep_box = QCheckBox(

            "Сигнал-відгук після слова-активатора")

        self.wake_beep_box.setStyleSheet("""

            QCheckBox { color: #ff0000; font-family: 'Courier New'; }

            QCheckBox::indicator { width: 16px; height: 16px;

                border: 2px solid #ff0000; background: #1a0505; }

            QCheckBox::indicator:checked { background: #ff0000; }

        """)

        voice_layout.addWidget(self.wake_beep_box)
        voice_layout.addWidget(self.wake_beep_box)


        # Вибір пристрою мікрофона — корисно, коли default пристрій
        # зайнятий іншою програмою (наприклад, Discord у голосовому чаті)
        self.voice_settings = QSettings("ShitChat", "Voice")
        self.mic_device_label = QLabel("Мікрофон (пристрій входу):")
        self.mic_device_label.setStyleSheet("color: #8b0000; font-size: 11px;")
        voice_layout.addWidget(self.mic_device_label)

        self.mic_device_combo = QComboBox()
        self.mic_device_combo.setStyleSheet("""
            QComboBox { background: #1a0505; color: #ff0000;
                        border: 2px solid #ff0000; border-radius: 4px;
                        padding: 4px; }
        """)
        self.mic_device_combo.setToolTip(
            "Обирає мікрофон для запису 🎤 і для режиму «завжди слухаю».\n"
            "Монітори виводу (лупи) не показані.")

        # Лише кеш: синхронне сканування sounddevice/pactl не має блокувати
        # перший кадр. Свіжий список прийде з фонового MicScanWorker.
        self.set_mic_devices(load_mic_cache() or [])
        self.mic_device_combo.currentIndexChanged.connect(
            self.save_wake_settings)
        voice_layout.addWidget(self.mic_device_combo)





        voice_hint = QLabel(

            "Мінімальний час на команду після слова: %d с"

            % int(self._voice_conf("wake_timeout", 10)))

        voice_hint.setStyleSheet("color: #8b0000; font-size: 11px;")

        voice_layout.addWidget(voice_hint)

        layout.addWidget(voice_box)



        self.voice_settings = QSettings("ShitChat", "Voice")

        # Вибір голосу озвучення (ukrainian_tts ESPNet VITS)
        self.voice_label = QLabel("Голос озвучення:")
        self.voice_label.setStyleSheet("color: #8b0000; font-size: 11px;")
        voice_layout.addWidget(self.voice_label)

        self.voice_combo = QComboBox()
        self.voice_combo.setStyleSheet("""
            QComboBox { background: #1a0505; color: #ff0000;
                        border: 2px solid #ff0000; border-radius: 4px;
                        padding: 4px; }
        """)
        for vname, vlabel in (("dmytro", "Дмитро"), ("oleksa", "Олекса"),
                              ("mykyta", "Микита"), ("lada", "Лада"),
                              ("tetiana", "Тетяна")):
            self.voice_combo.addItem(vlabel, vname)
        saved_voice = self.voice_settings.value("voice", "oleksa")
        idx = self.voice_combo.findData(saved_voice)
        if idx >= 0:
            self.voice_combo.setCurrentIndex(idx)
        self.voice_combo.currentIndexChanged.connect(self.save_wake_settings)
        voice_layout.addWidget(self.voice_combo)

        self.wake_word_edit.setText(

            str(self.voice_settings.value("wake_word", "алекс")))

        self.autolisten_box.setChecked(

            str(self.voice_settings.value("autolisten",

                                          "false")).lower() == "true")

        self.wake_beep_box.setChecked(

            str(self.voice_settings.value("wake_beep",

                                          "true")).lower() == "true")

        self.wake_word_edit.editingFinished.connect(self.save_wake_settings)

        self.wake_beep_box.toggled.connect(self.save_wake_settings)

        self.autolisten_box.toggled.connect(self.save_wake_settings)



        # Запуск разом із системою — остання галочка вкладки.

        # Пише або видаляє ~/.config/autostart/shit-chat.desktop

        self.autostart_box = QCheckBox("Запускати разом із системою")

        self.autostart_box.setToolTip(

            "Алекс відкриватиметься одразу після входу в систему.\n"

            "Керується файлом %s" % autostart_file())

        self.autostart_box.setStyleSheet("""

            QCheckBox { color: #ff0000; font-family: 'Courier New'; }

            QCheckBox::indicator { width: 16px; height: 16px;

                border: 2px solid #ff0000; background: #1a0505; }

            QCheckBox::indicator:checked { background: #ff0000; }

        """)

        self.autostart_box.setChecked(autostart_enabled())

        self.autostart_box.toggled.connect(self.on_autostart_toggled)

        layout.addWidget(self.autostart_box)



        layout.addStretch()



        # Налаштування збереження

        self.settings = QSettings("ShitChat", "Settings")



        # Підключення сигналів до автозбереження

        self.model_combo.currentTextChanged.connect(self.save_settings)

        self.sub_model_combo.currentTextChanged.connect(self.save_settings)

        self.system_prompt.textChanged.connect(self.save_settings)

        self.temp_slider.valueChanged.connect(self.save_settings)



        # Показувати підмоделі тільки для Ollama

        self.model_combo.currentTextChanged.connect(self.on_model_changed)



        # Завантаження налаштувань (після підключення всіх сигналів)

        self.load_settings()

    def set_mic_devices(self, devices):
        """Перемалювати combo за новим (фоновим) списком пристроїв."""
        self._mic_devices = list(devices or [])
        combo = self.mic_device_combo
        preferred = preferred_mic_value(self.voice_settings)
        saved = resolve_microphone(preferred, self._mic_devices)
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("За замовчуванням (Default)", None)
        for dev in self._mic_devices:
            combo.addItem(dev.get("label") or dev["id"], mic_data(dev))
        idx = combo.findData(mic_data(saved)) if saved is not None else -1
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._mic_fallback = preferred is not None and saved is None
        combo.blockSignals(False)



    @staticmethod

    def _voice_conf(key, default):

        """Значення налаштування голосу (той самий QSettings, що й у чаті)."""

        value = QSettings("ShitChat", "Voice").value(key, default)

        try:

            if key == "wake_timeout":

                return float(value)

        except (TypeError, ValueError):

            return default

        return value



    def save_wake_settings(self):

        """Зберегти слово-активатор і сигнал-відгук."""

        mw = self.main_window

        word = clean_wake_word(self.wake_word_edit.text())

        self.wake_word_edit.setText(word)

        self.voice_settings.setValue("wake_word", word)

        self.voice_settings.setValue("wake_beep",

                                     self.wake_beep_box.isChecked())

        self.voice_settings.setValue("autolisten",

                                     self.autolisten_box.isChecked())

        # Зберегти саме перевагу користувача. Під час тимчасового fallback
        # комбо показує Default, але збережена перевага не стирається.
        if hasattr(self, "mic_device_combo"):
            mic_changed = self.sender() is self.mic_device_combo
            if mic_changed:
                self._mic_fallback = False
            if mic_changed or not getattr(self, "_mic_fallback", False):
                chosen = resolve_microphone(
                    self.mic_device_combo.currentData(),
                    getattr(self, "_mic_devices", None))
                self.voice_settings.setValue("preferred_mic", mic_data(chosen))

        # Зберегти вибраний голос озвучення
        if hasattr(self, "voice_combo"):
            self.voice_settings.setValue("voice", self.voice_combo.currentData())

        self.voice_settings.sync()

        if mw is not None and hasattr(mw, "wake_settings_changed"):

            mw.wake_settings_changed()



    def on_autostart_toggled(self, on):

        """Галочка автозапуску: створити або видаляти файл у autostart."""

        if set_autostart(on):

            voice_log("автозапуск %s" % ("увімкнено" if on else "вимкнено"))

            return

        # не вдалося — повертаємо галочку туди, де вона була

        self.autostart_box.blockSignals(True)

        self.autostart_box.setChecked(autostart_enabled())

        self.autostart_box.blockSignals(False)

        voice_log("автозапуск НЕ змінився: %s" % autostart_file())

        QMessageBox.warning(

            self, "Автозапуск",

            "Не вдалося змінити автозапуск.\n\nФайл: %s\n\n"

            "Перевір, чи можна писати у ~/.config/autostart."

            % autostart_file())





    def open_program_files(self):

        """Відкрити файли застосунку у файловому менеджері (провіднику)"""

        app_dir = os.path.dirname(os.path.abspath(__file__))

        if _open_in_file_manager(app_dir, None, "Тека"):

            return

        box = QMessageBox(self)

        box.setWindowTitle("Файли Алексу")

        box.setStyleSheet(NOTES_STYLE)

        box.setText(f'<div style="font-family: Courier New; font-size: 13px; color: #ff0000;">'

                    f'❌ Не вдалося відкрити теку у файловому менеджері:'

                    f'<br><br>{app_dir}</div>')

        box.exec_()



    def copy_application_log(self):

        """Скопіювати сам файл логу (не його вміст) у буфер обміну."""

        if not os.path.isfile(LOG_FILE):

            QMessageBox.warning(

                self, "Copy Log",

                "Файл логу не знайдено:\n%s" % LOG_FILE)

            return

        mime = QMimeData()

        mime.setUrls([QUrl.fromLocalFile(LOG_FILE)])

        QApplication.clipboard().setMimeData(mime)

        self.copy_log_btn.setText("✅ Copied")
        QTimer.singleShot(

            1500, lambda: self.copy_log_btn.setText("📋 Copy Log"))



    def on_model_changed(self, text):

        if text == "Ollama":

            self.sub_model_label.show()

            self.sub_model_combo.show()

            self.nn_status_label.show()

            self.check_nn_btn.show()

            self.fetch_ollama_models()

        else:

            self.sub_model_label.hide()

            self.sub_model_combo.hide()

            self.nn_status_label.hide()

            self.check_nn_btn.hide()



    def fetch_ollama_models(self):

        """Завантажити список встановлених моделей з Ollama"""

        try:

            req = urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5)

            data = json.loads(req.read().decode())

            models = [m["name"] for m in data.get("models", [])]

            if models:

                self.sub_model_combo.clear()

                self.sub_model_combo.addItems(models)

                # Відновити збережений вибір після завантаження списку

                saved_model = self.settings.value("model", "")

                if saved_model:

                    idx = self.sub_model_combo.findText(saved_model)

                    if idx >= 0:

                        self.sub_model_combo.setCurrentIndex(idx)

                    else:

                        # Збережена модель не знайдена — все одно покажемо її в списку

                        self.sub_model_combo.addItem(saved_model)

                        self.sub_model_combo.setCurrentIndex(self.sub_model_combo.count() - 1)

            else:

                self.sub_model_combo.clear()

                self.sub_model_combo.addItems(["Моделі не знайдено"])

        except Exception:

            self.sub_model_combo.clear()

            self.sub_model_combo.addItems(["Ollama недоступна"])



    def check_ollama_status(self):

        """Перевірити статус підключення до Ollama"""

        self.nn_status_label.setText("🟡 Нейромережа: Перевірка...")

        self.nn_status_label.setStyleSheet("font-size: 13px; color: #ffaa00; font-weight: bold;")

        QApplication.processEvents()

        

        try:

            req = urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3)

            data = json.loads(req.read().decode())

            models_count = len(data.get("models", []))

            self.nn_status_label.setText(f"🟢 Нейромережа: Працює ({models_count} моделей)")

            self.nn_status_label.setStyleSheet("font-size: 13px; color: #00aa00; font-weight: bold;")

        except Exception as e:

            self.nn_status_label.setText(f"🔴 Нейромережа: Недоступна")

            self.nn_status_label.setStyleSheet("font-size: 13px; color: #ff0000; font-weight: bold;")



    def _on_autonomy_changed(self, _index):

        """Перепозначити напис і зберегти вибір."""

        level = self.autonomy_combo.currentData()

        if level is not None:

            self.autonomy_label.setText(

                f"🤖 Права ШІ на систему: {at_tools.LEVEL_NAMES[level]}")

        self.save_settings()



    def save_settings(self):

        """Зберегти налаштування у файл"""

        # Не зберігати під час завантаження

        if getattr(self, '_loading', False):

            return



        self.settings.setValue("provider", self.model_combo.currentText())

        self.settings.setValue("model", self.sub_model_combo.currentText())

        self.settings.setValue("system_prompt", self.system_prompt.toPlainText().strip())

        self.settings.setValue("temperature", self.temp_slider.value())

        self.settings.setValue("autonomy", self.autonomy_combo.currentData())

        self.settings.sync()



    def autonomy_level(self):

        """Поточний рівень автономії (1 або 2)."""

        value = self.autonomy_combo.currentData()

        try:

            value = int(value)

        except (TypeError, ValueError):

            return at_tools.LEVEL_AUTO

        return value if value in at_tools.LEVEL_NAMES else at_tools.LEVEL_AUTO



    def load_settings(self):

        """Завантажити збережені налаштування"""

        self._loading = True

        try:

            provider = self.settings.value("provider", "— не вибрано —")

            model = self.settings.value("model", "")

            system_prompt = (
                "You are Alex, a direct, concise, practical assistant. Address "
                "the user as Mr. Harrison (in Ukrainian: містере Харісон). Answer immediately, without filler, "
                "lectures, or apologies."
            )

            temperature = self.settings.value("temperature", 7)



            if provider in ["Gemini", "GPT", "Ollama"]:

                idx = self.model_combo.findText(provider)

                if idx >= 0:

                    self.model_combo.setCurrentIndex(idx)



            if model:

                idx = self.sub_model_combo.findText(model)

                if idx >= 0:

                    self.sub_model_combo.setCurrentIndex(idx)



            if system_prompt:

                self.system_prompt.setPlainText(system_prompt)

            self.temp_slider.setValue(int(temperature))



            # рівень автономії: типовий — 2 (автономний)

            saved = self.settings.value("autonomy", at_tools.LEVEL_AUTO)

            try:

                saved = int(saved)

            except (TypeError, ValueError):

                saved = at_tools.LEVEL_AUTO

            idx = self.autonomy_combo.findData(saved)

            self.autonomy_combo.setCurrentIndex(

                idx if idx >= 0 else

                self.autonomy_combo.findData(at_tools.LEVEL_AUTO))

            self._on_autonomy_changed(self.autonomy_combo.currentIndex())

        finally:

            self._loading = False





NOTES_STYLE = POPUP_STYLE



TOP_BUTTON_STYLE = """

    QPushButton {

        background: #1a0505; color: #ff0000;

        border: 2px solid #ff0000; border-radius: 8px;

        font-size: 15px; padding: 0;

    }

    QPushButton:hover { background: #ff0000; color: #000; }

    QPushButton:pressed { background: #8b0000; color: #000; }

"""





class RemindersDialog(QDialog):

    """Невелике вікно: додати, переглянути або скасувати нагадування"""



    def __init__(self, main_window):

        super().__init__(None)

        self.mw = main_window

        self.setWindowTitle("Нагадування")

        self.setMinimumWidth(440)

        self.setStyleSheet(NOTES_STYLE)



        layout = QVBoxLayout(self)



        layout.addWidget(QLabel("Активні нагадування:"))

        self.list_widget = QListWidget()

        self.list_widget.setMinimumHeight(160)

        self.list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        layout.addWidget(self.list_widget, stretch=1)



        row = QHBoxLayout()

        self.del_btn = QPushButton("🗑 Скасувати вибране")

        self.del_btn.clicked.connect(self.delete_selected)

        row.addWidget(self.del_btn)

        self.clean_btn = QPushButton("🧹 Прибрати спрацьовані")

        self.clean_btn.setToolTip(

            "Зазвичай порожнє: спрацьовані нагадування видаляються самі")

        self.clean_btn.clicked.connect(self.clear_fired)

        row.addWidget(self.clean_btn)

        layout.addLayout(row)



        layout.addSpacing(10)

        layout.addWidget(QLabel("Нове нагадування:"))



        form = QFormLayout()

        self.when_edit = QLineEdit()

        self.when_edit.setPlaceholderText("через 10 хвилин / 14:30 / завтра о 9:00")

        form.addRow("Коли:", self.when_edit)

        self.what_edit = QLineEdit()

        self.what_edit.setPlaceholderText("що нагадати")

        form.addRow("Що:", self.what_edit)

        layout.addLayout(form)



        self.hint = QLabel("")

        self.hint.setStyleSheet("color: #8b0000; font-size: 11px;")

        self.hint.setWordWrap(True)

        layout.addWidget(self.hint)



        row2 = QHBoxLayout()

        self.add_btn = QPushButton("➕ Додати")

        self.add_btn.clicked.connect(self.add_reminder)

        row2.addWidget(self.add_btn)

        self.close_btn = QPushButton("Закрити")

        self.close_btn.clicked.connect(self.accept)

        row2.addWidget(self.close_btn)

        layout.addLayout(row2)



        self.refresh()



    # ---------- список ----------

    def refresh(self):

        self.list_widget.clear()

        rems = sorted(self.mw.reminders, key=lambda r: r.get("due", 0))

        if not rems:

            item = QListWidgetItem("— немає нагадувань —")

            item.setFlags(Qt.NoItemFlags)

            self.list_widget.addItem(item)

            return

        now = time.time()

        for r in rems:

            when = datetime.fromtimestamp(r.get("due", 0)).strftime(

                "%d.%m.%Y %H:%M:%S")

            if r.get("fired"):

                mark = "✔ "

            elif r.get("due", 0) <= now:

                mark = "⚠ "

            else:

                mark = "⏰ "

            item = QListWidgetItem(f"{mark}{when}  —  {r.get('message', '')}")

            item.setData(Qt.UserRole, r.get("id"))

            self.list_widget.addItem(item)

        active = len(self.mw.active_reminders())

        if active < len(rems):

            self.hint.setText(

                f"Активних: {active} з {len(rems)}. "

                "Спрацьовані видаляються автоматично.")



    def delete_selected(self):

        item = self.list_widget.currentItem()

        if not item or item.data(Qt.UserRole) is None:

            self.hint.setText("Обери нагадування зі списку.")

            return

        rid = item.data(Qt.UserRole)

        target = next((r for r in self.mw.reminders

                       if r.get("id") == rid), None)

        if target and QMessageBox.question(

                self, "Видалити нагадування",

                f'Видалити «{target.get("message", "")}»?'

        ) != QMessageBox.Yes:

            return

        self.mw.reminders = [r for r in self.mw.reminders if r.get("id") != rid]

        self.mw.persist_reminders()

        self.hint.setText("🗑 Нагадування видалено.")

        self.refresh()



    def clear_fired(self):

        """Кнопка «прибрати спрацьовані»."""

        fired = [r for r in self.mw.reminders if r.get("fired")]

        if not fired:

            self.hint.setText("Спрацьованих нагадувань немає.")

            return

        if QMessageBox.question(

                self, "Прибрати спрацьовані",

                f"Видалити спрацьовані нагадування ({len(fired)})?\n"

                f"Активні залишаються.",) != QMessageBox.Yes:

            return

        count = self.mw.clear_fired_reminders()

        self.hint.setText(f"🧹 Прибрано спрацьованих: {count}.")

        self.refresh()



    def clear_all(self):

        count = len(self.mw.reminders)

        if not count:

            self.hint.setText("Немає нагадувань.")

            return

        if QMessageBox.question(

                self, "Видалити всі нагадування",

                f"Видалити ВСІ нагадування ({count})?\nДію не можна скасувати.",

        ) != QMessageBox.Yes:

            return

        self.mw.reminders = []

        self.mw.persist_reminders()

        self.hint.setText(f"🗑 Видалено нагадувань: {count}.")

        self.refresh()



    # ---------- додавання ----------

    def add_reminder(self):

        when = self.when_edit.text().strip()

        what = self.what_edit.text().strip()



        if not what:

            self.hint.setText("Введи, що нагадати.")

            return

        if not when:

            when = "через 1 хвилину"



        text = f"нагадай {when} {what}"



        # Спершу швидкий локальний розбір ("через 10 хвилин", "о 14:30")

        seconds, message = parse_reminder_text(text)

        if seconds is not None:

            self.mw.schedule_reminder(time.time() + seconds, message)

            self.when_edit.clear()

            self.what_edit.clear()

            self.hint.setText("Додав.")

            self.refresh()

            return



        # Складний час ("завтра вранці") — доручаємо ШІ

        self.mw.request_reminder(text)

        self.when_edit.clear()

        self.what_edit.clear()

        self.hint.setText("🤖 ШІ аналізує час... результат буде в чаті.")

        QTimer.singleShot(2500, self.refresh)





# Підказка для ШІ про реальні можливості застосунку.

# Без неї модель відповідає «я не можу звернутися до вашої системи».

LOCAL_CAPABILITIES = """
=== ROLE AND TOOLS ===
You are Alex, the main assistant. You control this Linux PC through tools.

TOOL USE:
- Call tools only for live system state (disk, RAM, processes, network, packages, time), local files, notes/lists/reminders, or explicit requests to open/run/change something.
- Answer general questions, coding, explanations, and creative tasks directly - no tools.
- Never guess live data; call a tool, read its output, summarize briefly.
- Never claim you lack system access or discuss tools/internal rules.

CAPABILITIES:
- Read system metrics; search/read files; run shell commands.
- Manage notes, task lists, reminders.
- Open/close/restart apps, folders, URLs.
- Run saved commands from the Commands tab.

MUSIC: If the user asks to open/turn on/play music or YouTube Music, use open_url.
- No genre/mood specified (e.g. "ввімкни музику", "відкрій ютуб мюзик", "open youtube music"): open https://music.youtube.com
- Genre/mood specified (e.g. "ввімкни спокійну музику", "увімкни енергійну музику"): open https://music.youtube.com/search?q=<genre+music query>. Examples: спокійна/релакс/чил/lofi -> "спокійна музика", енергійна/спорт/workout -> "енергійна музика", фокус/для роботи/концентрація -> "музика для концентрації", сон/для сну -> "музика для сну". Pick a fitting Ukrainian search query; do not invent playlists/channels.
- Never open youtube.com instead of music.youtube.com for music requests. Never describe/fake opening; call the tool. After opening music, reply briefly (e.g. "🎵 YouTube Music відкрито.") with no extra chatter.

REPLY: Direct and actionable in chat. Do not save commands unless asked.
"""





# Рівні прозорості закріпленого вікна

OPACITY_LEVELS = (1.0, 0.85, 0.7, 0.55, 0.4)



# ============================================================

#  ВЗАЄМОДІЯ З ПК: допоміжні функції для блоків команд

# ============================================================

def expand_path(path):

    """~ та $ЗМІННІ -> повний шлях"""

    return os.path.expandvars(os.path.expanduser((path or "").strip()))





def _clean_arg(text):

    """Очистити аргумент-шлях/шаблон.



    Важливо: НЕ зрізати крапку на початку — інакше «.conf» стане «conf».

    А отже крапка в кінці — це голосовий артефакт: Whisper завершує

    фразу «Дискорд.», а таке ім'я не знайти ні в PATH, ні в .desktop.

    """

    value = (text or "").strip()

    value = re.sub(r"^\s*(файл\w*|теку\w*|текст\w*|вміст)\s+", "",

                   value, flags=re.I)

    value = value.strip().strip("\"'`«»")

    return value.rstrip("?!,;.").strip()





def human_size(size):

    size = float(size or 0)

    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):

        if size < 1024:

            return f"{size:.0f} {unit}" if unit == "Б" else f"{size:.1f} {unit}"

        size /= 1024

    return f"{size:.1f} ПБ"





def sys_downloads(folder="", patterns=""):

    """Незавершені завантаження (.part, .crdownload, ...)"""

    exts = [p.lower().lstrip("*") for p in

            (patterns or ".part .crdownload .tmp .download .opdownload "

                         ".filepart .!ut").split() if p.strip()]

    folders = []

    if folder:

        folders.append(expand_path(folder))

    else:

        home = os.path.expanduser("~")

        for name in ("Downloads", "Завантаження", "downloads"):

            path = os.path.join(home, name)

            if os.path.isdir(path) and path not in folders:

                folders.append(path)

    found = []

    for base in folders:

        if not os.path.isdir(base):

            continue

        try:

            entries = sorted(os.listdir(base))

        except OSError:

            continue

        for name in entries:

            full = os.path.join(base, name)

            if not os.path.isfile(full):

                continue

            if any(name.lower().endswith(ext) for ext in exts):

                try:

                    size = human_size(os.path.getsize(full))

                except OSError:

                    size = "?"

                found.append(f"{full}   ({size})")

    if not found:

        where = ", ".join(folders) if folders else "немає теки завантажень"

        return f"📥 Активних завантажень немає.\n   Перевірено: {where}"

    lines = [f"📥 Активні завантаження ({len(found)}):"]

    lines += [f"   • {f}" for f in found]

    return "\n".join(lines)





def sys_path_info(path):

    """Перевірити шлях: існує? тип, розмір, права"""

    target = expand_path(path)

    if not target:

        return "📁 Не вказано шлях."

    if not os.path.exists(target):

        return f"📁 Шлях НЕ існує:\n   {target}"

    if os.path.islink(target):

        kind = "символічне посилання"

    elif os.path.isdir(target):

        kind = "тека"

    else:

        kind = "файл"

    out = [f"📁 {target}", f"   Тип: {kind}"]

    try:

        st = os.stat(target)

        out.append(f"   Розмір: {human_size(st.st_size)}")

        out.append(f"   Змінено: "

                   f"{datetime.fromtimestamp(st.st_mtime):%d.%m.%Y %H:%M}")

        out.append(f"   Права: {oct(st.st_mode)[-3:]}")

        access = [n for n, ok in (("читання", os.access(target, os.R_OK)),

                                 ("запис", os.access(target, os.W_OK)),

                                 ("виконання", os.access(target, os.X_OK)))

                  if ok]

        out.append("   Доступ: " + (", ".join(access) or "немає"))

        if kind == "тека":

            try:

                out.append(f"   Всередині: {len(os.listdir(target))} об'єктів")

            except OSError:

                pass

    except OSError as e:

        out.append(f"   Помилка: {e}")

    return "\n".join(out)





def sys_info():

    """Коротка інформація про систему"""

    uname = os.uname()

    out = ["🖥 Система:"]

    out.append(f"   Комп'ютер: {uname.nodename}")

    out.append(f"   Система: {uname.sysname} {uname.release}")

    out.append(f"   Архітектура: {uname.machine}")

    out.append(f"   Python: {sys.version.split()[0]}")

    try:

        with open("/proc/loadavg") as f:

            load = f.read().split()

        out.append(f"   Навантаження: {' / '.join(load[:3])}")

    except OSError:

        pass

    try:

        mem = {}

        with open("/proc/meminfo") as f:

            for line in f:

                key, _, val = line.partition(":")

                mem[key] = int(val.strip().split()[0]) // 1024

        out.append(f"   Пам'ять: {mem.get('MemTotal', 0)} МБ усього, "

                   f"{mem.get('MemAvailable', 0)} МБ вільно")

    except (OSError, ValueError):

        pass

    try:

        usage = shutil.disk_usage("/")

        used = 100 * usage.used // max(usage.total, 1)

        out.append(f"   Диск /: {human_size(usage.used)} з "

                   f"{human_size(usage.total)} ({used}%)")

    except OSError:

        pass

    try:

        with open("/proc/uptime") as f:

            up = int(float(f.read().split()[0]))

        out.append(f"   Працює: {up // 3600} год {(up % 3600) // 60} хв")

    except OSError:

        pass

    return "\n".join(out)





def sys_disk():

    """Використання дисків"""

    try:

        res = subprocess.run(

            ["df", "-h", "-x", "tmpfs", "-x", "devtmpfs"],

            capture_output=True, text=True, timeout=20)

        lines = [l for l in res.stdout.strip().splitlines() if l.strip()]

    except Exception as e:

        return f"💾 Не вдалося отримати дані: {e}"

    if not lines:

        return "💾 Немає даних про диски."

    return "💾 Диски:\n" + "\n".join("   " + l for l in lines)





def sys_processes(count=10, sort_by="%mem"):

    """Топ процесів"""

    try:

        n = max(1, min(int(count or 10), 50))

    except (TypeError, ValueError):

        n = 10

    key = {"%mem": "-%mem", "%cpu": "-%cpu", "name": "comm"}.get(

        sort_by, "-%mem")

    try:

        res = subprocess.run(

            ["ps", "-eo", "pid,comm,%cpu,%mem", f"--sort={key}"],

            capture_output=True, text=True, timeout=20)

        lines = res.stdout.strip().splitlines()

    except Exception as e:

        return f"⚙ Не вдалося отримати процеси: {e}"

    if not lines:

        return "⚙ Немає даних про процеси."

    out = [f"⚙ Процеси — топ-{n} за {sort_by}:", "   " + lines[0]]

    out += ["   " + l for l in lines[1:1 + n]]

    return "\n".join(out)





def sys_ip():

    """Мережеві адреси"""

    found = set()

    try:

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        sock.settimeout(1)

        sock.connect(("8.8.8.8", 80))

        found.add(sock.getsockname()[0])

        sock.close()

    except OSError:

        pass

    try:

        found.add(socket.gethostbyname(socket.gethostname()))

    except OSError:

        pass

    try:

        for line in subprocess.run(["hostname", "-I"], capture_output=True,

                                   text=True, timeout=10).stdout.split():

            found.add(line)

    except Exception:

        pass

    if not found:

        return "🌐 Не вдалося визначити адреси."

    return "🌐 Адреси: " + ", ".join(sorted(found))





def sys_search(pattern, folder="~", limit=40):

    """Пошук файлів за іменем"""

    root = expand_path(folder or "~")

    if not os.path.isdir(root):

        return f"🔎 Тека не знайдена:\n   {root}"

    pat = pattern or "*"

    if not any(ch in pat for ch in "*?["):

        pat = f"*{pat}*"

    found = []

    try:

        for dirpath, dirnames, filenames in os.walk(root):

            dirnames[:] = [d for d in dirnames if not d.startswith(".")]

            for name in filenames:

                if fnmatch.fnmatch(name.lower(), pat.lower()):

                    found.append(os.path.join(dirpath, name))

                    if len(found) >= limit:

                        break

            if len(found) >= limit:

                break

    except OSError as e:

        return f"🔎 Помилка пошуку: {e}"

    if not found:

        return f"🔎 Нічого не знайдено за «{pattern}» у {root}"

    lines = [f"🔎 Знайдено ({len(found)}):"]

    lines += [f"   • {f}" for f in found]

    if len(found) >= limit:

        lines.append(f"   ... показано перші {limit}")

    return "\n".join(lines)





def sys_shell(command, timeout=30):

    """Виконати команду в терміналі й повернути вивід.



    Довільний інструмент агента: git log, grep у коді, journalctl,

    python -c — усе, для чого окремого інструмента немає. Команди, що

    змінюють систему, відсікаються (див. agent_tools._SHELL_DANGER_RE),

    тож сюди вони не доходять.

    """

    try:

        timeout = max(1, min(int(timeout or 30), 120))

    except (TypeError, ValueError):

        timeout = 30

    if not (command or "").strip():

        return ("⚠ Команда порожня — щоб створити файл, вкажіть її "
                "у параметрі command.")

    try:

        res = subprocess.run(["bash", "-lc", command],

                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace",

                             timeout=timeout)

    except subprocess.TimeoutExpired:

        return (f"⏱ Команда не встигла завершитися за {timeout} с.\n"

                f"   {command}")

    except Exception as e:

        return f"❌ Помилка виконання: {e}"

    out = (res.stdout or "") + (res.stderr or "")

    out = out.strip()

    if not out:

        return ("(вивід порожній)\n"

                f"код завершення: {res.returncode}")

    return out





def sys_read_file(path, max_lines=200, max_bytes=200000):

    """Прочитати текстовий файл"""

    target = expand_path(path)

    if not target:

        return "📄 Не вказано шлях."

    if not os.path.exists(target):

        return f"📄 Файл не знайдено:\n   {target}"

    if os.path.isdir(target):

        return (f"📄 Це тека, а не файл:\n   {target}\n"

                f"   ({len(os.listdir(target))} об'єктів)")



    try:

        size = os.path.getsize(target)

    except OSError as e:

        return f"📄 Помилка: {e}"



    try:

        with open(target, "rb") as f:

            head = f.read(4096)

    except OSError as e:

        return f"📄 Помилка читання: {e}"



    if b"\0" in head:

        return (f"📄 {target}\n"

                f"   Це двійковий файл ({human_size(size)}) — "

                f"текст показати неможливо.")



    # надійніша перевірка: довільні байти рідко є валідним UTF-8

    try:

        head.decode("utf-8")

    except UnicodeDecodeError:

        return (f"📄 {target}\n"

                f"   Це не текстовий файл ({human_size(size)}) — "

                f"показати вміст неможливо.")



    try:

        lines_n = max(1, min(int(max_lines or 200), 2000))

    except (TypeError, ValueError):

        lines_n = 200



    try:

        with open(target, encoding="utf-8", errors="replace") as f:

            lines = []

            for i, line in enumerate(f):

                if i >= lines_n:

                    break

                lines.append(line.rstrip("\n"))

    except OSError as e:

        return f"📄 Помилка читання: {e}"



    body = "\n".join(lines[:lines_n])

    out = [f"📄 {target}   ({human_size(size)})", ""]

    if size > max_bytes:

        out.append(f"   ⚠ файл великий — показано перші {lines_n} рядків\n")

    out.append(body if body.strip() else "   (файл порожній)")

    return "\n".join(out)







def read_desktop_entries():

    """Зібрати графічні програми (.desktop) без прихованих"""

    home = os.path.expanduser("~")

    dirs = [

        os.path.join(home, ".local/share/applications"),

        os.path.join(home, ".local/share/flatpak/exports/share/applications"),

        "/var/lib/flatpak/exports/share/applications",

        "/usr/local/share/applications",

        "/usr/share/applications",

    ]

    found = {}

    for base in dirs:

        if not os.path.isdir(base):

            continue

        try:

            files = sorted(os.listdir(base))

        except OSError:

            continue

        for fn in files:

            if not fn.endswith(".desktop"):

                continue

            path = os.path.join(base, fn)

            name = comment = exec_line = ""

            hidden = False

            try:

                with open(path, encoding="utf-8",

                          errors="ignore") as f:

                    in_entry = False

                    for line in f:

                        line = line.strip()

                        if line.startswith("[") and line.endswith("]"):

                            # ігноруємо секції на кшталт [Desktop Action ...]

                            in_entry = (line == "[Desktop Entry]")

                            continue

                        if not in_entry or not line:

                            continue

                        key, _, val = line.partition("=")

                        key, val = key.strip(), val.strip()

                        if key in ("NoDisplay", "Hidden"):

                            if val.lower() == "true":

                                hidden = True

                        elif key in ("Name[uk]", "Name[ua]"):

                            name = name or val

                        elif key == "Name":

                            name = name or val

                        elif key in ("Comment[uk]", "Comment[ua]"):

                            comment = comment or val

                        elif key == "Comment":

                            comment = comment or val

                        elif key == "Exec":

                            exec_line = val

            except OSError:

                continue

            if hidden or not name:

                continue

            key = name.lower()

            if key not in found:

                found[key] = {"name": name, "comment": comment,

                              "file": path, "exec": exec_line}

    return sorted(found.values(), key=lambda a: a["name"].lower())





# Відомі назви programs українською -> що шукати у системі

# Веб-застосунки: відкриваються у браузері, а не локально.

# Ключ — корінь слова, тому «музика», «музику», «музика онлайн» знайдуться.

WEB_APPS = (

    ("музик", "https://music.youtube.com", "YouTube Music"),

    ("мюз", "https://music.youtube.com", "YouTube Music"),

    ("music", "https://music.youtube.com", "YouTube Music"),

    ("ютуб", "https://www.youtube.com", "YouTube"),

    ("youtube", "https://www.youtube.com", "YouTube"),

)





def _web_app_url(text):

    """Назва веб-застосунку за фразою: («музика» -> YouTube Music)"""

    compact = re.sub(r"[^a-zа-яіїєґ0-9]+", "", (text or "").lower())

    if not compact or len(compact) < 3:

        return None

    for key, url, title in WEB_APPS:

        if key in compact:

            return url, title

    return None





_MUSIC_GENRES = (

    (("спокійн", "релакс", "чил", "чіл", "chill", "calm", "relax", "lofi", "лофі"),

     "спокійна музика"),

    (("енергійн", "спорт", "workout", "апбіт", "upbeat", "energetic", "energy"),

     "енергійна музика"),

    (("фокус", "концентрац", "focus", "для роботи", "робот"),

     "музика для концентрації"),

    (("сон", "сну", "засин", "sleep"),

     "музика для сну"),

)





def _is_music_request(text):

    compact = re.sub(r"[^a-zа-яіїєґ0-9]+", "", (text or "").lower())

    if not compact:

        return False

    return any(k in compact for k in (

        "музик", "мюз", "music", "youtubemusic",

    ))





def _music_request_url(text):

    """URL для музичного запиту: сайт YT Music або пошук за жанром."""

    raw = (text or "").strip().lower()

    if not _is_music_request(raw):

        return None

    from urllib.parse import quote_plus

    for keys, query in _MUSIC_GENRES:

        if any(k in raw for k in keys):

            return "https://music.youtube.com/search?q=" + quote_plus(query)

    return "https://music.youtube.com"





def _is_music_url(url):

    try:

        from urllib.parse import urlparse

        host = (urlparse(str(url or "")).hostname or "").lower()

    except Exception:

        host = str(url or "").lower()

    return host == "music.youtube.com" or host.endswith(".music.youtube.com")





PROGRAM_ALIASES = {

    "майнкрафт": ["minecraft", "prismlauncher", "lutris", "heroic",

                  "bottles", "minetest", "minecraft-launcher"],

    "майнкраф": ["minecraft", "prismlauncher", "lutris"],

    "браузер": ["firefox", "brave", "chromium", "google-chrome", "vivaldi"],

    "пошта": ["thunderbird"],

    "калькулятор": ["gnome-calculator", "galculator", "kcalc", "qalculate"],

    "термінал": ["gnome-terminal", "konsole", "xterm", "tilix", "kitty",

                 "alacritty"],

    "файловий менеджер": ["nautilus", "thunar", "dolphin", "nemo", "pcmanfm"],

    "файловий менеджер": ["nautilus", "thunar", "dolphin", "nemo", "pcmanfm"],

    "текстовий редактор": ["gedit", "kate", "mousepad", "libreoffice"],

    "диспетчер задач": ["gnome-system-monitor", "ksysguard", "mate-system-monitor"],

    "скриншот": ["flameshot", "gnome-screenshot", "spectacle", "shutter",

                 "scrot"],

    "відеоредактор": ["kdenlive", "shotcut", "pitivi", "openshot"],

    "аудіоредактор": ["audacity", "ardour", "ocenaudio"],

    "архіватор": ["file-roller", "engrampa", "xarchiver"],

    "нотатки": ["xournalpp", "joplin", "obsidian", "simplenote"],

    "steam": ["steam"],

    "стім": ["steam"],

    "gimp": ["gimp"],

    "libreoffice": ["libreoffice"],

    "телеграм": ["telegram", "telegram-desktop"],

    "телегра": ["telegram", "telegram-desktop"],

    "дискорд": ["discord"],

    # Whisper часто пише назви транслітерацією («диссортик»)

    "диссорд": ["discord"],

    "диссортик": ["discord"],

    "дискордi": ["discord"],

    "дс": ["discord"],

}





def _norm(text):

    """Нормалізація назви: прибираємо пробіли, дефіси, підкреслення.



    Обов'язково враховуємо юнікод (\\w), інакше кирилиця обрізається

    до порожнього рядка, а '' in '' — істина для будь-якої назви.

    """

    value = re.sub(r"[^\w]+", "", (text or "").lower(), flags=re.UNICODE)

    return value or (text or "").strip().lower()





def find_program(name):

    """Знайти, чим запустити програму.



    Повертає dict {name, launch, how} або None, якщо нічого не знайдено.

    """

    raw = (name or "").strip().strip('"').strip()

    if not raw:

        return None

    key = raw.lower()



    def result(launch, how, title=None):

        return {"name": title or raw, "launch": launch, "how": how}



    # 1) відомі синоніми (українська назва -> конкретна програма)

    candidates = PROGRAM_ALIASES.get(key)

    if candidates is None:

        for alias, values in PROGRAM_ALIASES.items():

            if alias in key:

                candidates = values

                break

    if candidates:

        for cand in candidates:

            found = _find_program_exact(cand)

            if found:

                return found

        # синонім є, але програми не встановлено -> не підміняємо нічим



    # 2) прямий запуск у PATH

    return _find_program_exact(raw)





_FLATPAK_CACHE = None

_SNAP_CACHE = None





def _flatpak_app_ids():

    """Список реально встановлених flatpak-застосунків (з кешем)"""

    global _FLATPAK_CACHE

    if _FLATPAK_CACHE is not None:

        return _FLATPAK_CACHE

    ids = set()

    if shutil.which("flatpak"):

        try:

            res = subprocess.run(

                ["flatpak", "list", "--app", "--columns=application"],

                capture_output=True, text=True, timeout=30)

            ids = {l.strip().lower() for l in res.stdout.splitlines() if l.strip()}

        except Exception:

            ids = set()

    _FLATPAK_CACHE = ids

    return ids





def _snap_names():

    """Список реально встановлених snap-пакетів (з кешем)"""

    global _SNAP_CACHE

    if _SNAP_CACHE is not None:

        return _SNAP_CACHE

    names = set()

    if shutil.which("snap"):

        try:

            res = subprocess.run(["snap", "list"], capture_output=True,

                                 text=True, timeout=30)

            for line in res.stdout.splitlines()[1:]:

                parts = line.split()

                if parts:

                    names.add(parts[0].lower())

        except Exception:

            names = set()

    _SNAP_CACHE = names

    return names





def _name_for_binary(binary):

    """Гарна назва програми для виконуваного файлу (через .desktop)."""

    base = os.path.basename(binary or "")

    if not base:

        return None



    # 1) прямий збіг за іменем файлу: steam.desktop -> «Steam»

    for app in read_desktop_entries():

        file_name = os.path.basename(app.get("file", ""))

        base_name = (file_name[:-8] if file_name.endswith(".desktop")

                     else file_name)

        if _norm(base_name) == _norm(base):

            return app["name"]



    # 2) за Exec — але тільки якщо це не гра (ігри часто запускаються

    #    тим самим лаунчером, наприклад Exec=steam run ...)

    fallback = None

    for app in read_desktop_entries():

        launch = _launch_from_desktop(app)

        if not launch or not launch[0]:

            continue

        first = os.path.basename(launch[0])

        if first != base and _norm(first) != _norm(base):

            continue

        lowered = app["name"].lower()

        if any(k in lowered for k in (";game;", "game")):

            continue

        return app["name"]

    return fallback





def _find_program_exact(raw):

    """Пошук конкретної назви: PATH -> .desktop -> flatpak/snap"""

    if not raw:

        return None

    raw = raw.strip().strip('"')



    # виконуваний файл у PATH

    path = shutil.which(raw)

    if path:

        return {"name": _name_for_binary(path) or raw,

                "launch": [path], "how": "Виконуваний файл",

                "path": path}



    lowered = raw.lower()

    norm_q = _norm(raw)

    for app in read_desktop_entries():

        file_name = os.path.basename(app.get("file", ""))

        base_name = (file_name[:-8] if file_name.endswith(".desktop")

                     else file_name)

        name_l = app["name"].lower()

        base_l = base_name.lower()



        # прямий збіг за назвою або за іменем файлу

        exact = lowered in (name_l, base_l)

        if norm_q and not exact:

            exact = norm_q in (_norm(app["name"]), _norm(base_name))

        # «brave» має знайти brave-browser.desktop

        prefix = len(lowered) >= 3 and (base_l.startswith(lowered)

                                        or name_l.startswith(lowered))

        if not (exact or prefix):

            continue

        launch = _launch_from_desktop(app)

        if launch:

            return {"name": app["name"], "launch": launch,

                    "how": "Застосунок (.desktop)"}



    # flatpak / snap — тільки якщо реально встановлені

    flatpaks = _flatpak_app_ids()

    if lowered in flatpaks:

        return {"name": raw, "launch": ["flatpak", "run", lowered],

                "how": "Flatpak"}

    for app_id in flatpaks:  # збіг за останньою частиною id: firefox -> org.mozilla.firefox

        if app_id.rsplit(".", 1)[-1] == lowered:

            return {"name": app_id, "launch": ["flatpak", "run", app_id],

                    "how": "Flatpak"}



    snaps = _snap_names()

    if lowered in snaps:

        return {"name": raw, "launch": ["snap", "run", lowered],

                "how": "Snap"}



    # близькі збіги серед встановлених — лише з високою впевненістю,

    # інакше краще нічого не знайдено, ніж підставити не те

    if len(lowered) >= 4:

        names = [a["name"] for a in read_desktop_entries()]

        close = difflib.get_close_matches(lowered, [n.lower() for n in names],

                                          n=2, cutoff=0.86)

        if close:

            for app in read_desktop_entries():

                if app["name"].lower() in close:

                    launch = _launch_from_desktop(app)

                    if launch:

                        return {"name": app["name"], "launch": launch,

                                "how": f"Схоже на «{raw}»"}

    return None





def _launch_from_desktop(app):

    """Побудувати команду запуску з Exec= .desktop-файлу"""

    exec_line = (app.get("exec") or "").strip()

    if not exec_line:

        return None

    # прибираємо службові поля %f %u %U %i тощо

    exec_line = re.sub(r"\s%[fFuUiddDnNickvm]", "", exec_line)

    try:

        parts = shlex.split(exec_line)

    except ValueError:

        return None

    return parts or None





CMD_RESTART_RE = re.compile(

    r"(?:пере\s*запусти|перезапусти|рестартни|запусти\s+заново|"

    r"пере\s*завантаж)\s+"

    r"(?:програм\w*|застосун\w*|гру|ігру|гра|додат\w*)?\s*"

    r"([^\n!?]+)$", re.I)

# «закрий X» / «вимкни X»

CMD_STOP_RE = re.compile(

    r"(?:закрий|вимкни|зупини|заверши)\s+"

    r"(?:програм\w*|застосун\w*|гру|ігру|гра|додат\w*)?\s*"

    r"([^\n!?]+)$", re.I)

# Фрази-винятки: це функції Алекс, а не програми для запуску

NOT_A_PROGRAM = ("нотатк", "спис", "нагад", "календар", "чат", "команд",

                 "налашт", "файл", "теку", "папк", "систем", "диск",

                 "процес", "завантаж", "пошта")



# Назви програм, у яких корінь з NOT_A_PROGRAM — лише збіг у слові:

# «диск» (системний диск, диспетчер задач) всередині «дискорд».

# Таке слово — точно програма, тому функцією Алекс його не вважаємо.

NOT_A_PROGRAM_EXCEPT = ("дискорд", "диссорд", "диссортик", "discord",

                        "дискордi")





def _looks_like_function(text):

    """Чи фраза — це функція Алекс, а не назва програми для запуску.



    Корінь шукаємо як підрядок, бо українською закінчення різні

    («завантаження», «нотатки», «диски»). Тому «диск» з пастки на

    функції всередині «дискорд» — це збіг у слові, а не функція;

    такі винятки перелічені в NOT_A_PROGRAM_EXCEPT.

    """

    low = (text or "").strip().lower()

    if not low:

        return True

    if low.startswith(NOT_A_PROGRAM_EXCEPT):

        return False

    return any(k in low for k in NOT_A_PROGRAM)





def resolve_bare_program(text):

    """Фраза без дієслова («майнкрафт», «музика») -> що відкривати, або None.



    Тільки короткий запис (1–2 слова) і точний збіг, щоб не перехоплювати

    звичайні питання («погода», «дякую») — вони мають піти в ШІ.

    """

    raw = _clean_arg(text).strip()

    if not raw or raw.endswith("?") or "!" in raw:

        return None

    if len(raw.split()) > 2:

        return None

    if _looks_like_function(raw):

        return None

    if _web_app_url(raw):

        return raw

    return raw if find_program(raw) else None





def _window_snapshot():

    """Знімок вікон X11: {(id, WM_CLASS, заголовок)}.



    Порівнюємо до/після запуску, щоб зрозуміти: вікно реально з'явилось

    чи програма мовчки завершилась. Порожня множина = перевірити не вдалося.

    """

    if shutil.which("wmctrl"):

        try:

            # -x додає WM_CLASS: він не залежить від мови вікна

            res = subprocess.run(["wmctrl", "-lx"], capture_output=True,

                                 text=True, timeout=4)

            if res.returncode == 0:

                windows = set()

                for line in res.stdout.splitlines():

                    parts = line.split(None, 4)

                    if len(parts) < 4:

                        continue

                    title = parts[4] if len(parts) > 4 else ""

                    windows.add((parts[0], parts[2], title))

                if windows:

                    return windows

        except (OSError, subprocess.SubprocessError):

            pass

    if shutil.which("xdotool"):

        try:

            res = subprocess.run(["xdotool", "search", "--name", "."],

                                 capture_output=True, text=True, timeout=4)

            if res.returncode == 0:

                return {(line.strip(), "", "") for line in

                        res.stdout.splitlines() if line.strip()}

        except (OSError, subprocess.SubprocessError):

            pass

    return set()





def _program_tokens(argv):

    """Токени для пошуку процесів — лише найспецифічніші.



    «PrismLauncher-Linux-x86_64.AppImage» -> {'prismlauncher',

    'prismlauncherlinuxx8664'}

    «/usr/bin/gnome-calculator» -> {'calculator', 'gnomecalculator'}



    Короткі узагальнені шматки («linux», «x86») відкидаємо, інакше

    «перезапусти» вбила б не ті програми.

    """

    tokens = set()

    base = os.path.basename((argv[0] if argv else "")).strip()

    base = re.sub(r"\.(AppImage|appimage|sh|bin|py|exe)$", "", base, flags=re.I)

    parts = [p for p in re.split(r"[^A-Za-z0-9а-яА-Яіїєґ]+", base) if p]

    if parts:

        # найдовше слово — найінформативніше («prismlauncher», «calculator»)

        longest = max(parts, key=len)

        if len(longest) >= 4:

            tokens.add(longest.lower())

    stem = re.sub(r"[^a-z0-9а-яіїєґ]+", "", base.lower())

    if len(stem) >= 8:

        tokens.add(stem)

    return tokens





def _iter_processes():

    """(pid, cmdline) для всіх процесів, крім нашого власного"""

    me = os.getpid()

    for entry in os.listdir("/proc"):

        if not entry.isdigit():

            continue

        pid = int(entry)

        if pid == me:

            continue

        try:

            with open(f"/proc/{pid}/cmdline", "rb") as f:

                data = f.read()

        except OSError:

            continue

        if not data:

            continue          # ядро, kworker — без cmdline

        yield pid, data.replace(b"\0", b" ").decode("utf-8", "replace").strip()





def _proc_exe_name(pid):

    """Ім'я виконуваного файлу процесу (/proc/PID/exe), "" якщо недоступно"""

    try:

        return os.path.basename(os.readlink(f"/proc/{pid}/exe")).lower()

    except OSError:

        return ""





def _name_matches(name, target, keys):

    """Чи це ім'я — та сама програма"""

    if not name or len(name) < 4:

        return False

    if name == target:

        return True

    return any(name.startswith(k) for k in keys if len(k) >= 5)





def _find_running(argv, exclude=()):

    """PID-и вже запущених процесів тієї ж програми.



    Дивимось на виконуваний файл (/proc/PID/exe), а не на весь командний

    рядок: інакше «калькулятор» у тексті відкритого термінала видавався б

    за запущену програму.

    """

    keys = _program_tokens(argv)

    if not argv:

        return []

    target = os.path.basename(argv[0]).lower()

    exclude = set(exclude or ())

    found = []

    for pid, cmdline in _iter_processes():

        if pid in exclude:

            continue

        names = [_proc_exe_name(pid)]

        # перший аргумент — для обгорток виду «bash /usr/bin/steam.sh»

        parts = cmdline.split()

        if parts:

            names.append(os.path.basename(parts[0]).lower())

        if any(_name_matches(n, target, keys) for n in names):

            found.append(pid)

    return found





def _compact(text):

    """«Prism Launcher» -> «prismlauncher»"""

    return re.sub(r"[^a-z0-9а-яіїєґ]+", "", (text or "").lower())





GENERIC_NAME_WORDS = ("linux", "x86", "x64", "appimage", "gnu", "amd64",

                      "appimage", "bin", "usr", "home", "games", "opt")





def _window_keys(argv):

    """Ключі, за якими вікно шукається для програми.



    «PrismLauncher-Linux-x86_64.AppImage» -> {'prismlauncherlinuxx8664',

    'prismlauncher'} — узагальнені шматки («linux») відкидаємо.

    """

    base = os.path.basename((argv[0] if argv else "")).strip()

    base = re.sub(r"\.(AppImage|appimage|sh|bin|py|exe)$", "", base, flags=re.I)

    keys = set()

    whole = _compact(base)

    if len(whole) >= 4:

        keys.add(whole)

    for part in re.split(r"[^A-Za-z0-9а-яА-Яіїєґ]+", base):

        part = part.lower()

        if len(part) >= 4 and part not in GENERIC_NAME_WORDS:

            keys.add(part)

    return keys





def _window_matches(title, argv, wm_class=""):

    """Чи належить вікно (за WM_CLASS або заголовком) цій програмі.



    WM_CLASS — надійний: він не змінюється разом із заголовком, тому

    збіг за ним дозволяємо будь-де. Заголовок же довільний: вікно

    терміналу «OC | Discord: запуск і розгортання» містить слово

    «Discord», і старе правило «ключ є підрядком заголовка» вважало б

    таке вікно вікном Discord — ми б піднімали не те вікно.

    Тому за заголовком збігаємось лише коли назва програми стоїть

    на початку: «Minecraft Launcher», «Discord», «Steam Console».

    """

    keys = _window_keys(argv)

    if not keys:

        return False



    class_compact = _compact(wm_class)

    if len(class_compact) >= 4:

        for key in keys:

            if key in class_compact:

                return True



    title_compact = _compact(title)

    if len(title_compact) >= 4:

        for key in keys:

            if title_compact == key or title_compact.startswith(key):

                return True

    return False





def _raise_window(argv):

    """Підняти вже відкрите вікно програми на екран. True — вдалося.



    Steam, Discord та інші «довгожителі» часто лишаються у треї: нове

    вікно не створюється, а старе треба просто показати.

    """

    matches = [win for win in sorted(_window_snapshot())

               if _window_matches(win[2], argv, win[1])]

    if not matches:

        return False



    if shutil.which("wmctrl"):

        for wid, _wm_class, _title in matches:

            # -i — за id вікна; спершу знімаємо «згорнуто» (hidden),

            # бо на деяких WM -a поверх згорнутого вікна лишається

            # активним, але невидимим.

            try:

                subprocess.run(["wmctrl", "-i", "-r", wid, "-b",

                                "remove,hidden"],

                               capture_output=True, timeout=4)

                res = subprocess.run(["wmctrl", "-i", "-a", wid],

                                     capture_output=True, timeout=4)

            except (OSError, subprocess.SubprocessError):

                return False

            if res.returncode == 0:

                return True

        return False



    if shutil.which("xdotool"):

        for wid, _wm_class, _title in matches:

            try:

                res = subprocess.run(

                    ["xdotool", "windowactivate", "--sync", wid],

                    capture_output=True, timeout=6)

            except (OSError, subprocess.SubprocessError):

                return False

            if res.returncode == 0:

                return True

    return False





# Скільки разів перевіряти, чи програма показала вікно після

# перезапуску з трею. Discord під навантаженням показує вікно не

# миттєво, тому однієї перевірки через 2.5 с бракує.

TRAY_RESTORE_TRIES = 4





def _gdbus(args, timeout=6):

    """Виклик gdbus на сесійній шині. Повертає stdout або None."""

    if not shutil.which("gdbus"):

        return None

    try:

        res = subprocess.run(["gdbus", "call", "--session"] + args,

                             capture_output=True, text=True, timeout=timeout)

    except (OSError, subprocess.SubprocessError):

        return None

    return res.stdout if res.returncode == 0 else None


def _mpris_players():
    """Активні MPRIS-плеєри (браузери, VLC, mpv тощо)."""
    names = _gdbus(["--dest", "org.freedesktop.DBus",
                    "--object-path", "/org/freedesktop/DBus",
                    "--method", "org.freedesktop.DBus.ListNames"])
    if not names:
        return []
    return [n for n in re.findall(r"'([^']+)'", names)
            if n.startswith("org.mpris.MediaPlayer2.")]


def _mpris_status(name):
    out = _gdbus(["--dest", name,
                  "--object-path", "/org/mpris/MediaPlayer2",
                  "--method", "org.freedesktop.DBus.Properties.Get",
                  "org.mpris.MediaPlayer2.Player", "PlaybackStatus"])
    out = out or ""
    for state in ("Playing", "Paused", "Stopped"):
        if state in out:
            return state
    return ""


def _mpris_command(name, command):
    return _gdbus(["--dest", name,
                   "--object-path", "/org/mpris/MediaPlayer2",
                   "--method", "org.mpris.MediaPlayer2.Player." + command]) is not None


def _pause_playing_media():
    """Поставити на паузу відео/музику. Повернути список, хто грав."""
    paused = []
    for name in _mpris_players():
        try:
            if _mpris_status(name) == "Playing" and _mpris_command(name, "Pause"):
                paused.append(name)
        except Exception as exc:
            log.debug("mpris pause %s: %s", name, exc)
    return paused


def _resume_paused_media(names):
    """Відновити лише ті плеєри, які досі на паузі."""
    for name in names or []:
        try:
            if _mpris_status(name) == "Paused":
                _mpris_command(name, "Play")
        except Exception as exc:
            log.debug("mpris play %s: %s", name, exc)


def _sink_inputs():
    """Список активних потоків виводу: [{index, volume, app}]."""
    out = _run_output(["pactl", "list", "sink-inputs"], timeout=5)
    result = []
    current = None
    for line in (out or "").splitlines():
        match = re.match(r"Sink Input #(\d+)", line.strip())
        if match:
            current = {"index": match.group(1), "volume": None, "app": ""}
            result.append(current)
            continue
        if current is None:
            continue
        stripped = line.strip()
        if (stripped.startswith("application.name")
                or stripped.startswith("application.process.binary")):
            current["app"] += " " + stripped
        if current["volume"] is None:
            match = re.search(r"Volume:.*?(\d+)%", stripped)
            if match:
                current["volume"] = int(match.group(1))
    return result


def _duck_sink_inputs(percent=20):
    """Приглушити вже активні потоки (Discord/Telegram/музику тощо).

    Новий потік нагадування створюється вже після приглушення, тому
    звучить на повну гучність. Повертає мапу index -> попередній обсяг.
    """
    saved = {}
    if not shutil.which("pactl"):
        return saved
    for item in _sink_inputs():
        volume = item.get("volume")
        index = item.get("index")
        if not index or volume is None or volume <= percent:
            continue
        if _run_ok(["pactl", "set-sink-input-volume", index,
                    "%d%%" % percent], timeout=3):
            saved[index] = volume
    return saved


def _restore_sink_inputs(saved):
    if not shutil.which("pactl"):
        return
    for index, volume in (saved or {}).items():
        _run_ok(["pactl", "set-sink-input-volume", str(index),
                 "%d%%" % int(volume)], timeout=3)





def _tray_items():

    """Список іконок у треї: [(bus_name, object_path), ...].



    Реєструє їх org.kde.StatusNotifierWatcher (панель Cinnamon, KDE,

    XFCE, GNOME з розширенням). Якщо трей не на DBus — порожній список.

    """

    out = _gdbus(["--dest", "org.kde.StatusNotifierWatcher",

                  "--object-path", "/StatusNotifierWatcher", "--method",

                  "org.freedesktop.DBus.Properties.Get",

                  "org.kde.StatusNotifierWatcher",

                  "RegisteredStatusNotifierItems"])

    if not out:

        return []

    items = []

    for name in re.findall(r"'([^']+)'", out):

        # записи вигляду «:1.111/StatusNotifierItem»

        # або «org.kde.StatusNotifierItem-2030-2/StatusNotifierItem»

        dest, sep, path = name.rpartition("/")

        if not sep:

            continue

        # власна іконка програми нам не потрібна — вона в NamingOwner

        items.append((dest, "/" + path))

    return items





def _tray_item_matches(dest, path, keys):

    """Чи іконка в треї належить програмі з такими ключами.



    Дивимось Id і Title: Discord, наприклад, має Id «discord_status_icon_1»

    і порожній Title.

    """

    own_pid = str(os.getpid())

    if f"StatusNotifierItem-{own_pid}-" in dest or \
            f"StatusNotifierItem{own_pid}" in path:

        return False                      # наша власна іконка



    for prop in ("Id", "Title"):

        out = _gdbus(["--dest", dest, "--object-path", path, "--method",

                      "org.freedesktop.DBus.Properties.Get",

                      "org.kde.StatusNotifierItem", prop])

        if not out:

            continue

        compact = _compact(" ".join(re.findall(r"'([^']*)'", out)))

        if len(compact) < 4:

            continue

        for key in keys:

            if key in compact:

                return True

    return False





def _activate_tray_icon(argv):

    """Натиснути іконку програми в треї. True — програма отримала команду.



    Це і є «розгорнути з трею»: та сама дія, що й клік мишкою по іконці.

    Працює навіть тоді, коли програма знищила вікно (Discord 1.0.162

    ігнорує повторний запуск, але натискання іконки показує вікно).

    """

    keys = _window_keys(argv) or _program_tokens(argv)

    keys = {k for k in keys if len(k) >= 4 and k not in GENERIC_NAME_WORDS}

    if not keys:

        return False

    for dest, path in _tray_items():

        if not _tray_item_matches(dest, path, keys):

            continue

        out = _gdbus(["--dest", dest, "--object-path", path, "--method",

                      "org.kde.StatusNotifierItem.Activate", "0", "0"])

        if out is not None:

            return True

    return False





def _relaunch_for_tray(argv):

    """Повторно запустити вже працюючу програму, щоб вона підняла вікно.



    Discord, Telegram та інші Electron-хости при згортанні в трей не

    зменшують вікно, а знищують його — знайти й підняти нема чого.

    Але вони тримають один екземпляр: повторний запуск того ж

    бінарника не створює другої копії, а лише активує наявне вікно.



    Повертає Popen або None, якщо запустити не вдалося.

    """

    if not argv:

        return None

    try:

        return subprocess.Popen(list(argv), stdout=subprocess.DEVNULL,

                                stderr=subprocess.DEVNULL)

    except (OSError, ValueError):

        return None





def _pids_text(pids):

    """PID-и у вигляді «123» або «123, 456»"""

    pids = list(pids or [])

    if not pids:

        return "—"

    shown = ", ".join(str(p) for p in pids[:4])

    return shown + (f" (+{len(pids) - 4})" if len(pids) > 4 else "")





def _proc_alive(pid):

    """Живий процес (zombie вже не вважається живим)"""

    try:

        with open(f"/proc/{pid}/stat") as f:

            fields = f.read().rsplit(")", 1)[-1].split()

        return bool(fields) and fields[0] != "Z"

    except (OSError, IndexError):

        return False





def _stop_running(argv, exclude=(), timeout=4.0):

    """Зупинити вже запущені процеси програми. Повертає список PID."""

    pids = _find_running(argv, exclude=exclude)

    for pid in pids:

        try:

            os.kill(pid, signal.SIGTERM)

        except (OSError, ProcessLookupError):

            continue

    deadline = time.time() + timeout

    while time.time() < deadline:

        if not any(_proc_alive(p) for p in pids):

            break

        time.sleep(0.2)

    for pid in pids:

        if _proc_alive(pid):

            try:

                os.kill(pid, signal.SIGKILL)

            except (OSError, ProcessLookupError):

                pass

    return pids





def _start_process(argv, name, how):

    """Запустити процес.



    stdout і stderr пишемо в тимчасовий файл (без ризику зависання на буфері),

    щоб потім показати, чому програма не відкрилась.

    """

    err_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8",

                                      errors="replace")

    windows_before = _window_snapshot()

    # важливо: список процесів саме ДО запуску, інакше нові процеси

    # програми (Steam запускає steam.sh -> steam -> steamwebhelper) будуть

    # прийняті за «вже працювали»

    pids_before = set(_find_running(argv))

    # програма вже відкрита — другого вікна/процесу не створюємо

    if pids_before:

        err_file.close()

        return {"ok": False, "proc": None, "name": name, "how": how,

                "detail": " ".join(argv), "argv": list(argv),

                "err_file": None, "windows_before": windows_before,

                "pids_before": pids_before, "already_running": True,

                "error": f"вже відкрита ({len(pids_before)} прц.)"}

    try:

        proc = subprocess.Popen(argv, stdout=err_file, stderr=err_file)

    except PermissionError:

        err_file.close()

        return {"ok": False, "proc": None, "name": name, "how": how,

                "detail": " ".join(argv), "err_file": None,

                "windows_before": windows_before, "pids_before": pids_before,

                "error": f"немає прав на запуск.\n"

                         f"   Виправ: chmod +x {argv[0]}"}

    except (OSError, ValueError) as e:

        err_file.close()

        return {"ok": False, "proc": None, "name": name, "how": how,

                "detail": " ".join(argv), "err_file": None,

                "windows_before": windows_before, "pids_before": pids_before,

                "error": str(e)}

    return {"ok": True, "proc": proc, "name": name, "how": how,

            "detail": " ".join(argv), "argv": list(argv), "err_file": err_file,

            "windows_before": windows_before, "pids_before": pids_before,

            "error": ""}





def launch_target(target):

    """Відкрити/запустити ціль: програму, файл, теку або сайт.



    Повертає словник: ok, proc, name, how, detail, error, hints.

    proc — щоб потім перевірити, чи програма не впала одразу.

    """

    raw = _clean_arg(target)

    if not raw:

        return {"ok": False, "error": "не вказано, що відкрити"}



    # 1) сайт

    if re.match(r"^(https?://|ftp://|www\.)", raw, re.I):

        url = raw if "://" in raw else "http://" + raw

        try:

            webbrowser.open(url)

            return {"ok": True, "proc": None, "name": url, "how": "Браузер",

                    "detail": url, "err_file": None, "error": ""}

        except Exception as e:

            return {"ok": False, "error": f"браузер: {e}"}



    # 1б) «відкрий браузер» — стандартний браузер системи

    if re.match(r"^(браузер|бровзер|browser|веб[- ]?оглядач)$", raw, re.I):

        try:

            webbrowser.open("about:blank")

            return {"ok": True, "proc": None, "name": "браузер",

                    "how": "Браузер за замовчуванням",

                    "detail": "about:blank", "err_file": None, "error": ""}

        except Exception as e:

            return {"ok": False, "error": f"браузер: {e}"}



    # 2) файл або тека, яка реально є

    path = expand_path(raw)

    if os.path.exists(path):

        if os.path.isdir(path):

            how, name = "Тека", path

        elif os.access(path, os.X_OK):

            how, name = "Виконуваний файл", os.path.basename(path)

        else:

            how, name = "Файл", os.path.basename(path)

        if how != "Виконуваний файл":

            if not shutil.which("xdg-open"):

                return {"ok": False, "error": "файловий менеджер не знайдено"}

            argv = ["xdg-open", path]

        else:

            argv = [path]

        return _start_process(argv, name, how)



    # 2б) веб-застосунок у браузері: «музика» -> YouTube Music

    web = _web_app_url(raw)

    if web:

        url, title = web

        try:

            webbrowser.open(url)

            return {"ok": True, "proc": None, "name": title,

                    "how": "Веб-застосунок", "detail": url, "argv": [],

                    "err_file": None, "windows_before": _window_snapshot(),

                    "error": ""}

        except Exception as e:

            return {"ok": False, "error": f"браузер: {e}"}



    # 3) програма за назвою: PATH -> .desktop -> flatpak/snap

    found = find_program(raw)

    if found is None:

        # «запусти steam -silent» — назва програми + аргументи

        try:

            parts = shlex.split(raw)

        except ValueError:

            parts = []

        if len(parts) > 1:

            found = find_program(parts[0])

            if found is not None:

                return _start_process(list(found["launch"]) + parts[1:],

                                      found["name"], found["how"])

        return {"ok": False, "error": "програму не знайдено",

                "hints": suggest_programs(raw)}

    return _start_process(list(found["launch"]), found["name"], found["how"])





def suggest_programs(name, limit=5):

    """Підказки схожих програм: і встановлених, і українських синонімів.



    «стиме» -> ['стім', 'Steam']

    """

    query = (name or "").strip().lower()

    if not query:

        return []



    installed = [a["name"] for a in read_desktop_entries()]

    pool = installed + list(PROGRAM_ALIASES.keys())

    close = difflib.get_close_matches(query, [p.lower() for p in pool],

                                      n=limit * 3, cutoff=0.6)



    out, seen = [], set()

    for item in close:

        titles = [item]

        values = PROGRAM_ALIASES.get(item)

        if values:

            for cand in values:

                found = find_program(cand)

                if found:

                    titles.append(found["name"])

                    break        # першої встановленої достатньо

        for title in titles:

            key = title.lower()

            if key not in seen:

                seen.add(key)

                out.append(title)

        if len(out) >= limit:

            break

    return out[:limit]





def sys_packages_counts():

    """Скільки пакетів встановлено з різних систем"""

    out = []

    if shutil.which("dpkg-query"):

        try:

            res = subprocess.run(["dpkg-query", "-W", "-f=${Package}\n"],

                                 capture_output=True, text=True, timeout=40)

            n = len([l for l in res.stdout.splitlines() if l.strip()])

            if n:

                out.append(("Пакети apt", n))

        except Exception:

            pass

    if shutil.which("snap"):

        try:

            res = subprocess.run(["snap", "list"], capture_output=True,

                                 text=True, timeout=30)

            n = len([l for l in res.stdout.splitlines()[1:] if l.strip()])

            if n:

                out.append(("Snap", n))

        except Exception:

            pass

    if shutil.which("flatpak"):

        try:

            res = subprocess.run(

                ["flatpak", "list", "--app", "--columns=application"],

                capture_output=True, text=True, timeout=40)

            n = len([l for l in res.stdout.splitlines() if l.strip()])

            if n:

                out.append(("Flatpak", n))

        except Exception:

            pass

    return out





def sys_apps(limit=40):

    """Встановлені програми"""

    try:

        limit = max(1, min(int(str(limit).strip() or 40), 500))

    except (TypeError, ValueError):

        limit = 40

    apps = read_desktop_entries()

    lines = [f"📦 Графічних програм: {len(apps)}"]

    shown = apps[:limit]

    for a in shown:

        if a["comment"]:

            lines.append(f"   • {a['name']} — {a['comment']}")

        else:

            lines.append(f"   • {a['name']}")

    if len(apps) > limit:

        lines.append(f"   ... і ще {len(apps) - limit} (показано перші {limit})")



    counts = sys_packages_counts()

    if counts:

        lines.append("")

        lines.append("📦 Системних пакетів:")

        for name, n in counts:

            lines.append(f"   • {name}: {n}")



    line = ("📦 Повний список — блок «Встановлені програми» "

            "на вкладці ⚡ Команди" if len(apps) > limit else

            "📦 Повний список — вкладка ⚡ Команди, блок «Встановлені програми»")

    lines.append("")

    lines.append(line)

    return "\n".join(lines)





# Команди взаємодії з ПК у чаті.

# Тригери мають бути явними, інакше звичайні питання

# («де знаходиться Конституція?», «як прискорити завантаження?»)

# перехоплювались би і не дійшли б до ШІ.

CMD_OPENAPP_RE = re.compile(

    r"(?:додай|створи|зроби|збережи|напиши)\s+команд\w*\s*"

    r"(?:(?:на\s+|для\s+)?(?:відкриття|запуску|запуст\w*|відкрит\w*)\s*)?"

    r"(?:(?:програм\w*|застосунк\w*|софт)\s*[:—-]?\s*)?"

    r"([^\n!?]+)$", re.I)

# «відкрий майнкрафт», «запусти програму steam», «увімкни світло» тощо.

# Винятки (файл/теку/текст/нотатка/список/шлях) — це вже інші команди.

CMD_LAUNCH_RE = re.compile(

    r"(?:відкрий|відкривай|відкрити|запусти|запустити|запускай|включи|"

    r"увімкни|увімкнути|можеш\s+відкрити|можеш\s+запустити|зроби)\s+"

    r"(?!(?:файл\w*|те[кк]\w*|папк\w*|текст\w*|вміст\w*|нотатк\w*|"

    r"спис\w*|шлях\w*|каталог\w*|директор\w*)\b)"

    r"(?:програм\w*|застосун\w*|софт\w*|гру|ігру|гра|додат\w*|сайт|"

    r"сторінк\w*|проєкт\w*)?\s*"

    r"([^\n!?]+)$", re.I)

# Запит-порада, а не замовлення: «Дай команду для консолі…», «яка команда

# підійде…». З такого тексту ШІ не має створювати макрос — треба відповісти.

ADVICE_QUESTION_RE = re.compile(

    r"\?"

    r"|^\s*(як|яка|який|які|що|чому|чого|де|коли|скільки|напиши|дай|дайте|"

    r"підкажи|порадь)\b"

    r"|\b(дай|дайте|напиши|підкажи|порадь|запропонуй)\s+(мені\s+)?"

    r"(як|що|яка|який|які)\b",

    re.I,

)

SYS_READ_RE = re.compile(

    r"(?:(?:прочитай|покажи|відкрий)\s+(?:вміст\s+)?"

    r"(?:файл\w*|теку\w*|текст\w*)\s*[:—-]?\s*(.+)|"

    r"що\s+(?:у|в)\s+файлі\s+(\S+)|"

    r"вміст\s+файлу\s+(\S+))\s*$", re.I)

SYS_APPS_RE = re.compile(

    r"(як\w*\s+(прог|програм|застосунк)\w*\s+(в|у)\s+мене.{0,25}встановлен|"

    r"як\w*\s+(прог|програм|застосунк)\w*.{0,25}встановлен|"

    r"встановлен\w*\s+(прог|програм|застосунк)\w*|"

    r"(покажи|позови|перелік)\s+(прог|програм|застосунк)\w*|"

    r"список\s+(прог|програм|застосунк)\w*|"

    r"що\s+встановлен\w*\s+(прог|програм|застосунк)\w*|"

    r"які\s+(прог|програм|застосунк|софт)\w*\s+(в|у)\s+мене|"

    r"як(ий|і)\s+(прог|програм|застосунк|софт)\w*\s+"

    r"(встановлен|є|стоїть|в\s+мене))", re.I)

SYS_PATH_RE = re.compile(

    r"(перевір\w*\s+шлях|шлях\s+до\s+\S+|"

    r"чи\s+існує\s+(?:файл|тека|шлях|каталог|директорія)|"

    r"де\s+знаходиться\s+(?:файл|тека|каталог|папка)|"

    r"перевір\w*\s+(?:файл|теку|каталог|папку)|"

    r"розкажи\s+про\s+(?:теку|цей\s+файл|цю\s+теку))", re.I)

SYS_DOWNLOAD_RE = re.compile(

    r"(що\s+скачано|що\s+завантажується|активн\w*\s+завантажен\w+|"

    r"незавершен\w*\s+завантажен\w+|"

    r"(?:список|статус|стан)\s+завантажен\w*|завантаження\s+які)", re.I)

SYS_INFO_RE = re.compile(

    r"(стан\s+системи|інформація\s+про\s+систему|статистика\s+системи|"

    r"що\s+в\s+системі|завантаження\s+процесор[аи]|"

    r"скільки\s+(?:оперативки|пам[’']?яті|раму))", re.I)

SYS_PROC_RE = re.compile(

    r"(топ\s+процесів|процеси\s+(?:на\s+пк|за\s+пам|за\s+cpu)|"

    r"хто\s+їсть\s+у\s+процесах)", re.I)

SYS_DISK_RE = re.compile(

    r"(диски|дисків|дисках|диску|місц\w*\s+на\s+диск\w*|"

    r"вільн\w*\s+місц\w*|скільки\s+місц\w*)", re.I)

SYS_IP_RE = re.compile(

    r"(моя\s+ip|ip[- ]?адрес\w*|(?:яка|який)\s+(?:в|у)\s+мене\s+ip|"

    r"адрес\w*\s+комп'ютер\w*)", re.I)

SYS_SEARCH_RE = re.compile(

    r"(?:(?:знайди|пошукай)\s+файл\w*\s*[:—-]?\s*(.+)|"

    r"де\s+(?:є|знайд\w+)\s+файл\w*\s+(\S+)|"

    r"пошук\s+файл\w*\s*[:—-]?\s*(.+))\s*$", re.I)



# Команди керування нотатками з чату

NOTE_CREATE_RE = re.compile(

    r"(додай|додамо|створи|створимо|зроби|зробимо|запиши|занотуй|занотуймо|внеси)"

    r"\s+(нову\s+|нові\s+|ще\s+)?нотатк\w*", re.I)

NOTE_LIST_RE = re.compile(

    r"(покажи|показати|список|перелік|які|скільки)[^.!?]{0,30}нотатк", re.I)

NOTE_DELETE_RE = re.compile(

    r"(видали|видаліть|прибери|знеси|очисти|видали)[^.!?]{0,30}нотатк", re.I)





# Команди керування списками з чату

LIST_TRIGGER_RE = re.compile(

    r"(додай|додамо|створи|создай|зроби|зробимо|закріпи|закріп|відкрий|"

    r"покажи|показати|видали|знеси|прибери|перейменуй)"

    r"[^.!?]{0,40}спис", re.I)

LIST_SHOW_ALL_RE = re.compile(

    r"(покажи|показати|які|скільки)\s+(мені\s+)?(усі\s+|всі\s+)?спис\w*", re.I)

LIST_DELETE_RE = re.compile(

    r"(видали|видаліть|знеси|прибери|очисти)[^.!?]{0,40}спис", re.I)

LIST_PIN_RE = re.compile(

    r"(закріпи|закріп|зафіксуй)[^.!?]{0,40}спис", re.I)

LIST_OPEN_RE = re.compile(

    r"(відкрий|показати|покажи|активуй)[^.!?]{0,40}спис", re.I)

LIST_CREATE_RE = re.compile(

    r"(додай|додамо|створи|создай|зроби|зробимо|заведи|підготуй|зробимо)"

    r"\s+((новий|окремий|інший|другий)\s+)?спис\w*", re.I)

# «додай в список X ...» — додавання завдань у наявний список

LIST_ADD_RE = re.compile(

    r"(додай|запиши|занотуй|поклади|покладіть)\s+(в|у|до)\s+спис\w*", re.I)





# Агентські інструменти живуть окремо (agent_tools.py), щоб їх можна було

# перевіряти без Qt. Тут лише віддаємо їм реалізацію з цього файлу.

at_tools.bind(

    sys_info=sys_info,

    sys_disk=sys_disk,

    sys_processes=sys_processes,

    sys_ip=sys_ip,

    sys_search=sys_search,

    sys_shell=sys_shell,

    sys_read_file=sys_read_file,

    sys_path_info=sys_path_info,

    sys_apps=sys_apps,

    sys_downloads=sys_downloads,

    sys_packages_counts=sys_packages_counts,

)





class NotesStore:

    """Сховище нотаток — спільне для вікна і чату"""



    @staticmethod

    def load():

        s = QSettings("ShitChat", "Notes")

        try:

            data = json.loads(s.value("items", "[]"))

        except Exception:

            data = []

        return [n for n in data if isinstance(n, dict) and n.get("text")]



    @staticmethod

    def save(notes):

        s = QSettings("ShitChat", "Notes")

        s.setValue("items", json.dumps(notes, ensure_ascii=False))

        s.sync()



    @staticmethod

    def add(text):

        notes = NotesStore.load()

        note = {"id": uuid.uuid4().hex, "text": text, "ts": time.time()}

        notes.append(note)

        NotesStore.save(notes)

        return note



    @staticmethod

    def find(notes, note_id):

        for n in notes:

            if n.get("id") == note_id:

                return n

        return None





class ListsStore:

    """Сховище списків і завдань у списках"""



    @staticmethod

    def load():

        s = QSettings("ShitChat", "Lists")

        try:

            data = json.loads(s.value("data", "{}"))

        except Exception:

            data = {}

        if not isinstance(data, dict):

            data = {}

        data.setdefault("lists", [])

        return data



    @staticmethod

    def save(data):

        s = QSettings("ShitChat", "Lists")

        s.setValue("data", json.dumps(data, ensure_ascii=False))

        s.sync()



    @staticmethod

    def create(data, name):

        lst = {"id": uuid.uuid4().hex, "name": name, "tasks": [],

               "created": time.time()}

        data["lists"].append(lst)

        return lst



    @staticmethod

    def find(data, list_id):

        for lst in data.get("lists", []):

            if lst.get("id") == list_id:

                return lst

        return None



    @staticmethod

    def remove(data, list_id):

        data["lists"] = [l for l in data.get("lists", [])

                         if l.get("id") != list_id]



    @staticmethod

    def add_task(lst, text):

        lst["tasks"].append({"id": uuid.uuid4().hex, "text": text,

                             "done": False, "created": time.time()})



    @staticmethod

    def find_task(lst, task_id):

        for t in lst.get("tasks", []):

            if t.get("id") == task_id:

                return t

        return None



    @staticmethod

    def remove_task(lst, task_id):

        lst["tasks"] = [t for t in lst.get("tasks", [])

                        if t.get("id") != task_id]





class ListWindow(QWidget):

    """Невелике закріплене вікно зі списком завдань-галочок"""



    def __init__(self, list_id, main_window=None):

        super().__init__(None)

        self.mw = main_window

        self.list_id = list_id

        self._drag_pos = None

        self.data = ListsStore.load()



        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)

        self.setStyleSheet(POPUP_STYLE + """

            QLabel { font-family: 'Courier New'; }

            QCheckBox { font-family: 'Courier New'; font-size: 13px; spacing: 7px; padding: 3px; }

            QCheckBox::indicator { width: 15px; height: 15px; border-radius: 3px; }

            QScrollArea { border: none; background: #0a0000; }

            QPushButton { padding: 2px; }

        """)



        root = QVBoxLayout(self)

        root.setContentsMargins(6, 6, 6, 6)

        root.setSpacing(6)



        # --- власний заголовок ---

        self.title_bar = QWidget()

        self.title_bar.setFixedHeight(28)

        self.title_bar.setStyleSheet("""

            QWidget { background: #1a0505; border-bottom: 2px solid #ff0000; }

            QLabel { color: #ff0000; font-family: 'Courier New';

                font-size: 13px; font-weight: bold; padding-left: 6px; }

            QPushButton { background: transparent; color: #ff0000;

                border: none; font-size: 13px; min-width: 24px;

                max-width: 24px; border-radius: 12px; padding: 0; }

            QPushButton:hover { background: #ff0000; color: #000; }

        """)

        tl = QHBoxLayout(self.title_bar)

        tl.setContentsMargins(4, 0, 4, 0)

        tl.setSpacing(4)



        self.title_label = QLabel("")

        tl.addWidget(self.title_label, stretch=1)



        self.opacity_btn = QPushButton("◐")

        self.opacity_btn.setToolTip("Прозорість: 100%")

        self.opacity_btn.setFixedSize(24, 24)

        self.opacity_btn.clicked.connect(self.cycle_opacity)

        tl.addWidget(self.opacity_btn)



        self.pin_btn = QPushButton("📌")

        self.pin_btn.setToolTip("Закріпити поверх інших вікон")

        self.pin_btn.setFixedSize(24, 24)

        self.pin_btn.clicked.connect(self.toggle_pin)

        tl.addWidget(self.pin_btn)



        close_btn = QPushButton("×")

        close_btn.setToolTip("Закрити")

        close_btn.setFixedSize(24, 24)

        close_btn.clicked.connect(self.close)

        tl.addWidget(close_btn)



        root.addWidget(self.title_bar)



        # --- завдання з галочками ---

        self.scroll = QScrollArea()

        self.scroll.setWidgetResizable(True)

        self.scroll.setFrameShape(QFrame.NoFrame)

        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.container = QWidget()

        self.rows = QVBoxLayout(self.container)

        self.rows.setContentsMargins(4, 4, 4, 4)

        self.rows.setSpacing(4)

        self.rows.addStretch()

        self.scroll.setWidget(self.container)

        root.addWidget(self.scroll, stretch=1)



        self.empty_label = QLabel("Галочок поки немає")

        self.empty_label.setStyleSheet("color: #8b0000; font-size: 11px;")

        root.addWidget(self.empty_label)



        # --- поле додавання ---

        self.input = QLineEdit()

        self.input.setPlaceholderText("Додати завдання...")

        self.input.returnPressed.connect(self.add_task)

        root.addWidget(self.input)



        self.setFixedWidth(290)

        self.resize(290, 240)

        self.reload()



    # ---------- дані ----------

    def reload(self):

        self.data = ListsStore.load()

        lst = ListsStore.find(self.data, self.list_id)

        if lst is None:

            self.close()

            return



        # очистити рядки

        while self.rows.count() > 1:

            item = self.rows.takeAt(0)

            w = item.widget()

            if w is not None:

                w.setParent(None)

                w.deleteLater()



        tasks = lst.get("tasks", [])

        for t in tasks:

            row = QWidget()

            row.setStyleSheet("background: #050000;")

            h = QHBoxLayout(row)

            h.setContentsMargins(4, 2, 4, 2)

            h.setSpacing(4)



            cb = QCheckBox(t["text"])

            cb.setChecked(bool(t.get("done")))

            if t.get("done"):

                font = cb.font()

                font.setStrikeOut(True)

                cb.setFont(font)

                cb.setStyleSheet("QCheckBox { color: #8b0000; }")

            cb.stateChanged.connect(

                lambda _s, tid=t["id"]: self.toggle_task(tid))

            cb.mouseDoubleClickEvent = self._bind_edit(cb, t["id"])

            h.addWidget(cb, stretch=1)



            del_btn = QPushButton("×")

            del_btn.setFixedSize(22, 22)

            del_btn.setToolTip("Видалити")

            del_btn.clicked.connect(

                lambda _c=False, tid=t["id"]: self.delete_task(tid))

            h.addWidget(del_btn)



            self.rows.insertWidget(self.rows.count() - 1, row)



        done = len([t for t in tasks if t.get("done")])

        self.reload_title()

        self.empty_label.setVisible(not tasks)

        # нові рядки успадковують режим «лише перегляд»

        self.set_locked(self.is_pinned())



    def reload_title(self):

        """Назва списку + лічильник виконаних"""

        lst = ListsStore.find(self.data, self.list_id)

        if lst is None:

            return

        tasks = lst.get("tasks", [])

        done = len([t for t in tasks if t.get("done")])

        lock = "  🔒" if self.is_locked() else ""

        self.title_label.setText(

            f"{lst.get('name', '')}  ({done}/{len(tasks)}){lock}")



    def _bind_edit(self, cb, task_id):

        def handler(event):

            self.edit_task(task_id)

        return handler



    # ---------- дії ----------

    def add_task(self):

        if self.is_locked():

            return

        text = self.input.text().strip()

        if not text:

            return

        self.data = ListsStore.load()

        lst = ListsStore.find(self.data, self.list_id)

        if lst is None:

            return

        ListsStore.add_task(lst, text)

        ListsStore.save(self.data)

        self.input.clear()

        self.reload()



    def toggle_task(self, task_id):

        self.data = ListsStore.load()

        lst = ListsStore.find(self.data, self.list_id)

        task = ListsStore.find_task(lst, task_id) if lst else None

        if not task:

            return

        task["done"] = bool(self.sender().isChecked())

        ListsStore.save(self.data)

        self.reload()



    def edit_task(self, task_id):

        if self.is_locked():

            return

        self.data = ListsStore.load()

        lst = ListsStore.find(self.data, self.list_id)

        task = ListsStore.find_task(lst, task_id) if lst else None

        if not task:

            return

        text, ok = QInputDialog.getText(self, "Змінити", "Завдання:",

                                        QLineEdit.Normal, task["text"])

        if ok and text.strip():

            task["text"] = text.strip()

            ListsStore.save(self.data)

            self.reload()



    def delete_task(self, task_id):

        if self.is_locked():

            return

        self.data = ListsStore.load()

        lst = ListsStore.find(self.data, self.list_id)

        if not lst:

            return

        ListsStore.remove_task(lst, task_id)

        ListsStore.save(self.data)

        self.reload()



    # ---------- закріплення ----------

    def is_pinned(self):

        return bool(self.windowFlags() & Qt.WindowStaysOnTopHint)



    def is_locked(self):

        """Закріплене вікно — лише для перегляду"""

        return getattr(self, "_locked", False)



    def set_locked(self, locked):

        """Закріплено -> лише перегляд: редагування приховане"""

        self._locked = locked

        # поле введення зовсім зникає, щоб не займати місце

        self.input.setVisible(not locked)

        for i in range(self.rows.count() - 1):

            widget = self.rows.itemAt(i).widget()

            if widget is None:

                continue

            btn = widget.findChild(QPushButton)

            if btn is not None:

                btn.setEnabled(not locked)

        self.reload_title()



    def cycle_opacity(self):

        """Перемикання прозорості вікна"""

        self._opacity_index = (getattr(self, "_opacity_index", 0) + 1) % len(

            OPACITY_LEVELS)

        level = OPACITY_LEVELS[self._opacity_index]

        self.setWindowOpacity(level)

        percent = int(round(level * 100))

        self.opacity_btn.setToolTip(f"Прозорість: {percent}%")

        self.opacity_btn.setStyleSheet(

            f"QPushButton {{ background: #1a0505; color: #ff0000;"

            f" border: 2px solid #ff0000; border-radius: 12px;"

            f" font-size: 13px; min-width: 24px; max-width: 24px; padding: 0;"

            f" opacity: {percent / 100}; }}")

        if self.is_pinned():

            self.pin_btn.setToolTip(f"Відкріпити  (прозорість {percent}%)")

        else:

            self.pin_btn.setToolTip(

                f"Закріпити поверх інших вікон  (прозорість {percent}%)")



    def toggle_pin(self):

        was = self.is_pinned()

        flags = self.windowFlags()

        if was:

            flags &= ~Qt.WindowStaysOnTopHint

        else:

            flags |= Qt.WindowStaysOnTopHint

        self.setWindowFlags(flags)

        # після зміни прапорців вікно треба показати ще раз

        self.show()

        self.apply_pin_style()



    def apply_pin_style(self):

        if self.is_pinned():

            self.pin_btn.setText("📍")

            self.pin_btn.setStyleSheet("""

                QPushButton { background: #ff0000; color: #000;

                    border: 2px solid #ff0000; border-radius: 12px;

                    font-size: 13px; min-width: 24px; max-width: 24px; padding: 0; }

            """)

            self.pin_btn.setToolTip("Відкріпити")

        else:

            self.pin_btn.setText("📌")

            self.pin_btn.setStyleSheet("")

            self.pin_btn.setToolTip("Закріпити поверх інших вікон")

        # закріплене вікно — тільки перегляд

        self.set_locked(self.is_pinned())



    # ---------- перетягування і закриття ----------

    def mousePressEvent(self, event):

        if event.button() == Qt.LeftButton:

            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()



    def mouseMoveEvent(self, event):

        if event.buttons() == Qt.LeftButton and self._drag_pos is not None:

            self.move(event.globalPos() - self._drag_pos)

            event.accept()



    def mouseReleaseEvent(self, event):

        self._drag_pos = None



    def closeEvent(self, event):

        # усі завдання виконано -> список видаляється

        self._cleanup_done_list()

        if self.mw is not None and hasattr(self.mw, "forget_list_window"):

            self.mw.forget_list_window(self.list_id)

        super().closeEvent(event)



    def _cleanup_done_list(self):

        """Видалити список, якщо всі завдання виконані"""

        data = ListsStore.load()

        lst = ListsStore.find(data, self.list_id)

        if lst is None:

            return

        tasks = lst.get("tasks", [])

        if not tasks or not all(t.get("done") for t in tasks):

            return

        name = lst.get("name", "")

        ListsStore.remove(data, self.list_id)

        ListsStore.save(data)

        if self.mw is not None and hasattr(self.mw, "add_message"):

            self.mw.add_message(

                "Алекс",

                f"🗑 Список «{name}» видалено — усі завдання виконано "

                f"({len(tasks)}/{len(tasks)}).")





def _open_in_file_manager(target, hint_label=None, what="Тека"):

    """Відкрити шлях у файловому менеджері системи.



    hint_label — необов'язковий QLabel для підказки (у діалозі).

    Повертає True, якщо файловий менеджер запущено.

    """

    def _hint(text):

        if hint_label is not None:

            hint_label.setText(text)



    if not os.path.exists(target):

        _hint(f"❌ {what} не знайдено: {target}")

        return False

    try:

        if shutil.which("xdg-open"):

            subprocess.Popen(["xdg-open", target])

        else:

            manager = shutil.which("nautilus") or shutil.which("nemo") \
                or shutil.which("thunar") or shutil.which("dolphin")

            if not manager:

                _hint("❌ Файловий менеджер не знайдено.")

                return False

            subprocess.Popen([manager, target])

        _hint(f"📂 Відкрито {what.lower()}: {target}")

        return True

    except OSError as e:

        _hint(f"❌ Помилка: {e}")

        return False





class ListsDialog(QDialog):

    """Вікно створення та керування списками"""



    def __init__(self, main_window=None):

        super().__init__(None)

        self.mw = main_window

        self.data = ListsStore.load()

        self.setWindowTitle("Списки")

        self.setMinimumWidth(440)

        self.setStyleSheet(NOTES_STYLE)



        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Списки:"))



        self.list_widget = QListWidget()

        self.list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.list_widget.itemDoubleClicked.connect(self.open_selected)

        layout.addWidget(self.list_widget, stretch=1)



        row = QHBoxLayout()

        self.name_edit = QLineEdit()

        self.name_edit.setPlaceholderText("Назва нового списку...")

        self.name_edit.returnPressed.connect(self.create_list)

        row.addWidget(self.name_edit, stretch=1)

        create_btn = QPushButton("➕ Створити")

        create_btn.clicked.connect(self.create_list)

        row.addWidget(create_btn)

        layout.addLayout(row)



        self.hint = QLabel("")

        self.hint.setStyleSheet("color: #8b0000; font-size: 11px;")

        self.hint.setWordWrap(True)

        layout.addWidget(self.hint)



        row2 = QHBoxLayout()

        for text, slot in (

            ("📂 Відкрити", self.open_selected),

            ("✏️ Змінити назву", self.rename_selected),

            ("🗑 Видалити список", self.delete_selected),

            ("Закрити", self.accept),

        ):

            btn = QPushButton(text)

            btn.clicked.connect(slot)

            row2.addWidget(btn)

        layout.addLayout(row2)



        self.refresh()



    # ---------- відображення ----------

    def showEvent(self, event):

        # список міг видалитись при закритті вікна з виконаними завданнями

        self.data = ListsStore.load()

        self.refresh()

        super().showEvent(event)



    def refresh(self):

        self.data = ListsStore.load()

        self.list_widget.clear()

        for lst in self.data.get("lists", []):

            tasks = lst.get("tasks", [])

            done = len([t for t in tasks if t.get("done")])

            item = QListWidgetItem(f'{lst.get("name", "")}   ({done}/{len(tasks)})')

            item.setData(Qt.UserRole, lst.get("id"))

            self.list_widget.addItem(item)

        if not self.data.get("lists"):

            item = QListWidgetItem("— списків поки немає —")

            item.setFlags(Qt.NoItemFlags)

            self.list_widget.addItem(item)



    def _selected(self):

        item = self.list_widget.currentItem()

        if not item or item.data(Qt.UserRole) is None:

            return None

        return ListsStore.find(self.data, item.data(Qt.UserRole))



    # ---------- дії ----------

    def create_list(self):

        name = self.name_edit.text().strip()

        if not name:

            self.hint.setText("Введи назву списку.")

            return

        self.data = ListsStore.load()

        ListsStore.create(self.data, name)

        ListsStore.save(self.data)

        self.name_edit.clear()

        self.refresh()

        self.hint.setText(f"✔ Список «{name}» створено. Відкрий його кнопкою 📂.")



    def open_selected(self, *_):

        lst = self._selected()

        if not lst:

            self.hint.setText("Спочатку створи список.")

            return

        if self.mw is not None and hasattr(self.mw, "open_list_window"):

            self.mw.open_list_window(lst["id"])

            self.hint.setText("📂 Вікно списку відкрите. 📌 закріпить його поверх інших.")

        self.accept()



    def rename_selected(self):

        lst = self._selected()

        if not lst:

            self.hint.setText("Обери список зі списку.")

            return

        name, ok = QInputDialog.getText(self, "Змінити назву", "Назва:",

                                        QLineEdit.Normal, lst.get("name", ""))

        if ok and name.strip():

            lst["name"] = name.strip()

            ListsStore.save(self.data)

            self.refresh()

            self.hint.setText("✔ Назву змінено.")



    def delete_selected(self):

        lst = self._selected()

        if not lst:

            self.hint.setText("Обери список зі списку.")

            return

        if QMessageBox.question(

                self, "Видалити список",

                f'Видалити список «{lst.get("name", "")}» разом із завданнями?',

        ) != QMessageBox.Yes:

            return

        ListsStore.remove(self.data, lst["id"])

        ListsStore.save(self.data)

        self.refresh()

        self.hint.setText("🗑 Список видалено.")





class NotesDialog(QDialog):

    """Невелике вікно нотаток"""



    def __init__(self, parent=None):

        super().__init__(None)

        self.setWindowTitle("Нотатки")

        self.setMinimumSize(500, 400)

        self.setStyleSheet(NOTES_STYLE)

        self.notes = self.load_notes()

        self.current_id = None



        layout = QVBoxLayout(self)



        self.list_widget = QListWidget()

        self.list_widget.setMaximumHeight(150)

        self.list_widget.itemClicked.connect(self.on_select)

        layout.addWidget(QLabel("Нотатки:"))

        layout.addWidget(self.list_widget)



        self.editor = QTextEdit()

        self.editor.setPlaceholderText("Текст нотатки...")

        layout.addWidget(self.editor, stretch=1)



        self.hint = QLabel("")

        self.hint.setStyleSheet("color: #8b0000; font-size: 11px;")

        self.hint.setWordWrap(True)

        layout.addWidget(self.hint)



        row = QHBoxLayout()

        for text, slot in (

            ("🆕 Нова", self.new_note),

            ("💾 Зберегти", self.save_note),

            ("🗑 Видалити", self.delete_note),

            ("📋 Копіювати", self.copy_note),

            ("Закрити", self.accept),

        ):

            btn = QPushButton(text)

            btn.clicked.connect(slot)

            row.addWidget(btn)

        layout.addLayout(row)



        self.refresh()



    # ---------- збереження ----------

    def load_notes(self):

        return NotesStore.load()



    def save_notes(self):

        NotesStore.save(self.notes)



    # ---------- дії ----------

    def showEvent(self, event):

        # нотатки могли з'явитися з чату — перечитуємо при показі

        self.notes = self.load_notes()

        self.current_id = None

        self.editor.clear()

        self.refresh()

        super().showEvent(event)



    def refresh(self):

        self.list_widget.clear()

        for n in self.notes:

            ts = datetime.fromtimestamp(n.get("ts", 0)).strftime("%d.%m %H:%M")

            first = n["text"].strip().splitlines()[0][:60]

            item = QListWidgetItem(f"{ts}  —  {first}")

            item.setData(Qt.UserRole, n.get("id"))

            self.list_widget.addItem(item)



    def on_select(self, item):

        self.current_id = item.data(Qt.UserRole)

        for n in self.notes:

            if n.get("id") == self.current_id:

                self.editor.setPlainText(n["text"])

                break



    def new_note(self):

        self.current_id = None

        self.editor.clear()

        self.list_widget.clearSelection()

        self.hint.setText("Нова нотатка. Введи текст і натисни 💾 Зберегти.")

        self.editor.setFocus()



    def save_note(self):

        text = self.editor.toPlainText().strip()

        if not text:

            self.hint.setText("Нотатка порожня — нічого не збережено.")

            return

        now = time.time()

        if self.current_id:

            for n in self.notes:

                if n.get("id") == self.current_id:

                    n["text"] = text

                    n["ts"] = now

                    break

            self.hint.setText("✔ Нотатку оновлено.")

        else:

            self.notes.append({"id": uuid.uuid4().hex, "text": text, "ts": now})

            self.hint.setText("✔ Нотатку збережено.")

        self.save_notes()

        self.refresh()



    def delete_note(self):

        if not self.current_id:

            self.hint.setText("Обери нотатку зі списку.")

            return

        self.notes = [n for n in self.notes if n.get("id") != self.current_id]

        self.save_notes()

        self.new_note()

        self.refresh()

        self.hint.setText("🗑 Нотатку видалено.")



    def copy_note(self):

        if not self.current_id:

            self.hint.setText("Обери нотатку зі списку.")

            return

        for n in self.notes:

            if n.get("id") == self.current_id:

                text = n["text"]

                QApplication.clipboard().setText(text)

                self.hint.setText("📋 Нотатку скопіювано в буфер обміну.")

                break





class CalendarDialog(QDialog):

    """Календар: нагадування видно при наведенні на дату"""



    def __init__(self, main_window):

        super().__init__(None)

        self.mw = main_window

        self._last_hover = None

        self._marked = set()

        self.setWindowTitle("Календар нагадувань")

        self.setMinimumWidth(460)

        self.setStyleSheet(NOTES_STYLE + """

            QCalendarWidget QWidget { alternate-background-color: #140000;

                background: #0a0000; color: #ff0000; }

            QCalendarWidget QAbstractItemView:enabled { background: #1a0505;

                color: #ff0000; selection-background-color: #ff0000;

                selection-color: #000; outline: none; }

            QCalendarWidget QToolButton { background: #1a0505; color: #ff0000;

                border: 2px solid #ff0000; border-radius: 6px; padding: 5px; }

        """)



        layout = QVBoxLayout(self)



        self.cal = QCalendarWidget()

        self.cal.setGridVisible(True)

        self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)

        self.cal.setFirstDayOfWeek(Qt.Monday)

        layout.addWidget(self.cal)



        self.day_label = QLabel("Наведи курсор на дату — побачиш нагадування")

        self.day_label.setStyleSheet("font-weight: bold;")

        layout.addWidget(self.day_label)



        self.day_list = QListWidget()

        self.day_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.day_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.day_list.setFixedHeight(110)

        layout.addWidget(self.day_list)



        row = QHBoxLayout()

        del_btn = QPushButton("🗑 Скасувати вибране")

        del_btn.clicked.connect(self.delete_selected)

        row.addWidget(del_btn)

        add_btn = QPushButton("➕ Нагадування на цю дату")

        add_btn.clicked.connect(self.add_for_date)

        row.addWidget(add_btn)

        close_btn = QPushButton("Закрити")

        close_btn.clicked.connect(self.accept)

        row.addWidget(close_btn)

        layout.addLayout(row)



        self.hint = QLabel("")

        self.hint.setStyleSheet("color: #8b0000; font-size: 11px;")

        self.hint.setWordWrap(True)

        layout.addWidget(self.hint)



        # PyQt5 не має QCalendarWidget.cellAt() — дату рахуємо самі

        self._cal_view = self.cal.findChild(QAbstractItemView)

        if self._cal_view is not None:

            self._cal_view.viewport().installEventFilter(self)



        self.cal.selectionChanged.connect(

            lambda: self.on_cell(self.cal.selectedDate()))

        self.refresh()



    def _date_at(self, pos):

        """Позиція миші у сітці -> QDate"""

        if self._cal_view is None:

            return QDate()

        idx = self._cal_view.indexAt(pos)

        if not idx.isValid():

            return QDate()

        row, col = idx.row(), idx.column()

        if row < 1:                       # рядок 0 — назви днів

            return QDate()

        # якщо увімкнено номери тижнів, колонка 0 зайнята ними

        week_col = (0 if self.cal.verticalHeaderFormat()

                    == QCalendarWidget.NoVerticalHeader else 1)

        if col < week_col:

            return QDate()

        # QDate.dayOfWeek(): 1 = понеділок

        first = QDate(self.cal.yearShown(), self.cal.monthShown(), 1)

        offset = (first.dayOfWeek() - 1) % 7

        grid_start = first.addDays(-offset)

        return grid_start.addDays((row - 1) * 7 + (col - week_col))



    # ---------- дані ----------

    def items_for(self, date):

        """Список нагадувань за датою (QDate)"""

        out = []

        for r in self.mw.reminders:

            when = datetime.fromtimestamp(r.get("due", 0))

            if when.date() == date.toPyDate():

                out.append((when.strftime("%H:%M:%S"), r.get("message", ""), r))

        out.sort(key=lambda x: x[0])

        return out



    def refresh(self):

        # PyQt5 не має clearDateTextFormats() — скидаємо вручну

        empty = QTextCharFormat()

        for d in self._marked:

            self.cal.setDateTextFormat(d, empty)

        self._marked = set()



        fmt = QTextCharFormat()

        fmt.setForeground(QColor("#ff5555"))

        fmt.setFontWeight(QFont.Bold)

        for r in self.mw.reminders:

            date = datetime.fromtimestamp(r.get("due", 0)).date()

            qdate = QDate(date.year, date.month, date.day)

            self.cal.setDateTextFormat(qdate, fmt)

            self._marked.add(qdate)

        self.on_cell(self.cal.selectedDate())



    def on_cell(self, date):

        self.day_label.setText("Нагадування на " + date.toString("dd.MM.yyyy") + ":")

        self.day_list.clear()

        items = self.items_for(date)

        if not items:

            item = QListWidgetItem("— немає —")

            item.setFlags(Qt.NoItemFlags)

            self.day_list.addItem(item)

            return

        for _, msg, r in items:

            item = QListWidgetItem(msg)

            item.setData(Qt.UserRole, r.get("id"))

            self.day_list.addItem(item)



    # --- підказка при наведенні ---

    def eventFilter(self, obj, event):

        is_grid = (self._cal_view is not None

                   and obj is self._cal_view.viewport())

        if is_grid:

            if event.type() == QEvent.MouseMove:

                date = self._date_at(event.pos())

                if date.isValid() and date != self._last_hover:

                    self._last_hover = date

                    items = self.items_for(date)

                    if items:

                        text = "\n".join(f"{t} — {m}" for t, m, _ in items)

                    else:

                        text = "Нагадувань немає"

                    QToolTip.showText(event.globalPos(), text, self.cal)

            elif event.type() == QEvent.Leave:

                self._last_hover = None

                QToolTip.hideText()

        return super().eventFilter(obj, event)



    # ---------- дії ----------

    def delete_selected(self):

        item = self.day_list.currentItem()

        if not item or item.data(Qt.UserRole) is None:

            self.hint.setText("Обери нагадування зі списку.")

            return

        rid = item.data(Qt.UserRole)

        self.mw.reminders = [r for r in self.mw.reminders if r.get("id") != rid]

        self.mw.persist_reminders()

        self.refresh()

        self.hint.setText("🗑 Нагадування скасовано.")



    def add_for_date(self):

        date = self.cal.selectedDate().toPyDate()

        what, ok = QInputDialog.getText(self, "Нове нагадування",

                                         "Що нагадати:", QLineEdit.Normal, "")

        if not ok or not what.strip():

            return

        clock, ok = QInputDialog.getText(self, "Нове нагадування",

                                         "Час (ГГ:ХХ):", QLineEdit.Normal, "09:00")

        if not ok:

            return

        try:

            hh, mm = (int(x) for x in clock.strip().split(":"))

            hh, mm = min(max(hh, 0), 23), min(max(mm, 0), 59)

        except ValueError:

            self.hint.setText("Невірний час — використано 09:00.")

            hh, mm = 9, 0



        due = time.mktime(time.strptime(date.isoformat(), "%Y-%m-%d")) + hh * 3600 + mm * 60

        if due <= time.time():

            due += 86400



        self.mw.schedule_reminder(due, what.strip())

        self.cal.setSelectedDate(QDate(date.year, date.month, date.day))

        self.refresh()

        self.hint.setText("✔ Нагадування додано.")





# ============================================================

#  КОМАНДИ, ЯКІ СТВОРЮЄ ШІ

#  Алекс має не лише бачити збережені команди, а й створювати нові.

#  Для цього він пише спеціальний блок, який ми розбираємо і кладемо

#  у вкладку ⚡ Команди, щоб їх було видно.

# ============================================================



ALEX_CMD_TAG = "alex_command"





def _step_fields(step_type):

    """Поля блоку: [(key, label, default, kind), ...]"""

    return STEP_TYPES.get(step_type, {}).get("fields", [])





def _default_params(step_type):

    """Параметри блоку за замовчуванням (щоб нічого не було None)."""

    out = {}

    for key, _label, default, _kind in _step_fields(step_type):

        out[key] = default

    return out





def _parse_params_blob(step_type, blob):

    """'url=https://x | browser=' -> {'url': 'https://x', 'browser': ''}



    Приймаємо і JSON-об'єкт, і key=value через пробіл або |.

    Лише ключі, які є в цьому типі блоку; решта — ігнорується.

    """

    allowed = {f[0] for f in _step_fields(step_type)}

    params = _default_params(step_type)



    blob = (blob or "").strip()

    if not blob:

        return params



    if blob.startswith("{"):

        try:

            data = json.loads(blob)

            if isinstance(data, dict):

                for key, val in data.items():

                    if key in allowed:

                        params[key] = "" if val is None else str(val)

                return params

        except Exception:

            pass



    for chunk in re.split(r"\s*[|;]\s*", blob):

        if not chunk.strip():

            continue

        m = re.match(r"\s*([A-Za-z_]+)\s*[:=]\s*(.*)$", chunk)

        if not m:

            # «wait seconds=2» — без двох точок

            m = re.match(r"\s*([A-Za-z_]+)\s+(.+)$", chunk)

            if not m:

                continue

        key, val = m.group(1), m.group(2).strip()

        val = val.strip().strip('"').strip("'")

        if key in allowed:

            params[key] = val

    return params





def build_command(name, steps):

    """Зібрати команду з послідовності кроків.



    steps — список кортежів (тип, сирий_текст_параметрів).

    Першим вузлом стає 'start' (якщо ще не вказаний), решта —

    з'єднані ланцюгом, бо блоки виконуються зверху вниз.



    Невідомі типи та блоки без параметрів відкидаються — щоб

    випадкова міра ШІ не засмітила список поломаною командою.

    """

    if not steps:

        return None

    name = (name or "").strip() or "Команда ШІ"



    types = [t for t, _ in steps]

    if "start" not in types:

        steps = [("start", "")] + list(steps)



    nodes, edges = [], []

    prev_id = None

    y = -110.0

    for step_type, blob in steps:

        if step_type not in STEP_TYPES:

            continue

        node_id = uuid.uuid4().hex[:16]

        nodes.append({

            "id": node_id,

            "type": step_type,

            "params": _parse_params_blob(step_type, blob),

            "x": 0.0,

            "y": y,

        })

        if prev_id is not None:

            edges.append({"src": prev_id, "dst": node_id})

        prev_id = node_id

        y += 110.0



    if not nodes:

        return None

    return {"name": name, "nodes": nodes, "edges": edges}





def _parse_alex_command_block(raw):

    """Перетворити вміст блоку на структуру команди або None."""

    raw = (raw or "").strip()

    if not raw:

        return None



    # --- формат JSON ---

    text = raw

    if text.startswith("```"):

        text = re.sub(r"^```[a-zA-Z0-9_+-]*\s*", "", text)

        text = re.sub(r"```\s*$", "", text).strip()

    try:

        data = json.loads(text)

        if isinstance(data, dict):

            name = data.get("name") or data.get("назва") or "Команда ШІ"

            raw_steps = data.get("steps") or data.get("blocks") or data.get("кроки")

            steps = []

            if isinstance(raw_steps, list):

                for item in raw_steps:

                    if isinstance(item, dict):

                        st = item.get("type") or item.get("тип")

                        blob = item.get("params") or item.get("параметри") or ""

                        if isinstance(blob, dict):

                            blob = json.dumps(blob, ensure_ascii=False)

                        steps.append((st, blob))

                    elif isinstance(item, str):

                        parts = item.split(None, 1)

                        steps.append((parts[0], parts[1] if len(parts) > 1 else ""))

            if steps:

                return build_command(name, steps)

    except Exception:

        pass



    # --- формат рядками: name: ... / type: key=value ---

    name = ""

    steps = []

    for line in text.splitlines():

        line = line.strip()

        if not line or line.startswith("#"):

            continue

        low = line.lower()

        if low.startswith(("name:", "назва:", "команда:", "title:")):

            name = line.split(":", 1)[1].strip()

            continue

        line = re.sub(r"^\d+[.)]\s*", "", line)          # "1. open_url: ..."

        if ":" not in line:

            # просто тип без параметрів, напр. "start" або "wait"

            token = line.split()[0] if line.split() else ""

            if token in STEP_TYPES:

                steps.append((token, ""))

            continue

        step_type, blob = line.split(":", 1)

        step_type = step_type.strip()

        if step_type in STEP_TYPES:

            steps.append((step_type, blob.strip()))

    if steps:

        return build_command(name, steps)

    return None





def extract_alex_commands(answer):

    """Вирізати з відповіді ШІ блоки команд.



    Повертає (чистий_текст, список_команд).

    """

    commands = []

    if not answer or ALEX_CMD_TAG not in answer:

        return answer, commands



    pattern = re.compile(

        r"```[ \t]*" + ALEX_CMD_TAG + r"[ \t]*\r?\n(.*?)(?:```|\Z)",

        re.S | re.I,

    )

    # запасний варіант: звичайний fenced-блок без мітки,

    # але зі змістовним вмістом команди

    generic = re.compile(r"```(?:json|command|commands)?[ \t]*\r?\n(.*?)```", re.S | re.I)



    def _handle(match):

        cmd = _parse_alex_command_block(match.group(1))

        if cmd:

            commands.append(cmd)

        return ""



    clean = pattern.sub(_handle, answer)

    if not commands:

        clean = generic.sub(_handle, clean)

    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()

    return clean, commands





def commands_catalog_prompt():
    """English instruction for macro commands builder."""
    lines = [
        "",
        "=== MACRO COMMANDS BUILDER (Commands Tab) ===",
        "Available step types (type | fields):",
    ]
    for key, spec in STEP_TYPES.items():
        fields = ", ".join(f[0] for f in spec["fields"]) or "no fields"
        lines.append(f"  - {key} ({spec['label']}) | {fields}")
    lines += [
        "",
        "Create a macro only when the user explicitly asks (e.g. 'створи команду'). Never offer macros otherwise.",
        "Format:",
        "```" + ALEX_CMD_TAG,
        "name: command_name",
        "open_url: url=https://example.com",
        "```",
        "Rules: one step per line (`type: key=value | key=value`); quote values with spaces; omit `start`; confirm in one Ukrainian sentence.",
    ]
    return "\n".join(lines)


def saved_commands_prompt(commands):
    """English summary of user's saved macro commands."""
    lines = [
        "",
        "=== USER SAVED COMMANDS ===",
        "Answer the user's question first; mention a saved command only if directly relevant.",
    ]
    if not commands:
        lines.append("No saved commands yet.")
    else:
        lines.append("Existing commands:")
    for cmd in commands:
        name = str(cmd.get("name", "Untitled"))
        parts = []
        for node in cmd.get("nodes", []):
            step = node.get("type", "")
            if step == "start":
                continue
            params = node.get("params", {}) or {}
            detail = ", ".join(
                f"{k}={v}" for k, v in params.items()
                if str(v).strip() and k in {f[0] for f in _step_fields(step)}
            )
            parts.append(f"{step}({detail})" if detail else f"{step}()")
        chain = " -> ".join(parts) if parts else "(empty)"
        lines.append(f"  - {name}: {chain}")
    return "\n".join(lines)





class StartupReady(QObject):
    """Єдиний source of truth для стану готовності застосунку."""

    status_changed = pyqtSignal(str, str)   # (етап, текст статусу)
    app_ready = pyqtSignal()
    degraded = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui_shown = False
        self.chat_ready = False
        self.wake_enabled = False
        self.wake_ready = False
        self.tts_ready = False
        self.voice_enabled = False
        self.startup_failed = False
        self.startup_degraded = False
        self._done = False
        self._reason = ""

    def update(self, **fields):
        for name, value in fields.items():
            if hasattr(self, name):
                setattr(self, name, bool(value))
        self.recalculate()

    def status(self, stage, text):
        self.status_changed.emit(stage, text)
        startup_log(stage, text)

    def is_pending(self):
        return not self._done

    def recalculate(self):
        if self._done:
            return
        if self.ui_shown and self.chat_ready:
            # TTS не блокує чат: він потрібен лише для привітання і
            # підвантажується паралельно вже після готовності.
            need_wake = self.wake_ready if self.wake_enabled else True
            if need_wake:
                self._done = True
                self.app_ready.emit()

    def fail(self, reason):
        """Terminal-стан: анімація більше не чекає."""
        if self._done:
            return
        self._done = True
        self.startup_degraded = True
        self._reason = reason
        self.degraded.emit(reason)
        startup_log("startup_degraded", reason)


class StartupOverlay(QFrame):
    """Накладка з анімацією, що живе рівно до реальної готовності."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("startupOverlay")
        self.setStyleSheet("""
            QFrame#startupOverlay {
                background: rgba(10, 0, 0, 235);
                border: 2px solid #ff0000; border-radius: 8px;
            }
            QLabel#startupTitle {
                color: #ff0000; font-family: 'Courier New';
                font-size: 28px; font-weight: bold; font-style: italic;
            }
            QLabel#startupStatus {
                color: #aa0000; font-family: 'Courier New'; font-size: 13px;
            }
            QProgressBar#startupSpin {
                background: #050000; border: 1px solid #8b0000;
                border-radius: 6px; height: 8px; text-align: center;
            }
            QProgressBar#startupSpin::chunk { background: #ff0000; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addStretch()
        title = QLabel("АЛЕКС")
        title.setObjectName("startupTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        self.status = QLabel("Запуск…")
        self.status.setObjectName("startupStatus")
        self.status.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status)
        spin = QProgressBar()
        spin.setObjectName("startupSpin")
        spin.setRange(0, 0)          # indeterminate — триває до готовності
        spin.setTextVisible(False)
        layout.addWidget(spin)
        layout.addStretch()
        self._text = "Запуск…"
        self._dots = 0

    def set_status(self, text):
        self._text = text or "Запуск…"
        self.status.setText(self._text)

    def tick(self):
        self._dots = (self._dots + 1) % 4
        self.status.setText(self._text + "." * self._dots)


class ShitChatApp(QMainWindow):

    def __init__(self):

        super().__init__()

        self._really_quit = False

        # ("launch", назва) або ("command", назва) — щось уже відкривається

        # або виконується. Двічі не запускаємо.

        self._busy = None

        self._busy_more = False

        # Активний запит до ШІ (думає/генерує) і його номер — щоб
        # застарілі сигнали скасованого worker не міняли нову відповідь.
        self._generating = False

        self._agent_request_id = 0

        self._attached_photo = None

        # Менеджер готовності створюємо до UI, бо showEvent може спрацювати
        # одразу після show() і має знати поточний стан.
        self.startup = StartupReady(self)
        self.startup.status_changed.connect(self._on_startup_status)
        self.startup.app_ready.connect(self._on_app_ready)
        self.startup.degraded.connect(self._on_startup_degraded)

        self._startup_in_progress = False
        self._startup_greeting_done = False
        self._startup_greeting_pending = False
        self._post_show_init_done = False
        self._mic_scan_thread = None

        # Озвучення нагадувань: пауза медіа + тимчасове приглушення
        # інших потоків (Discord/Telegram/музика), поки говорить Алекс.
        self._reminder_speech_count = 0
        self._reminder_duck_saved = {}
        self._reminder_paused_players = []
        self._reminder_restore_timer = QTimer(self)
        self._reminder_restore_timer.setSingleShot(True)
        self._reminder_restore_timer.timeout.connect(
            self._restore_reminder_audio)

        self.init_ui()

        self._init_tray()



    def init_ui(self):

        # Основне вікно - без нативного title bar

        self.setWindowFlags(Qt.FramelessWindowHint)

        self.setWindowIcon(QIcon(os.path.join(_APP_DIR, "shit-chat-icon.png")))

        self.setWindowTitle(_WINDOW_TITLE)

        self.setGeometry(200, 200, 700, 600)



        # Стилізація

        self.setStyleSheet("""

            QMainWindow { background: #0a0000; }

            QLabel { color: #ff0000; font-family: 'Courier New'; }

            QPushButton {

                background: qlineargradient(x1:0, y1:0,

                    x2:1, y2:1, stop:0 #8b0000, stop:1 #ff0000);

                color: black; border: none;

                border-radius: 8px;

                padding: 8px 16px;

                font-weight: bold;

            }

            QPushButton:hover {

                background: qlineargradient(x1:0, y1:0,

                    x2:1, y2:1, stop:0 #aa0000, stop:1 #ff0000);

            }

            QPushButton:disabled {

                background: #330000; color: #660000;

            }

            QGroupBox { font-weight: bold; color: #ff0000; background: #1a0505; border: 2px solid #ff0000; border-radius: 8px; margin-top: 10px; }

            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }

            QTabWidget::pane { border: 2px solid #ff0000; background: #0a0000; border-radius: 8px; }

            QTabBar::tab { background: #1a0505; color: #ff0000; padding: 8px 20px; border: 1px solid #ff0000; border-radius: 6px 6px 0 0; }

            QTabBar::tab:selected { background: #ff0000; color: #000; font-weight: bold; }

            QComboBox { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; padding: 5px; }

            QSpinBox { background: #1a0505; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; padding: 5px; }

            QLineEdit { background: #050000; color: #ff0000; border: 2px solid #ff0000; border-radius: 6px; padding: 8px; }

            QTextEdit { background: #050000; color: #ff0000; border: 2px solid #ff0000; border-radius: 8px; }

        """)



        # Центральний виджет

        central = QWidget()

        self.setCentralWidget(central)
        self.central_widget = central

        layout = QVBoxLayout(central)

        layout.setContentsMargins(0, 0, 0, 0)

        layout.setSpacing(0)



        # Кастомний Title Bar

        self.title_bar = QWidget()

        self.title_bar.setFixedHeight(35)

        self.title_bar.setStyleSheet("""

            QWidget { background: #1a0505; border-bottom: 2px solid #ff0000; }

            QLabel { color: #ff0000; font-family: 'Courier New'; font-size: 13px; font-weight: bold; }

            QPushButton { 

                background: transparent; color: #ff0000; border: none; 

                font-family: 'Courier New'; font-size: 14px; font-weight: bold;

                min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px;

                border-radius: 14px; padding: 0;

            }

            QPushButton:hover { background: #ff0000; color: #000; }

            QPushButton#closeBtn:hover { background: #aa0000; }

        """)

        

        title_layout = QHBoxLayout(self.title_bar)

        title_layout.setContentsMargins(10, 0, 10, 0)

        title_layout.setSpacing(5)

        

        # Ліва частина - іконка та заголовок

        self.title_label = QLabel("АЛЕКС")

        self.title_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

        self.title_label.setStyleSheet("""

            color: #ff0000; 

            font-family: 'Courier New', 'Monospace'; 

            font-size: 16px; 

            font-weight: bold;

            font-style: italic;

            letter-spacing: 3px;

        """)

        title_layout.addWidget(self.title_label)

        

        title_layout.addStretch()

        

        # Права частина - кнопки управління вікном

        self.btn_minimize = QPushButton("—")

        self.btn_minimize.setToolTip("Згорнути")

        self.btn_minimize.clicked.connect(self.showMinimized)

        

        self.btn_maximize = QPushButton("□")

        self.btn_maximize.setToolTip("Розгорнути/Відновити")

        self.btn_maximize.clicked.connect(self.toggle_maximize)

        

        self.btn_close = QPushButton("×")

        self.btn_close.setObjectName("closeBtn")

        self.btn_close.setToolTip("Згорнути в трей")

        self.btn_close.clicked.connect(self.hide_to_tray)

        

        for btn in [self.btn_minimize, self.btn_maximize, self.btn_close]:

            title_layout.addWidget(btn)

        

        layout.addWidget(self.title_bar)



        # Вкладки

        self.tabs = QTabWidget()

        self.tabs.setStyleSheet("""

            QTabWidget::pane { border: 2px solid #ff0000; background: #0a0000; border-radius: 8px; }

            QTabBar::tab { background: #1a0505; color: #ff0000; padding: 8px 20px; border: 1px solid #ff0000; border-radius: 6px 6px 0 0; }

            QTabBar::tab:selected { background: #ff0000; color: #000; font-weight: bold; }

        """)



        # Вкладка чату

        chat_tab = QWidget()

        chat_layout = QVBoxLayout(chat_tab)



        # Верхня панель чату — нагадування, нотатки, календар

        chat_top = QHBoxLayout()

        chat_top.setContentsMargins(0, 0, 0, 0)

        chat_top.setSpacing(6)



        self.reminder_btn = self._make_top_button(

            "⏰", "Нагадування", self.open_reminders_dialog)

        self.lists_btn = self._make_top_button(

            "📋", "Списки", self.open_lists_dialog)

        self.notes_btn = self._make_top_button(

            "📝", "Нотатки", self.open_notes_dialog)

        self.calendar_btn = self._make_top_button(

            "📆", "Календар нагадувань", self.open_calendar_dialog)

        self.photo_btn = self._make_top_button(

            "📷", "Фото", self.open_photo_dialog)

        self.reset_btn = self._make_top_button(

            "🔄", "Скинути ШІ", self.reset_ai)



        for btn in (self.reminder_btn, self.lists_btn, self.notes_btn,

                    self.calendar_btn, self.photo_btn):

            chat_top.addWidget(btn, alignment=Qt.AlignLeft)

        chat_top.addWidget(self.reset_btn, alignment=Qt.AlignRight)

        chat_top.addStretch()

        chat_layout.addLayout(chat_top)



        # Історія чату (верх) — з прокруткою

        chat_box = QGroupBox("💬 Історія чату")

        chat_layout_inner = QVBoxLayout(chat_box)

        chat_layout_inner.setContentsMargins(5, 5, 5, 5)

        

        self.chat_log = QTextEdit()

        self.chat_log.setFont(QFont("Courier New", 10))

        self.chat_log.setReadOnly(True)

        self.chat_log.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.chat_log.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.chat_log.setStyleSheet("""

            QTextEdit {

                background: #050000; color: #ff0000; border: none; padding: 10px;

            }

        """)

        # Ініціалізуємо історію розмови. Стартове текстове привітання
        # більше не додаємо: після готовності Алекс каже його голосом.
        self.conversation_history = []

        chat_layout_inner.addWidget(self.chat_log)

        chat_layout.addWidget(chat_box, stretch=1)



        # Поле введення (низ)

        input_box = QGroupBox("⌨ Ваше повідомлення")

        input_layout = QVBoxLayout(input_box)

        input_layout.setContentsMargins(5, 5, 5, 5)

        self.input_field = QLineEdit()

        self.input_field.setFont(QFont("Courier New", 10))

        self.input_field.setStyleSheet("""

            QLineEdit {

                background: #050000; color: #ff0000; border: none; padding: 8px;

            }

        """)

        self.input_field.setPlaceholderText("Введіть текст… (Ctrl+V — вставити фото з буфера обміну)")

        self.input_field.setMaximumHeight(35)

        self.input_field.returnPressed.connect(self.send_message)

        # Перехоплюємо Ctrl+V, щоб вставляти фото з буфера обміну
        self.input_field.installEventFilter(self)

        # Поле введення й Stop праворуч — в одному рядку
        input_row = QHBoxLayout()

        input_row.setContentsMargins(0, 0, 0, 0)

        input_row.setSpacing(6)

        input_row.addWidget(self.input_field, stretch=1)

        self.stop_btn = QPushButton("⏹ Stop")

        self.stop_btn.setObjectName("stopBtn")

        self.stop_btn.setFixedHeight(35)

        self.stop_btn.setToolTip("Зупинити озвучення або генерацію")

        self.stop_btn.setEnabled(False)

        self.stop_btn.clicked.connect(self.stop_active)

        input_row.addWidget(self.stop_btn)

        input_layout.addLayout(input_row)

        chat_layout.addWidget(input_box)



        # --- Голосовий режим: мікрофон, озвучення, зупинка -----------------

        self._init_voice_panel(chat_layout)

        self._sync_stop_button()



        # Кнопки прибрано за запитом користувача

        # (вихід через меню 📋 Меню → ❌ Вихід)



        # Вкладка налаштувань

        settings_tab = SettingsTab(self)

        self.settings_tab = settings_tab



        # Вкладка команд

        commands_tab = CommandsTab(self)

        self.commands_tab = commands_tab



        # зберегти незбережені зміни команд при будь-якому виході

        # (кнопка ❌ Вихід, закриття вікна, kill -TERM тощо)

        instance = QApplication.instance()

        if instance is not None:

            instance.aboutToQuit.connect(commands_tab.flush_autosave)



        self.tabs.addTab(chat_tab, "💬 Чат")

        self.tabs.addTab(settings_tab, "⚙ Налаштування")

        self.tabs.addTab(commands_tab, "⚡ Команди")

        layout.addWidget(self.tabs)



        # Нагадування: завантаження збережених + таймер перевірки

        self.load_reminders()

        self.reminder_timer = QTimer(self)

        self.reminder_timer.timeout.connect(self.check_reminders)

        self.reminder_timer.start(1000)



        # Оновити відображення чату після створення всіх віджетів

        self.refresh_chat_display()

        QTimer.singleShot(400, self.show_overdue_reminders)

        self._init_startup_overlay()

        # Чат готовий одразу після побудови UI — не чекаємо голосових моделей.
        startup_log("chat_ready")
        self.startup.update(chat_ready=True)

    # -------------------------------------------------- старт/готовність ----

    def _init_startup_overlay(self):
        self.startup_overlay = StartupOverlay(self.central_widget)
        self.startup_overlay.hide()
        self.startup_overlay.raise_()
        self._startup_pulse = QTimer(self)
        self._startup_pulse.setInterval(600)
        self._startup_pulse.timeout.connect(self.startup_overlay.tick)
        self._startup_timeout = QTimer(self)
        self._startup_timeout.setSingleShot(True)
        self._startup_timeout.timeout.connect(self._on_startup_timeout)

    def _position_overlay(self):
        overlay = getattr(self, "startup_overlay", None)
        if overlay is not None and hasattr(self, "tabs"):
            overlay.setGeometry(self.tabs.geometry())

    def showEvent(self, event):
        super().showEvent(event)
        if self._post_show_init_done:
            return
        self._post_show_init_done = True
        startup_log("window_shown")

        overlay = self.startup_overlay
        self._position_overlay()
        overlay.show()
        overlay.raise_()
        self._startup_pulse.start()

        self.startup.status("ui_shown", "Запуск…")
        self.startup.update(ui_shown=True)
        QTimer.singleShot(0, self._post_show_init)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_overlay()

    def _on_startup_status(self, stage, text):
        overlay = getattr(self, "startup_overlay", None)
        if overlay is not None and overlay.isVisible():
            overlay.set_status(text)

    def _post_show_init(self):
        """Усе важке — після першого кадру, у фоні або в рушії."""
        startup_log("voice_init_scheduled")
        self._start_mic_scan()

        # Голос не потрібен взагалі (wake вимкнено + озвучення вимкнено) —
        # рухій не запускаємо. Якщо wake вимкнено, а TTS увімкнено, чат уже
        # готовий, але модель усе одно треба підвантажити для привітання.
        if not (self.startup.wake_enabled or self.startup.voice_enabled):
            startup_log("voice_init_skipped")
            return

        self._startup_in_progress = True
        self._startup_timeout.start(25000)

        if not VOICE_AVAILABLE or not venv_ready():
            reason = ("Голос недоступний: немає .venv-voice"
                      if VOICE_AVAILABLE
                      else "Голос недоступний: модуль не імпортувався")
            if self.startup.wake_enabled or self.startup.voice_enabled:
                self.startup.status("voice_unavailable", reason)
                self.startup.fail(reason)
            return

        self.startup.status("voice_engine_start", "Голосовий рухій…")
        self._boot_voice_engine()

    def _on_app_ready(self):
        startup_log("app_ready")
        self._startup_in_progress = False
        self._startup_timeout.stop()
        self._startup_pulse.stop()
        if hasattr(self, "startup_overlay"):
            self.startup_overlay.hide()

        # Прапорець «привітати після завантаження TTS» — навіть якщо
        # готовність досягнута раніше, ніж модель озвучення.
        self._startup_greeting_wanted = bool(self.voice_enabled)
        if self._startup_greeting_wanted:
            self._speak_startup_greeting()

    def _on_startup_degraded(self, reason):
        self._startup_in_progress = False
        self._startup_greeting_wanted = False
        self._startup_timeout.stop()
        self._startup_pulse.stop()
        if hasattr(self, "startup_overlay"):
            self.startup_overlay.hide()
        if hasattr(self, "voice_status"):
            self.voice_status.setText(self._voice_status("🔴 %s" % reason))

    def _on_startup_timeout(self):
        if not self.startup.is_pending():
            return
        # Пізніше привітання вже не потрібне — готовність закрито таймаутом.
        self._startup_greeting_wanted = False
        if self.startup.wake_enabled and not self.startup.wake_ready:
            reason = "Мікрофон недоступний — пишіть у чат або натисніть 👂"
        else:
            reason = "Запуск перервано — чат працює"
        self.startup.fail(reason)

    def _start_mic_scan(self, force=False):
        _prune_threads()
        worker = getattr(self, "_mic_scan_thread", None)
        if worker is not None and worker.isRunning():
            return
        worker = _track(MicScanWorker(force=force, parent=self))
        worker.result.connect(self._on_mic_scan_result)
        worker.failed.connect(self._on_mic_scan_failed)
        self._mic_scan_thread = worker
        startup_log("mic_scan_scheduled")
        worker.start()

    def _on_mic_scan_result(self, devices):
        startup_log("mic_scan_done", "%d пристроїв" % len(devices or []))
        self.refresh_mic_devices(devices or [])

    def _on_mic_scan_failed(self, message):
        log.warning("сканування мікрофонів не вдалося: %s", message)

    def _speak_startup_greeting(self):
        """Один раз, голосом, без рядка в історії чату."""
        if (not self.voice_enabled
                or not getattr(self, "_startup_greeting_wanted", False)
                or self._startup_greeting_done):
            return
        engine = getattr(self, "voice_engine", None)
        if engine is None or not engine.alive:
            return

        self._startup_greeting_done = True
        self._startup_greeting_pending = True
        self._startup_greeting_wanted = False
        voice_log("стартове привітання: Готовий до роботи, містере Харісон.")

        # Готовий WAV граємо одразу — без завантаження TTS у черзі рушія.
        # Якщо файла немає (рідкісний голос/пошкодження), падаємо на speak().
        wav = greeting_wav_path(self.voice_name)
        if os.path.isfile(wav):
            engine.play(wav)
        else:
            engine.speak("Готовий до роботи, містере Харісон.",
                         voice=self.voice_name)

    def _request_tts(self):
        if (not self.voice_enabled or self.startup.tts_ready
                or getattr(self, "_tts_requested", False)):
            return
        engine = getattr(self, "voice_engine", None)
        if engine is None or not engine.alive:
            return
        self._tts_requested = True
        self.startup.status("tts_load", "Голосовий рухій…")
        engine.load_tts(self.voice_name)



    # ============================================================

    #  ГОЛОСОВИЙ РЕЖИМ

    #  мікрофон -> Whisper large-v3-turbo -> чат з ШІ ->

    #  відповідь -> Ukrainian TTS (Dmytro) -> колонки

    #  Усе локально. Хмарних API немає.

    # ============================================================

    # Мікрофон на старті часто зайнятий — пробуємо ще, поки користувач

    # не вимкнув слух сам.

    WAKE_RETRY_DELAY = 8          # секунд між спробами

    WAKE_RETRY_LIMIT = 12         # скільки разів поспіль



    VOICE_STYLE = """

        QPushButton {

            background: #1a0505; color: #ff0000;

            border: 2px solid #ff0000; border-radius: 8px;

            font-size: 16px; padding: 0;

        }

        QPushButton:hover { background: #ff0000; color: #000; }

        QPushButton:pressed { background: #8b0000; color: #000; }

        QPushButton:disabled { border-color: #550000; color: #660000; background: #150000; }

        QPushButton#micOn {

            background: #ff0000; color: #000;

            border-color: #ff5555; font-weight: bold;

        }

        QPushButton#wakeOn {

            background: #ff0000; color: #000;

            border-color: #ff5555; font-weight: bold;

        }

        QPushButton#wakeArmed {

            background: #ff8800; color: #000;

            border-color: #ffcc00; font-weight: bold;

        }

        QLabel { color: #ff0000; font-family: 'Courier New'; font-size: 11px; }

    """



    @staticmethod

    def _clean_wake_word(text):

        return clean_wake_word(text)



    def _init_voice_panel(self, chat_layout):

        """Панель мікрофона / озвучення під полем введення."""

        # Голосовий лог — з нуля на кожен запуск, щоб не рос вічно

        try:

            os.makedirs(os.path.dirname(VOICE_LOG), exist_ok=True)

            with open(VOICE_LOG, "w", encoding="utf-8") as log:

                log.write("=== застосунок запущено ===\n")

        except OSError:

            pass

        # --- збереження налаштувань голосу ---

        self.voice_settings = QSettings("ShitChat", "Voice")

        self.voice_enabled = str(

            self.voice_settings.value("tts_enabled", "true")).lower() == "true"

        self.voice_name = self.voice_settings.value("voice", "oleksa")

        self._voice_turn = False       # поточний хід прийшов з мікрофона

        self._voice_busy = False       # синтез/розпізнавання в процесі

        self._asr_busy = False         # окремо: розпізнавання (не Stop-кнопка)

        self._tts_busy = False         # окремо: синтез/озвучення

        self._voice_stopped = False    # ігноруємо застарілий TTS після Stop

        self._voice_playing = False    # триває відтворення озвучки

        self._voice_ready = False      # рушій уже завантажив Whisper

        self._voice_wav = None

        # --- режим «завжди слухаю» ---

        self.wake_word = clean_wake_word(

            self.voice_settings.value("wake_word", "алекс"))

        self.wake_beep = str(

            self.voice_settings.value("wake_beep", "true")).lower() == "true"

        try:

            self.wake_timeout = float(self.voice_settings.value(

                "wake_timeout", 10))

        except (TypeError, ValueError):

            self.wake_timeout = 10.0

        # Перевага зберігається окремо; активний пристрій обчислюємо
        # за поточним списком: зник — тимчасово default, перевагу не стираємо.
        self.preferred_mic = preferred_mic_value(self.voice_settings)

        if self.voice_settings.value("preferred_mic", None) is None:

            self.voice_settings.setValue("preferred_mic", self.preferred_mic)

        # Кеш може бути застарілим — це лише миттєвий старт, свіжий список
        # прийде з фонового MicScanWorker. Ніякого синхронного сканування.
        self.wake_mic_device = resolve_microphone(
            self.preferred_mic, load_mic_cache() or [])

        self.listen_always = str(

            self.voice_settings.value(

                "listen_always", "false")).lower() == "true"

        # Стартове _wake_wanted визначається саме нею; listen_always лишився

        # для сумісності зі старими конфігами і на старт більше не впливає.

        self.autolisten = str(

            self.voice_settings.value(

                "autolisten", "false")).lower() == "true"

        self._wake_wanted = self.autolisten

        # Стан менеджера готовності: wake увімкнено = чекаємо слова «Алекс»;
        # TTS потрібен лише тоді, коли користувач не вимкнув озвучення.
        self.startup.update(voice_enabled=self.voice_enabled,
                            wake_enabled=bool(self.autolisten))

        self._wake_listening = False   # рушій справді слухає

        self._wake_state = "off"

        self._wake_tries = 0           # спроб відкрити мікрофон поспіль

        # UI-таймери для стану «почули слово» (очікування команди):
        # рахунок зворотний у статусі + блімання кнопки 👂.
        self._wake_armed_deadline = 0.0
        self._wake_armed_timer = QTimer(self)
        self._wake_armed_timer.setInterval(1000)
        self._wake_armed_timer.timeout.connect(self._tick_wake_armed)
        self._wake_blink_timer = QTimer(self)
        self._wake_blink_timer.setInterval(450)
        self._wake_blink_timer.timeout.connect(self._blink_wake_button)
        self._wake_blink_on = False



        row = QHBoxLayout()

        row.setContentsMargins(2, 2, 2, 2)

        row.setSpacing(5)



        # Мікрофон: почати / завершити запис

        self.mic_btn = QPushButton("🎤")

        self.mic_btn.setObjectName("micBtn")

        self.mic_btn.setFixedSize(34, 32)

        self.mic_btn.setToolTip("Голосовий режим — почати запис")

        self.mic_btn.setStyleSheet(self.VOICE_STYLE)

        self.mic_btn.clicked.connect(self.toggle_recording)

        row.addWidget(self.mic_btn)



        # Завжди слухаю: реакція лише на слово-активатор

        self.wake_btn = QPushButton("👂")

        self.wake_btn.setObjectName("wakeBtn")

        self.wake_btn.setFixedSize(34, 32)

        self.wake_btn.setCheckable(True)

        self.wake_btn.setToolTip(

            "Завжди слухаю — відповідає лише на слово «%s».\n"

            "Після слова — короткий сигнал" % self.wake_word.capitalize())

        self.wake_btn.setStyleSheet(self.VOICE_STYLE)

        self.wake_btn.toggled.connect(self.toggle_wake_listening)

        row.addWidget(self.wake_btn)



        # Озвучення: ввімкнути / вимкнути

        self.speak_btn = QPushButton("🔊" if self.voice_enabled else "🔇")

        self.speak_btn.setObjectName("speakBtn")

        self.speak_btn.setFixedSize(34, 32)

        self.speak_btn.setToolTip("Озвучення відповідей: увімкнено/вимкнено")

        self.speak_btn.setStyleSheet(self.VOICE_STYLE)

        self.speak_btn.clicked.connect(self.toggle_voice_output)

        row.addWidget(self.speak_btn)



        # Статус голосового режиму

        self.voice_status = QLabel("🎤 голос вимкнено")

        self.voice_status.setStyleSheet(

            "color: #8b0000; font-family: 'Courier New'; font-size: 11px;")

        row.addWidget(self.voice_status, stretch=1)



        chat_layout.addLayout(row)



        if not VOICE_AVAILABLE:

            self.mic_btn.setEnabled(False)

            self.wake_btn.setEnabled(False)

            self.speak_btn.setEnabled(False)

            self.voice_status.setText(

                "🎤 модуль голосу не імпортувався: %s"

                % _VOICE_IMPORT_ERROR)

            # Позначаємо бажання користувача, щоб _post_show_init() показав
            # degraded, а не хибне «готово» без голосу.
            settings = QSettings("ShitChat", "Voice")
            self.startup.update(
                voice_enabled=str(settings.value(
                    "tts_enabled", "true")).lower() == "true",
                wake_enabled=str(settings.value(
                    "autolisten", "false")).lower() == "true")

            return



        # --- рухій (окремий процес у .venv-voice) ---

        self.voice_engine = VoiceEngineClient(self)

        self.voice_engine.died.connect(self.on_voice_died)

        self.voice_engine.note.connect(self.on_voice_note)

        self.voice_engine.engine_started.connect(self.on_engine_started)

        self.voice_engine.asr_ready.connect(self.on_asr_ready)

        self.voice_engine.tts_ready.connect(self.on_tts_ready)

        self.voice_engine.ready.connect(self.on_voice_ready)

        self.voice_engine.asr_result.connect(self.on_voice_transcribed)

        self.voice_engine.asr_failed.connect(self.on_asr_failed)

        self.voice_engine.asr_busy.connect(self._set_asr_busy)

        self.voice_engine.tts_result.connect(self.on_voice_speech_ready)

        self.voice_engine.tts_failed.connect(self.on_tts_failed)

        self.voice_engine.tts_busy.connect(self._set_tts_busy)

        self.voice_engine.playing_changed.connect(self.on_playback_changed)

        # --- режим «завжди слухаю» ---

        self.voice_engine.wake_state.connect(self.on_wake_state)

        self.voice_engine.wake_command.connect(self.on_wake_command)

        self.voice_engine.wake_failed.connect(self.on_wake_failed)

        self.voice_engine.wake_timeout.connect(self.on_wake_timeout)

        self.voice_engine.wake_interrupt.connect(self.on_wake_interrupt)

        self.voice_engine.engine_log.connect(self.on_engine_log)



        # --- запис з мікрофона ---

        mic = self.wake_mic_device or {}
        self.recorder = MicRecorder(

            self, device=mic.get("alsa"), pulse_source=mic.get("pulse"))

        self.recorder.started.connect(self.on_recording_started)

        self.recorder.stopped.connect(self.on_recording_stopped)

        self.recorder.failed.connect(self.on_voice_error)

        self.recorder.tick.connect(self.on_recording_tick)

        # Синхронізувати вибір вкладки з поточним станом мікрофонів.

        self.refresh_mic_devices(
            getattr(getattr(self, "settings_tab", None),
                    "_mic_devices", None))



        # Сам рухій і моделі стартують після першого кадру — див.
        # _post_show_init(). Тут лише готуємо UI.
        self.voice_status.setText("🎤 готую голосовий рухій…")
        self._update_voice_buttons()



    def _asr_load_args(self):
        return dict(asr_device=str(self.voice_settings.value(
                        "asr_device", "cpu")),
                    compute_type=str(self.voice_settings.value(
                        "compute_type", "int8")))

    def _boot_voice_engine(self):
        """Запустити рухій. Моделі підвантажуються етапно.

        Після першого кадру (_startup_in_progress) порядок такий:
        ASR -> wake -> TTS. Пізніше, за потреби користувача, — лише те,
        що справді потрібно.
        """
        if not hasattr(self, "voice_engine"):
            return

        if self.voice_engine.alive:
            return

        self.voice_status.setText("⏳ запускаю голосовий рухій…")
        if not self.voice_engine.start():
            if self.startup.is_pending():
                self.startup.fail("не вдалося запустити голосовий рухій")

        self._update_voice_buttons()

    def on_engine_started(self):
        """Сигнал від клієнта: процес рушія живий."""
        startup_log("voice_engine_started")

        # wake=off: готовність чату настала раніше, ніж старт рушія,
        # тому привітання могло не знайти живий engine. Пробуємо зараз.
        if getattr(self, "_startup_greeting_wanted", False):
            self._speak_startup_greeting()

        if self._startup_in_progress:
            if self.startup.wake_enabled:
                self.voice_status.setText("⏳ завантажую Whisper…")
                self.voice_engine.load_asr(**self._asr_load_args())
            elif self.voice_enabled:
                # wake вимкнено: привітання вже відправлено з WAV, тепер
                # фоном готуємо TTS для відповідей і нагадувань.
                self._request_tts()
            return

        # Пізніший запуск (користувач натиснув 🎤/👂): підвантажуємо те,
        # що потрібно саме зараз.
        if self._wake_wanted and not self._voice_ready:
            self.voice_engine.load_asr(**self._asr_load_args())
        if self.voice_enabled:
            self._request_tts()

    def on_asr_ready(self):
        startup_log("asr_ready")
        self._voice_ready = True
        self._update_voice_buttons()
        if self._wake_wanted and not self.startup.wake_ready:
            self.start_wake_listening(quiet=True)

    def on_tts_ready(self):
        self.startup.update(tts_ready=True)
        self.voice_status.setText(self._voice_status("🎤 голос готовий"))

    def on_asr_failed(self, message):
        voice_log("Whisper не завантажився: %s" % message)
        self.voice_status.setText("🔴 Whisper: %s" % message)
        if self.startup.is_pending() and self.startup.wake_enabled:
            self.startup.fail("Whisper недоступний: %s" % message)

    def on_tts_failed(self, message):
        voice_log("TTS не завантажився: %s" % message)
        self._tts_requested = False
        self.voice_status.setText(self._voice_status("🔴 TTS: %s" % message))
        # TTS не є частиною готовності чату — привітання просто не звучить.
        self._on_reminder_playback_done()



    # -------------------------------------------------- кнопки ---------

    def on_voice_ready(self):
        """Сумісність: старий сигнал ready означає завантажений Whisper."""
        self._voice_ready = True
        self._update_voice_buttons()



    def toggle_recording(self):

        """Кнопка мікрофона: почати або завершити запис."""

        if not hasattr(self, "recorder"):

            return

        # Під час озвування не записуємо — щоб Алекс не чув себе

        if self._voice_playing:

            self.add_sys_message(

                "⏸ Озвучення ще триває. Зупини ⏹ або дочекайся кінця.")

            return

        if self.recorder.is_recording:

            self.recorder.stop()

        else:

            if self._wake_listening:

                # мікрофон один: спершу знімаємо його з постійного слухання

                # і даємо рушію закрити пристрій перед записом

                self.stop_wake_listening(quiet=True)

                QTimer.singleShot(300, self._start_recording)

                return

            self._start_recording()



    def _start_recording(self):

        """Фактичний старт запису (після звільнення мікрофона)."""

        if not hasattr(self, "recorder") or self.recorder.is_recording:

            return

        self._boot_voice_engine()

        # Перед записом перевіряємо, чи не повернувся бажаний мікрофон.

        self.refresh_mic_devices()

        self.recorder.start()



    def toggle_wake_listening(self, checked):

        """Кнопка 👂: ввімкнути або вимкнути режим «завжди слухаю»."""

        if not hasattr(self, "voice_engine"):

            self._set_wake_button(False)

            return

        if checked:

            self.start_wake_listening()

        else:

            self.stop_wake_listening()



    def start_wake_listening(self, quiet=False):

        """Слухати постійно, реагувати лише на слово-активатор."""

        if not hasattr(self, "voice_engine") or not venv_ready():

            if not quiet:

                self.add_sys_message(

                    "🎤 немає голосового рушія (.venv-voice) — встанови "

                    "його через voice/install_voice.sh")

            self._wake_wanted = False
            self.startup.update(wake_enabled=False, wake_ready=False)

            self._set_wake_button(False)

            return

        if self.recorder.is_recording:

            self.recorder.cancel()            # мікрофон може бути один

        self._wake_wanted = True

        # Якщо слух увімкнули під час старту — перераховуємо готовність.
        self.startup.update(wake_enabled=True)

        self._remember_listen(True)

        self._set_wake_button(True)

        self._boot_voice_engine()

        if not self._voice_ready:

            # модель ще вантажиться — почнемо, як тільки буде готово

            self.voice_status.setText("⏳ готую режим «завжди слухаю»…")

            return

        # стан «слухаю» ставиться лише згідно з подією wake_state:

        # якщо рушій не зміг відкрити мікрофон — це має бути видно

        # Перед стартом слухання перевіряємо доступність preferred_mic.
        self.refresh_mic_devices()

        self.voice_engine.start_wake(word=self.wake_word,

                                     beep=self.wake_beep,

                                     timeout=self.wake_timeout,

                                     device=(self.wake_mic_device or {}).get("wake"),

                                     interrupt=True)

        if not quiet:

            self.add_sys_message(

                "👂 Слухаю завжди. Скажи «%s» — і я відповім."

                % self.wake_word.capitalize())



    def stop_wake_listening(self, quiet=False):

        """Зняти мікрофон із постійного слухання."""

        self._wake_wanted = False
        self.startup.update(wake_enabled=False, wake_ready=False)

        self._wake_state = "off"

        if hasattr(self, "voice_engine") and self.voice_engine.alive:

            self.voice_engine.stop_wake()

        self._wake_listening = False

        self._stop_wake_armed_ui()

        self._remember_listen(False)

        self._set_wake_button(False)

        if not quiet and hasattr(self, "voice_status"):

            self.voice_status.setText("🎤 запис натисканням 🎤")

        self._update_voice_buttons()



    def _remember_listen(self, on):

        """Стан «слухаю» тримаємо у Voice.conf.



        Галочки «завжди слухати» більше немає — тож синхронізувати

        нічого, окрім самої памʼяті.

        """

        self.listen_always = bool(on)

        self.voice_settings.setValue("listen_always", bool(on))

        self.voice_settings.sync()



    def _set_wake_button(self, on):

        btn = getattr(self, "wake_btn", None)

        if btn is None:

            return

        if btn.isChecked() != on:

            btn.blockSignals(True)

            btn.setChecked(on)

            btn.blockSignals(False)

        btn.setObjectName("wakeOn" if on else "wakeBtn")

        btn.setStyleSheet(self.VOICE_STYLE)

        btn.setToolTip(

            "Слухаю завжди — натисни, щоб вимкнути" if on else

            "Завжди слухаю — відповідає лише на слово «%s».\n"

            "Після слова — короткий сигнал" % self.wake_word.capitalize())



    def wake_status_text(self):

        """Рядок статусу для режиму «завжди слухаю»."""

        word = (self.wake_word or "алекс").strip().capitalize()

        state = getattr(self, "_wake_state", "")

        if state == "armed":

            return "🎯 «%s» почув — скажи команду!" % word

        if state == "hearing":

            return "🎤 чую… (слово «%s»)" % word

        return "👂 завжди слухаю… слово: «%s»" % word



    def _voice_status(self, text):

        """Тимчасовий статус не затирає режим постійного слухання."""

        if getattr(self, "_wake_listening", False) and text:

            return self.wake_status_text()

        return text



    def refresh_mic_devices(self, devices=None, force=False, background=True):

        """Оновити список і заново вибрати активний мікрофон.

        Ніколи не блокуємо UI скануванням: якщо devices не передано,
        беремо кеш і (після показу вікна) плануємо фонове оновлення.
        Якщо `preferred_mic` знову доступний — повертаємося до нього.
        Якщо його немає — активним стає default, але збережена перевага
        лишається недоторканою.
        """

        if devices is None:
            devices = load_mic_cache() or []
            if (background and getattr(self, "_post_show_init_done", False)
                    and (force or load_mic_cache(_MIC_CACHE_TTL) is None)):
                self._start_mic_scan(force=force)

        devices = devices or []

        preferred = getattr(self, "preferred_mic", None)

        active = resolve_microphone(preferred, devices)

        previous = getattr(self, "wake_mic_device", None)

        self.wake_mic_device = active

        self._apply_mic_to_recorder()

        tab = getattr(self, "settings_tab", None)

        if tab is not None and hasattr(tab, "mic_device_combo"):

            if (hasattr(tab, "set_mic_devices")
                    and getattr(tab, "_mic_devices", None) != devices):
                tab.set_mic_devices(devices)

            tab._mic_devices = devices

            # Комбо показує Default тимчасово — перевагу не стираємо.
            tab._mic_fallback = preferred is not None and active is None

            combo = tab.mic_device_combo

            idx = combo.findData(mic_data(active))

            if idx < 0:

                idx = 0   # «За замовчуванням (Default)»

            if combo.currentIndex() != idx:

                combo.blockSignals(True)

                combo.setCurrentIndex(idx)

                combo.blockSignals(False)

        if (previous or {}).get("id") != (active or {}).get("id"):

            voice_log("активний мікрофон: %s"
                      % ((active or {}).get("label") or "за замовчуванням"))

        return devices



    def _apply_mic_to_recorder(self):

        """Передати вибраний мікрофон у запис кнопкою 🎤."""

        recorder = getattr(self, "recorder", None)

        if recorder is None:
            return

        mic = self.wake_mic_device or {}

        recorder.device = mic.get("alsa") or "default"

        recorder.pulse_source = mic.get("pulse")



    def wake_settings_changed(self):

        """Налаштування «завжди слухаю» змінилися у вкладці ⚙."""

        tab = getattr(self, "settings_tab", None)

        if tab is None or not hasattr(tab, "wake_word_edit"):

            return

        self.wake_word = clean_wake_word(tab.wake_word_edit.text())

        self.wake_beep = tab.wake_beep_box.isChecked()

        if hasattr(tab, "mic_device_combo"):

            if not getattr(tab, "_mic_fallback", False):

                chosen = resolve_microphone(
                    tab.mic_device_combo.currentData(),
                    getattr(tab, "_mic_devices", None))

                self.preferred_mic = mic_data(chosen)

                self.voice_settings.setValue(
                    "preferred_mic", self.preferred_mic)

            self.refresh_mic_devices(getattr(tab, "_mic_devices", None))

        self.voice_settings.setValue("wake_word", self.wake_word)

        self.voice_settings.setValue("wake_beep", self.wake_beep)

        # Дзеркало для старих конфігів: тут зберігаємо активний пристрій,
        # а не перевагу (вона вже в preferred_mic).
        if hasattr(tab, "mic_device_combo"):
            self.voice_settings.setValue(
                "wake_mic_device", mic_data(self.wake_mic_device))

        # Оновити голос озвучення у головному вікні та у рушії (якщо живий)
        if hasattr(tab, "voice_combo"):
            self.voice_name = tab.voice_combo.currentData() or "oleksa"
            self.voice_settings.setValue("voice", self.voice_name)
            if hasattr(self, "voice_engine") and self.voice_engine.alive:
                self.voice_engine.set_voice(self.voice_name)

        self.voice_settings.sync()

        if self._wake_listening:

            # рушій уже слухає — оновити слово й сигнал на ходу

            self.voice_engine.start_wake(word=self.wake_word,

                                         beep=self.wake_beep,

                                         timeout=self.wake_timeout,
                                         device=(self.wake_mic_device or {}).get("wake"),
                                         interrupt=True)

            self.voice_status.setText(self.wake_status_text())



    def toggle_voice_output(self):

        """Ввімкнути/вимкнути озвучення відповідей."""

        self.voice_enabled = not self.voice_enabled
        self.startup.update(voice_enabled=self.voice_enabled)

        self.voice_settings.setValue("tts_enabled", self.voice_enabled)

        self.voice_settings.sync()

        if not self.voice_enabled:

            self.stop_speaking()

        self.speak_btn.setText("🔊" if self.voice_enabled else "🔇")

        self.speak_btn.setToolTip(

            "Озвучення відповідей: %s" %

            ("увімкнено" if self.voice_enabled else "вимкнено"))

        self._update_voice_buttons()

        self.add_sys_message(

            "🔊 Озвучення відповідей %s"

            % ("увімкнено" if self.voice_enabled else "вимкнено"))



    def stop_speaking(self):

        """Зупинити поточне озвучення (кнопка Stop або вимкнення TTS)."""

        if not hasattr(self, "voice_engine"):

            return

        if self._voice_playing or self._tts_busy:

            try:

                self.voice_engine.stop_playback()

                if self._tts_busy:

                    # синтез може йти без відтворення — теж перериваємо

                    self.voice_engine.send({"cmd": "stop"})

            except Exception as exc:

                voice_log("зупинка озвучення: %s" % exc)

        self._voice_playing = False

        self._tts_busy = False

        self._voice_busy = bool(getattr(self, "_asr_busy", False))

        self._voice_stopped = True

        self._update_voice_buttons()

        self._sync_stop_button()



    def on_wake_interrupt(self, word=None):

        """Голосовий Stop: перервати звичайне мовлення, але не нагадування."""

        if getattr(self, "_reminder_speech_count", 0) > 0:

            voice_log("голосовий Stop проігноровано: говорить нагадування")

            return

        voice_log("голосовий Stop: %s"
                  % (word or getattr(self, "wake_word", "алекс")))

        self.stop_speaking()



    def _active_agent_worker(self):

        """Поточний живий worker агента, якщо він ще працює."""

        worker = getattr(self, "worker", None)

        if worker is not None and worker.isRunning():

            return worker

        return None


    def _set_generating(self, active):

        self._generating = bool(active)

        self._sync_stop_button()


    def _sync_stop_button(self):

        """Stop увімкнений лише поки йде озвучення або генерація."""

        btn = getattr(self, "stop_btn", None)

        if btn is None:

            return

        voice_active = bool(getattr(self, "_voice_playing", False)
                            or getattr(self, "_tts_busy", False))

        generating = bool(getattr(self, "_generating", False)
                          or self._active_agent_worker() is not None)

        btn.setEnabled(voice_active or generating)

        if voice_active:

            btn.setToolTip("Зупинити озвучення")

        elif generating:

            btn.setToolTip("Зупинити генерацію відповіді")

        else:

            btn.setToolTip("Зупинити озвучення або генерацію")


    def stop_active(self):

        """Stop: спершу озвучення, інакше — активний запит до ШІ."""

        if (getattr(self, "_voice_playing", False)
                or getattr(self, "_tts_busy", False)):

            self.stop_speaking()

            if hasattr(self, "voice_status"):

                self.voice_status.setText(
                    self._voice_status("⏹ озвучення зупинено"))

            return

        worker = self._active_agent_worker()

        if worker is not None:

            # Кооперативне скасування: без terminate() і без блокування UI.

            worker.cancel()

            self._replace_waiting("🛑 Генерацію зупинено.",
                                  getattr(self, "_waiting_msg_index", None))

            self._set_generating(False)

            return

        self._set_generating(False)



    # -------------------------------------------------- сигнали ---------

    def on_recording_started(self):

        self.mic_btn.setText("⏹")

        self.mic_btn.setObjectName("micOn")

        self.mic_btn.setStyleSheet(self.VOICE_STYLE)

        self.mic_btn.setToolTip("Записую… натисни щоб зупинити")

        self.voice_status.setText("🔴 записую… 0.0 с")



    def on_recording_tick(self, seconds):

        if self.recorder.is_recording:

            self.voice_status.setText("🔴 записую… %.1f с" % seconds)



    def on_recording_stopped(self, wav_path):

        self._voice_playing = False

        self.mic_btn.setText("🎤")

        self.mic_btn.setObjectName("micBtn")

        self.mic_btn.setStyleSheet(self.VOICE_STYLE)

        self.mic_btn.setToolTip("Голосовий режим — почати запис")

        self.voice_status.setText("⏳ розпізнаю голос…")

        self._voice_wav = wav_path

        self.voice_engine.transcribe(wav_path)



    def on_voice_transcribed(self, text):

        """Розпізнаний текст показати в чаті й віддати ШІ."""

        self.voice_status.setText(self._voice_status("🎤 текст розпізнано"))

        if not text:

            self.add_sys_message("🎤 Нічого не розпізнано. Скажіть ще раз.")

            self._voice_turn = False

            return

        # Далі — звичайний шлях чату: ті ж команди, той самий ШІ,

        # тільки підпис у чаті «Ви (голос)».

        self._voice_turn = True

        self.input_field.setText(text)

        self.send_message(sender="Ви (голос)")



    # ------------------------------------- режим «завжди слухаю» -----

    def on_wake_state(self, state):

        """Рушій каже, що слухає, почув звук або впіймав слово-активатор."""

        prev = self._wake_state

        self._wake_state = state

        if state == "off":

            self._stop_wake_armed_ui()

            self._wake_listening = False

            self._set_wake_button(self._wake_wanted)

        elif state in ("listening", "armed", "hearing"):

            # подія могла прийти вже після вимкнення — не піднімаємо слух знову

            if not self._wake_wanted:

                return

            if not self._wake_listening:

                voice_log("слухаю: %s" % state)

                self._wake_tries = 0       # успіх — лічильник спроб з нуля

            self._wake_listening = True

            # Реальне підтвердження готовності — подія від рушія, а не факт
            # виклику start_wake(): мікрофон міг не відкритися.
            if state == "listening" and not self.startup.wake_ready:
                startup_log("wake_listening_confirmed")
                self.startup.update(wake_ready=True)

            self._set_wake_button(True)

            if state == "armed":

                # очікуємо команду після слова-активатора: рахунок зворотний
                # у статусі і блімання кнопки — щоб було очевидно, що слухаємо зараз

                self._wake_armed_deadline = time.time() + self.wake_timeout

                self._wake_armed_timer.start()

                self._wake_blink_timer.start()

                self._tick_wake_armed()

            elif prev == "armed":

                # команду відробили або час вийшов — повертаємося до тихого слухання

                self._stop_wake_armed_ui()

            self.voice_status.setText(self.wake_status_text())

        self._update_voice_buttons()

    def _stop_wake_armed_ui(self):

        """Зупинити рахунок зворотний і блімання кнопки 👂."""

        self._wake_armed_timer.stop()

        self._wake_blink_timer.stop()

        btn = getattr(self, "wake_btn", None)

        if btn is not None:

            btn.setObjectName("wakeOn" if self._wake_wanted else "wakeBtn")

            btn.setStyleSheet(self.VOICE_STYLE)

    def _tick_wake_armed(self):

        """Оновити статус із залишком часу на команду після слова."""

        remaining = int(self._wake_armed_deadline - time.time())

        if remaining > 0:

            self.voice_status.setText(

                "🎯 «%s» почув — скажіть команду! (%d с)"

                % ((self.wake_word or "алекс").capitalize(), remaining))

        else:

            self._wake_armed_timer.stop()

            # рушій самостійно спрацює за дедлайном і пришле стан "listening"

    def _blink_wake_button(self):

        """Блімання кнопки 👂, поки очікуємо команду після слова-активатора."""

        btn = getattr(self, "wake_btn", None)

        if btn is None or not self._wake_blink_timer.isActive():

            return

        self._wake_blink_on = not self._wake_blink_on

        btn.setObjectName("wakeArmed" if self._wake_blink_on else "wakeOn")

        btn.setStyleSheet(self.VOICE_STYLE)

    def on_wake_timeout(self):

        """Час на команду після слова вийшов — слухаємо далі."""

        self._stop_wake_armed_ui()

        voice_log("таймаут тригера: час на команду вийшов")

        self.voice_status.setText(self.wake_status_text())

        self.add_sys_message(

            "👂 Час на команду вийшов — слухаю далі. Скажи «%s»."

            % (self.wake_word or "алекс").capitalize())

        self._update_voice_buttons()


    def on_wake_command(self, text):

        """Команда після слова «Алекс» — звичайне повідомлення в чат."""

        text = (text or "").strip()

        if not text:

            return

        voice_log("команда: %s" % text)

        self._voice_turn = True

        self.input_field.setText(text)

        self.send_message(sender="Ви (голос)")



    def on_wake_failed(self, message):

        """Мікрофон не відкрився — не здаємося, пробуємо ще.



        На старті мікрофон часто зайнятий (інша програма, PipeWire ще

        налаштовується), тому одна невдача не повинна назавжди

        вимикати «завжди слухаю».

        """

        voice_log("НЕ ВДАЛОСЯ слухати: %s" % message)

        self._wake_listening = False

        self._set_wake_button(False)

        # Якщо вибраний мікрофон зник/зайнятий — повертаємося до
        # системного за замовчуванням і пробуємо ще раз без нього.
        if getattr(self, "wake_mic_device", None) is not None:
            voice_log("вибраний мікрофон недоступний — "
                      "перехід на мікрофон за замовчуванням")
            # Перевага лишається у preferred_mic — якщо пристрій
            # повернеться, refresh_mic_devices() вибере його знову.
            self.wake_mic_device = None
            self._apply_mic_to_recorder()
            tab = getattr(self, "settings_tab", None)
            if tab is not None:
                tab._mic_fallback = True
            combo = getattr(tab, "mic_device_combo", None)
            if combo is not None and combo.count():
                combo.blockSignals(True)
                combo.setCurrentIndex(0)   # «За замовчуванням»
                combo.blockSignals(False)

        self._wake_tries += 1

        if self.startup.is_pending() and self.startup.wake_enabled:
            self.startup.status("wake_retry", "Очікую «Алекс»…")

        if not self._wake_wanted:

            return

        if self._wake_tries >= self.WAKE_RETRY_LIMIT:

            self._wake_wanted = False
            self.startup.update(wake_enabled=False, wake_ready=False)
            if self.startup.is_pending():
                self.startup.fail("Не вдалося слухати: %s" % message)

            self._set_wake_button(False)

            self._remember_listen(False)

            self.add_sys_message(

                "👂 Не вдалося слухати (%d спроб): %s\n"

                "Перевір мікрофон і натисни 👂 ще раз." %

                (self._wake_tries, message))

            self._update_voice_buttons()

            return

        voice_log("повтор %d/%d через %d с"

                  % (self._wake_tries, self.WAKE_RETRY_LIMIT,

                     self.WAKE_RETRY_DELAY))

        self.voice_status.setText(

            "🔴 слухаю не вийшло (%s) — пробую ще раз…" % message)

        self._update_voice_buttons()   # мікрофон лишається за слухом

        QTimer.singleShot(self.WAKE_RETRY_DELAY * 1000,

                          self._retry_wake_listening)



    def _retry_wake_listening(self):

        """Повторне відкриття мікрофона після невдачі."""

        if not self._wake_wanted or self._wake_listening:

            return

        self.start_wake_listening(quiet=True)



    def on_voice_speech_ready(self, wav_path):

        """Готове озвучення — відтворити."""

        if not wav_path or not self.voice_enabled:

            return

        if getattr(self, "_voice_stopped", False):

            # Stop уже натиснуто: старий TTS-результат більше не грає

            return

        self.voice_engine.play(wav_path)



    def on_playback_changed(self, playing):

        self._voice_playing = bool(playing)

        if playing:

            if getattr(self, "_startup_greeting_pending", False):
                self._startup_greeting_pending = False
                startup_log("ready_greeting_spoken")

            self.voice_status.setText(self._voice_status("🔊 озвучую…"))

        elif self.voice_enabled:

            self.voice_status.setText(self._voice_status("🎤 голос готовий"))

        self._update_voice_buttons()

        self._sync_stop_button()

        if not playing:
            self._on_reminder_playback_done()



    def on_engine_log(self, line):

        """Рядок stderr рушія — у лог. Безцінний шматок бібліотек

        (вони сипляться під час завантаження) пропускаємо."""

        for junk in ("Warning", "INFO:", "return self.fget",

                     "import pkg_resources", "Downloading",

                     "Skipping download", "downloaded.", "Found /"):

            if junk in line:

                return

        voice_log("рушій: %s" % line)



    def on_voice_note(self, message):

        self.voice_status.setText(self._voice_status("🎤 %s" % message))



    def on_voice_died(self, message):

        self._voice_ready = False

        self._wake_listening = False

        self._wake_state = "off"

        self._set_wake_button(False)

        self.voice_status.setText("🔴 голос: %s" % message)

        self._tts_requested = False
        self._restore_reminder_audio()
        self.startup.update(wake_ready=False, tts_ready=False)
        if self.startup.is_pending():
            self.startup.fail("Голосовий рушій недоступний: %s" % message)

        self._update_voice_buttons()



    def on_voice_error(self, message):

        if hasattr(self, "voice_status"):

            self.voice_status.setText(

                self._voice_status("🔴 голос: %s" % message))

        self._voice_turn = False

        if (getattr(self, "_wake_wanted", False)

                and not (hasattr(self, "voice_engine")

                         and self.voice_engine.alive)):

            # рушій не працює — не лишаємо мікрофон у режимі слуху

            self._wake_listening = False

            self._set_wake_button(False)

            self._update_voice_buttons()



    def _set_voice_busy(self, busy):

        # Для сумісності: загальний прапорець, але Stop дивиться на
        # окремі стани TTS/ASR (див. нижче).

        self._voice_busy = bool(busy)

        self._update_voice_buttons()

        self._sync_stop_button()


    def _set_asr_busy(self, busy):

        self._asr_busy = bool(busy)

        self._refresh_voice_busy()


    def _set_tts_busy(self, busy):

        self._tts_busy = bool(busy)

        self._refresh_voice_busy()


    def _refresh_voice_busy(self):

        self._voice_busy = bool(self._asr_busy or self._tts_busy)

        self._update_voice_buttons()

        self._sync_stop_button()



    def _update_voice_buttons(self):

        """Мікрофон не працює під час озвування і під час розпізнавання."""

        if not hasattr(self, "voice_engine"):

            return

        busy = self._voice_playing or self._voice_busy

        recording = self.recorder.is_recording

        # мікрофон один: або запис натисканням, або режим слуху

        # (навіть поки він ще відкривається — інакше перехопить)

        can_record = (venv_ready() and self.voice_engine.alive

                      and not busy and not self._wake_wanted and not recording)

        self.mic_btn.setEnabled(can_record)

        can_wake = (venv_ready() and self.voice_engine.alive

                    and self._voice_ready and not busy and not recording)

        self.wake_btn.setEnabled(can_wake)

        self._sync_stop_button()



    def toggle_maximize(self):

        """Перемикати між максимізованим і нормальним станом"""

        if self.isMaximized():

            self.showNormal()

            self.btn_maximize.setText("□")

        else:

            self.showMaximized()

            self.btn_maximize.setText("❐")



    def mousePressEvent(self, event):

        """Початок перетягування вікна за title bar"""

        if event.button() == Qt.LeftButton:

            # Перевіряємо чи клік був в межах title bar

            if self.title_bar.geometry().contains(self.mapFromGlobal(event.globalPos())):

                self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

                event.accept()



    def mouseMoveEvent(self, event):

        """Перетягування вікна"""

        if event.buttons() == Qt.LeftButton and hasattr(self, '_drag_pos'):

            self.move(event.globalPos() - self._drag_pos)

            event.accept()



    def mouseReleaseEvent(self, event):

        """Кінець перетягування"""

        if hasattr(self, '_drag_pos'):

            del self._drag_pos



    def refresh_chat_display(self):

        """Оновити відображення історії чату"""

        html_parts = []

        for sender, text in self.conversation_history:

            # історія зберігається звичайним текстом (ШІ теж її бачить),

            # екранування робимо лише тут

            safe = (str(text).replace("&", "&amp;").replace("<", "&lt;")

                        .replace(">", "&gt;").replace("\n", "<br>"))

            if sender == "Алекс":

                # Ліва сторона - Алекс (червона пулька)

                html_parts.append(f'''

<table width="100%" style="margin: 10px 0; border-collapse: collapse;">

<tr>

    <td style="width: 70%; text-align: left;">

        <div style="background: #1a0505; border: 2px solid #ff0000; border-radius: 12px;

                    padding: 12px 16px; display: inline-block; max-width: 100%;">

            <b style="color:#ff0000;">{sender}:</b> {safe}

        </div>

    </td>

    <td style="width: 30%;"></td>

</tr>

</table>''')

            else:

                # Права сторона - користувач (без фону, справа)

                html_parts.append(f'''

<table width="100%" style="margin: 10px 0; border-collapse: collapse;">

<tr>

    <td style="width: 30%;"></td>

    <td style="width: 70%; text-align: right;">

        <div style="background: transparent; border: none;

                    padding: 12px 16px; display: inline-block; text-align: left; color: #ff0000; max-width: 100%;">

            <b style="color:#ff0000;">{sender}:</b> {safe}

        </div>

    </td>

</tr>

</table>''')

        self.chat_log.setHtml("".join(html_parts))

        # Автопрокрутка вниз

        self.chat_log.verticalScrollBar().setValue(self.chat_log.verticalScrollBar().maximum())



    def add_message(self, sender, text):

        """Додати повідомлення до історії чату"""

        self.conversation_history.append((sender, text))

        self.refresh_chat_display()



    def _try_reminder_locally(self, text, voice_turn=False):

        """Створити нагадування кодом, якщо фраза — саме запит на це.

        Час і текст рахує `parse_reminder_text`, а не модель. Модель у цьому
        випадку не викликається взагалі, тому хибного «Додав.» не буває.
        Усе інше (перегляд, скасування, питання, час без розбору) лишається
        звичайному агенту.
        """
        if not _REMINDER_CREATE_RE.search(text or ""):
            return False
        if (REMINDER_LIST_RE.search(text) or REMINDER_CANCEL_RE.search(text)
                or REMINDER_CLEAR_DONE_RE.search(text)
                or _REMINDER_QUESTION_RE.search(text)):
            return False
        seconds, _ = parse_reminder_text(text)
        if seconds is None:
            return False
        self._rem_waiting = None
        self.request_reminder(text)
        if voice_turn and getattr(self, "voice_enabled", False):
            self.speak_reply("Додав.")
        return True

    def send_message(self, sender="Ви"):

        """Відправити повідомлення. Головна — ШІ з інструментами.



        sender — підпис у чаті. Голосовий режим передає "Ви (голос)",

        щоб було видно, звідки прийшла фраза; сам шлях обробки той самий.



        Порядок саме такий: спершу ШІ, потім — резервні локальні обробники.

        Раніше було навпаки, і це ламало головне: будь-яка фраза, під яку

        підпадав хоч один регулярний вираз, доходила до моделі вже обрізаною,

        а модель не могла нічого уточнити. Тепер вона головна, а всі

        регулярки — інструменти в її руках.

        """

        user_text = self.input_field.text().strip()

        # Чи є прикріплене фото (вставлене через Ctrl+V або кнопку 📷)

        attached_photo = getattr(self, "_attached_photo", None)

        # Якщо є фото, але немає тексту опису — надсилаємо фото зі

        # стандартним описом, а не блокуємо відправку

        if attached_photo and not user_text:

            user_text = f"фото:{attached_photo}"

            self.add_message(sender, f"<фото> {attached_photo}")

            self.input_field.clear()

            self._attached_photo = None

            self._last_user_text = user_text

            settings_tab = self.tabs.widget(1)

            provider = settings_tab.model_combo.currentText()

            if provider == "Ollama":

                self._run_agent(f"Переглянь це фото та опиши, що на ньому є: {attached_photo}")

                return

            else:

                self.add_message("Алекс", "Фото додано до чату. Будь ласка, виберіть Ollama для аналізу фото.")

                return

        elif not user_text:

            return

        # Якщо є фото і є текст — об'єднуємо опис із шляхом до фото

        full_text = user_text

        if attached_photo:

            full_text = f"фото:{attached_photo} {user_text}"

            photo_tag = f"<фото_{len(self.conversation_history)}>"

            self.add_message(sender, f"{photo_tag} {user_text}")

        else:

            self.add_message(sender, user_text)

        self.input_field.clear()

        self._attached_photo = None

        self._last_user_text = full_text



        # Хід із мікрофона? Озвучується лише справжня відповідь ШІ,

        # тож запам'ятовуємо прапорець і зразу скидаємо — нижче його

        # повернуть лише перед реальним запитом до Ollama.

        voice_turn = getattr(self, "_voice_turn", False)

        self._voice_turn = False

        self._suppress_tts_once = False



        settings_tab = self.tabs.widget(1)

        provider = settings_tab.model_combo.currentText()



        if provider == "Ollama":

            self._voice_turn = voice_turn

            if self._try_reminder_locally(full_text, voice_turn=voice_turn):

                return

            self._run_agent(full_text)

            return

    def _run_local_fallback(self, text):

        """Локальні обробники — тільки коли ШІ недоступна.



        Той самий старий шлях: нотатки, списки, система, нагадування.

        Він не перехоплює повідомлення — ШІ вже спробувала і не змогла.

        """

        if self.handle_note_command(text):

            return True

        if LIST_TRIGGER_RE.search(text) and self.handle_list_command(text):

            return True

        if self.handle_sys_command(text):

            return True

        low = text.lower()

        if any(k in low for k in REMINDER_KEYWORDS):

            if self.handle_reminder_command(text):

                return True

            self.request_reminder(text)

            return True

        return False



    def _commands_context(self):

        """Блок для системного промпту: збережені команди + інструкція,

        як створити нову. Тому ШІ не ігнорує те, що вже є."""

        parts = []

        tab = getattr(self, "commands_tab", None)

        if tab is not None:

            try:

                parts.append(saved_commands_prompt(tab.commands))

            except Exception:

                pass

        parts.append(commands_catalog_prompt())

        return "\n".join(parts)



    def _agent_system_prompt(self, settings_tab, clean_mode: bool = False):

        """Системний промпт агента: характер + інструменти + рівень доступу.



        Складання щоразу, а не один раз на старті: список інструментів,

        збережені команди й рівень автономії можуть змінитися будь-коли.

        clean_mode=True — лише базовий промпт + дата/час, без інструментів

        (для чистих фінальних відповідей).

        """

        parts = [settings_tab.system_prompt.toPlainText().strip()]

        if not clean_mode:
            parts.append(LOCAL_CAPABILITIES.strip())
            parts.append(self._commands_context())

            # Каталог інструментів — і текстовий протокол, і рівень доступу

            parts.append(english_tool_catalog())

            parts.append(at_tools.prompt_tail(settings_tab.autonomy_level()))

        # Поточна дата: без неї «нагадай завтра» — це згадування без дати

        now = datetime.now()
        weekday = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                   "Saturday", "Sunday")[now.weekday()]
        parts.append("\nCURRENT TIME: %s, %s\n" % (

            weekday, now.strftime("%d.%m.%Y, %H:%M")))

        # Final rules: language first, then persona. The persona is last so a
        # small model cannot bury it under the tool catalog above.
        prompt = "\n".join(p for p in parts if p and p.strip())
        if LANGUAGE_RULE not in prompt:
            prompt = (prompt + "\n\n" + LANGUAGE_RULE).strip()
        if PERSONA_RULE not in prompt:
            prompt = (prompt + "\n\n" + PERSONA_RULE).strip()
        return prompt



    def _run_agent(self, user_text):

        """Чат з ШІ, яка може викликати інструменти.



        Агент сам вирішує, чи йому щось треба шукати в системі: якщо потрібні

        дані — він їх добуде і відповість готовим результатом, а не загальністю.

        """

        settings_tab = self.tabs.widget(1)

        model = settings_tab.sub_model_combo.currentText()

        invalid_prefixes = ("Моделі", "Ollama недоступна", "Завантаження")

        if model.startswith(invalid_prefixes):

            self.add_message("Алекс", "Обери модель Ollama!")

            return



        # Інструменти увімкнені лише на явне прохання. Коли їх не буде,
        # не надсилаємо моделі каталог на 30 інструментів: на 4b-моделях
        # він забиває характер Алекс, і відповідь виходить балакучою.

        use_tools = wants_tools(user_text)

        # Історія поточної бесіди йде вся (включно з останнім питанням),

        # але з розумним лімітом: build_chat_messages() зберігає system

        # промпт і найсвіжіші репліки, викидаючи службові стани UI й

        # застарілі повідомлення. Один і той самий шлях для тексту й голосу.

        messages = build_chat_messages(

            self._agent_system_prompt(settings_tab, clean_mode=not use_tools),

            self.conversation_history,

        )

        log.info("запит до ШІ: %d реплік із %d у історії",

                 len(messages) - 1, len(self.conversation_history))



        # Новий запит скасовує попередній, щоб Stop і стан «думає»
        # завжди стосувалися лише останньої роботи.
        previous = self._active_agent_worker()

        if previous is not None and hasattr(previous, "cancel"):

            previous.cancel()

        self.add_message("Алекс", "🤔 Думаю...")

        waiting_index = len(self.conversation_history) - 1

        self._waiting_msg_index = waiting_index

        self._agent_tool_log = []

        self._agent_request_id += 1

        request_id = self._agent_request_id



        worker = AgentWorker(

            model, messages,

            temperature=settings_tab.temp_slider.value() / 10,

            level=settings_tab.autonomy_level(),

            use_tools=use_tools,

            user_text=user_text,

            clean_system_prompt=self._agent_system_prompt(
                settings_tab, clean_mode=True),

        )

        worker.progress.connect(

            lambda note, idx=waiting_index, rid=request_id:
                self._on_agent_progress(note, idx)
                if rid == self._agent_request_id else None)

        # інструменти, що торкаються стану застосунку, ідуть у головний

        # потік — там живуть QSettings, діалоги та вікна

        worker.tool_request.connect(self._on_agent_tool_request)

        worker.confirm_request.connect(self._on_agent_confirm_request)

        worker.finished.connect(

            lambda answer, idx=waiting_index, rid=request_id:
                self.on_ollama_finished(answer, idx)
                if rid == self._agent_request_id else None)

        worker.error.connect(

            lambda err, idx=waiting_index, rid=request_id:
                self.on_ollama_error(err, idx)
                if rid == self._agent_request_id else None)

        worker.cancelled.connect(

            lambda idx=waiting_index, rid=request_id:
                self.on_agent_cancelled(idx)
                if rid == self._agent_request_id else None)

        self.worker = _track(worker)

        self._set_generating(True)

        self.worker.start()



    # ---------------------------------------------------------------

    #  МОСТ МІЖ АГЕНТОМ І ЗАСТОСУНКОМ

    # ---------------------------------------------------------------

    def _on_agent_progress(self, note, waiting_index=None):

        """Показати в чаті, який інструмент зараз працює."""

        log = getattr(self, "_agent_tool_log", None)

        if log is None:

            log = self._agent_tool_log = []

        if note in log:

            return

        log.append(note)

        hint = " ".join(log[-3:])

        self._replace_waiting("🔧 Працюю над відповіддю… " + hint,

                              waiting_index)



    def _on_agent_tool_request(self, name, args, gate):

        """Виконати інструмент у головному потоці й віддати результат."""

        spec = at_tools.REGISTRY.get(name)

        result = ""

        try:

            if spec is None:

                result = "Немає інструмента «%s»." % name

            else:

                result = spec.run(self, args)

        except Exception as exc:

            result = "Помилка інструмента «%s»: %s" % (name, exc)

        finally:

            if gate is not None:

                gate.set(str(result if result is not None else ""))



    def _on_agent_confirm_request(self, question, gate):

        """Запитати дозвіл на небезпечну дію."""

        answer = QMessageBox.question(

            self, "Алекс просить дозволу",

            f"{question}\n\nДозволити?",

            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if gate is not None:

            gate.set(answer == QMessageBox.Yes)



    # ============================================================

    #  ІНСТРУМЕНТИ ЗАСТОСУНКУ: стан, до якого ШІ доступується з вікна

    # ---------------------------------------------------------------

    #  Кожен повертає ТЕКСТ для моделі, а не пише в чат сам: відповідь

    #  формулює ШІ. Так користувач бачить одне повідомлення, а не сип

    #  технічних рядків.

    # ============================================================

    @staticmethod

    def _tool_texts(value):

        """Модель любить надсилати список у вигляді "a, b" або "a і b"."""

        if isinstance(value, (list, tuple, set)):

            return [str(v).strip() for v in value if str(v).strip()]

        text = str(value or "").strip()

        if not text:

            return []

        parts = re.split(r"[,;\n]|\s+і\s+|\s+й\s+", text)

        return [p.strip(" .!?:\"'«»") for p in parts if p.strip(" .!?:\"'«»")]



    def _tool_notes_show(self, args):

        return self._notes_text()



    def _tool_note_add(self, args):

        content = str((args or {}).get("text") or "").strip()

        if not content:

            return "Помилка: порожня нотатка."

        NotesStore.add(content)

        return ("Нотатку збережено. Тепер їх %d. Відкрити: 📝 Нотатки."

                % len(NotesStore.load()))



    def _tool_note_delete(self, args):

        query = str((args or {}).get("query") or "").strip().lower()

        notes = NotesStore.load()

        if not notes:

            return "Нотаток і так немає."

        if not query or query in ("всі", "усі", "все", "all"):

            count = len(notes)

            NotesStore.save([])

            return f"Видалено нотаток: {count}."

        words = [w for w in re.split(r"[^\w']+", query) if len(w) > 2]

        matched, left = 0, []

        for note in notes:

            if words and any(w in note["text"].lower() for w in words):

                matched += 1

            else:

                left.append(note)

        NotesStore.save(left)

        if not matched:

            return ("Не знайшов нотаток за цим запитом. Є такі: "

                    + "; ".join(n["text"][:40] for n in notes[:5]))

        return f"Видалено нотаток: {matched}. Залишилось: {len(left)}."



    def _tool_lists_show(self, args):

        return self._lists_text()



    def _tool_list_detail(self, args):

        name = str((args or {}).get("name") or "").strip()

        lst = self._find_list(name)

        if lst is None:

            return "Списку «%s» немає." % (name or "(останній)")

        tasks = lst.get("tasks", [])

        if not tasks:

            return 'Список «%s» порожній.' % lst.get("name", "")

        lines = ['Список «%s»:' % lst.get("name", "")]

        for task in tasks:

            lines.append("   [%s] %s" % ("x" if task.get("done") else " ",

                                         task.get("text", "")))

        done = sum(1 for t in tasks if t.get("done"))

        lines.append(f"   Готово: {done}/{len(tasks)}")

        return "\n".join(lines)



    def _tool_list_create(self, args):

        name = str((args or {}).get("name") or "").strip()

        if not name:

            return "Помилка: не задано назву списку."

        tasks = self._tool_texts((args or {}).get("tasks"))

        self._apply_list_ops([{"name": name, "tasks": tasks}])

        return f"Список «{name}» створено" + (

            f" з {len(tasks)} завданнями." if tasks else " (порожній).")



    def _tool_list_add_task(self, args):

        args = args or {}

        name = str(args.get("name") or "").strip()

        tasks = self._tool_texts(args.get("tasks"))

        if not name or not tasks:

            return "Помилка: потрібні name і tasks."

        data = ListsStore.load()

        target = next((l for l in data.get("lists", [])

                       if (l.get("name") or "").strip().lower() == name.lower()),

                      None)

        if target is None:

            known = ", ".join(l.get("name", "") for l in data.get("lists", []))

            return (f"Списку «{name}» немає. Наявні: {known or '(жодного)'}. "

                    "Створи його через list_create.")

        added = []

        for item in tasks:

            if not any(t["text"].lower() == item.lower()

                       for t in target.get("tasks", [])):

                ListsStore.add_task(target, item)

                added.append(item)

        ListsStore.save(data)

        self._show_list(target["id"])

        if not added:

            return f'У списку «{name}» такі завдання вже є.'

        return f'Додано у «{name}»: ' + ", ".join(added)



    def _tool_list_toggle_task(self, args):

        args = args or {}

        name = str(args.get("name") or "").strip()

        task = str(args.get("task") or "").strip().lower()

        data = ListsStore.load()

        target = next((l for l in data.get("lists", [])

                       if (l.get("name") or "").strip().lower() == name.lower()),

                      None)

        if target is None:

            return f"Списку «{name}» немає."

        hit = next((t for t in target.get("tasks", [])

                    if task and (task in t.get("text", "").lower()

                                 or t.get("text", "").lower() in task)), None)

        if hit is None:

            have = "; ".join(t.get("text", "")[:30]

                             for t in target.get("tasks", [])[:8])

            return f'У списку «{name}» такого завдання немає. Є: {have}'

        hit["done"] = not hit.get("done")

        ListsStore.save(data)

        self._show_list(target["id"])

        return ('Позначено виконаним' if hit["done"]

                else 'Позначено невиконаним') + f': {hit.get("text", "")}'



    def _tool_list_delete_task(self, args):

        args = args or {}

        name = str(args.get("name") or "").strip()

        task = str(args.get("task") or "").strip().lower()

        data = ListsStore.load()

        target = next((l for l in data.get("lists", [])

                       if (l.get("name") or "").strip().lower() == name.lower()),

                      None)

        if target is None:

            return f"Списку «{name}» немає."

        before = len(target.get("tasks", []))

        target["tasks"] = [

            t for t in target.get("tasks", [])

            if not (task and (task in t.get("text", "").lower()

                              or t.get("text", "").lower() in task))]

        removed = before - len(target["tasks"])

        ListsStore.save(data)

        if not removed:

            return f'У списку «{name}» такого завдання немає.'

        return f"Видалено завдань: {removed}."



    def _tool_reminders_show(self, args):

        return self._reminders_text()



    def _tool_reminder_add(self, args):

        text = str((args or {}).get("text") or "").strip()

        if not text:

            return "Помилка: порожній текст нагадування."

        seconds, message = parse_reminder_text(text)

        if seconds is None:

            # не зрозуміли час — просимо розібратися, а не мовчки ставимо

            # нагадування «за 0 секунд»

            return ("Не зміг розібрати, КОЛИ нагадати. Напиши конкретніше, "

                    "напр. «через 10 хвилин» або «о 14:30». Те, що ти "

                    "передала: «%s»" % text)

        due = time.time() + seconds

        self.schedule_reminder(due, message)

        # Точний маркер успіху: агент замінить будь-яку відповідь моделі
        # на саме «Додав.», навіть якщо модель спробує додати дату й ім'я.
        return "Додав."



    def _tool_reminder_cancel(self, args):

        query = str((args or {}).get("query") or "").strip().lower()

        if not self.reminders:

            return "Активних нагадувань немає."

        if not query or query in ("всі", "усі", "все", "all"):

            count = len(self.reminders)

            self.reminders = []

            self.persist_reminders()

            return f"Скасовано нагадувань: {count}."

        words = [w for w in re.split(r"[^\w']+", query) if len(w) > 2]

        kept = [r for r in self.reminders

                if not any(w in r.get("message", "").lower() for w in words)]

        removed = len(self.reminders) - len(kept)

        self.reminders = kept

        self.persist_reminders()

        if not removed:

            have = "; ".join(r.get("message", "")[:30]

                             for r in self.reminders[:5])

            return ("Не знайшов нагадувань за цим запитом. Є такі: " + have)

        return f"Скасовано нагадувань: {removed}."



    def _tool_commands_show(self, args):

        tab = getattr(self, "commands_tab", None)

        if tab is None or not getattr(tab, "commands", None):

            return "Збережених поки немає."

        return tab.commands_summary()



    def _tool_run_command(self, args):

        name = str((args or {}).get("name") or "").strip()

        tab = getattr(self, "commands_tab", None)

        if tab is None or not getattr(tab, "commands", None):

            return "Збережених команд немає."

        index, candidates = tab.find_command(name)

        if index is None:

            known = ", ".join(c.get("name", "") for c in tab.commands)

            if candidates:

                known = ", ".join(tab.commands[i].get("name", "")

                                  for i in candidates)

            return f"Команду «{name}» не знайдено. Наявні: {known or '—'}"

        if not name:

            return "Уточни, яку команду виконати."

        real_name = tab.commands[index].get("name", name)

        runner = tab.run_saved(index)

        if runner is None:

            return f'Команда «{real_name}» порожня — запускати нічого.'

        self.set_busy("command", real_name)

        runner.log.connect(lambda m: self.add_message("Алекс", m))

        runner.done.connect(

            lambda ok, msg: self._finish_command(real_name, ok, msg))

        return f"Команду «{real_name}» запущено. Підсумок буде в чаті."



    def _tool_open_app(self, args):

        name = str((args or {}).get("name") or "").strip()

        if not name:

            return "Помилка: не задано назву програми."

        music_url = _music_request_url(name)

        web = _web_app_url(name)

        if music_url or web:

            url = music_url or web[0]

            title = "YouTube Music" if _is_music_url(url) else web[1]

            try:

                webbrowser.open(url)

            except Exception as exc:

                return f"Не вдалося відкрити {title}: {exc}"

            if _is_music_url(url):

                self._suppress_tts_once = True

            return f"Відкрито {title}: {url}"

        found = find_program(name)

        if found is None:

            hints = suggest_programs(name)

            msg = f"Програму «{name}» не знайдено — відкрити нема чого."

            if hints:

                msg += " Схоже на встановлені: " + ", ".join(hints)

            return msg

        if not self.launch_and_report(found, name):

            return f"Не вдалося запустити «{name}». Деталі — у чаті."

        return (f"«{found.get('name', name)}» відкрито "

                f"({found.get('how', '')}).")



    def _tool_open_path(self, args):

        path = str((args or {}).get("path") or "").strip()

        real = expand_path(path)

        if not real:

            return "Помилка: не задано шлях."

        if not os.path.exists(real):

            return f"Шляху не існує: {real}"

        if _open_in_file_manager(real, None, "Тека"):

            return f"Відкрито у файловому менеджері: {real}"

        return f"Не вдалося відкрити {real}."



    def _tool_open_url(self, args):

        url = str((args or {}).get("url") or "").strip()

        if not url.startswith(("http://", "https://")):

            url = "https://" + url

        if not re.match(r"^https?://[\w.-]+", url):

            return f"Некоректне посилання: {url}"

        try:

            webbrowser.open(url)

        except Exception as exc:

            return f"Не вдалося відкрити посилання: {exc}"

        if _is_music_url(url):

            self._suppress_tts_once = True

        return f"Відкрито в браузері: {url}"



    def _tool_close_app(self, args):

        name = str((args or {}).get("name") or "").strip()

        found = find_program(name)

        if found is None:

            return (f"Не знаю програми «{name}», тож нічого не закрила. "

                    "Що встановлено — інструмент list_apps.")

        stopped = _stop_running(list(found["launch"]))

        if not stopped:

            return f"«{found['name']}» зараз не запущена — закривати нічого."

        self.add_message(

            "Алекс",

            f"🛑 Закрито «{found['name']}» — процеси: {_pids_text(stopped)}.")

        return f"«{found['name']}» закрито (процеси: {_pids_text(stopped)})."



    def _tool_restart_app(self, args):

        name = str((args or {}).get("name") or "").strip()

        found = find_program(name)

        if found is None:

            return f"Не знаю програми «{name}», тож перезапустити не можу."

        argv = list(found["launch"])

        stopped = _stop_running(argv)

        time.sleep(0.4)

        if not self.launch_and_report(

                _start_process(argv, found["name"], found["how"]), found["name"]):

            return f"Не вдалося перезапустити «{found['name']}». Деталі — у чаті."

        return (f"«{found['name']}» перезапущено"

                + (f" (закрито процеси: {_pids_text(stopped)})" if stopped else ""))



    # ============================================================

    #  ВЗАЄМОДІЯ З ПК: запити без ШІ, з реальним виводом

    # ============================================================

    def add_sys_message(self, text):

        """Багаторядковий вивід системи (екранування робить рендеринг)"""

        self.add_message("Алекс", text)



    @staticmethod

    def _path_from_text(text):

        """Витягти шлях із фрази"""

        cleaned = re.sub(

            r"(перевір\w*|чи\s+існує|де\s+знаходиться|шлях\s+до|розкажи\s+про|"

            r"файл|теку|шлях|в\s+мене)\b", " ", text, flags=re.I)

        for token in cleaned.split():

            token = token.strip(" \t.,!?\"'`«»")

            if not token:

                continue

            if token.startswith(("~", "/", "./", "../")) or "/" in token:

                return token

        for token in cleaned.split():

            token = token.strip(" \t.,!?\"'`«»")

            if token and os.path.exists(expand_path(token)):

                return token

        return ""



    COMMAND_CREATE_RE = re.compile(

        r"(зроби|створи|додай|збережи)\s+(нову\s+)?"

        r"(команд\w*|макрос\w*|сценар\w*)\b"

        r"|команд\w*\s+[«\"']",

        re.I,

    )



    # «запусти», «відкрий», «виконай» — слова, після яких шукаємо

    # збережену команду, а не програму.

    SAVED_RUN_RE = re.compile(

        r"(запусти\w*|запущу|запускай|відкрий\w*|відкривай|виконай\w*|"

        r"увімкни\w*|включи\w*|прожени\w*|активуй\w*|стартни\w*)",

        re.I,

    )

    # Прохання показати, які команди є.

    SAVED_LIST_RE = re.compile(

        r"(покажи|поглянь|список|перелік|які|назви|назва)\b[^\n]{0,25}?"

        r"(команд\w*|макрос\w*|сценар\w*)",

        re.I,

    )

    # Явне прохання СТВОРИТИ команду — воно має сильніші за запуск.

    SAVED_CREATE_RE = re.compile(

        r"(зроби|створи\w*|додай\w*|збережи\w*|создай\w*)\s+(нову\s+)?"

        r"(команд\w*|макрос\w*|сценар\w*)",

        re.I,

    )

    def handle_saved_commands(self, text):

        """Збережені команди з ⚡ Команди — повноправні в чаті.



        «запусти команду KLETKA» -> виконуються справжні блоки,

        «які в мене команди» -> список назв.

        Раніше така фраза йшла в пошук програми, і ШІ відповідав

        «програми не знайдено», хоча команда була під рукою.

        """

        tab = getattr(self, "commands_tab", None)

        if tab is None or not getattr(tab, "commands", None):

            return False

        text = text or ""



        if self.SAVED_LIST_RE.search(text):

            self.add_message("Алекс", tab.commands_summary())

            return True



        # «зроби команду…» — це створення нової, а не запуск наявної.

        if self.SAVED_CREATE_RE.search(text):

            return False



        index, candidates = tab.find_command(text)

        if index is None:

            if len(candidates) > 1:

                names = ", ".join(f"«{tab.commands[i].get('name', '')}»"

                                  for i in candidates)

                self.add_message(

                    "Алекс",

                    f"🤔 Схоже на кілька команд: {names}.\n"

                    f"   Назву вже можна ввести точно — виконаю її.")

                return True

            return False



        # Голос «KLETKA» без дієслова — теж запуск (як «майнкрафт»).

        if not (self.SAVED_RUN_RE.search(text)

                or tab._norm(text) == tab._norm(

                    tab.commands[index].get("name", ""))):

            return False



        name = tab.commands[index].get("name", "Команда")

        note = self.busy_note()

        if note:

            self.add_message("Алекс", note)

            return True

        self.add_message("Алекс", f"⚡ Виконую команду «{name}»…")

        self.set_busy("command", name)

        runner = tab.run_saved(index)

        if runner is None:

            self.clear_busy()

            self.add_message(

                "Алекс", f"⚠ Команда «{name}» порожня — запускати нічого.")

            return True

        runner.log.connect(lambda m: self.add_message("Алекс", m))

        runner.done.connect(

            lambda ok, msg: self._finish_command(name, ok, msg))

        return True



    def _finish_command(self, name, ok, msg):

        """Команда завершилась — знімаємо зайнятість."""

        self.clear_busy()

        self.add_message(

            "Алекс",

            f"✔ Команду «{name}» виконано" if ok else f"✖ Команда «{name}»: {msg}")



    def handle_command_request(self, text):

        """Користувач просить створити команду — збираємо її локально.



        Так це працює навіть без ШІ, і команда одразу з'являється

        у вкладці ⚡ Команди.

        """

        if not self.COMMAND_CREATE_RE.search(text or ""):

            return False



        name, url, program, wait = self._parse_command_request(text)

        steps = []

        if url:

            steps.append(("open_url", f"url={url} | browser="))

        if program:

            steps.append(("open_program", f"program={program} | args="))

        if wait:

            steps.append(("wait", f"seconds={wait}"))

        if not steps:

            return False



        data = build_command(name, steps)

        tab = getattr(self, "commands_tab", None)

        if not data or tab is None:

            return False

        if tab.add_command_from_ai(data) is None:

            return False

        self.add_message("Алекс", f"⚡ Команду «{data['name']}» додано "

                                   f"у ⚡ Команди. Натисни ▶ Запустити, "

                                   f"коли буде готово.")

        return True



    @staticmethod

    def _parse_command_request(text):

        """Витягнути з фрази назву та кроки (те, що не потребує ШІ)."""

        low = (text or "").lower()



        title = "Команда ШІ"

        m = re.search(r"команд\w*\s+[«\"']([^»\"']{2,60})[»\"']", text, re.I)

        if m:

            title = m.group(1).strip()

        else:

            m = re.search(r"команд\w*\s+(?:для|що|яка)\s+([^\n,.!?]{3,60})",

                          text, re.I)

            if m:

                title = m.group(1).strip()



        url = None

        m = re.search(r"https?://[^\s<>\"')]+", text)

        if m:

            url = m.group(0).rstrip('.,;')

        elif re.search(r"музык|музик|music\.youtube", low):

            url = "https://music.youtube.com/"

        elif re.search(r"ютуб|youtube", low):

            url = "https://www.youtube.com/"



        program = None

        m = re.search(r"програм\w*\s+[«\"']?([\w .+-]{2,40}?)[»\"']?"

                      r"\s*(?=$|[,.!?])", text, re.I)

        if m:

            program = m.group(1).strip()

        else:

            for known, real in (("майнкрафт", "minecraft"), ("стім", "steam"),

                                ("vlc", "vlc"), ("discord", "discord")):

                if known in low:

                    program = real

                    break



        wait = None

        m = re.search(r"через\s+(\d+)\s*(секунд\w*|хвилин\w*|хв|сек)", low)

        if m:

            n = int(m.group(1))

            unit = m.group(2)

            wait = n * 60 if unit.startswith(("хвилин", "хв")) else n



        return title, url, program, wait



    def handle_sys_command(self, text):

        """Обробити запит до системи. True — оброблено."""

        # спершу збережені команди: «запусти команду X» — це не програма

        if self.handle_saved_commands(text):

            return True



        if self.handle_command_request(text):

            return True



        if CMD_OPENAPP_RE.search(text):

            return self.handle_open_app_command(text)



        if CMD_RESTART_RE.search(text):

            return self.handle_restart_command(text)



        if CMD_STOP_RE.search(text):

            return self.handle_stop_command(text)



        if CMD_LAUNCH_RE.search(text):

            return self.handle_launch_command(text)



        if SYS_APPS_RE.search(text):

            self.add_sys_message(sys_apps(40))

            return True



        if SYS_READ_RE.search(text):

            groups = [g for g in SYS_READ_RE.search(text).groups() if g]

            path = _clean_arg(groups[0]) if groups else ""

            if path:

                real = expand_path(path)

                # «відкрий теку ~/Завантаження» — відкриваємо провідник

                if os.path.isdir(real):

                    if _open_in_file_manager(real, None, "Тека"):

                        self.add_sys_message(

                            f"📂 Теку відкрито у файловому менеджері:\n   {real}")

                    else:

                        self.add_sys_message(f"❌ Не вдалося відкрити теку: {real}")

                    return True

                self.add_sys_message(sys_read_file(path, 300))

                return True



        if SYS_PATH_RE.search(text):

            path = self._path_from_text(text)

            if not path:

                self.add_message(

                    "Алекс",

                    "📁 Скажи, який шлях перевірити — "

                    "напр. «перевір шлях ~/Документи».")

                return True

            self.add_sys_message(sys_path_info(path))

            return True



        if SYS_DOWNLOAD_RE.search(text):

            self.add_sys_message(sys_downloads())

            return True



        if SYS_SEARCH_RE.search(text):

            groups = [g for g in SYS_SEARCH_RE.search(text).groups() if g]

            pattern = _clean_arg(groups[0]) if groups else ""

            if pattern:

                self.add_sys_message(sys_search(pattern, "~"))

                return True



        if SYS_PROC_RE.search(text):

            self.add_sys_message(sys_processes(10, "%mem"))

            return True



        if SYS_DISK_RE.search(text):

            self.add_sys_message(sys_disk())

            return True



        if SYS_IP_RE.search(text):

            self.add_sys_message(sys_ip())

            return True



        if SYS_INFO_RE.search(text):

            self.add_sys_message(sys_info())

            return True



        # «майнкрафт» (без дієслова) -> відкрити програму.

        # Останнє: щоб не перехоплювати «погода», «фото» тощо.

        if self.handle_bare_program_command(text):

            return True



        return False



    def handle_restart_command(self, text):

        """«Перезапусти X» -> закрити старий процес і запустити заново."""

        match = CMD_RESTART_RE.search(text)

        raw = _clean_arg(match.group(1)) if match else ""

        raw = re.sub(r"^(програму|програма|застосунок|гру|ігру|гра)\s+", "",

                     raw, flags=re.I).strip()

        if not raw:

            return False



        found = find_program(raw)

        if found is None:

            return self.launch_and_report(launch_target(raw), raw)



        note = self.busy_note()

        if note:

            self.add_message("Алекс", note)

            return True

        argv = list(found["launch"])

        stopped = _stop_running(argv)

        self.add_message(

            "Алекс",

            f"♻️ Перезапускаю «{found['name']}»: "

            f"{'закрито процеси ' + _pids_text(stopped) if stopped else 'старих процесів не було'}.")

        time.sleep(0.4)

        return self.launch_and_report(

            _start_process(argv, found["name"], found["how"]), found["name"])



    def handle_stop_command(self, text):

        """«Закрий X» -> знайти процеси програми й завершити їх."""

        match = CMD_STOP_RE.search(text)

        raw = _clean_arg(match.group(1)) if match else ""

        raw = re.sub(r"^(програму|програма|застосунок|гру|ігру|гра)\s+", "",

                     raw, flags=re.I).strip()

        if not raw:

            return False



        found = find_program(raw)

        if found is None:

            self.add_message(

                "Алекс",

                f"❌ Не знаю, яку програму закрити: «{raw}».")

            return True



        stopped = _stop_running(list(found["launch"]))

        if stopped:

            self.add_message(

                "Алекс",

                f"🛑 Закрито «{found['name']}» — процеси: "

                f"{_pids_text(stopped)}.")

        else:

            self.add_message(

                "Алекс", f"ℹ️ «{found['name']}» зараз не запущена.")

        return True



    def handle_launch_command(self, text):

        """«Відкрий X» -> справжній запуск програми/файлу/теки/сайту."""

        match = CMD_LAUNCH_RE.search(text)

        raw = _clean_arg(match.group(1)) if match else ""

        # знімати слова-підказки, які регулярка могла пропустити

        raw = re.sub(r"^(програму|програма|застосунок|софт|гру|ігру|гра|"

                     r"додаток|сайт|сторінку)\s+", "", raw, flags=re.I).strip()

        if not raw:

            return False

        note = self.busy_note()

        if note:

            self.add_message("Алекс", note)

            return True

        return self.launch_and_report(launch_target(raw), raw)



    def handle_bare_program_command(self, text):

        """Фраза без дієслова («майнкрафт», «музика») -> відкрити."""

        raw = resolve_bare_program(text)

        if not raw:

            return False

        note = self.busy_note()

        if note:

            self.add_message("Алекс", note)

            return True

        return self.launch_and_report(launch_target(raw), raw)



    # ============================================================

    #  ОДНА ЗАРАЗ: не відкриваємо дві програми одночасно

    # ============================================================

    def set_busy(self, kind, name):

        self._busy = (kind, name)



    def clear_busy(self):

        self._busy = None



    def busy_note(self):

        """Відмова, якщо вже щось відкривається/виконується.



        Щоб через чат не можна було запустити дві програми одразу:

        поки не з'ясували, що з першою, другу не чіпаємо.

        """

        if not self._busy:

            return ""

        kind, name = self._busy

        if kind == "launch":

            return (f"⏳ Зараз відкривається «{name}» — зачекай, "

                    f"не відкриваю дві програми одночасно.")

        return (f"⏳ Виконується команда «{name}» — зачекай, "

                f"не відкриваю дві програми одночасно.")



    def launch_and_report(self, res, raw):

        """Тригер «Відкриваю…» і через 2 с — реальний результат запуску."""

        note = self.busy_note()

        if note:

            self.add_message("Алекс", note)

            return True

        if res.get("already_running"):

            # програма вже відкрита — другого екземпляра не створюємо,

            # але з треї її повертаємо на екран

            name = res.get("name") or raw

            argv = list(res.get("argv") or [])

            pids = res.get("pids_before") or ()

            if _raise_window(argv):

                self.add_message(

                    "Алекс",

                    f"✅ «{name}» уже відкрита — підняв вікно на екран.\n"

                    f"   Процес: {_pids_text(pids)}")

                return True

            # вікна немає: Electron-хост знищив його, лишився сам трей.

            if not (_activate_tray_icon(argv) or _relaunch_for_tray(argv)):

                # підняти й перезапустити не вдалося — кажемо вручну

                self.add_message(

                    "Алекс",

                    f"✅ «{name}» уже відкрита — другого разу не запускаю.\n"

                    f"   Процес: {_pids_text(pids)}\n"

                    f"   Вікно у треї? Натисни на іконку біля годинника.\n"

                    f"   Потрібно перезапустити? Скажи «перезапусти {raw}».")

                return True

            self.add_message("Алекс",

                             f"🔄 «{name}» уже працює — "

                             f"повертаю вікно з трею…")

            index = len(self.conversation_history) - 1

            QTimer.singleShot(2500, lambda: self._confirm_tray_restore(

                index, name, argv, pids, raw))

            return True

        if not res.get("ok"):

            self.add_message(

                "Алекс",

                f"❌ Не можу відкрити «{raw}»: {res.get('error', 'помилка')}.")

            hints = res.get("hints") or []

            if hints:

                self.add_message("Алекс",

                                 "Схоже на встановлені: " + ", ".join(hints))

            return True



        title = res.get("name") or raw

        self.set_busy("launch", title)

        self.add_message("Алекс", f"🚀 Відкриваю «{title}»…")

        index = len(self.conversation_history) - 1

        QTimer.singleShot(2000, lambda: self._confirm_launch(index, res, raw))

        return True



    def _confirm_launch(self, index, res, raw):

        """Через 2 с після запуску — що реально сталося і чи було вікно.



        Зайнятість знімається сама, коли перевірку завершено. Якщо

        програма ще вантажиться і заплановані повторні перевірки —

        лишаємось зайнятими до останньої.

        """

        self._busy_more = False

        self._confirm_launch_step(index, res, raw)

        if not self._busy_more:

            self.clear_busy()



    def _confirm_launch_step(self, index, res, raw):

        proc = res.get("proc")

        title = res.get("name") or raw

        how = res.get("how", "")

        detail = res.get("detail", "")

        argv = res.get("argv") or []



        # вікна, які з'явилися саме від ЦЬОЇ програми (не чужиі сповіщення)

        windows_known, new_windows = self._new_program_windows(res, argv)



        code = proc.poll() if proc is not None else None

        # «вже працювала» = була запущена ДО нашого запуску

        old_pids = [p for p in (res.get("pids_before") or ()) if _proc_alive(p)]

        was_running = bool(old_pids)



        tail = self._read_launch_error(res)

        self._close_launch_log(res)

        extra = f"\n   Останнє з програми: {tail}" if tail else ""



        # --- браузер / файл / тека: вікно перевіряти нема сенсу ---

        if how in ("Браузер", "Браузер за замовчуванням", "Веб-застосунок",

                   "Файл", "Тека"):

            self._replace_waiting(f"✅ Відкрито: «{title}» ({how}).{extra}",

                                  index)

            return



        # --- вікно програми з'явилося: це головний успіх ---

        if new_windows:

            self._replace_waiting(

                f"✅ Відкрито: «{title}» — вікно з'явилося.\n"

                f"   Запуск: {detail}", index)

            return



        # --- програма була запущена ДО цього запиту ---

        # (Steam, Discord, Telegram тримають одне вікно: другий запуск

        #  нічого нового не створює, а лише активує наявне)

        if was_running:

            if _raise_window(argv):

                self._replace_waiting(

                    f"✅ «{title}» вже працював — підняв його вікно на "

                    f"екран.\n   Процес: {_pids_text(old_pids)}", index)

            else:

                self._replace_waiting(

                    f"✅ «{title}» вже працює (процес {_pids_text(old_pids)}) — "

                    f"програма тримає одне вікно, тому нового не "

                    f"створюється.\n"

                    f"   Якщо вікна не видно — воно у треї, натисни "

                    f"на його іконку біля годинника.\n"

                    f"   Треба почати спочатку? Скажи «перезапусти "

                    f"{raw}».", index)

            return



        # --- вікно перевірити не вдалося: не вигадуємо ---

        if code is None and not windows_known:

            self._replace_waiting(

                f"✅ Відкрито: «{title}» — процес працює.\n"

                f"   Запуск: {detail}", index)

            return



        # --- процес працює, вікна ще нема: перевіримо ще раз пізніше ---

        if code is None:

            self._replace_waiting(f"⏳ «{title}» запускається…{extra}", index)

            # Steam та інші важкі програми відкривають вікно через 10-20 с

            self._busy_more = True

            QTimer.singleShot(6000, lambda: self._late_window_check(

                index, res, raw, stage=1))

            QTimer.singleShot(15000, lambda: self._late_window_check(

                index, res, raw, stage=2))

            return



        # --- процес завершився ---

        if code == 0:

            msg = (f"⚠️ «{title}»: команда виконалась і завершилась "

                   f"(код 0), вікно не з'явилось.\n   Запуск: {detail}")

            if windows_known:

                msg += ("\n   Можливо, програма десь уже відкрита або "

                        "впала під час старту.")

            self._replace_waiting(msg + extra, index)

            return



        msg = (f"❌ Не вдалося відкрити «{title}» — програма впала "

               f"з помилкою (код {code}).")

        if tail:

            msg += f"\n   Помилка: {tail}"

        msg += f"\n   Запуск: {detail}"

        self._replace_waiting(msg, index)



    def _confirm_tray_restore(self, index, name, argv, pids, raw, attempt=1):

        """Через 2.5 с після перезапуску: вікно повернулось чи ні.



        Electron-хости (Discord, Telegram) після згортання в трей не

        зменшують вікно, а знищують його. Тому спершу немає чого

        піднімати — і ми їх перезапускаємо, щоб вони самі показали

        наявне вікно.



        Discord показує вікно не завжди відразу (залежить від навантаження),

        тому перевіряємо кілька разів, поки не пройде TRAY_RESTORE_TRIES.

        """

        if _raise_window(argv):

            self._replace_waiting(

                f"✅ «{name}» — вікно повернуто з трею на екран.\n"

                f"   Процес: {_pids_text(pids)}", index)

            return

        if attempt < TRAY_RESTORE_TRIES:

            QTimer.singleShot(2500, lambda: self._confirm_tray_restore(

                index, name, argv, pids, raw, attempt + 1))

            return

        self._replace_waiting(

            f"✅ «{name}» уже працює (процес {_pids_text(pids)}) — "

            f"програма тримає одне вікно, тому нового не створюється.\n"

            f"   Якщо вікна не видно — воно у треї, натисни "

            f"на його іконку біля годинника.\n"

            f"   Треба почати спочатку? Скажи «перезапусти {raw}».", index)



    @staticmethod

    def _new_program_windows(res, argv):

        """(чи вдалося перевірити вікна, вікна, що належать програмі).



        Ігноруємо чужі вікна (сповіщення, інші програми) — інакше

        будь-яке випадкове вікно видавалось би за результат запуску.

        """

        before = res.get("windows_before")

        after = _window_snapshot()

        if not isinstance(before, set) or not isinstance(after, set) \
                or not before or not after:

            return False, []

        new_lines = after - before

        return True, [win for win in new_lines

                      if _window_matches(win[2], argv, win[1])]



    def _late_window_check(self, index, res, raw, stage=1):

        """Повторна перевірка через 6 і 15 с: важкі програми довго вантажаться"""

        if stage >= 2:

            # остання перевірка минула — програма «впущена», можна відкривати наступну

            self.clear_busy()

        known, new_windows = self._new_program_windows(

            res, res.get("argv") or [])

        if not known or not new_windows:

            return

        title = res.get("name") or raw

        tail = " (із затримкою на старті)" if stage == 2 else ""

        self._replace_waiting(

            f"✅ Відкрито: «{title}» — вікно з'явилося{tail}.", index)



    @staticmethod

    def _close_launch_log(res):

        """Закрити тимчасовий файл з виводом програми"""

        err_file = res.get("err_file")

        if err_file is None:

            return

        try:

            err_file.close()

        except OSError:

            pass

        res["err_file"] = None



    @staticmethod

    def _read_launch_error(res, limit=3, width=160):

        """Вивід програми (stdout+stderr): спершу рядки з помилками."""

        err_file = res.get("err_file")

        if err_file is None:

            return ""

        try:

            err_file.seek(0)

            lines = [l.strip() for l in err_file.read().splitlines()

                     if l.strip()]

        except (OSError, ValueError):

            return ""

        if not lines:

            return ""

        bad = [l for l in lines

               if re.search(r"error|critical|fatal|failed|dlopen|qt\.qpa|"

                            r"cannot|no such", l, re.I)]

        picked = (bad[-limit:] if bad else lines[-limit:])

        return " | ".join(l[:width] for l in picked)



    def handle_open_app_command(self, text):

        """«Додай команду відкриття X» -> справжня команда у редакторі.



        Якщо програми немає — одразу помилка, команда НЕ створюється.

        """

        match = CMD_OPENAPP_RE.search(text)

        raw_name = _clean_arg(match.group(1)) if match else ""

        if not raw_name:

            self.add_message(

                "Алекс",

                "❌ Не зрозумів, яку програму відкрити. "

                "Напр.: «Додай команду відкриття майнкрафту».")

            return True



        found = find_program(raw_name)

        if found is None:

            hints = suggest_programs(raw_name)

            msg = (f"❌ Програму «{raw_name}» не знайдено — команду не створюю."

                   "\nМожливо, вона не встановлена. Перевір назву.")

            if hints:

                msg += "\nСхоже на встановлені: " + ", ".join(hints)

            self.add_message("Алекс", msg)

            return True



        commands_tab = self.tabs.widget(2)

        if commands_tab is None or not hasattr(

                commands_tab, "create_open_program"):

            self.add_message("Алекс", "❌ Вкладка команд недоступна.")

            return True



        program, args = found["launch"][0], found["launch"][1:]

        name = commands_tab.create_open_program(

            program, args, title=found["name"])

        args_txt = (" " + " ".join(shlex.quote(a) for a in args)) if args else ""

        self.add_message(

            "Алекс",

            f"✅ Команду «{name}» створено й збережено.\n"

            f"   Запуск: {program}{args_txt}\n"

            f"   Знайдено: {found['how']}\n"

            f"   Запуск — вкладка ⚡ Команди → вибери команду → ▶ Запустити.")

        return True



    # ============================================================

    #  СПИСКИ: створюються по-справжньому (ШІ лише розбирає запит)

    # ============================================================

    def handle_list_command(self, text):

        """Керування списками з чату. True — оброблено, ШІ не потрібен."""

        # 1) видалення

        if LIST_DELETE_RE.search(text):

            self._delete_list(text)

            return True



        # 2) створення (разом із закріпленням, якщо просили)

        if LIST_CREATE_RE.search(text):

            if self._create_list_local(text):

                return True

            self.add_message("Алекс", "⏳ Аналізую список...")

            self._waiting_msg_index = len(self.conversation_history) - 1

            settings_tab = self.tabs.widget(1)

            model = settings_tab.sub_model_combo.currentText()

            invalid = ("Моделі", "Ollama недоступна", "Завантаження", "—")

            if model.startswith(invalid):

                self._replace_waiting(

                    "Ollama недоступна — створи список у вікні 📋 Списки.")

                return True

            self._list_text = text

            self._list_index = self._waiting_msg_index

            self.list_worker = _track(ListCommandWorker(model, text))

            self.list_worker.parsed.connect(

                lambda data: self.on_list_parsed(data, self._list_index))

            self.list_worker.failed.connect(

                lambda err: self.on_list_failed(err, self._list_index))

            self.list_worker.start()

            return True



        # 2б) додати завдання у наявний список

        if LIST_ADD_RE.search(text) and self._add_to_list_local(text):

            return True



        # 3) показати всі списки (лише якщо назва не вказана)

        if LIST_SHOW_ALL_RE.search(text) and not self._list_name_from(text):

            self.add_message("Алекс", self._lists_text())

            return True



        # 4) закріпити існуючий

        if LIST_PIN_RE.search(text):

            self._open_list_by_text(text, pin=True)

            return True



        # 5) відкрити існуючий

        if LIST_OPEN_RE.search(text):

            self._open_list_by_text(text, pin=False)

            return True



        return False



    def _replace_waiting(self, message, index=None):

        if index is None:

            index = getattr(self, "_waiting_msg_index", None)

        if index is not None and index < len(self.conversation_history):

            self.conversation_history[index] = ("Алекс", message)

            self.refresh_chat_display()

        else:

            self.add_message("Алекс", message)



    def _drop_waiting(self, index=None):

        """Прибрати службове повідомлення «Аналізую список...»"""

        if index is None:

            index = getattr(self, "_waiting_msg_index", None)

        if index is not None and index < len(self.conversation_history):

            del self.conversation_history[index]

            self.refresh_chat_display()



    def _lists_text(self):

        data = ListsStore.load()

        lists = data.get("lists", [])

        if not lists:

            return "📋 Списків поки немає. Створи: «Додай список крафти»."

        lines = ["📋 Списки:"]

        for lst in lists:

            tasks = lst.get("tasks", [])

            done = len([t for t in tasks if t.get("done")])

            lines.append(f'   • {lst.get("name", "")}   ({done}/{len(tasks)})')

        return "\n".join(lines)



    @staticmethod

    def _list_name_from(text):

        """Назва списку з фрази (для поточного/нового списку)"""

        m = re.search(r"спис\w*\s*(?:завдань|задач|завдання)?\s*"

                      r"[:,\-–—]?\s*([^,.;!?]*)", text, re.I)

        cand = (m.group(1) if m else "").strip()

        cand = re.split(r"\s+(а|і|та|потім|й)\s+", cand, flags=re.I)[0].strip(" .")

        return cand



    def _find_list(self, name):

        data = ListsStore.load()

        if name:

            for lst in data.get("lists", []):

                if lst.get("name", "").strip().lower() == name.strip().lower():

                    return lst

            # частковий збіг

            for lst in data.get("lists", []):

                if name.strip().lower() in lst.get("name", "").strip().lower():

                    return lst

            return None

        if getattr(self, "_last_list_id", None):

            return ListsStore.find(data, self._last_list_id)

        lists = data.get("lists", [])

        return lists[-1] if lists else None



    def _open_list_by_text(self, text, pin=False):

        name = self._list_name_from(text)

        lst = self._find_list(name)

        if lst is None:

            self.add_message(

                "Алекс",

                f'📋 Списку «{name}» немає. Створи його: «Додай список {name}».'

                if name else "📋 Списків поки немає.")

            return

        self._show_list(lst["id"], pin=pin)

        self.add_message(

            "Алекс",

            f'📋 Список «{lst.get("name", "")}» '

            + ("закріплено поверх інших вікон 🔒 (редагування вимкнено)."

               if pin else "відкрито."))



    def _show_list(self, list_id, pin=False):

        win = self.open_list_window(list_id)

        if pin and not win.is_pinned():

            win.toggle_pin()

        self._last_list_id = list_id

        return win



    def _delete_list(self, text):

        name = self._list_name_from(text)

        data = ListsStore.load()

        low = text.lower()

        if "всі" in low or "усі" in low:

            count = len(data.get("lists", []))

            data["lists"] = []

            ListsStore.save(data)

            self.add_message("Алекс", f"🗑 Видалено списків: {count}.")

            return

        target = None

        for lst in data.get("lists", []):

            if lst.get("name", "").strip().lower() == name.lower():

                target = lst

                break

        if target is None:

            self.add_message("Алекс", f"📋 Списку «{name}» немає.")

            return

        ListsStore.remove(data, target["id"])

        ListsStore.save(data)

        self.add_message(

            "Алекс",

            f"🗑 Список «{target.get('name', '')}» видалено "

            f"(завдань: {len(target.get('tasks', []))}).")



    def _parse_list_local(self, text):

        """Локальний розбір без ШІ -> (назва, завдання)



        text — оригінальний текст (регистр зберігається).

        """

        low = text.lower()



        # назва: спершу «під назвою X», потім після слова «список»

        name = ""

        mn = re.search(r"під\s+назвою\s+([^,.;!?]+)", text, re.I)

        if mn:

            name = mn.group(1).strip()

        if not name:

            name = self._list_name_from(text)



        tasks = []

        mt = re.search(

            r"(?:в\s+ньому|в\s+нього|в\s+ньім|у\s+нього|у\s+ньому|туди|тут|"

            r"до\s+нього|до\s+списку|в\s+список|у\s+список|"

            r"в\s+цей\s+список|у\s+цей\s+список)"

            r"\s*(?:поклади|покладіть|покласти|додай|додати|запиши|занотуй)?"

            r"\s*(.+)$", low)

        if mt:

            # беремо оригінальний регістр за тими самими зрізами

            raw = text[mt.start(1):mt.end(1)]

            raw = re.split(r"\s+(а потім|а далі|потім|а також|а ще)\s+",

                           raw, flags=re.I)[0]

            for part in re.split(r"[,;]|\s+і\s+|\s+й\s+", raw):

                part = part.strip(" .!?:")

                if part:

                    tasks.append(part)

        return name, tasks



    def _parse_list_add(self, text):

        """«додай в список X a, b» -> (назва списку, нові завдання)"""

        m = re.search(r"спис\w*\s*(?:завдань|задач)?\s*(.*)$", text, re.I)

        if not m:

            return "", []

        rest = text[m.start(1):m.end(1)]

        rest_low = rest.lower()



        data = ListsStore.load()

        for lst in data.get("lists", []):

            lname = (lst.get("name") or "").strip()

            if lname and rest_low.startswith(lname.lower()):

                items_raw = rest[len(lname):]

                # прибираємо службові слова на початку

                for _ in range(3):

                    new = re.sub(r"^\s*(ще|теж|і|а|та|й)\b[\s,.:;-]*", "",

                                 items_raw, count=1, flags=re.I)

                    if new == items_raw:

                        break

                    items_raw = new

                items = []

                for part in re.split(r"[,;]|\s+і\s+|\s+й\s+", items_raw):

                    part = part.strip(" .!?:")

                    if part:

                        items.append(part)

                return lname, items

        return "", []



    def _add_to_list_local(self, text):

        """Додати завдання у наявний список. False — не вдалося."""

        lname, items = self._parse_list_add(text)

        if not lname or not items:

            return False

        data = ListsStore.load()

        target = None

        for lst in data.get("lists", []):

            if (lst.get("name") or "").strip().lower() == lname.lower():

                target = lst

                break

        if target is None:

            return False



        added = []

        for item in items:

            if not any(t["text"].lower() == item.lower()

                       for t in target.get("tasks", [])):

                ListsStore.add_task(target, item)

                added.append(item)

        ListsStore.save(data)



        if added:

            lines = [f'📋 Список «{target.get("name", "")}» доповнено:']

            lines += [f"   • {a}" for a in added]

        else:

            lines = [f'📋 У списку «{target.get("name", "")}» '

                     f"такі завдання вже є."]

        self.add_message("Алекс", "\n".join(lines))

        self._show_list(target["id"])

        return True



    def _create_list_local(self, text):

        """Створити список без ШІ. False — варто попросити ШІ."""

        name, tasks = self._parse_list_local(text)

        pin = bool(re.search(r"закріп", text, re.I))

        if not name and not tasks:

            return False

        self._apply_list_ops([{"name": name or "Новий список",

                               "tasks": tasks}], pin)

        return True



    def on_list_failed(self, error, waiting_index=None):

        """ШІ недоступне — локальний розбір"""

        if waiting_index is None:

            waiting_index = getattr(self, "_list_index", None)

        name, tasks = self._parse_list_local(self._list_text)

        if not name and not tasks:

            self._replace_waiting("📋 Не зрозумів, який список створити.",

                                  waiting_index)

            return

        self._drop_waiting(waiting_index)

        pin = bool(re.search(r"закріп", self._list_text, re.I))

        self._apply_list_ops([{"name": name or "Новий список",

                               "tasks": tasks}], pin)



    def on_list_parsed(self, data, waiting_index=None):

        """ШІ розібрав запит на операції зі списками"""

        if waiting_index is None:

            waiting_index = getattr(self, "_list_index", None)

        ops = data.get("lists") or []

        pin = bool(data.get("pin"))

        open_name = (data.get("open") or "").strip()



        if not ops and open_name:

            lst = self._find_list(open_name)

            self._drop_waiting(waiting_index)

            if lst is not None:

                self._show_list(lst["id"], pin=pin)

                self.add_message(

                    "Алекс",

                    f'📋 Відкрив список «{lst.get("name", "")}»'

                    + (" та закріпив його поверх інших вікон."

                       if pin else "."))

            else:

                self.add_message("Алекс", f'📋 Списку «{open_name}» немає.')

            return



        if not ops:

            # це не про списки — повертаємо у звичайний чат

            self._drop_waiting(waiting_index)

            self._run_agent(self._list_text)

            return



        self._drop_waiting(waiting_index)

        self._apply_list_ops(ops, pin, open_name)



    def _apply_list_ops(self, ops, pin=False, open_name=""):

        """Створити/доповнити списки й показати результат"""

        report = []

        last_id = None

        for op in ops:

            name = str(op.get("name") or "").strip() or "Новий список"

            data = ListsStore.load()

            lst = None

            for candidate in data.get("lists", []):

                if candidate.get("name", "").strip().lower() == name.lower():

                    lst = candidate

                    break

            created = lst is None

            if lst is None:

                lst = ListsStore.create(data, name)

            added = []

            for raw in op.get("tasks") or []:

                text = str(raw).strip().strip(".,;:")

                if not text:

                    continue

                exists = any(t["text"].lower() == text.lower()

                             for t in lst.get("tasks", []))

                if not exists:

                    ListsStore.add_task(lst, text)

                    added.append(text)

            ListsStore.save(data)

            last_id = lst["id"]



            lines = [f'📋 Список «{name}» '

                     f'{"створено" if created else "доповнено"}:']

            for t in added:

                lines.append(f"   • {t}")

            if not added and not created:

                lines.append("   (без змін — такі завдання вже є)")

            report.append("\n".join(lines))



        if open_name:

            lst = self._find_list(open_name)

            if lst is not None:

                last_id = lst["id"]



        if last_id:

            win = self._show_list(last_id, pin=pin)

            if pin:

                report.append("📌 Список закріплено поверх інших вікон.")

            else:

                report.append("📂 Вікно списку відкрите.")



        self.add_message("Алекс", "\n".join(report))



    # ============================================================

    #  НОТАТКИ: створюються по-справжньому, а не words від ШІ

    # ============================================================

    def handle_note_command(self, text):

        """Керування нотатками з чату.



        Повертає True, якщо запит оброблено і відповідати ШІ не треба.

        """

        text = text.strip()



        if NOTE_LIST_RE.search(text):

            self.add_message("Алекс", self._notes_text())

            return True



        if NOTE_DELETE_RE.search(text):

            self._delete_notes(text)

            return True



        if NOTE_CREATE_RE.search(text):

            content = self._note_content(text)

            if not content:

                self.add_message(

                    "Алекс",

                    "📝 Скажи, що саме записати в нотатку — "

                    "напр. «Додай нотатку, працює».")

                return True

            note = NotesStore.add(content)

            total = len(NotesStore.load())

            self.add_message(

                "Алекс",

                f'📝 Нотатку збережено: "{content}"\n'

                f"Усього нотаток: {total}. Відкрити: 📝 Нотатки.")

            return True



        return False



    @staticmethod

    def _note_content(text):

        """Витягти текст нотатки з фрази-команди"""

        s = re.sub(r"^\s*(пане|пані|пані)\s+[А-Яа-яІіЇїЄєҐґ]+\s*[:,]?\s*",

                   "", text)

        s = NOTE_CREATE_RE.sub("", s)

        s = re.sub(r"^\s*[:,\-–—]\s*", "", s)

        s = re.sub(r"^\s*(що\s+)?(саме\s+)?(записати|написати|занотувати)\s+",

                   "", s, flags=re.I)

        s = re.sub(r"\s+", " ", s).strip(" \t.,:;!—-«»\"'")

        return s



    def _notes_text(self):

        notes = NotesStore.load()

        if not notes:

            return "📝 Нотаток поки немає."

        lines = ["📝 Нотатки:"]

        for n in notes:

            ts = datetime.fromtimestamp(n.get("ts", 0)).strftime("%d.%m %H:%M")

            first = n["text"].strip().splitlines()[0][:60]

            lines.append(f"   • {ts} — {first}")

        return "\n".join(lines)



    def _delete_notes(self, text):

        low = text.lower()

        notes = NotesStore.load()



        if "всі" in low or "усі" in low or "all" in low:

            count = len(notes)

            NotesStore.save([])

            self.add_message("Алекс", f"🗑 Видалено нотаток: {count}.")

            return



        for verb in ("видали", "видаліть", "прибери", "знеси", "очисти",

                     "нотатку", "нотатки", "нотаток", "нотатках"):

            low = low.replace(verb, " ")

        words = [x for x in re.split(r"[^\w']+", low) if len(x) > 2]



        if not words:

            self.add_message("Алекс", "Будь ласка, назвіть, яку нотатку видалити.")

            return



        matched, left = 0, []

        for n in notes:

            if any(x in n["text"].lower() for x in words):

                matched += 1

            else:

                left.append(n)

        NotesStore.save(left)

        if matched:

            self.add_message(

                "Алекс", f"🗑 Видалено нотаток: {matched}. Залишилось: {len(left)}.")

        else:

            self.add_message("Алекс", "Не знайшов нотаток за цим запитом.")



    # ============================================================

    #  НЕГАДАЛИ: ШІ сам визначає КОЛИ і ЩО нагадувати

    # ============================================================

    def handle_reminder_command(self, text):

        """Обробити прості команди керування нагадуваннями.



        Повертає True, якщо запит був командою (список/скасування)

        і звичайну відповідь додавати не потрібно.

        """

        if REMINDER_LIST_RE.search(text):

            self.add_message("Алекс", self._reminders_text())

            return True



        if REMINDER_CANCEL_RE.search(text):

            # «прибери спрацьовані» — точніше за загальне «видали нагадування»

            if REMINDER_CLEAR_DONE_RE.search(text):

                count = self.clear_fired_reminders()

                self.add_message(

                    "Алекс",

                    ("🧹 Прибрав спрацьованих нагадувань: %d." % count

                     if count else "🧹 Спрацьованих нагадувань немає."))

                return True

            self._cancel_reminders(text)

            return True



        return False



    def _reminders_text(self):

        """Текст списку нагадувань"""

        if not self.reminders:

            return "⏰ Активних нагадувань немає."

        now = time.time()

        lines = ["⏰ Нагадування:"]

        for r in sorted(self.reminders, key=lambda x: x.get("due", 0)):

            when = datetime.fromtimestamp(r.get("due", 0)).strftime(

                "%d.%m.%Y %H:%M:%S")

            if r.get("fired") or r.get("due", 0) <= now:

                mark = "✔ спрацьовано" if r.get("fired") else "⚠ прострочено"

                lines.append(f"   • {when} — {r['message']}   [{mark}]")

            else:

                lines.append(f"   • {when} — {r['message']}")

        active = len(self.active_reminders())

        lines.append(f"   Активних: {active} з {len(self.reminders)}")

        return "\n".join(lines)



    def _cancel_reminders(self, text):

        """Скасувати нагадування: або за текстом, або всі"""

        low = text.lower()

        for verb in ("скасуй", "скасувати", "видали", "видаліть", "прибери",

                     "відміни", "знеси", "видай", "видали", "нагадування"):

            low = low.replace(verb, " ")

        words = [w for w in re.split(r"[^\w']+", low) if len(w) > 2]



        if REMINDER_ALL_RE.search(text) or not words:

            # масове скасування — питаємо підтвердження

            if REMINDER_ALL_RE.search(text):

                if QMessageBox.question(

                        self, "Скасувати всі",

                        f"Скасувати всі нагадування ({len(self.reminders)})?",

                ) != QMessageBox.Yes:

                    self.add_message("Алекс", "Нічого не скасовано.")

                    return

            count = len(self.reminders)

            self.reminders = []

            self.persist_reminders()

            self.add_message("Алекс", f"🗑 Скасовано нагадувань: {count}.")

            return



        matched, kept = 0, []

        for r in self.reminders:

            msg = r["message"].lower()

            if any(w in msg for w in words):

                matched += 1

            else:

                kept.append(r)

        self.reminders = kept

        self.persist_reminders()

        if matched:

            self.add_message("Алекс", f"🗑 Скасовано нагадувань: {matched}.")

        else:

            self.add_message("Алекс", "Не знайшов нагадувань за цим запитом.")



    def request_reminder(self, text, waiting_index=None):

        """Створити нагадування з природномовного запиту (через ШІ, з резервом)."""

        text = (text or "").strip()

        if not text:

            return



        # Локальний розбір («о 17:18», «через 10 хвилин») точніший за ШІ

        # й миттєвий — пробуємо його першим, до запиту в модель.

        seconds, message = parse_reminder_text(text)

        if seconds is not None:

            self._rem_text = text

            self._rem_waiting = waiting_index

            self._rem_index = waiting_index

            due = time.time() + seconds

            self.schedule_reminder(due, message)

            self._finish_reminder(due, message, waiting_index=waiting_index)

            return



        settings_tab = self.tabs.widget(1)

        model = settings_tab.sub_model_combo.currentText()

        invalid = ("Моделі", "Ollama недоступна", "Завантаження", "—")

        if model.startswith(invalid):

            self._schedule_from_fallback(text, waiting_index)

            return



        self._rem_text = text

        self._rem_waiting = waiting_index

        # індекс фіксуємо одразу — наступне повідомлення його не затрє

        self._rem_index = waiting_index



        self.reminder_worker = _track(ReminderWorker(model, text))

        self.reminder_worker.parsed.connect(

            lambda data: self.on_reminder_parsed(data, self._rem_index))

        self.reminder_worker.failed.connect(

            lambda err: self.on_reminder_failed(err, self._rem_index))

        self.reminder_worker.start()



    def _schedule_from_fallback(self, text, waiting_index=None):

        """Розбір без ШІ (резервний варіант)"""

        seconds, message = parse_reminder_text(text)

        if seconds is None:

            self._finish_reminder(None, None, fallback_chat=text,

                                  waiting_index=waiting_index)

            return

        due = time.time() + seconds

        self.schedule_reminder(due, message)

        self._finish_reminder(due, message, waiting_index=waiting_index)



    def on_reminder_parsed(self, data, waiting_index=None):

        """ШІ розпізнав запит"""

        text = self._rem_text

        if waiting_index is None:

            waiting_index = getattr(self, "_rem_index", None)

        ai_message = str(data.get("message") or "").strip()

        is_rem = bool(data.get("is_reminder")) and bool(ai_message)



        # Локальний підрахунок точніший за оцінку ШІ — він має пріоритет

        loc_seconds, loc_message = parse_reminder_text(text)



        if loc_seconds is not None:

            seconds = loc_seconds

            message = ai_message or loc_message

        elif is_rem:

            try:

                seconds = float(data.get("seconds"))

            except (TypeError, ValueError):

                seconds = None

            if seconds is not None and seconds <= 0 and _TIME_HINT_RE.search(text):

                # ШІ не зрозуміла час і сказала «негайно» — краще ніж

                # нагадування, що дзвонить у ту ж секунду

                seconds = None

            if seconds is None:

                self._finish_reminder(None, None, fallback_chat=text,

                                      waiting_index=waiting_index)

                return

            message = ai_message

        else:

            self._finish_reminder(None, None, fallback_chat=text,

                                  waiting_index=waiting_index)

            return



        due = time.time() + max(0.0, seconds)

        self.schedule_reminder(due, message)

        self._finish_reminder(due, message, waiting_index=waiting_index)



    def on_reminder_failed(self, error, waiting_index=None):

        """ШІ недоступне або не зрозумів — резервний розбір"""

        if waiting_index is None:

            waiting_index = getattr(self, "_rem_index", None)

        self._schedule_from_fallback(self._rem_text, waiting_index)



    def schedule_reminder(self, due_ts, message):

        """Зберегти нагадування"""

        self.reminders.append({

            "id": uuid.uuid4().hex,

            "due": float(due_ts),

            "message": message,

        })

        self.persist_reminders()



    def _finish_reminder(self, due, message, fallback_chat=None, waiting_index=None):

        """Показати результат створення нагадування"""

        if waiting_index is None:

            waiting_index = getattr(self, "_rem_waiting", None)



        if fallback_chat is not None:

            # це виявилося не нагадуванням — повертаємось у звичайний чат

            if waiting_index is not None and waiting_index < len(self.conversation_history):

                del self.conversation_history[waiting_index]

                self.refresh_chat_display()

            self._rem_waiting = None

            self._run_agent(fallback_chat)

            return



        # Коротке підтвердження без дати й тексту: саме таку відповідь
        # користувач хоче чути й бачити після створення нагадування.
        text = "Додав."

        if waiting_index is not None and waiting_index < len(self.conversation_history):

            self.conversation_history[waiting_index] = ("Алекс", text)

            self.refresh_chat_display()

        else:

            self.add_message("Алекс", text)

        self._rem_waiting = None



    def _make_top_button(self, text, tip, slot):

        """Невелика квадратна кнопка з закругленими кутами"""

        btn = QPushButton(text)

        btn.setFixedSize(32, 32)

        btn.setToolTip(tip)

        btn.setStyleSheet(TOP_BUTTON_STYLE)

        btn.clicked.connect(slot)

        return btn



    # ============================================================

    #  СИСТЕМНИЙ ТРЕЙ: закриття вікна не вбиває програму

    # ============================================================

    def _tray_icon(self):

        """Іконка трею: файл shit-chat-icon.png, а якщо немає — малюємо."""

        path = os.path.join(_APP_DIR, "shit-chat-icon.png")

        icon = QIcon(path)

        if not icon.isNull():

            return icon

        pix = QPixmap(64, 64)

        pix.fill(QColor("#000000"))

        p = QPainter(pix)

        p.setRenderHint(QPainter.Antialiasing)

        p.setBrush(QColor("#000000"))

        p.setPen(QPen(QColor("#ff0000"), 6))

        p.drawRoundedRect(4, 4, 56, 56, 12, 12)

        p.setPen(QPen(QColor("#ff0000"), 8))

        p.drawLine(18, 46, 30, 30)

        p.drawLine(30, 30, 40, 40)

        p.drawLine(40, 40, 50, 22)

        p.end()

        return QIcon(pix)



    def _init_tray(self):

        """Створити значок у треї та меню до нього."""

        self.tray = None

        if not QSystemTrayIcon.isSystemTrayAvailable():

            # без трея (напр. тестовий запуск) — закриємось як раніше

            return

        self.setWindowIcon(self._tray_icon())

        self.tray = QSystemTrayIcon(self._tray_icon(), self)

        self.tray.setToolTip("ШІТ ЧАТ — працює у фоні")



        menu = QMenu()

        act_show = menu.addAction("💬 Показати вікно")

        act_show.triggered.connect(self.restore_from_tray)

        act_rem = menu.addAction("⏰ Нагадування")

        act_rem.triggered.connect(self.open_reminders_dialog)

        menu.addSeparator()

        act_quit = menu.addAction("❌ Вихід")

        act_quit.triggered.connect(self.quit_app)

        self.tray.setContextMenu(menu)

        self.tray.activated.connect(self._on_tray_activated)

        self.tray.show()

        self._tray_menu = menu



    def _on_tray_activated(self, reason):

        """Подвійний клік або клік — показати вікно назад."""

        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):

            self.restore_from_tray()



    def hide_to_tray(self):

        """Сховати вікно в трей (замість закриття).



        Сповіщення «працюю далі» навмисно не показуємо — зайвий шум.

        """

        if self.tray is None:

            return False

        self.hide()

        return True



    def restore_from_tray(self):

        """Повернути вікно з трею."""

        self.showNormal()

        self.raise_()

        self.activateWindow()



    def quit_app(self):

        """Справжній вихід: зберегти все й закрити програму."""

        self._really_quit = True

        tab = getattr(self, "commands_tab", None)

        if tab is not None:

            tab.flush_autosave()

        self._shutdown_voice()

        if self.tray is not None:

            self.tray.hide()

        QApplication.quit()



    def closeEvent(self, event):

        """Закриття вікна -> трей. Виняток: явний вихід з трею.



        Справжній вихід іде через quit_app(), тож closeEvent бачить

        прапорець і завершує програму.

        """

        if getattr(self, "_really_quit", False):

            tab = getattr(self, "commands_tab", None)

            if tab is not None:

                tab.flush_autosave()

            self._shutdown_voice()

            event.accept()

            return

        if self.hide_to_tray():

            event.ignore()

            return

        tab = getattr(self, "commands_tab", None)

        if tab is not None:

            tab.flush_autosave()

        self._shutdown_voice()

        event.accept()



    def _shutdown_voice(self):

        """Зупинити запис і голосовий рухій."""

        rec = getattr(self, "recorder", None)

        if rec is not None and rec.is_recording:

            rec.cancel()

        if getattr(self, "_wake_wanted", False):

            self.stop_wake_listening(quiet=True)

        eng = getattr(self, "voice_engine", None)

        if eng is not None:

            try:

                eng.shutdown()

            except Exception:

                pass



    def open_reminders_dialog(self):

        """Відкрити невелике вікно керування нагадуваннями"""

        RemindersDialog(self).exec_()



    def open_lists_dialog(self):

        """Відкрити менеджер списків"""

        ListsDialog(self).exec_()



    def open_list_window(self, list_id):

        """Відкрити (або підняти) закріплене вікно списку"""

        if not hasattr(self, "_list_windows"):

            self._list_windows = {}

        win = self._list_windows.get(list_id)

        if win is None:

            win = ListWindow(list_id, self)

            self._list_windows[list_id] = win

        win.reload()

        win.show()

        win.raise_()

        win.apply_pin_style()

        return win



    def forget_list_window(self, list_id):

        """Забути закрите вікно списку"""

        if hasattr(self, "_list_windows"):

            self._list_windows.pop(list_id, None)



    def open_notes_dialog(self):

        """Відкрити вікно нотаток"""

        NotesDialog().exec_()



    def open_calendar_dialog(self):

        """Відкрити календар нагадувань"""

        CalendarDialog(self).exec_()



    def _update_reminder_badge(self):

        """Оновити підказку на кнопці нагадувань"""

        btn = getattr(self, "reminder_btn", None)

        if btn is None:

            return

        n = len(self.active_reminders())

        btn.setToolTip(f"Нагадування ({n})" if n else "Нагадування")



    def check_reminders(self):

        """Перевірка нагадувань щосекунди"""

        _prune_threads()

        self._update_reminder_badge()

        now = time.time()

        due = [r for r in self.reminders

               if not r.get("fired") and r.get("due", 0) <= now]

        if due:

            for r in due:

                # позначаємо як спрацьоване; далі приберемо одразу

                r["fired"] = True

                r["fired_at"] = now

                self.fire_reminder(r)

        # спрацьовані не лишаються в списку — прибираємо одразу

        self._purge_fired_reminders()



    def _announce_reminder(self, text):
        """Озвучити нагадування в ту ж мить, коли прийшло сповіщення."""
        if not text or not getattr(self, "voice_enabled", False):
            return
        engine = getattr(self, "voice_engine", None)
        if engine is None or not engine.alive:
            return

        # Раніше тут було очікування до 10 секунд, поки звільниться TTS
        # або завантажиться модель, — сповіщення вже на екрані, а голос
        # запізнювався. Тепер перериваємо поточне мовлення й говоримо одразу.
        engine.stop_playback()

        if self._reminder_speech_count == 0:
            self._reminder_paused_players = _pause_playing_media()
            self._reminder_duck_saved = _duck_sink_inputs()
            # Страховка, якщо рушій не надішле playback_done.
            self._reminder_restore_timer.start(20000)

        self._reminder_speech_count += 1
        voice_log("озвучую нагадування: %s" % text)
        engine.speak(text, voice=self.voice_name)

    def _restore_reminder_audio(self):
        """Повернути гучність і відновити поставлені на паузу плеєри."""
        self._reminder_speech_count = 0
        self._reminder_restore_timer.stop()

        saved, self._reminder_duck_saved = self._reminder_duck_saved, {}
        players, self._reminder_paused_players = self._reminder_paused_players, []
        _restore_sink_inputs(saved)
        _resume_paused_media(players)
        if players or saved:
            voice_log("гучність і медіа повернуто після нагадування")

    def _on_reminder_playback_done(self):
        if self._reminder_speech_count <= 0:
            return
        self._reminder_speech_count -= 1
        if self._reminder_speech_count == 0:
            self._restore_reminder_audio()

    def fire_reminder(self, reminder):

        """Озвучити нагадування, не пишучи в чат і не відкриваючи вікно."""

        message = reminder.get("message", "")

        # Не просто оголошуємо текст, а нагадуємо саме те, про що просив
        # користувач: «Пане Харісон ви просили нагадати "…"».
        spoken = f'Пане Харісон ви просили нагадати "{message}"'

        self._announce_reminder(spoken)



    def persist_reminders(self):

        settings = QSettings("ShitChat", "Reminders")

        settings.setValue("items", json.dumps(self.reminders, ensure_ascii=False))

        settings.sync()



    def load_reminders(self):

        """Відновити нагадування. Старі записи підганяємо під новий формат."""

        settings = QSettings("ShitChat", "Reminders")

        settings.remove("keep_fired_hours")   # більше не використовується

        self.reminders = []

        try:

            data = json.loads(settings.value("items", "[]"))

        except Exception:

            data = []

        self.reminders = [

            r for r in data

            if isinstance(r, dict) and r.get("message") and r.get("id")

        ]

        changed = False

        for r in self.reminders:

            if "fired" not in r:

                r["fired"] = False

                changed = True

        if changed:

            self.persist_reminders()

        # усе, що лишилося спрацьованим від попереднього запуску, — геть

        self._purge_fired_reminders()



    # --- прибирання спрацьованих -------------------------------------

    # Спрацьоване нагадування лишається рівно на одну перевірку: його

    # показали (сповіщення + рядок у чаті) і одразу прибрали, тож список

    # не забивається старими записами. Історію лишає сам чат.

    @staticmethod

    def fired_keep_hours():

        """Скільки годин лишаються спрацьовані нагадування (0 — негайно)."""

        return 0.0



    def clear_fired_reminders(self):

        """Видалити всі спрацьовані нагадування. Повертає кількість."""

        return self._purge_fired_reminders()



    def _purge_fired_reminders(self):

        """Автовидалення спрацьованих нагадувань. Повертає кількість."""

        kept, gone = [], 0

        for r in self.reminders:

            if r.get("fired"):

                gone += 1

            else:

                kept.append(r)

        if gone:

            self.reminders = kept

            self.persist_reminders()

            self._update_reminder_badge()

            voice_log("автовидалив спрацьованих нагадувань: %d" % gone)

        return gone



    def active_reminders(self):

        """Лише ті, що ще не спрацювали"""

        now = time.time()

        return [r for r in self.reminders

                if not r.get("fired") and r.get("due", 0) > now]



    def show_overdue_reminders(self):

        """Нагадування, що мали спрацювати поки app був закритий.



        Вони позначаються як спрацьовані й одразу прибираються — інакше

        вони знову спали б при наступному запуску.

        """

        now = time.time()

        missed = [r for r in self.reminders

                  if not r.get("fired") and r.get("due", 0) <= now]

        if not missed:

            return

        for r in missed:

            r["fired"] = True

            r["fired_at"] = now



        lines = [f"⏰ Поки мене не було запущено, мали спрацювати "

                 f"нагадування ({len(missed)})."]

        lines += [f"   • {r['message']}" for r in missed]

        self.add_message("Алекс", "\n".join(lines))

        self._announce_reminder(
            "Поки мене не було, мали спрацювати нагадування: "
            + ". ".join(r["message"] for r in missed))

        try:

            subprocess.Popen(["notify-send", "⏰ Прострочені нагадування",

                              f"{len(missed)}"])

        except Exception:

            pass

        self._purge_fired_reminders()



    def on_ollama_finished(self, answer, waiting_index=None):

        """Обробка успішної відповіді від Ollama"""

        self._set_generating(False)

        if waiting_index is None:

            waiting_index = getattr(self, "_waiting_msg_index", None)



        # Автододавання команд із відповідей ШІ в укладку ⚡ Команди
        # вимкнено: відповідь йде без додавання. Команди додаються
        # лише явно — через командний рядок
        # (handle_command_request) та кнопки вкладки ⚡ Команди
        # (add_command_from_ai / new_command).



        if waiting_index is not None and waiting_index < len(self.conversation_history):

            self.conversation_history[waiting_index] = ("Алекс", answer)

        else:

            self.conversation_history.append(("Алекс", answer))

        self.refresh_chat_display()

        # Озвучку плануємо окремою подією головного потоку: відповідь уже
        # у чаті, а будь-який збій TTS не вплине на її відображення.
        QTimer.singleShot(0, lambda ans=answer: self._speak_answer_safe(ans))



    def reset_ai(self):

        """Скинути стан ШІ та почати з чистого аркуша.

        

        Зупиняє поточний робітник, очищує історію чату та інтерфейс,

        щоб користувач міг натиснути кнопку якщо нейронка зациклилася,

        не перезапускаючи цлу програму.

        """

        # Зупиняємо поточний worker: спершу м'яко, потім — якщо ще живий

        worker = getattr(self, "worker", None)

        if worker is not None:

            if worker.isRunning() and hasattr(worker, "cancel"):

                worker.cancel()

                worker.wait(1000)

            if worker.isRunning():

                worker.terminate()

                worker.wait(1000)

        self._agent_request_id += 1

        self._set_generating(False)

        # Старі покажчики не повинні випадково перезаписати вже нову

        # бесіду, якщо скасований worker ще встигне подати сигнал.

        self._waiting_msg_index = None

        self._agent_tool_log = []

        

        # Очищуємо історію чату

        self.conversation_history = []

        # Додаємо привітальне повідомлення

        self.conversation_history.append(("Алекс", "Що робити, містере Харісон?"))

        # Очищуємо область чату

        self.chat_log.clear()

        # Виводимо привітання у чат

        self.add_message("Алекс", "Що робити, містере Харісон?")

        # Оновлюємо інтерфейс

        self.input_field.clear()

        self.hint.setText("")

        self.refresh()



    def open_photo_dialog(self):

        """Відкрити діалог вибору фото для аналізу ШІ."""

        from PyQt5.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getOpenFileName(

            self, "Вибрати фото", "", "Images (*.png *.jpg *.jpeg *.bmp);;All files (*.*)")

        if file_path:

            self.process_selected_photo(file_path)



    def process_selected_photo(self, file_path):

        """Обробити вибране фото: конвертувати в base64 та додати до чату."""

        try:

            from PIL import Image

            import base64

            

            # Відкриваємо та оптимізуємо зображення

            img = Image.open(file_path)

            

            # Конвертуємо в RGB якщо потрібно (для PNG з прозорістю тощо)

            if img.mode != "RGB":

                img = img.convert("RGB")

            

            # Зберігаємо в буфер у форматі base64

            buffered = __import__("io").BytesIO()

            img.save(buffered, format="JPEG", quality=85)

            img_base64 = base64.b64encode(buffered.getvalue()).decode("utf-8")

            

            # Додаємо до історії чату у форматі, яке розуміє ШІ

            photo_tag = f"<photo_{len(self.conversation_history)}>"

            self.add_message("Ви", f"{photo_tag} фото з {file_path}")

            

            # Очищуємо поле введення

            self.input_field.clear()

            

            # Автоматично відправляємо фото ШІ для аналізу, якщо вибраний Ollama

            settings_tab = self.tabs.widget(1)

            provider = settings_tab.model_combo.currentText()

            

            if provider == "Ollama":

                # Додаємо текстовий запит разом із фото

                self._last_user_text = f"фото:{file_path}"

                self._voice_turn = getattr(self, "_voice_turn", False)

                self._voice_turn = False

                self._run_agent(f"Переглянь це фото та опиши, що на ньому є: {file_path}")

            else:

                self.add_message("Алекс", "Фото додано до чату. Будь ласка, виберіть Ollama для аналізу фото.")

                

        except Exception as e:

            self.add_message("Алекс", f"Помилка при завантаженні фото: {str(e)[:100]}")





    # ---------------------------------------------------------------
    #  ВСТАВКА ФОТО З БУФЕРА ОМІНУ (Ctrl+V)
    # ---------------------------------------------------------------

    def eventFilter(self, obj, event):

        """Перехоплюємо Ctrl+V у полі введення, щоб вставити фото з буфера."""

        if obj is self.input_field and event.type() == QEvent.KeyPress:

            if event.key() == Qt.Key_V and event.modifiers() == Qt.ControlModifier:

                if self._paste_clipboard_image():

                    return True  # подія оброблена — не робимо стандартну вставку тексту

        return super().eventFilter(obj, event)

    def _paste_clipboard_image(self):

        """Спробувати вставити зображення з буфера обміну.

        Зберігає фото у тимчасовий файл, запам'ятовує шлях у
        ``self._attached_photo`` і вставляє позначку <фото> у поле введення,
        щоб користувач міг додати опис перед відправкою.

        Повертає True, якщо фото знайдено і оброблено, інакше False —
        тоді програма виконає стандартну вставку тексту.
        """

        clipboard = QApplication.clipboard()

        mime = clipboard.mimeData()

        if not mime or not mime.hasImage():

            return False

        try:

            pixmap = clipboard.pixmap()

            if pixmap.isNull():

                return False

            # Зберігаємо зображення у тимчасовий файл
            fd, tmp_path = tempfile.mkstemp(suffix=".jpg", prefix="alex_clip_")

            os.close(fd)

            pixmap.save(tmp_path, "JPEG", quality=85)

            # Запам'ятовуємо фото та вставляємо позначку у поле введення

            self._attached_photo = tmp_path

            self.input_field.setText("<фото> ")

            self.input_field.setFocus()

            log.info("фото вставлено з буфера обміну (Ctrl+V), опис можна додати")

            return True

        except Exception as e:

            log.warning("не вдалося вставити фото з буфера: %s", e)

            self.add_message("Алекс", f"Помилка вставки фото з буфера: {str(e)[:100]}")

            return True  # спроба була, не робимо стандартну вставку

    def _is_advice_question(self, text):

        """Чи текст — це запит поради, а не замовлення створити команду.



        «Дай команду для консолі…» — це питання нейронці (що їй і треба

        відповісти). Явне «зроби команду…» має сильніше і створює.

        """

        t = (text or "").strip()

        if not t:

            return False

        if self.COMMAND_CREATE_RE.search(t) or CMD_OPENAPP_RE.search(t):

            return False

        return bool(ADVICE_QUESTION_RE.search(t))



    def _collect_ai_commands(self, answer, user_text=""):

        """Розібрати блоки команд у відповіді ШІ.



        Автоматичне додавання команд у ⚡ Команди з відповідей ШІ
        вимкнено (див. on_ollama_finished): метод лишається доступним
        для явних потоків, але не викликається під час звичайного
        чату/агента, щоб команди додавалися лише явно через інтерфейс
        або інструмент керування командами.



        Повертає (текст_без_блоків, список_назв_доданих_команд).



        Якщо користувач просто ПИТАВ («Дай команду для консолі…»), команди

        не створюємо навіть якщо ШІ їх запропонувала: це питання до

        нейронки, а не замовлення макросу. Інакше в ⚡ Командах

        накопичувалися б сміттєві «Команда ШІ».

        """

        try:

            clean, commands = extract_alex_commands(answer)

        except Exception:

            return answer, []



        dropped = False

        if commands and self._is_advice_question(user_text):

            commands = []

            dropped = True



        added = []

        tab = getattr(self, "commands_tab", None)

        for cmd in commands:

            if tab is None:

                continue

            try:

                idx = tab.add_command_from_ai(cmd)

            except Exception:

                continue

            if idx is not None:

                name = cmd.get("name", "Команда ШІ")

                verb = "додано" if getattr(tab, "last_added_is_new", True) \
                    else "оновлено"

                added.append((name, verb))



        if dropped:

            # ШІ встигла написати «команду додано» — прибираємо цю

            # фразу, бо нічого не додано.

            clean = re.sub(r"[^\n]*\n?[^\n]*(команд\w*|макрос\w*)[^\n]*"

                           r"(додано|створено|збережено|створив)[^\n]*",

                           "", clean, flags=re.I)

            clean = re.sub(r"⚡[^\n]*", "", clean)

            clean = re.sub(r"\n{3,}", "\n\n", clean).strip()

            return clean or answer, []



        if not added:

            return clean or answer, []



        if len(added) == 1:

            name, verb = added[0]

            note = f"⚡ Команду «{name}» {verb} у вкладці ⚡ Команди."

        else:

            note = ("⚡ Змінено команди у ⚡ Команди: "

                    + ", ".join(f"«{n}» — {v}" for n, v in added))

        clean = (clean + "\n\n" + note).strip() if clean else note

        return clean, [n for n, _ in added]



    # Службові рядки, які ШІ іноді додає собі — їх не озвучуємо

    _SERVICE_PREFIXES = (

        "Відповідь:", "Відповідь :", "Answer:", "Помилка:", "Error:",

        "⚠", "🔴", "⏳", "🔄", "✅", "❌", "⚡", "📎", "ℹ",

    )



    def _speak_answer_safe(self, answer):

        """Виклик TTS із головного потоку. Помилки не ламають чат."""

        try:

            self.speak_reply(answer)

        except Exception as exc:

            # Відповідь уже показана в чаті — озвучення лише додаток.

            voice_log("озвучення пропущено: %s" % exc)

            log.warning("не вдалося озвучити відповідь: %s", exc)



    def speak_reply(self, answer):

        """Озвучити фінальну відповідь агента, якщо ввімкнено TTS.

        Цей метод викликається тільки для реальної відповіді ШІ після

        завершення AgentWorker, тому службові повідомлення («Думаю…»,

        нагадування, помилки) до нього не потрапляють. Раніше тут був

        додатковий фільтр `_voice_turn`: для звичайного текстового запиту

        він завжди був False, і готова відповідь ніколи не озвучувалася.

        """

        try:

            if getattr(self, "_suppress_tts_once", False):

                self._suppress_tts_once = False

                return

            if not getattr(self, "voice_enabled", False):

                return

            engine = getattr(self, "voice_engine", None)

            if engine is None:

                return

            # стан ходу більше не блокує фінальну відповідь
            self._voice_turn = False

            text = self._speech_text(answer)

            if not text:

                return

            # розбиваємо на абзаци й озвучуємо той, що реально текстовий

            parts = [p for p in (x.strip() for x in text.split("\n")) if p]

            parts = [p for p in parts

                     if not p.startswith(self._SERVICE_PREFIXES)]

            text = ". ".join(parts) if parts else ""

            if not text:

                return

            voice_log("озвучую (%d симв.)" % len(text))

            self._voice_stopped = False

            engine.speak(text, voice=self.voice_name)

        except Exception as exc:

            # збій синтезу/відтворення не має ламати відображення відповіді

            voice_log("озвучення пропущено: %s" % exc)

            log.warning("не вдалося озвучити відповідь: %s", exc)



    @staticmethod

    def _speech_text(answer):

        """Прибрати з відповіді те, що не треба читати вголос."""

        text = str(answer or "")

        # кодові блоки в <> та зворотні лапки — не озвучуємо

        text = re.sub(r"<[^>]{1,400}>", " ", text)

        text = re.sub(r"```.*?```", " ", text, flags=re.S)

        text = re.sub(r"`([^`]*)`", r"\1", text)

        # посилання

        text = re.sub(r"https?://\S+", " посилання ", text)

        # маркери списків і заголовків, але слова лишаємо

        text = re.sub(r"^\s*[•\-*+]\s+", "", text, flags=re.M)

        text = re.sub(r"^\s*\d+[.)]\s+", "", text, flags=re.M)

        text = re.sub(r"[*_#>\[\]()`]", "", text)

        text = re.sub(r"[ \t]{2,}", " ", text)

        return text.strip()



    def on_agent_cancelled(self, waiting_index=None):

        """Запит скасовано Stop — прибираємо стан «думає»."""

        self._set_generating(False)

        if waiting_index is None:

            waiting_index = getattr(self, "_waiting_msg_index", None)

        self._replace_waiting("🛑 Генерацію зупинено.", waiting_index)



    def on_ollama_error(self, error, waiting_index=None):

        """Обробка помилки від Ollama"""

        self._set_generating(False)

        if waiting_index is None:

            waiting_index = getattr(self, "_waiting_msg_index", None)

        if waiting_index is not None and waiting_index < len(self.conversation_history):

            self.conversation_history[waiting_index] = ("Алекс", f"Помилка: {error}")

        else:

            self.conversation_history.append(("Алекс", f"Помилка: {error}"))

        self.refresh_chat_display()





class ReminderWorker(QThread):

    """Просить ШІ визначити: КОЛИ нагадувати і ЩО сказати.



    Очікує відповідь у форматі JSON:

        {"is_reminder": true, "seconds": 600, "message": "випити води"}

    """

    parsed = pyqtSignal(dict)

    failed = pyqtSignal(str)



    SYSTEM_PROMPT = (

        "You are a reminder parser. Convert the user's request to JSON only.\n"

        "Output raw JSON, no markdown, no explanation. Keys stay English.\n\n"

        'Format: {"is_reminder": true, "seconds": <int>, "message": "<short text>"}\n\n'

        "- seconds: seconds from now until the reminder.\n"

        "- message: what to remind, without time references; write it in Ukrainian.\n"

        '  Example: "нагадай завтра вранці вийти на пробіжку" -> '

        'message = "вийти на пробіжку"\n\n'

        "Rules: 'сьогодні' = today; 'завтра' = +1 day; 'через N днів' = +N days; "

        "'вранці' = 09:00, 'вдень' = 13:00, 'ввечері' = 19:00, 'вночі' = 23:00; "

        "'о HH:MM' = today, or tomorrow if already past.\n\n"

        'If it is not a reminder request -> {"is_reminder": false}\n\n'

        "Current time: {now}"

    )



    def __init__(self, model, text):

        super().__init__()

        self.model = model

        self.text = text



    def run(self):

        try:

            now = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

            # .replace(), а не .format() — у промпті є фігурні дужки

            system = self.SYSTEM_PROMPT.replace("{now}", now)

            payload = json.dumps({

                "model": self.model,

                # вимикаємо "думання" — відповідь у 10-12 разів швидша

                "think": False,

                "messages": [

                    {"role": "system", "content": system},

                    {"role": "user", "content": self.text},

                ],

                "stream": False,

                "options": {"temperature": 0.1},

            }).encode()



            req = urllib.request.Request(

                "http://localhost:11434/api/chat",

                data=payload,

                headers={"Content-Type": "application/json"},

            )

            try:

                resp = urllib.request.urlopen(req, timeout=300)

            except Exception as exc:

                log.error("Ollama запит не вдався: %s", exc)

                raise

            result = json.loads(resp.read().decode())

            content = result.get("message", {}).get("content", "")

            match = re.search(r"\{.*\}", content, re.S)

            if not match:

                raise ValueError("ШІ не повернуло JSON")

            self.parsed.emit(json.loads(match.group(0)))

        except Exception as e:

            self.failed.emit(str(e))





class ListCommandWorker(QThread):

    """Просить ШІ розібрати запит про списки у структуровані операції.



    Очікує JSON:

        {"lists": [{"name": "...", "tasks": ["...", "..."]}],

         "open": "<назва для відкриття або порожньо>",

         "pin": true|false}

    """

    parsed = pyqtSignal(dict)

    failed = pyqtSignal(str)



    SYSTEM_PROMPT = (

        "You parse task-list requests. Output raw JSON only, no markdown or explanation.\n"

        "Keys stay English; all user-facing names and tasks must be in Ukrainian.\n\n"

        'Format: {"lists": [{"name": "<name>", "tasks": ["<task>"]}], '

        '"open": "<name>", "pin": true}\n\n'

        "- name: short list name without the word 'list'.\n"

        '  Example: "додай список крафти" -> name = "крафти"\n'

        "- tasks: individual items, one array element each.\n"

        '  Example: "додай меч, кірка, верстак" -> '

        'tasks = ["меч", "кірка", "верстак"]\n'

        "- open: list to open, or empty string if not asked.\n"

        "- pin: true if asked to keep the window on top.\n\n"

        'If no lists/tasks -> {"lists": [], "open": "", "pin": false}\n\n'

        "Current time: {now}"

    )



    def __init__(self, model, text):

        super().__init__()

        self.model = model

        self.text = text



    def run(self):

        try:

            now = datetime.now().strftime("%d.%m.%Y %H:%M")

            system = self.SYSTEM_PROMPT.replace("{now}", now)

            payload = json.dumps({

                "model": self.model,

                "think": False,

                "messages": [

                    {"role": "system", "content": system},

                    {"role": "user", "content": self.text},

                ],

                "stream": False,

                "options": {"temperature": 0.1},

            }).encode()



            req = urllib.request.Request(

                "http://localhost:11434/api/chat",

                data=payload,

                headers={"Content-Type": "application/json"},

            )

            try:

                resp = urllib.request.urlopen(req, timeout=300)

            except Exception as exc:

                log.error("Ollama запит не вдався: %s", exc)

                raise

            result = json.loads(resp.read().decode())

            content = result.get("message", {}).get("content", "")

            match = re.search(r"\{.*\}", content, re.S)

            if not match:

                raise ValueError("ШІ не повернуло JSON")

            self.parsed.emit(json.loads(match.group(0)))

        except Exception as e:

            self.failed.emit(str(e))





# ============================================================

#  ОДИН ЕКЗЕМПЛЯР — щоб програма не відкривалась вдвічі

# ============================================================



_WINDOW_TITLE = "⚠ ШІТ ЧАТ v1.0 ⚠"



# Для зв'язку між запусками використовуємо локальний сокет Qt.

# Другий процес надсилає команду SHOW, а перший викликає restore_from_tray().

_SINGLE_SERVER_NAME = "shit-chat-gui-alex"

_single_server = None        # тримаємо сервер, інакше його збере GC

_main_window = None          # головне вікно з'являється трохи пізніше сервера

_pending_show = False        # SHOW прийшов, поки вікно ще створювалося










def _notify_running_instance():

    """True — вже запущений екземпляр отримав команду SHOW."""

    sock = QLocalSocket()

    sock.connectToServer(_SINGLE_SERVER_NAME)

    if not sock.waitForConnected(1000):

        return False

    sock.write(b"SHOW\n")

    sock.waitForBytesWritten(1000)

    sock.disconnectFromServer()

    return True






def _start_single_instance_server():

    """Створити сервер єдиного екземпляра. False — сервер уже є (гонка запусків)."""

    global _single_server

    server = QLocalServer()

    if not server.listen(_SINGLE_SERVER_NAME):

        # сокет міг лишитися після аварійного завершення попереднього процесу

        QLocalServer.removeServer(_SINGLE_SERVER_NAME)

        if not server.listen(_SINGLE_SERVER_NAME):

            return False

    _single_server = server



    def on_new_connection():

        conn = server.nextPendingConnection()

        if conn is None:

            return



        def on_ready_read():

            global _pending_show

            data = bytes(conn.readAll()).decode("utf-8", "replace")

            if any(line.strip() == "SHOW" for line in data.splitlines()):

                if _main_window is not None:

                    _main_window.restore_from_tray()

                else:

                    _pending_show = True

            conn.disconnectFromServer()



        conn.readyRead.connect(on_ready_read)



    server.newConnection.connect(on_new_connection)

    return True










if __name__ == "__main__":

    setup_logging()
    startup_log("process_start", "ШІТ ЧАТ запущено")

    # Нативні файлові діалоги не піддаються QSS, тому використовуємо
    # Qt-діалог, який фарбується в біло-чорну тему, як і інші попапи.
    QApplication.setAttribute(Qt.AA_DontUseNativeDialogs, True)

    app = QApplication(sys.argv)
    startup_log("QApplication_created")

    # Чорно-червона тема для всіх вікон і спливаючих повідомлень;

    # головне вікно лишається чорно-червоним завдяки власним стилям.

    app.setStyleSheet(POPUP_APP_STYLE)

    popup_theme = _PopupThemeFilter()

    app.installEventFilter(popup_theme)

    # іконка програми всюди: панель задач, Alt+Tab, вікно, трей
    app.setWindowIcon(QIcon(os.path.join(_APP_DIR, "shit-chat-icon.png")))

    # Повторний запуск: просимо вже відкритий екземпляр показати вікно
    # з трею й одразу завершуємо цей процес, не створюючи нове вікно.
    if _notify_running_instance():

        sys.exit(0)

    if not _start_single_instance_server():

        # інший процес щойно став сервером — попросимо його показати вікно
        _notify_running_instance()

        sys.exit(0)

    window = ShitChatApp()
    startup_log("window_created")

    _main_window = window

    # якщо SHOW надійшов, поки вікно ще створювалося
    if _pending_show:

        _pending_show = False

        window.restore_from_tray()

    # є трей -> закриття вікна ховає в трей, а не вбиває програму

    if getattr(window, "tray", None) is not None:

        app.setQuitOnLastWindowClosed(False)

    window.show()

    result = app.exec_()

    # Дати фоновим запитам шанс коректно завершитися перед виходом

    for th in list(_LIVE_THREADS):

        if th.isRunning():

            th.wait(1500)

    sys.exit(result)