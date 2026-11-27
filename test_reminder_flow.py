#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регрес-тести створення нагадувань і захисту від хибних обіцянок."""

import math
import os
import struct
import sys
import types
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import agent          # noqa: E402
import app            # noqa: E402


class _FakeArray(list):
    def copy(self):
        return _FakeArray(self)

    def astype(self, dtype=None):
        return self


class _FakeNp:
    """Мінімум операцій, які використовує _callback — без numpy."""

    @staticmethod
    def frombuffer(data, dtype=None):
        count = len(data) // 4
        return _FakeArray(struct.unpack("<%df" % count, data[:count * 4]))

    @staticmethod
    def square(values):
        return _FakeArray(v * v for v in values)

    @staticmethod
    def mean(values):
        return sum(values) / max(len(values), 1)

    @staticmethod
    def sqrt(value):
        return math.sqrt(value)

    @staticmethod
    def concatenate(items):
        out = _FakeArray()
        for item in items:
            out.extend(item)
        return out


class _Stub:
    """Мінімальна заміна вікна: ніяких QSettings і ніякої моделі."""

    def __init__(self):
        self.calls = []
        self._rem_waiting = 99
        self.conversation_history = []
        self.voice_enabled = False

    def request_reminder(self, text):
        self.calls.append(("reminder", text))
        self._rem_waiting = None

    def speak_reply(self, text):
        self.calls.append(("speak", text))

    def add_message(self, who, text):
        self.calls.append((who, text))

    def refresh_chat_display(self):
        pass


