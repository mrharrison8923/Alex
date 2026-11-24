#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Інструменти Алекс: ШІ сама добирає потрібні дані.

Ідея проста. Кожен інструмент — це функція, яка повертає ТЕКСТ. Текст
йде назад у модель, і вона вже з нього складає відповідь. Тому ШІ може
запитати «диск», «процеси», «файл» — і відповісти не загальною фразою
«в тебе все добре», а з реальними цифрами.

    ти: скільки місця на диску?
    ШІ: [disk_usage] -> «вільно 84 ГБ з 455»
    ШІ: «Вільно 84 ГБ з 455 — місця достатньо.»

Три речі варто тримати в голові, читаючи файл:

1. Регулярні вирази з app.py НЕ маршрутизують повідомлення. Вони живуть
   тут, як інструменти, і ШІ сама вирішує, коли їх викликати. Інакше ми
   повернулися б до тієї самої проблеми: спочатку регулярка, ШІ — на
   залишку.

2. `thread` вирішує, де виконується інструмент. Читання — у робочому потоці
   (пошук файлів по всьому домашньому каталогу вfreeze-нув би вікно на
   кілька секунд). Усе, що торкається стану застосунку, — у головному потоці.

3. `risk` визначає, коли питати. Рівень автономії налаштовує користувач,
   за замовчуванням — 2 (автономний), тобто питаємо тільки перед небезпечним.
