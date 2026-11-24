# -*- coding: utf-8 -*-
"""
Централізоване логування для ШІТ ЧАТу.

Одна точка входу для логів усього застосунку (app.py, agent.py, voice/).
Пише у stderr і у файл ~/.config/ShitChat/shit-chat.log, щоб помилки не
зникали, коли програмку запускають без консолі.

Виклик у кожному модулі:

    from chat_log import get_logger
    log = get_logger(__name__)
    ...
    log.info("рушій готовий")
    log.exception("не вдалося відкрити мікрофон")

Рівень логування керується змінною середовища SHITCHAT_LOG (DEBUG/INFO/
WARNING/ERROR), за замовчуванням INFO.
"""

import logging
import os
import sys

LOG_DIR = os.path.expanduser("~/.config/ShitChat")
LOG_FILE = os.path.join(LOG_DIR, "shit-chat.log")

_FORMAT = "%(asctime)s %(process)d %(name)s %(levelname)s: %(message)s"
_DATEFMT = "%H:%M:%S"

_configured = False


def setup_logging(name="shitchat", level=None, log_file=LOG_FILE,
                  console=True):
    """Одна точка налаштування логування для усього застосунку.

    Допустима повторна назва — друге викликання є нетівим ( Rückkehr),
    тому безпечно викликати з будь-якого модуля.
    """
    global _configured
    logger = logging.getLogger(name)
    if _configured:
        return logger
    _configured = True

    if level is None:
        level = os.environ.get("SHITCHAT_LOG", "INFO").upper()
    level = getattr(logging, level, logging.INFO)

    logger.setLevel(level)
    logger.propagate = False

    fmt = logging.Formatter(_FORMAT, datefmt=_DATEFMT)

    if console:
        sh = logging.StreamHandler(sys.stderr)
        sh.setFormatter(fmt)
        logger.addHandler(sh)

    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError as exc:
        # немає права писати у файл — залишаємо лише stderr
        sys.stderr.write("[chat_log] не вдалося відкрити лог-файл %s: %s\n"
                         % (log_file, exc))

    # приглушуємо шумні бібліотеки, якщо користувач не просив DEBUG
    if level > logging.DEBUG:
        for noisy in ("urllib3", "faster_whisper", "torch", "numba",
                      "sounddevice", "PIL", "matplotlib"):
            logging.getLogger(noisy).setLevel(logging.WARNING)

    return logger


def get_logger(name="shitchat"):
    """Повернути логер модуля (створить, якщо ще не існує)."""
    return logging.getLogger(name)