class ReminderFlowTest(unittest.TestCase):

    def test_parse_keeps_reminder_text(self):
        cases = (
            ("створи нагадування 12:20 зайти на виш мат", "зайти на виш мат"),
            ("Дай нагадування на 12.30. Зайти на Вишмат.", "Зайти на Вишмат"),
            # Голосовий шум не має потрапити в текст нагадування.
            ("Нодай нагадування. У на 12.20 зайти на вишмат.",
             "зайти на вишмат"),
            # Час без двокрапки, який часто дає ASR.
            ("Нагадай, у 1147 просто.", "просто"),
        )
        for phrase, expected in cases:
            seconds, message = app.parse_reminder_text(phrase)
            self.assertIsNotNone(seconds, phrase)
            self.assertEqual(message, expected)

    def test_fired_reminder_phrase(self):
        from unittest import mock

        class Fired(_Stub):
            def __init__(self):
                super().__init__()
                self.spoken = []
                self.window_calls = []

            def _announce_reminder(self, text):
                self.spoken.append(text)

            def showNormal(self):
                self.window_calls.append("showNormal")

            def raise_(self):
                self.window_calls.append("raise_")

            def activateWindow(self):
                self.window_calls.append("activateWindow")

        stub = Fired()
        with mock.patch.object(app.subprocess, "Popen") as popen, \
                mock.patch.object(app.QApplication, "beep") as beep:
            app.ShitChatApp.fire_reminder(
                stub, {"message": "зайти на вишмат"})
        phrase = 'Пане Харісон ви просили нагадати "зайти на вишмат"'
        self.assertEqual(stub.spoken, [phrase])
        # Спрацьоване нагадування не пише в чат, не показує popup/beep
        # і не піднімає вікно — лише озвучування.
        self.assertEqual(stub.calls, [])
        self.assertEqual(stub.window_calls, [])
        popen.assert_not_called()
        beep.assert_not_called()

    def test_wake_interrupt_stops_normal_speech(self):
        class Wake(_Stub):
            def __init__(self):
                super().__init__()
                self.wake_word = "алекс"
                self.stopped = 0

            def stop_speaking(self):
                self.stopped += 1

        stub = Wake()
        stub._reminder_speech_count = 0
        app.ShitChatApp.on_wake_interrupt(stub, "алекс")
        self.assertEqual(stub.stopped, 1)

    def test_wake_interrupt_ignored_for_reminder(self):
        class Wake(_Stub):
            def __init__(self):
                super().__init__()
                self.wake_word = "алекс"
                self.stopped = 0

            def stop_speaking(self):
                self.stopped += 1

        stub = Wake()
        stub._reminder_speech_count = 1
        app.ShitChatApp.on_wake_interrupt(stub, "алекс")
        self.assertEqual(stub.stopped, 0)

    def test_wake_interrupt_requires_exact_trigger(self):
        from voice import engine

        self.assertTrue(engine.is_wake_only("алекс", "алекс"))
        for text in ("алекс привіт", "привіт алекс", "привіт"):
            self.assertFalse(engine.is_wake_only(text, "алекс"), text)

    def test_tts_does_not_pollute_wake_vad(self):
        from unittest import mock
        from voice import engine

        listener = engine.WakeListener()
        listener._enabled = True
        listener._np = _FakeNp
        listener._noise = 0.004
        listener.interrupt_enabled = True
        count = engine.WakeListener.BLOCK
        loud = struct.pack("<%df" % count, *([0.2] * count))
        quiet = struct.pack("<%df" % count, *([0.0] * count))

        with mock.patch.object(engine.PLAYER, "is_active", return_value=True), \
                mock.patch.object(engine.SPEAKER, "is_active",
                                  return_value=True):
            listener._callback(loud, count, None, None)

        # Гучна луна не має піднімати шумовий поріг і заповнювати
        # звичайну чергу — інакше «Алекс» після відповіді не чути.
        self.assertEqual(listener._noise, 0.004)
        self.assertTrue(listener._queue.empty())
        self.assertTrue(listener._during_speech)

        with mock.patch.object(engine.PLAYER, "is_active", return_value=False), \
                mock.patch.object(engine.SPEAKER, "is_active",
                                  return_value=False):
            listener._callback(quiet, count, None, None)
        self.assertFalse(listener._during_speech)

    def test_stop_distinguishes_echo_from_extra_command(self):
        import time
        from voice import engine

        echo = "пане харісон ви просили нагадати зайти на вишмат"
        self.assertTrue(engine.rest_is_echo(
            "пане харісон ви просили нагадати", echo))
        self.assertFalse(engine.rest_is_echo("привіт", echo))

        listener = engine.WakeListener()
        listener._enabled = True
        listener._during_speech = False
        listener._speech_ended_at = time.time()
        self.assertTrue(listener._interrupt_window_open())
        listener._speech_ended_at = time.time() - 10
        self.assertFalse(listener._interrupt_window_open())

    def test_wake_trigger_falls_back_to_primary_model(self):
        """Основна модель викликається тільки на «майже Алекс»."""
        from unittest import mock
        from voice import engine

        listener = engine.WakeListener()
        fast, primary = object(), object()
        calls = []

        def wake_text(fast_text, primary_text="алекс"):
            calls.clear()

            def fake_run_asr(path, **kwargs):
                calls.append(kwargs.get("model"))
                text = (fast_text if kwargs.get("model") is fast
                        else primary_text)
                return {"text": text}

            with mock.patch.object(engine, "wake_asr", return_value=fast), \
                    mock.patch.object(engine, "run_asr",
                                      side_effect=fake_run_asr), \
                    mock.patch.dict(engine.ASR, {"model": primary}):
                return listener._wake_text("fake.wav")

        # Швидка почула «алеска» — split_wake не приймає, але це near-miss.
        self.assertEqual(wake_text("алеска"), "алекс")
        self.assertEqual(calls, [fast, primary])

        # Звичайний фон і сторонні фрази основну модель не викликають:
        # саме тут раніше витрачалося ~хвилину на CPU.
        for text in ("привіт", "релакс", "пане харісон ви просили"):
            self.assertEqual(wake_text(text), text)
            self.assertEqual(calls, [fast], text)

        # Якщо швидка модель почула ім'я — повтор не потрібен.
        self.assertEqual(wake_text("алекс"), "алекс")
        self.assertEqual(calls, [fast])

    def test_wake_chunk_limit_but_command_keeps_full_limit(self):
        from unittest import mock
        from voice import engine

        count = engine.WakeListener.BLOCK
        loud = struct.pack("<%df" % count, *([0.2] * count))

        def flushed_chunk(armed):
            listener = engine.WakeListener()
            listener._enabled = True
            listener._np = _FakeNp
            listener._armed = armed
            target = listener._cmd_queue if armed else listener._queue
            with mock.patch.object(listener, "_emit_wake"), \
                    mock.patch.object(engine.PLAYER, "is_active",
                                      return_value=False), \
                    mock.patch.object(engine.SPEAKER, "is_active",
                                      return_value=False):
                for _ in range(2000):
                    listener._callback(loud, count, None, None)
                    if not target.empty():
                        break
            return target.get_nowait()[1]

        wake_chunk = flushed_chunk(False)
        self.assertGreater(len(wake_chunk), engine.WakeListener.MIN_FRAMES)
        self.assertLessEqual(len(wake_chunk),
                             engine.WakeListener.MAX_WAKE_FRAMES + count)

        # Команда після активації дослуховується до кінця, як і раніше.
        cmd_chunk = flushed_chunk(True)
        self.assertGreater(len(cmd_chunk), engine.WakeListener.MAX_WAKE_FRAMES)

    def test_stop_check_interval_and_fresh_windows(self):
        from unittest import mock
        from voice import engine

        listener = engine.WakeListener()
        listener._enabled = True
        listener._np = _FakeNp
        listener.interrupt_enabled = True
        count = engine.WakeListener.BLOCK
        loud = struct.pack("<%df" % count, *([0.2] * count))

        with mock.patch.object(engine.PLAYER, "is_active", return_value=True), \
                mock.patch.object(engine.SPEAKER, "is_active",
                                  return_value=True):
            for _ in range(engine.WakeListener.INTERRUPT_TICK - 1):
                listener._callback(loud, count, None, None)
            self.assertTrue(listener._interrupt_queue.empty())
            listener._callback(loud, count, None, None)
            self.assertEqual(listener._interrupt_queue.qsize(), 1)

            # Черга лишає 1–2 найсвіжіші вікна, не купу застарілих.
            for _ in range(engine.WakeListener.INTERRUPT_TICK * 3):
                listener._callback(loud, count, None, None)
            self.assertEqual(listener._interrupt_queue.qsize(), 2)
            while not listener._interrupt_queue.empty():
                self.assertLessEqual(
                    len(listener._interrupt_queue.get_nowait()),
                    listener.INTERRUPT_WINDOW * count)

    def test_split_speech_first_chunk_is_short(self):
        from voice import engine

        answer = ("Раскажи щось про бази даних. " * 6).strip()
        chunks = engine.split_speech(answer)
        self.assertGreater(len(chunks), 1)
        self.assertLessEqual(len(chunks[0]), engine._FIRST_CHUNK)
        self.assertGreaterEqual(len(chunks[0]), engine._FIRST_CHUNK_MIN)
        self.assertEqual(" ".join(chunks), answer)
        # межі частин мають збігатися з пробілами — слово не ріжемо
        for chunk in chunks:
            self.assertIn(chunk, answer)

    def test_quiet_play_keeps_speech_text_for_echo(self):
        from unittest import mock
        from voice import engine

        class _Stream:
            def start(self):
                pass

            def write(self, data):
                pass

            def stop(self):
                pass

            def close(self):
                pass

        class _Sd:
            @staticmethod
            def OutputStream(**kwargs):
                return _Stream()

        class _Audio(list):
            ndim = 1

            @property
            def size(self):
                return len(self)

        fake_np = types.SimpleNamespace(
            ascontiguousarray=lambda data, dtype=None: data)
        fake_sf = types.SimpleNamespace(
            read=lambda path, dtype=None: (_Audio([0.0] * 32), 16000))
        player = engine.Player()
        player._sd = _Sd()

        with mock.patch.dict(sys.modules, {"numpy": fake_np,
                                           "soundfile": fake_sf}), \
                mock.patch.object(engine, "emit"):
            with mock.patch.dict(engine.SPEECH_TEXT, {"text": "повний текст"}):
                player.play("fake.wav", quiet=True)
                self.assertTrue(player.wait_done(2.0))
                self.assertEqual(engine.SPEECH_TEXT["text"], "повний текст")
            # готовий WAV без озвучення частинами текст усе ж чистить
            with mock.patch.dict(engine.SPEECH_TEXT, {"text": "старе"}):
                player.play("fake.wav", quiet=False)
                self.assertTrue(player.wait_done(2.0))
                self.assertEqual(engine.SPEECH_TEXT["text"], "")

    def test_say_restores_speech_text_before_each_chunk(self):
        from unittest import mock
        from voice import engine

        speaker = engine.Speaker()
        answer = ("Перше довше речення про бази даних і таблиці. "
                  "Друге довше речення про запити та індекси.")
        seen = []

        def fake_play(path, quiet=False):
            seen.append(engine.SPEECH_TEXT.get("text"))
            engine.SPEECH_TEXT["text"] = ""   # як робить Player.play

        with mock.patch.object(engine, "TTS", {"engine": object()}), \
                mock.patch.object(engine, "run_tts",
                                  return_value={"elapsed": 0.1}), \
                mock.patch.object(engine.PLAYER, "play",
                                  side_effect=fake_play), \
                mock.patch.object(engine.PLAYER, "wait_done",
                                  return_value=True), \
                mock.patch.object(engine, "emit"):
            speaker.say(answer)
        self.assertGreaterEqual(len(seen), 2)
        self.assertEqual(seen, [answer] * len(seen))

    def test_intercept_only_creation(self):
        yes = (
            "створи нагадування 12:20 зайти на виш мат",
            "Дай нагадування на 12.30. Зайти на Вишмат.",
        )
        no = ("покажи нагадування", "скасуй нагадування",
              "що таке нагадування", "нагадай подзвонити мамі")
        for phrase in yes:
            stub = _Stub()
            self.assertTrue(app.ShitChatApp._try_reminder_locally(stub, phrase))
            self.assertEqual(stub.calls, [("reminder", phrase)])
        for phrase in no:
            stub = _Stub()
            self.assertFalse(app.ShitChatApp._try_reminder_locally(stub, phrase))
            self.assertEqual(stub.calls, [])

    def test_confirmation_is_short(self):
        stub = _Stub()
        app.ShitChatApp._finish_reminder(stub, 123, "зайти на виш мат",
                                         waiting_index=None)
        self.assertEqual(stub.calls, [("Алекс", "Додав.")])

    def test_announce_is_immediate(self):
        from unittest import mock

        class Announce(_Stub):
            def __init__(self):
                super().__init__()
                self.events = []
                self.voice_enabled = True
                self.voice_name = "dmytro"
                self._reminder_speech_count = 0
                self._reminder_paused_players = []
                self._reminder_duck_saved = {}
                self._reminder_restore_timer = types.SimpleNamespace(
                    start=lambda ms: None, stop=lambda: None)
                self.voice_engine = types.SimpleNamespace(
                    alive=True,
                    stop_playback=lambda: self.events.append("stop"),
                    speak=lambda text, voice: self.events.append(
                        ("speak", text, voice)))

        stub = Announce()
        with mock.patch.object(app, "_pause_playing_media", return_value=[]), \
                mock.patch.object(app, "_duck_sink_inputs", return_value={}):
            app.ShitChatApp._announce_reminder(
                stub, 'Пане Харісон ви просили нагадати "зайти на вишмат"')
        self.assertEqual(stub.events[0], "stop")
        self.assertEqual(stub.events[1], (
            "speak", 'Пане Харісон ви просили нагадати "зайти на вишмат"',
            "dmytro"))

    def test_agent_replaces_false_claim(self):
        worker = types.SimpleNamespace(
            _honest_failure=True, _reminder_add_ok=False,
            _reminder_add_error=None)
        self.assertEqual(
            agent.AgentWorker._finalize(worker, "Додав.", 1),
            "Не зміг виконати цю дію — нічого не було зроблено.")

    def test_agent_shortens_successful_reminder(self):
        worker = types.SimpleNamespace(
            _honest_failure=False, _reminder_add_ok=True,
            _reminder_add_error=None)
        answer = ("Додано нагадування на 26.11.2026, 11:19, "
                  "міistere Харісон.")
        self.assertEqual(agent.AgentWorker._finalize(worker, answer, 1),
                         "Додав.")

    def test_agent_keeps_tool_failure(self):
        error = "Не зміг розібрати, КОЛИ нагадати."
        worker = types.SimpleNamespace(
            _honest_failure=False, _reminder_add_ok=False,
            _reminder_add_error=error)
        self.assertEqual(agent.AgentWorker._finalize(worker, "Додав.", 1),
                         error)

    def test_action_request_detection(self):
        yes = ("Дай нагадування на 12:30", "створи нотатку після обіду")
        no = ("покажи нагадування", "що таке нагадування",
              "що не так з кодом")
        for phrase in yes:
            self.assertTrue(
                agent._ACTION_REQUEST_RE.search(phrase)
                and not agent._ACTION_QUERY_RE.search(phrase))
            self.assertTrue(agent._ACTION_CLAIM_RE.search("Додав."))
        for phrase in no:
            self.assertFalse(
                agent._ACTION_REQUEST_RE.search(phrase)
                and not agent._ACTION_QUERY_RE.search(phrase))


if __name__ == "__main__":
    unittest.main()