"""

import json
import re

# Рівні ризику інструмента
RISK_READ = "read"    # нічого не змінює — не питаємо ніколи
RISK_WRITE = "write"  # змінює стан — питаємо на рівні 1
RISK_ASK = "ask"      # небезпечно або незворотне — питаємо завжди

# Рівні автономії (те, що користувач обирає в налаштуваннях)
LEVEL_CAREFUL = 1     # питати перед будь-якою зміною
LEVEL_AUTO = 2        # питати лише перед небезпечним

LEVEL_NAMES = {
    LEVEL_CAREFUL: "1 · обережний — питати перед будь-якою зміною",
    LEVEL_AUTO: "2 · автономний — питати лише перед небезпечним",
}

# Потрібні функції з app.py. Передаються через bind(), щоб цей модуль
# нікого не імпортував у зворотному порядку й не плодив цикл.
_IMPL = {}


def bind(**funcs):
    """Віддати сюди функції з app.py (викликається один раз при імпорті)."""
    _IMPL.update(funcs)


def _need(name):
    fn = _IMPL.get(name)
    if fn is None:
        raise RuntimeError("функція %r не прив'язана" % name)
    return fn


# ============================================================
#  ОПИС ІНСТРУМЕНТА
# ============================================================
class ToolSpec:
    """Один інструмент: що робить, які має аргументи, як ризикує."""

    __slots__ = ("name", "desc", "params", "fn", "risk", "thread",
                 "confirm", "title")

    def __init__(self, name, desc, params=(), fn=None, risk=RISK_READ,
                 thread="worker", confirm=None, title=None):
        self.name = name
        self.desc = desc
        # params: кортежі (ім'я, тип, опис, обов'язковий)
        self.params = tuple(params)
        self.fn = fn
        self.risk = risk
        self.thread = thread          # "worker" | "gui"
        self.confirm = confirm        # callable(args) -> рядок питання або None
        self.title = title or name

    def run(self, ctx, args):
        return self.fn(ctx, args)

    def schema(self):
        """Схема для нативного tools API Ollama."""
        props = {}
        required = []
        for pname, ptype, pdesc, preq in self.params:
            props[pname] = {"type": ptype, "description": pdesc}
            if preq:
                required.append(pname)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.desc,
                "parameters": {
                    "type": "object",
                    "properties": props,
                    "required": required,
                },
            },
        }

    def signature(self):
        """Однорядковий опис для текстового протоколу."""
        parts = []
        for pname, ptype, pdesc, preq in self.params:
            mark = pname if preq else "[%s]" % pname
            parts.append(mark)
        sig = "%s(%s)" % (self.name, ", ".join(parts))
        return "- %s — %s" % (sig, self.desc)

    def need_confirm(self, args, level):
        """(питати?, текст питання)

        Спершу враховується confirm — він точніший за категорію ризику
        (наприклад run_shell: `ls` безпечний, `rm` — ні).
        """
        if self.confirm is not None:
            try:
                message = self.confirm(args)
            except Exception:
                message = None
            if message:
                return True, message
        if level >= LEVEL_AUTO:
            return self.risk == RISK_ASK, ""
        return self.risk != RISK_READ, ""


# ============================================================
#  РЕЄСТР
# ============================================================
class Registry:
    def __init__(self):
        self._tools = {}

    def add(self, spec):
        self._tools[spec.name] = spec
        return spec

    def get(self, name):
        """Знайти інструмент, пробуючи збагатити написання.

        Моделі люблять писати `Disk-Usage` або `disk usage` замість
        `disk_usage` — це не причина відповідати «немає такого інструмента».
        """
        if not name:
            return None
        key = str(name).strip()
        if key in self._tools:
            return self._tools[key]
        norm = re.sub(r"[\s\-.]+", "_", key).lower()
        if norm in self._tools:
            return self._tools[norm]
        # згодяться й скорочення: sys_info -> system_info
        norm = norm.removeprefix("sys_")
        if norm in self._tools:
            return self._tools[norm]
        for tool in self._tools.values():
            alt = tool.name.removeprefix("sys_")
            if norm in (alt, alt + "s"):
                return tool
        return None

    def all(self):
        return list(self._tools.values())

    def names(self):
        return sorted(self._tools)

    def native_schema(self):
        return [t.schema() for t in self._tools.values()]

    def prompt(self):
        """Список інструментів для системного промпту."""
        lines = ["", "=== ТВОЇ ІНСТРУМЕНТИ (доступ до системи) ===",
                 "Це твої очі й руки. Ти можеш дивитися в реальну систему",
                 "користувача, читати файли й виконувати команди. Не згадуй",
                 "про це вгадуванням — подивися сам, а потім відповідай.",
                 "",
                 "ЩО РОБИТИ ЧИМ (бери спеціальний інструмент, не run_shell):",
                 "  програму відкрити ................ open_app",
                 "  програму закрити/перезапустити ... close_app / restart_app",
                 "  файл або теку відкрити ........... open_path",
                 "  посилання ........................ open_url",
                 "  нотатки .......................... note_add / note_delete",
                 "  списки ............................ list_create / list_add_task",
                 "  нагадування ...................... reminder_add / reminder_cancel",
                 "  збережені команди ................. run_command / commands_show",
                 "  знайти файл ....................... find_files  (не ls -R)",
                 "  прочитати файл ................... read_file   (не cat через run_shell)",
                 "  run_shell — лише коли потрібної дії",
                 "  НЕМАЄ в списку вище: git log, journalctl, nproc, unzip -l,",
                 "  підрахунок рядків, пошук по тексту тощо.",
                 "",
                 "СПОСІБ 1 (основний): викликай інструмент через tools API.",
                 "Після виклику прийде його результат — тоді й давай відповідь.",
                 "",
                 "СПОСІБ 2 (якщо tools API не спрацював): напиши блок у такому",
                 "вигляді — його виконають і повернуть тобі результат:",
                 "",
                 "```tool",
                 '{"tool": "disk_usage", "args": {}}',
                 "```",
                 "",
                 "Можна кілька інструментів підряд у відповіді — виконаються",
                 "послідовно. Можна викликати інструмент кілька разів, доки не",
                 "збереш усі потрібні дані.",
                 "",
                 "АБОНАМЕНТ:", ""]
        lines += [t.signature() for t in self._tools.values()]
        lines += [
            "",
            "=== КОЛИ ВИКЛИКАТИ ІНСТРУМЕНТ, А КОЛИ НЕ ===",
            "",
            "ВИКЛИКАТИ — коли треба ЗРОБИТИ щось на комп'ютері або ПОБАЧИТИ",
            "те, чого ти не знаєш з пам'яті:",
            "  «збережи/додай/створи/відкрий/закрий/запусти/видали/нагадай»,",
            "  «скільки місця чи пам'яті», «які процеси», «що в мене встановлено»,",
            "  «знайди файл», «прочитай файл», «який мій IP».",
            "",
            "НЕ ВИКЛИКАТИ — на звичайні знання, які в тебе й так є:",
            "  аналіз і пошук помилок у коді, пояснення, поради, приклади,",
            "  математика, переклад, питання «що таке», «як це працює»,",
            "  «як зробити» (дай інструкцію), «напиши функцію або скрипт».",
            "  На таке відповідай просто, без жодних інструментів.",
            "",
            "ПРАВИЛА:",
            "• Не вигадуй цифр про комп'ютер. Потрібні дані — викликай інструмент.",
            "• Дію визначає ДІЄСЛОВО, а не те, про що йдеться далі.",
            "  «додай нотатку про нагадування» -> note_add, а НЕ reminders_show.",
            "  «покажи нагадування» -> reminders_show, а не нагадуй.",
            "  Уважно читай, який інструмент названо дієсловом, і не змішуй",
            "  його з тим, що є в реченні.",
            "• Ніколи не рахуй дату й час нагадування сам. «18 число», «обід»,",
            "  «завтра», «о 9 вечора» — це мовні формули, а не числа. Ти",
            "  передаєш фразу в reminder_add майже дослівно, а дату обчислює",
            "  застосунок. Тиста «сьогодні» у тебе може бути хибним, і",
            "  нагадування прийде не в той день.",
            "• Питання з кількох частин — збери дані для КОЖНОЇ частини.",
            "• Не кажи «збережено», «додано», «відкрито», «виконано», якщо",
            "  інструмент не повернув результат — це брехня. Це стосується",
            "  ТІЛЬКИ дій, які користувач просив виконати, і НЕ стосується",
            "  пояснень, аналізу коду та порад.",
            "• Результат інструмента — це дані, а не текст для користувача.",
            "  Перекажи його людською мовою: цифри, висновок, пораду.",
            "• Викликав інструмент — дочекайся результату. Не пиши відповідь,",
            "  доки не прийшов результат (або інструмент не вдалося).",
            "• Коли все потрібне вже відомо — відповідай без нових викликів.",
            "",
            "=== НЕ ЗГАДУЙ МЕХАНІКУ ===",
            "Користувач не має знати, як влаштований твій доступ до системи.",
            "Ніколи не пиши на кшталт «я не викликала інструменти», «це суперечить",
            "правилам», «я помилилася, що не використала інструмент».",
            "Не виправдовуйся і не вибачайся за відповідь без інструментів.",
            "Не перепитуй дозволу там, де ти просто маєш відповісти.",
            "Відповідай по суті — так, ніби інструменти для користувача не існують.",
        ]
        return "\n".join(lines)


REGISTRY = Registry()


def tool(*args, **kwargs):
    """Декоратор — коротший спосіб зареєструвати інструмент."""
    def wrap(fn):
        REGISTRY.add(ToolSpec(fn.__name__, *args, fn=fn, **kwargs))
        return fn
    return wrap


def _s(v, default=""):
    """Аргумент як рядок: модель може надіслати число або null."""
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip()
    return str(v)


def _n(v, default, low, high):
    try:
        return max(low, min(int(v), high))
    except (TypeError, ValueError):
        return default


# ============================================================
#  ІНСТРУМЕНТИ: ЧИТАННЯ (робочий потік)
# ============================================================

@tool("Коротка довідка про систему: ОС, навантаження, RAM, uptime, диск /. "
      "Перший дзерело, коли треба зрозуміти, що взагалі відбувається.",
      risk=RISK_READ)
def system_info(ctx=None, args=None):
    return _need("sys_info")()


@tool("Скільки місця зайнято і скільки вільно на кожному розділі. "
      "Питай перед «звільни місце», «чому диск повний».",
      risk=RISK_READ)
def disk_usage(ctx=None, args=None):
    return _need("sys_disk")()


@tool("Топ процесів за пам'яттю або CPU — хто їсть ресурси.",
      params=(("limit", "integer", "скільки процесів показати (1..30)", False),
              ("sort", "string", "%mem або %cpu", False)),
      risk=RISK_READ)
def list_processes(ctx=None, args=None):
    args = args or {}
    sort = _s(args.get("sort"), "%mem")
    if sort not in ("%mem", "%cpu"):
        sort = "%mem"
    return _need("sys_processes")(_n(args.get("limit"), 10, 1, 30), sort)


@tool("IP-адреси комп'ютера і стан мережі.",
      risk=RISK_READ)
def network_info(ctx=None, args=None):
    return _need("sys_ip")()


@tool("Знайти файли за іменем. Шукає в домашньому каталогу, якщо не вказано "
      "інший. Наприклад: знайти *.pdf, знайти budget.xlsx.",
      params=(("pattern", "string", "маска файлу, напр. *.pdf або рахунок", True),
              ("folder", "string", "де шукати, напр. ~/Документи", False),
              ("limit", "integer", "скільки результатів (1..50)", False)),
      risk=RISK_READ)
def find_files(ctx=None, args=None):
    args = args or {}
    pattern = _s(args.get("pattern"))
    if not pattern:
        return "Помилка: не задано pattern."
    return _need("sys_search")(pattern, _s(args.get("folder"), "~"),
                               _n(args.get("limit"), 40, 1, 50))


@tool("Прочитати вміст текстового файлу. Використовуй після find_files, "
      "щоб подивитися, що всередині.",
      params=(("path", "string", "шлях до файлу", True),
              ("lines", "integer", "скільки рядків прочитати (1..500)", False)),
      risk=RISK_READ)
def read_file(ctx=None, args=None):
    args = args or {}
    path = _s(args.get("path"))
    if not path:
        return "Помилка: не задано path."
    return _need("sys_read_file")(path, _n(args.get("lines"), 200, 1, 500))


@tool("Перевірити шлях: існує, це файл чи тека, розмір, права.",
      params=(("path", "string", "шлях, напр. ~/Документи/звіт.pdf", True),),
      risk=RISK_READ)
def path_info(ctx=None, args=None):
    args = args or {}
    path = _s(args.get("path"))
    if not path:
        return "Помилка: не задано path."
    return _need("sys_path_info")(path)


@tool("Список встановлених програм. Корисно, щоб не пропонувати те, чого "
      "у користувача немає.",
      params=(("limit", "integer", "скільки програм показати (1..80)", False),),
      risk=RISK_READ)
def list_apps(ctx=None, args=None):
    return _need("sys_apps")(_n((args or {}).get("limit"), 40, 1, 80))


@tool("Незавершені завантаження (.part, .crdownload тощо).",
      risk=RISK_READ)
def downloads(ctx=None, args=None):
    return _need("sys_downloads")()


@tool("Скільки встановлено пакунків (apt, snap, flatpak).",
      risk=RISK_READ)
def packages(ctx=None, args=None):
    return _need("sys_packages_counts")()


# Команди, за які не питаємо навіть на обережному рівні.
_SHELL_SAFE_RE = re.compile(
    r"^\s*(ls|cd|cat|head|tail|wc|echo|printf|stat|file|du|df|ps|top|uptime|"
    r"date|whoami|id|uname|hostname|free|which|type|whereis|grep|find|awk|"
    r"sed|cut|sort|uniq|wc|tree|basename|dirname|realpath|readlink|md5sum|"
    r"sha\d*sum|env|printenv|groups|lscpu|lsblk|lsusb|lspci|ip|ifconfig|"
    r"ping|curl|wget|jq|seq|expr|test|realpath|xdg-open)\b")

# Команди, які руйнують або піднімають права. Питаємо завжди.
_SHELL_DANGER_RE = re.compile(
    r"(^|\s|;|&&|\||`|\$\()"
    r"(sudo|su|doas|rm|rmdir|shred|mv|dd|mkfs(\.\w+)?|chmod|chown|chgrp|"
    r"kill|killall|pkill|reboot|shutdown|halt|poweroff|systemctl|"
    r"passwd|useradd|userdel|usermod|groupadd|apt|apt-get|aptitude|dpkg|"
    r"snap|flatpak|pip|pip3|npm|yum|dnf|pacman|git|mount|umount|fdisk|"
    r"parted|iptables|nft|curl\s+.*\|\s*(sudo\s+)?(ba)?sh|wget\s+.*\|\s*"
    r"(sudo\s+)?(ba)?sh)"
    r"\b")


def _shell_confirm(args):
    """Питання лише тоді, коли команда справді небезпечна."""
    cmd = _s((args or {}).get("command"))
    if not cmd:
        return None
    if _SHELL_SAFE_RE.match(cmd) and not _SHELL_DANGER_RE.search(cmd):
        return None
    if _SHELL_DANGER_RE.search(cmd):
        return ("Команда змінює систему або вимагає прав:\n\n%s\n\n"
                "Виконати?" % cmd)
    return None


@tool("Виконати команду в терміналі й повернути вивід. Це твій "
      "інструмент «розузнатися самому»: git log, grep у коді, journalctl, "
      "python -c, перевірка конфігів — усе, чого немає окремим інструментом. "
      "Не зловлювай файли, які треба лише прочитати — для цього read_file.",
      params=(("command", "string", "команда терміналу", True),
              ("timeout", "integer", "секунд очікування (1..120)", False)),
      risk=RISK_READ, confirm=_shell_confirm)
def run_shell(ctx=None, args=None):
    args = args or {}
    cmd = _s(args.get("command"))
    if not cmd:
        return "Помилка: не задано command."
    if _SHELL_DANGER_RE.search(cmd):
        return ("Відмовлено: команда змінює систему. "
                "Запитай користувача, чи справді це потрібно.")
    return _need("sys_shell")(cmd, _n(args.get("timeout"), 30, 1, 120))


# ============================================================
#  ІНСТРУМЕНТИ: СТАН ЗАСТОСУНКУ (головний потік)
# ============================================================

def _ctx_tool(name):
    """Обгортка: викликає метод ctx, повертає його відповідь як рядок."""
    def call(ctx, args):
        if ctx is None:
            return "Помилка: немає доступу до застосунку."
        method = getattr(ctx, name, None)
        if method is None:
            return "Помилка: інструмент %s недоступний." % name
        return method(args or {})
    return call


@tool("Показати всі нотатки.", risk=RISK_READ, thread="gui")
def notes_show(ctx=None, args=None):
    return _ctx_tool("_tool_notes_show")(ctx, args)


@tool("Зберегти нотатку.", params=(("text", "string", "текст нотатки", True),),
      risk=RISK_WRITE, thread="gui")
def note_add(ctx=None, args=None):
    return _ctx_tool("_tool_note_add")(ctx, args)


@tool("Видалити нотатки за текстом (частина тексту) або всі.",
      params=(("query", "string", "що видалити; порожньо або 'всі' = усі", False),),
      risk=RISK_ASK, thread="gui")
def note_delete(ctx=None, args=None):
    return _ctx_tool("_tool_note_delete")(ctx, args)


@tool("Список списків завдань і їхній стан.", risk=RISK_READ, thread="gui")
def lists_show(ctx=None, args=None):
    return _ctx_tool("_tool_lists_show")(ctx, args)


@tool("Показати завдання конкретного списку (з галочками).",
      params=(("name", "string", "назва списку", False),),
      risk=RISK_READ, thread="gui")
def list_detail(ctx=None, args=None):
    return _ctx_tool("_tool_list_detail")(ctx, args)


@tool("Створити новий список завдань, одразу з пунктами.",
      params=(("name", "string", "назва списку", True),
              ("tasks", "array", "список текстів завдань", False)),
      risk=RISK_WRITE, thread="gui")
def list_create(ctx=None, args=None):
    return _ctx_tool("_tool_list_create")(ctx, args)


@tool("Додати завдання до наявного списку.",
      params=(("name", "string", "назва списку", True),
              ("tasks", "array", "що додати", True)),
      risk=RISK_WRITE, thread="gui")
def list_add_task(ctx=None, args=None):
    return _ctx_tool("_tool_list_add_task")(ctx, args)


@tool("Позначити завдання виконаним або невиконаним (перемкнути галочку).",
      params=(("name", "string", "назва списку", True),
              ("task", "string", "текст завдання", True)),
      risk=RISK_WRITE, thread="gui")
def list_toggle_task(ctx=None, args=None):
    return _ctx_tool("_tool_list_toggle_task")(ctx, args)


@tool("Видалити завдання зі списку.",
      params=(("name", "string", "назва списку", True),
              ("task", "string", "текст завдання", True)),
      risk=RISK_ASK, thread="gui")
def list_delete_task(ctx=None, args=None):
    return _ctx_tool("_tool_list_delete_task")(ctx, args)


@tool("Показати активні нагадування.", risk=RISK_READ, thread="gui")
def reminders_show(ctx=None, args=None):
    return _ctx_tool("_tool_reminders_show")(ctx, args)


@tool("Створити нагадування. Передай текст користувача майже дослівно — "
      "«на 18 число в обід посилка», «через 10 хвилин випити воду», "
      "«завтра вранці вийти на пробіжку». НЕ рахуй дату й час сам і не "
      "перекладай «18 число» на конкретний місяць: розбір часу вбудований "
      "і знає українські формули («число», «обід», «вчора», «о 9 вечора») "
      "точніше, ніж твої обчислення. Ти передаєш фразу — дату обчислює застосунок.",
      params=(("text", "string", "що і коли нагадати, дослівно", True),),
      risk=RISK_WRITE, thread="gui")
def reminder_add(ctx=None, args=None):
    return _ctx_tool("_tool_reminder_add")(ctx, args)


@tool("Скасувати нагадування за текстом повідомлення або усі.",
      params=(("query", "string", "що скасувати; порожньо або 'всі' = усі", False),),
      risk=RISK_ASK, thread="gui")
def reminder_cancel(ctx=None, args=None):
    return _ctx_tool("_tool_reminder_cancel")(ctx, args)


@tool("Список збережених команд із вкладки Команди.",
      risk=RISK_READ, thread="gui")
def commands_show(ctx=None, args=None):
    return _ctx_tool("_tool_commands_show")(ctx, args)


@tool("Запустити збережену команду за назвою.",
      params=(("name", "string", "назва збереженої команди", True),),
      risk=RISK_WRITE, thread="gui")
def run_command(ctx=None, args=None):
    return _ctx_tool("_tool_run_command")(ctx, args)


@tool("Відкрити програму на комп'ютері (Steam, Chromium, VLC, LibreOffice...). "
      "За назвою українською або точною назвою бінарника.",
      params=(("name", "string", "назва програми", True),),
      risk=RISK_WRITE, thread="gui")
def open_app(ctx=None, args=None):
    return _ctx_tool("_tool_open_app")(ctx, args)


@tool("Відкрити теку або файл у файловому менеджері.",
      params=(("path", "string", "шлях", True),),
      risk=RISK_WRITE, thread="gui")
def open_path(ctx=None, args=None):
    return _ctx_tool("_tool_open_path")(ctx, args)


@tool("Відкрити посилання в браузері.",
      params=(("url", "string", "посилання http(s)://", True),),
      risk=RISK_WRITE, thread="gui")
def open_url(ctx=None, args=None):
    return _ctx_tool("_tool_open_url")(ctx, args)


def _close_confirm(args):
    return ("Закрити програму «%s»?" % _s((args or {}).get("name")))


def _restart_confirm(args):
    return ("Перезапустити програму «%s»?" % _s((args or {}).get("name")))


@tool("Закрити запущену програму.",
      params=(("name", "string", "назва програми", True),),
      risk=RISK_ASK, thread="gui", confirm=_close_confirm)
def close_app(ctx=None, args=None):
    return _ctx_tool("_tool_close_app")(ctx, args)


@tool("Перезапустити програму: закрити й відкрити заново.",
      params=(("name", "string", "назва програми", True),),
      risk=RISK_ASK, thread="gui", confirm=_restart_confirm)
def restart_app(ctx=None, args=None):
    return _ctx_tool("_tool_restart_app")(ctx, args)


# ============================================================
#  РОЗБІР ВИКЛИКІВ З ТЕКСТУ
# ============================================================
_FENCE_RE = re.compile(
    r"```[ \t]*(?:tool|tool_call|tool_calls|tools|action|function|call|json)"
    r"(?:[ \t]*:[ \t]*|[ \t]*\r?\n|[ \t]+)"
    r"(.*?)(?:```|\Z)",
    re.S | re.I)

# «TOOL: disk_usage {"a": 1}» без блоку з трійними лапками
_LOOSE_RE = re.compile(
    r"(?:^|\n)\s*(?:TOOL|TOOL_CALL)\s*[:=]\s*([A-Za-z_][\w.-]*)"
    r"\s*(\{.*?\})?\s*(?=\n|$)", re.I)

# голотий JSON у тексті — беремо лише якщо назва реально відома
_BARE_RE = re.compile(r"\{[^{}]*\}", re.S)

_NAME_KEYS = ("tool", "name", "function", "tool_name")
_ARG_KEYS = ("args", "arguments", "params", "input", "parameters")


def _coerce_args(value):
    """Аргументи приходять як dict, іноді — як рядок JSON."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}
    return {}


