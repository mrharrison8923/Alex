#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Агентний цикл Алекс: ШІ не просто відповідає, а сам добирає дані.

Класичний чат працює так: запит -> відповідь. Все. Якщо модель не знає
стан вашого комп'ютера, вона або вигадує, або знітиться.

Тут інакше:

    запит -> [крок 1: disk_usage -> "84 Гб вільно"]
          -> [крок 2: list_processes -> "steam з'їдає 4 ГБ"]
          -> фінальна відповідь з реальними цифрами

Модель отримує інструменти, просить те, що їй потрібно, отримує справжній
вивід системи й лише тоді формулює відповідь. Максимум — MAX_STEPS кроків,
щоб не зациклитися.

Два механізми виклику працюють одночасно:
  * нативний tools API Ollama — основний;
  * текстовий блок ```tool {...}``` — запасний, для малих моделей, які
    нативні виклики не вміють.

Що вгадується, того не робимо: якщо потрібні дані — інструмент викликається.
"""

import json
import os
import re
import threading
import urllib.request

from PyQt5.QtCore import QThread, pyqtSignal

from chat_log import get_logger

import agent_tools as at

log = get_logger(__name__)

DEBUG_LOG = "/home/mrharrison/shit-chat-gui/agent_debug.log"


def _reset_debug_log():
    """На старті програми видалити старий лог і створити новий, порожній."""
    try:
        if os.path.exists(DEBUG_LOG):
            os.remove(DEBUG_LOG)
        with open(DEBUG_LOG, "a"):
            pass
    except OSError:
        pass


_reset_debug_log()

# Більше шести кроків — модель зациклилася; краще відповісти, ніж крутитися
MAX_STEPS = 6
# Одним шматком результату більше ніж стільки в контекст не варто
MAX_RESULT = 2500
# Скільки разів можна повторити той самий виклик, перш ніж обривати
MAX_REPEAT = 2

# Модель іноді пише «нотатку збережено», «відкрив програму» — навіть не
# викликавши жодного інструмента. Для користувача це найгірше з можливого:
# він вірить, що ділось, і не повторить запит.
#
# Але рухати цю перевірку на будь-яку відповідь не можна: на питання
# «що не так з цим кодом» інструменти не потрібні взагалі, і модель має
# право відповісти без них. Тому перевірка дивиться ще й на те, чи просили
# користувач щось СДЕЛАТИ.
_ACTION_CLAIM_RE = re.compile(
    r"(збережен(о|а|и|і)\w*|зберегл\w*|записан(о|а|и|і)\w*|"
    r"дода(в|л|н|и|а|й|е)|додано|"
    r"створен(о|а|і|ий)\w*|створив|створила|запущен(о|ий)\w*|"
    r"запусти(в|ла|ли)|закри(в|ла|ли|то)|відкри(в|ла|ли|то)\w*|"
    r"видален(о|а|і)\w*|видал(в|и|а)\w*|позначен(о|а|ий)\w*|"
    r"викона(в|ла|но|ли)\w*|встанови(в|ла|ли)|нагада(в|ла|но)\w*|"
    r"постави(в|ла|ли)|підтверджено)",
    re.I)

# Слова, за якими видно, що користувач просить ДІЮ, а не думку.
# «(?!лен|ен|ений)» — щоб «які програми встановлені?» (питання про факт)
# не вважалося проханням щось встановити.
_ACTION_REQUEST_RE = re.compile(
    r"(збережи|збережити|збережіть|запиши|занотуй|додай|додати|додайно|"
    r"створи|створити|создай|зроби|зробити|напиши|відкрий|відкрити|"
    r"запусти|запустити|включи|увімкни|видали|видалити|видай|прибери|"
    r"прибрати|знеси|нагадай|нагадати|нагадуй|закрий|закрити|"
    r"перезапусти|перезапустити|постав(?!лен)|встанов(и|ити|іть|лю)|онови|"
    r"копіюй|перенеси|познач(?!ен)|відміть|позначи)",
    re.I)

OLLAMA_URL = "http://localhost:11434/api/chat"


class _Gate:
    """Запрос результату з головного потоку.

    Потік агента не має доступу до віджеків, тому інструменти, які
    торкаються стану застосунку, виконуються в головному потоці: агент
    просить — головний потік робить і віддає відповідь через цей ворота.
    """

    def __init__(self):
        self._event = threading.Event()
        self._value = None

    def set(self, value):
        self._value = value
        self._event.set()

    def wait(self, timeout):
        if not self._event.wait(timeout):
            raise TimeoutError("застосунок не відповів")
        return self._value


class AgentWorker(QThread):
    """Один запит до ШІ — з можливістю кількох кроків інструментів."""

    progress = pyqtSignal(str)        # «🔧 шукаю дані: disk_usage»
    tool_request = pyqtSignal(str, dict, object)   # ім'я, аргументи, ворота
    confirm_request = pyqtSignal(str, object)      # питання, ворота
    finished = pyqtSignal(str)        # фінальна відповідь
    error = pyqtSignal(str)

    def __init__(self, model, messages, temperature=0.7, level=None,
                 use_tools=True, max_steps=MAX_STEPS, user_text="",
                 parent=None, clean_system_prompt=None):
        super().__init__(parent)
        self.model = model
        self.messages = messages
        self.temperature = temperature
        self.clean_system_prompt = clean_system_prompt
        self.level = at.LEVEL_AUTO if level is None else int(level)
        self.use_tools = use_tools
        self.max_steps = max_steps
        self.user_text = user_text or ""
        self.calls_made = []           # що вже викликали — показувати в чаті
        # Чи просили користувач щось зробити. «Що не так з кодом?» — ні,
        # і тоді відповідь без інструментів — правильна, а не вигадка.
        self.action_expected = bool(_ACTION_REQUEST_RE.search(self.user_text))

    # ---------------------------------------------------------------
    def _dbg(self, msg):
        """Безпечний запис у лог: помилка не повинна ламати агента."""
        try:
            import time
            with open(DEBUG_LOG, "a") as f:
                f.write("%s %s\n" % (time.ctime(), msg))
        except Exception:
            pass

    # ---------------------------------------------------------------
    def run(self):
        try:
            answer = self._loop()
            self.finished.emit(answer)
        except Exception as exc:
            self.error.emit(str(exc))

    # ---------------------------------------------------------------
    def _loop(self):
        """Крок за кроком: запит -> інструменти -> запит -> відповідь."""
        self._dbg("_loop start: model=%s use_tools=%s action_expected=%s"
                  % (self.model, self.use_tools, self.action_expected))
        messages = list(self.messages)
        if self.clean_system_prompt:
            if not messages or messages[0].get("role") != "system":
                messages.insert(0, {"role": "system", "content": self.clean_system_prompt})
        # Правило вимкнення інструментів головніше за зовнішні налаштування
        # і за use_tools, яке app.py передав у __init__: інструменти лишаються
        # вимкненими, поки користувач їх явно не попросив.
        self.use_tools = bool(self._wants_tools())
        self.action_expected = bool(self.use_tools and _ACTION_REQUEST_RE.search(self.user_text))
        self._dbg("_loop state after check: use_tools=%s action_expected=%s"
                  % (self.use_tools, self.action_expected))
        repeats = {}
        empties = 0
        nudges = 0

        for step in range(self.max_steps):
            message = self._ask(messages)
            content = message.get("content") or ""

            native = at.parse_native_calls(message)
            text_calls, clean = at.parse_text_calls(content)
            # нативні виклики мають пріоритет: якщо модель скористалася
            # tools API, текстові залишки — це її пояснення, а не виклик
            calls = native or text_calls

            if not calls:
                text = (clean or content).strip()
                if text and self._needs_action_check(text):
                    nudges += 1
                    if nudges > 2:
                        messages.append({"role": "assistant", "content": text})
                        messages.append({
                            "role": "user",
                            "content": (
                                "No tool was called, so the action was NOT performed. "
                                "State honestly in Ukrainian (male gender) that the "
                                "action could not be executed because no tool call "
                                "occurred. Do not claim any file or command was "
                                "created, saved, opened, or run."),
                        })
                        fallback_msg = self._post({
                            "model": self.model,
                            "messages": messages,
                            "stream": False,
                            "think": False,
                            "keep_alive": "1m",
                            "options": {
                                "temperature": min(self.temperature, 0.3),
                                "num_ctx": 12288,
                                "repeat_penalty": 1.15,
                                "top_p": 0.9,
                            },
                        })
                        _, fb_clean = at.parse_text_calls(
                            fallback_msg.get("content") or "")
                        return self._finalize(
                            fb_clean or fallback_msg.get("content") or "", step)
                    messages.append({"role": "assistant", "content": text})
                    messages.append({
                        "role": "user",
                        "content": (
                            "You claimed an action was completed without calling any tool. "
                            "Call the required tool now, wait for its output, and then "
                            "reply in Ukrainian (male gender). Do not mention tools."),
                    })
                    continue
                if text:
                    return self._finalize(text, step)
                # Модель не сказала нічого й нічого не викликала. Найчастіше
                # це кривий блок виклику, який розібрати не вдалося. Не
                # здаємося одразу — підкажемо формат і попросимо ще раз.
                empties += 1
                if empties > 2:
                    return self._finalize("", step)
                messages.append({"role": "assistant", "content": clean or ""})
                messages.append({
                    "role": "user",
                    "content": ("Твоя попередня відповідь була порожньою. "
                                "Або виклич інструмент (блок ```tool з "
                                "JSON), або дай готову відповідь користувачу "
                                "текстом."),
                })
                continue

            reply = {"role": "assistant", "content": clean}
            if native:
                reply["tool_calls"] = message.get("tool_calls")
            messages.append(reply)

            for spec, args in calls:
                tool_name = spec.name if spec else "unknown"
                key = (spec.name if spec else "?",
                       json.dumps(args, sort_keys=True, ensure_ascii=False))
                repeats[key] = repeats.get(key, 0) + 1
                if repeats[key] > MAX_REPEAT:
                    result = ("Ти вже викликала цей інструмент із такими самими "
                              "аргументами — результат той самий. Використай "
                              "те, що вже знаєш, або зміни запит.")
                    messages.append({
                        "role": "tool",
                        "name": tool_name,
                        "content": result,
                    })
                    continue

                result = self._invoke(spec, args)
                messages.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": result,
                })

        # кроки вичерпались — нехай модель зробить висновок із наявного
        self._dbg("_loop end: final_step=%s" % step)
        messages.append({
            "role": "user",
            "content": ("Більше не можеш викликати інструменти. Дай фінальну "
                        "відповідь користувачу тим, що вже знаєш."),
        })
        message = self._ask(messages)
        _, clean = at.parse_text_calls(message.get("content") or "")
        return self._finalize(clean or message.get("content") or "", self.max_steps)

    # ---------------------------------------------------------------
    def _needs_action_check(self, text):
        """Відповідь обіцяє дію, якої ніхто не виконав.

        Перевірка має дві умови, інакше вона сама шкодить:

        * користувач справді просив щось ЗРОБИТИ — на питання «що не так
          з цим кодом» жоден інструмент не потрібний, і вимагати його
          буде плутаниною, а не безпеку;
        * жодного інструменту не викликано.

        Тригером є або обіцянка дії («збережено», «відкрито»), або розмова
        про механіку («інструменти ще не викликав»). Обидва знічують
        результат: перше — брехня, друге відводить розмову на крок назад
        замість виконаного прохання.
        """
        if not self.action_expected or self.calls_made or not self.use_tools:
            return False
        return bool(_ACTION_CLAIM_RE.search(text)) or at.is_meta_talk(text)

    def _finalize(self, text, steps):
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
        if not text:
            return ("Не змогла сформувати відповідь. Спробуй переформулювати "
                    "запит.")
        return text

    # Явні ознаки того, що користувач просить інструмент або системну дію.
    # Без них агент відповідає текстом і не викликає жодного інструмента.
    _TOOL_HINT_RE = re.compile(
        r"(інструмент\w*|тул\w*|tools?\b|"
        r"створи\s+(папку|файл)|запиши\s+у\s+файл|"
        r"запусти\w*|відкрий\w*|закрий\w*|перезапусти\w*|"
        r"перевір\w*\s+диск|процеси|мереж\w*|пам'?ят\w*|"
        r"команду|shell)",
        re.I)

    def _wants_tools(self) -> bool:
        """Інструменти увімкнені, лише якщо користувач їх явно попросив."""
        return bool(self._TOOL_HINT_RE.search(self.user_text or ""))

    def _invoke(self, spec, args):
        """Виконати один виклик і повернути його результат текстом."""
        if spec is None:
            wanted = (args or {}).get("__unknown__", "?")
            known = ", ".join(at.REGISTRY.names()[:8])
            return ("Немає інструмента «%s». Доступні, серед інших: %s…"
                    % (wanted, known))

        args = dict(args or {})
        need, question = spec.need_confirm(args, self.level)
        if need:
            if not self._ask_user(question or spec.title):
                return ("Користувач НЕ підтвердив цю дію. Не виконуй її — "
                        "скажи про це прямо у відповіді.")

        self.progress.emit("🔧 %s" % spec.title)
        # Записуємо спробу ДО виконання: якщо інструмент впаде, модель
        # все одно викликала його, і перевірка «нічого не зроблено» не
        # мусить її лаяти без підстав.
        self.calls_made.append(spec.name)
        try:
            if spec.thread == "gui":
                gate = _Gate()
                self.tool_request.emit(spec.name, args, gate)
                result = gate.wait(180)
            else:
                result = spec.run(None, args)
        except TimeoutError:
            return "Інструмент «%s» не відповів у часі." % spec.title
        except Exception as exc:
            return "Помилка інструмента «%s»: %s" % (spec.title, exc)

        result = str(result if result is not None else "").strip()
        if not result:
            result = "(інструмент нічого не повернув)"
        if len(result) > MAX_RESULT:
            result = result[:MAX_RESULT] + "\n…(обрізано)"
        return result

    def _ask_user(self, question):
        gate = _Gate()
        self.confirm_request.emit(question, gate)
        try:
            return bool(gate.wait(300))
        except TimeoutError:
            return False

    # ---------------------------------------------------------------
    def _ask(self, messages):
        """Один запит до Ollama. Повертає message як dict."""
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": "1m",
            "options": {
                "temperature": min(self.temperature, 0.45),
                "num_ctx": 12288,
                "repeat_penalty": 1.12,
                "top_p": 0.9,
            },
        }
        if self.use_tools:
            payload["tools"] = at.REGISTRY.native_schema()
        self._dbg("_ask: tools=%s msg_count=%d"
                  % ("tools" in payload, len(messages)))

        try:
            return self._post(payload)
        except Exception as exc:
            # Деякі моделі не вміють нативні виклики й віддають помилку.
            # Тоді йдемо текстовим протоколом — він уже описаний у промпті.
            log.debug("Ollama нативний виклик не вдався (%s), пробую текстом",
                      exc)
            if self.use_tools:
                self.use_tools = False
                payload.pop("tools", None)
                try:
                    return self._post(payload)
                except Exception:
                    pass
            raise exc

    @staticmethod
    def _post(payload):
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            OLLAMA_URL, data=data,
            headers={"Content-Type": "application/json"})
        # timeout=None означає «чекати назавжди» — якщо Ollama зависне,
        # агент зависне навмисно. Великі моделі (qwen3.5:9b і вище) можуть
        # довго завантажуватися у пам'ять при першому запиті, тому даємо
        # на відповідь 5 хвилин.
        try:
            resp = urllib.request.urlopen(req, timeout=300)
        except Exception as exc:
            log.error("Ollama запит не вдався: %s", exc)
            raise
        return json.loads(resp.read().decode()).get("message") or {}
