#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ШФІКС (ШітФікс) — Дія з чорно-червоним дизайном!
Працююча програма для Linux Mint.
"""

import os
import sys
import shutil
from PyQt5.QtWidgets import *
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtCore import Qt, QSize, pyqtSignal

class SettingsDialog(QDialog):
    """Діалог налаштувань"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle("Налаштування ШФІКС")
        self.setFixedSize(400, 350)
        
        style = """
            QDialog { background: #0a0000; }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, 
                    stop:0 #8b0000, stop:1 #ff0000);
                color: black; font-weight: bold; border: none; padding: 8px 15px;}
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2=1, stop:0 #aa0000, stop:1 #ee0000); }
            QComboBox { background: #1a0505; border: 2px solid #ff0000; }
        """
        self.setStyleSheet(style)
        
        layout = QVBoxLayout(self)
        
        title_label = QLabel("⚙ НАЛАШТУВАННЯ ШФІКС")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("""
            QLabel { font-size: 24px; font-weight: bold; background: #ff0000; color: black; padding: 8px;}
        """)
        layout.addWidget(title_label)
        
        layout.addSpacing(10)
        
        self.combo_theme = QComboBox()
        self.combo_theme.addItems(["Класичний Червоно-Чорний", "Червоний Шпалак", "Нічне"])
        theme_group = QGroupBox("🎨 Тема:")
        theme_layout = QVBoxLayout(theme_group)
        theme_layout.addWidget(self.combo_theme)
        layout.addWidget(theme_group, stretch=1)
        
        spacer = QSpacerItem(0, 20)
        layout.addSpacerItem(spacer)
        
        btn_box = QHBoxLayout()
        def accept(): self.accept(); QApplication.processEvents()
        btn_box.addWidget(QPushButton("Застосувати", clicked=accept))
        btn_box.addWidget(QPushButton("Скасувати", clicked=self.close), stretch=1)
        layout.addLayout(btn_box)

class AboutDialog(QDialog):
    """Діалог 'Про програму'"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle("Про ШФІКС")
        self.setFixedSize(380, 250)
        style = """QDialog {background: #0a0000;} QLabel{color:#ff0000; font-family:'Courier New';}"""
        self.setStyleSheet(style)
        
        layout = QVBoxLayout(self)
        
        logo = QLabel("🔥🖤")
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("QFrame::flat { border: 2px solid #ff0000; padding: 10px;}")
        layout.addWidget(logo, alignment=Qt.AlignCenter)
        
        title = QLabel("=" * 38)
        layout.addWidget(title)
        
        info_widget = QGroupBox("❗ ПРОГРАМА ❗")
        info_layout = QVBoxLayout(info_widget)
        
        self.text_version = QLabel("""Версія: 2.0 beta
Платформа: Linux Mint
Язик: Python + PyQt5
Дизайн: Чорно-червоний""")
        info_layout.addWidget(self.text_version, alignment=Qt.AlignCenter)
        
        dev_info = QLabel("Розробник: ШФІКС v2.0 (ШітФікс)\n\n" + "=" * 38)
        
        layout.addWidget(info_widget, stretch=1)
        
        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("✅ OK")
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn, alignment=Qt.AlignCenter)
        layout.addLayout(btn_layout)

class MainFrame(QFrame):
    """Рабочая область з вкладками"""
    def __init__(self):
        super().__init__()
        
        self.tabs = QTabWidget()
        # Калібрування
        calib_tab = QWidget()
        calib_layout = QVBoxLayout(calib_tab)
        
        calib_label = QLabel("📐 КАЛІБРУВАННЯ")
        calib_label.setStyleSheet("""QLabel{font-size:20px; font-weight:bold;}""")
        calib_layout.addWidget(calib_label, 0, Qt.AlignCenter)
        
        calib_spin = QSpinBox()
        calib_spin.setRange(10, 1000)
        calib_spin.setValue(640 * 72)
        
        self.width_label = QLabel(f"{calib_spin.value()} пкс")
        self.margin_label = QLabel(f"Відступ: {8} пкс")  # placeholder
        
        calib_layout.addWidget(calib_label, 0, Qt.AlignCenter)
        calib_layout.addWidget(QLabel("Розмір (пкс):"), alignment=Qt.AlignRight)
        calib_layout.addWidget(self.width_label)
        calib_layout.addWidget(QLabel("Бок (пкс):"), alignment=Qt.AlignRight)
        calib_layout.addWidget(QLabel(f"{calib_spin.value()} пкс"))
        
        ok_btn = QPushButton("✓ Застосувати")
        btn_layout = QHBoxLayout()
        
        # Налаштування відступів
        self.spin_width_lateral = QSpinBox()
        self.spin_width_lateral.setRange(0, 200)
        self.spin_width_lateral.setValue(70)
        calib_btn_layout.addWidget(QLabel("Бок (пкс):"), alignment=Qt.AlignRight)
        calib_btn_layout.addWidget(self.width_label)
        
        # Відступи
        main_layout = QVBoxLayout(calib_tab)  # FIX: was missing
        
        # Створимо label'и для відображення значень
        self.width_label = QLabel(f"{self.spin_width_lateral.value()} пкс")
        self.margin_label = QLabel(f"{self.spin_margin_top.value()} пкс")
        
        self.spin_margin_top.setRange(0, 30)
        self.spin_margin_top.setValue(8)
        
        main_layout.addWidget(QLabel("Верх (пкс):"), alignment=Qt.AlignRight)
        main_layout.addWidget(self.margin_label)
        
        calib_layout.addLayout(calib_btn_layout)
        calib_layout.addStretch()
        
        # Панель статусу
        self.status_bar = QStatusBar()
        
        status_widget = QLabel("🟥 Статус: Калібрування у процесі ... 🖤")
        status_widget.setStyleSheet("""QLabel {background:#1a0505;color:#ff0000;padding:3px;font-weight:bold;}""")
        self.statusBar().addPermanentWidget(status_widget)
        
        layout.addWidget(self.statusBar())