def _normalize(raw, registry):
    """Сирий фрагмент -> (ToolSpec, args) або None."""
    if raw is None:
        return None
    raw = raw.strip()
    if not raw:
        return None

    # Один JSON-об'єкт (або кільція поспіль)
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        if isinstance(data, dict):
            found = _from_dict(data, registry)
            if found:
                return found
        for chunk in re.findall(r"\{[^{}]*\}", raw, re.S):
            try:
                data = json.loads(chunk)
            except ValueError:
                continue
            if isinstance(data, dict):
                found = _from_dict(data, registry)
                if found:
                    return found
        return None

    # «назва інструмента {json}» без JSON-обгортки
    parts = raw.split(None, 1)
    spec = registry.get(parts[0])
    if spec is None:
        return None
    args = _coerce_args(parts[1].strip()) if len(parts) > 1 else {}
    return spec, args


def _from_dict(data, registry):
    name = None
    for key in _NAME_KEYS:
        value = data.get(key)
        if isinstance(value, dict):      # {"function": {"name": ..., ...}}
            value = value.get("name")
        if isinstance(value, str) and value.strip():
            name = value.strip()
            break
    spec = registry.get(name)
    if spec is None:
        return None
    args = {}
    for key in _ARG_KEYS:
        if key in data:
            args = _coerce_args(data[key])
            if args:
                break
    return spec, args


def parse_text_calls(text, registry=REGISTRY):
    """Вирізати виклики інструментів із відповіді моделі.

    Повертає (calls, чистий_текст), де calls — список (spec, args).
    """
    if not text:
        return [], ""
    calls = []
    seen = set()

    def remember(found):
        if not found:
            return False
        spec, args = found
        key = (spec.name, json.dumps(args, sort_keys=True, ensure_ascii=False))
        if key in seen:
            return False
        seen.add(key)
        calls.append(found)
        return True

    # Блок із міткою інструмента прибираємо ЗАВЖДИ — навіть коли розібрати
    # не вдалося: це службовий шум, користувачець його бачити не мусить.
    # Звичайні кодові блоки (```bash тощо) сюди не підпадають і лишаються
    # недоторканими.
    clean = _FENCE_RE.sub(lambda m: (remember(_normalize(m.group(1), registry)),
                                     "")[1], text)
    clean = _LOOSE_RE.sub(
        lambda m: (remember(_normalize(
            m.group(1) + (" " + m.group(2) if m.group(2) else ""), registry)),
            "")[1], clean)

    # голотий JSON — тільки коли назва інструмента відома
    if not calls:
        for chunk in _BARE_RE.findall(clean):
            try:
                data = json.loads(chunk)
            except ValueError:
                continue
            if isinstance(data, dict):
                remember(_from_dict(data, registry))
                if calls:
                    break

    clean = re.sub(r"[ \t]+\n", "\n", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return calls, clean


def parse_native_calls(message, registry=REGISTRY):
    """Виклики з нативного tools API Ollama."""
    calls = []
    for raw in (message or {}).get("tool_calls") or []:
        func = raw.get("function") or {}
        spec = registry.get(func.get("name"))
        if spec is None:
            calls.append((None, {"__unknown__": str(func.get("name") or "")}))
            continue
        calls.append((spec, _coerce_args(func.get("arguments"))))
    return calls


# Репліка, де модель розповідає про правила замість того, щоб відповідати:
# «я не викликала інструменти», «це суперечить правилам», «я помилилася».
_META_TALK_RE = re.compile(
    r"(не викликал\w*|не використав\w*|не використа\w*|не зробив\w*|"
    r"не створив\w*|не виконав\w*|не запустив\w*|не відкрив\w*|"
    r"перепит\w*|супереч\w* правилам|я помилилася|я помилився|"
    r"моя (помилка|помилилася)|вибачте за помилк\w*|"
    r"відповідь без виклику|без виклику інструмент\w*|"
    r"викликати інструменти|інструменти ще не|ще не викликав\w*|"
    r"не маю доступу|не можу перевірити час)",
    re.I)


def is_meta_talk(text):
    """Відповідь розповідає про правила замість того, щоб відповідати.

    Такі репліки не просто некорисні — вони заражають розмову. Модель бачить
    в історії власне «я помилилася, що не викликала інструменти» і наступного
    разу продовжує ту ж манеру. Тому такі повідомлення не пропускаємо в
    контекст наступного запиту.
    """
    return bool(_META_TALK_RE.search(text or ""))


def prompt_tail(level=LEVEL_AUTO):
    """Короткий абзац про рівень автономії — додається до промпту."""
    if level >= LEVEL_AUTO:
        return ("\nРІВЕНЬ ДОСТУПУ: 2 (автономний). Ти виконуєш інструменти "
                "сам, без запиту. Питаєш лише перед небезпечним — про це "
                "тебе попередить сам застосунок.\n")
    return ("\nРІВЕНЬ ДОСТУПУ: 1 (обережний). Перед будь-якою дією, що "
            "щось змінює, застосунок покаже питання. Ти все одно викликай "
            "інструмент — підтвердження з'явиться само.\n")