class SphinxMain(QMainWindow):
    """Головна програма"""
    def __init__(self):
        super().__init__()
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle(_WINDOW_TITLE)
        self.setGeometry(150, 120, 640, 520)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        # Логотип
        logo_widget = QGroupBox("🔥🖤 ШФІКС v2.0 (Виключено) 🔥")
        logo_layout = QVBoxLayout(logo_widget)
        
        status_label = QLabel("✅ ПРОГРАМА ГОТОВА... Але без дії! Только вигляд!")
        status_label.setStyleSheet("""QLabel{font-size:16px;font-weight:bold;color:#ff0000;background:#1a0505;padding:8px;}""")
        logo_layout.addWidget(status_label)
        main_layout.addWidget(logo_widget)

        # Блок чату
        chat_box = QGroupBox("💬 ЧАТ (БЕЗ ФУНКЦІОНАЛУ)")
        chat_layout = QVBoxLayout(chat_box)
        chat_log = QTextEdit()
        chat_log.setReadOnly(True)
        chat_log.setStyleSheet("QTextEdit { background: #050000; color: #ff0000; border: 1px solid #ff0000; }")
        chat_log.setHtml("<b>Алекс:</b> вітаю пане Харісон, очікую на вказівки 🖤")
        chat_layout.addWidget(chat_log)
        main_layout.addWidget(chat_box, stretch=1)

        # Кнопки (всі вимкнені)
        btn_layout = QHBoxLayout()
        for text in ["🤖 Модель: не вибрано", "⚠ Скинути", "❌ Закрити"]:
            b = QPushButton(text)
            b.setEnabled(False)
            btn_layout.addWidget(b)
        main_layout.addLayout(btn_layout)

        # Статус-бар
        status = QLabel("🟥 Статус: БЕЗ ФУНКЦІОНАЛУ | Тільки вигляд! 🖤")
        status.setStyleSheet("QLabel { background:#1a0505; color:#ff0000; padding:3px; font-weight:bold; }")
        main_layout.addWidget(status)


# ============================================================
#  ОДИН ЕКЗЕМПЛЯР — щоб програма не відкривалась вдвічі
# ============================================================

_WINDOW_TITLE = "ШФІКС — ШітФікс 💀🔥 (INTERFACE ONLY)"
_SINGLE_LOCK_FD = None


def _single_lock_path():
    import hashlib
    app_dir = os.path.dirname(os.path.abspath(__file__))
    stamp = hashlib.sha1(app_dir.encode("utf-8", "replace")).hexdigest()[:8]
    base = (os.environ.get("XDG_RUNTIME_DIR")
            or os.path.join(os.path.expanduser("~"), ".cache"))
    return os.path.join(base, "shit-fiks-%s.lock" % stamp)


def _acquire_single_instance():
    """True — можна запускатись далі. False — копія вже працює."""
    global _SINGLE_LOCK_FD
    import fcntl
    path = _single_lock_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd = open(path, "a+")
    except OSError:
        return True          # без файлу замка краще просто відкритись
    try:
        fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fd.close()           # замок занятий -> інший екземпляр живий
        return False
    _SINGLE_LOCK_FD = fd
    try:
        fd.seek(0)
        fd.truncate()
        fd.write("%d\n" % os.getpid())
        fd.flush()
    except OSError:
        pass
    return True


def _focus_running_instance():
    """Показати вікно вже запущеної копії."""
    import subprocess
    if not shutil.which("wmctrl"):
        return
    for flag in ("-a", "-u"):
        try:
            res = subprocess.run(["wmctrl", flag, "ШФІКС"],
                                 capture_output=True, timeout=4)
        except (OSError, subprocess.SubprocessError):
            return
        if res.returncode == 0:
            return


if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication

    if not _acquire_single_instance():
        _focus_running_instance()
        sys.exit(0)

    app = QApplication(sys.argv)
    window = SphinxMain()
    window.show()
    sys.exit(app.exec_())