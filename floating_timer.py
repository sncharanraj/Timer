# circular_timer.py
import sys
import os
import json
import time

try:
    import winsound
except Exception:
    winsound = None

from PyQt5.QtCore import Qt, QTimer, QRect
from PyQt5.QtGui import QFont, QColor, QPainter, QBrush, QRegion
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QMenu, QAction, QSystemTrayIcon, QStyle,
    QInputDialog, QMessageBox
)

# Optional global hotkey (only if keyboard module is installed)
try:
    import keyboard  # pip install keyboard
    KEYBOARD_AVAILABLE = True
except Exception:
    KEYBOARD_AVAILABLE = False

STATE_FILE = "circular_timer_state.json"

THEMES = {
    "Neon Blue": {
        "bg": QColor(10, 30, 60, 200),
        "accent": QColor(0, 200, 255, 220),
        "text": QColor(255, 255, 255)
    },
    "Sunset Orange": {
        "bg": QColor(60, 20, 10, 200),
        "accent": QColor(255, 120, 0, 220),
        "text": QColor(255, 255, 255)
    },
    "Mint Green": {
        "bg": QColor(10, 40, 30, 190),
        "accent": QColor(100, 255, 180, 220),
        "text": QColor(10, 10, 10)
    },
    "Dark": {
        "bg": QColor(20, 20, 20, 170),
        "accent": QColor(200, 200, 200, 200),
        "text": QColor(255, 255, 255)
    },
    "Light": {
        "bg": QColor(250, 250, 250, 220),
        "accent": QColor(60, 60, 60, 200),
        "text": QColor(10, 10, 10)
    },
    # --- NEW THEMES BELOW ---
    "Royal Purple": {
        "bg": QColor(30, 0, 40, 200),
        "accent": QColor(180, 0, 255, 220),
        "text": QColor(255, 230, 255)
    },
    "Crimson Red": {
        "bg": QColor(50, 0, 0, 200),
        "accent": QColor(255, 40, 40, 220),
        "text": QColor(255, 230, 230)
    },
    "Ocean Aqua": {
        "bg": QColor(0, 40, 50, 200),
        "accent": QColor(0, 255, 230, 220),
        "text": QColor(255, 255, 255)
    },
    "Solar Yellow": {
        "bg": QColor(60, 50, 0, 190),
        "accent": QColor(255, 230, 0, 220),
        "text": QColor(0, 0, 0)
    },
    "Cyber Pink": {
        "bg": QColor(40, 0, 30, 200),
        "accent": QColor(255, 0, 200, 220),
        "text": QColor(255, 255, 255)
    },
     "Soft White": {
        "bg": QColor(255, 255, 255, 180),
        "accent": QColor(150, 150, 150, 200),
        "text": QColor(20, 20, 20)
    },
    "Sky Blue": {
        "bg": QColor(200, 230, 255, 180),
        "accent": QColor(70, 150, 255, 220),
        "text": QColor(0, 0, 40)
    },
    "Mint Cream": {
        "bg": QColor(220, 255, 235, 180),
        "accent": QColor(0, 200, 130, 220),
        "text": QColor(0, 50, 40)
    },
    "Peach Glow": {
        "bg": QColor(255, 240, 220, 180),
        "accent": QColor(255, 170, 70, 220),
        "text": QColor(50, 30, 0)
    },
    "Lavender Mist": {
        "bg": QColor(240, 230, 255, 180),
        "accent": QColor(150, 120, 255, 220),
        "text": QColor(40, 20, 60)
    },
    "Pale Rose": {
        "bg": QColor(255, 230, 235, 180),
        "accent": QColor(255, 100, 130, 220),
        "text": QColor(60, 10, 20)
    },
    "Sand Beige": {
        "bg": QColor(245, 235, 220, 180),
        "accent": QColor(200, 150, 90, 220),
        "text": QColor(40, 30, 10)
    },
    "Cool Gray": {
        "bg": QColor(230, 230, 235, 180),
        "accent": QColor(120, 130, 140, 220),
        "text": QColor(20, 20, 20)
    }
}



class CircularTimer(QWidget):
    def __init__(self):
        super().__init__()

        # ---- state ----
        self.mode = "down"           # 'down' (countdown) or 'up' (stopwatch)
        self.theme_name = "Neon Blue"
        self.seconds = 60            # configured countdown length (and initial stopwatch offset)
        self.running = False
        self.start_ts = None         # for stopwatch start time (epoch)
        self.end_ts = None           # for countdown end time (epoch)
        self.remaining = self.seconds
        self.diameter = 140

        self.load_state()

        # ---- window / transparency ----
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setFixedSize(self.diameter, self.diameter)
        self.setMask(QRegion(self.rect(), QRegion.Ellipse))  # make click area circular

        # ---- label ----
        self.label = QLabel(self.seconds_to_text(), self)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setFont(QFont("Segoe UI", 30, QFont.Bold))
        self.label.setGeometry(0, 0, self.diameter, self.diameter)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents)

        # ---- timer tick ----
        self.timer = QTimer(self)
        self.timer.setInterval(200)  # updates smoothly
        self.timer.timeout.connect(self.on_tick)

        # ---- tray icon (default system icon) ----
        default_icon = self.style().standardIcon(QStyle.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(default_icon, parent=self)
        self.tray_menu = QMenu()
        show_action = QAction("Show / Hide", self); show_action.triggered.connect(self.toggle_visibility)
        exit_action = QAction("Exit", self); exit_action.triggered.connect(QApplication.quit)
        self.tray_menu.addAction(show_action)
        self.tray_menu.addAction(exit_action)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()

        # ---- context menu (right-click) ----
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.open_context_menu)

        # ---- dragging helpers ----
        self._drag_pos = None

        # ---- keyboard hotkey (optional) ----
        if KEYBOARD_AVAILABLE:
            try:
                keyboard.add_hotkey('ctrl+shift+t', lambda: self.toggle_visibility())
            except Exception:
                pass

        # ---- apply theme and show ----
        self.apply_theme(self.theme_name)
        self.update_label()
        self.show()

    # ---------- persistence ----------
    def save_state(self):
        data = {"mode": self.mode, "theme": self.theme_name, "seconds": int(self.seconds)}
        try:
            with open(STATE_FILE, "w") as f:
                json.dump(data, f)
        except Exception:
            pass

    def load_state(self):
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r") as f:
                    data = json.load(f)
                    self.mode = data.get("mode", self.mode)
                    self.theme_name = data.get("theme", self.theme_name)
                    self.seconds = int(data.get("seconds", self.seconds))
                    self.remaining = self.seconds
            except Exception:
                pass

    # ---------- painting ----------
    def apply_theme(self, name):
        if name not in THEMES:
            name = list(THEMES.keys())[0]
        self.theme_name = name
        t = THEMES[self.theme_name]
        self.bg_color = t["bg"]
        self.accent_color = t["accent"]
        self.text_color = t["text"]
        self.label.setStyleSheet(f"color: rgb({self.text_color.red()},{self.text_color.green()},{self.text_color.blue()});")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        # base circle
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(self.bg_color))
        painter.drawEllipse(0, 0, self.diameter, self.diameter)

        # progress pie for countdown
        if self.mode == "down" and self.seconds > 0:
            if self.running:
                elapsed = max(0, min(self.seconds, self.seconds - self.remaining))
            else:
                elapsed = 0
            fraction = float(elapsed) / float(self.seconds) if self.seconds > 0 else 0.0
            span_angle = int(fraction * 360 * 16)  # Qt uses 1/16 degree units
            inner_rect = QRect(6, 6, self.diameter - 12, self.diameter - 12)
            painter.setBrush(QBrush(self.accent_color))
            painter.drawPie(inner_rect, -90 * 16, -span_angle)

    # ---------- display ----------
    def seconds_to_text(self):
        if self.mode == "down":
            return str(int(self.remaining))
        else:  # stopwatch (up)
            if self.running and self.start_ts is not None:
                elapsed = int(time.time() - self.start_ts)
                return str(elapsed)
            else:
                # show stored seconds as offset when stopped (so user sees last elapsed)
                return str(int(self.seconds if not self.running else 0))

    def update_label(self):
        self.label.setText(self.seconds_to_text())

    # ---------- timer tick ----------
    def on_tick(self):
        if self.mode == "up":
            if self.running and self.start_ts is not None:
                self.update_label()
        else:  # down
            if self.running and self.end_ts is not None:
                remaining = int(self.end_ts - time.time())
                if remaining <= 0:
                    self.remaining = 0
                    self.update_label()
                    self.running = False
                    self.timer.stop()
                    self.on_finish()
                else:
                    self.remaining = remaining
                    self.update_label()
        self.update()

    def on_finish(self):
        # beep & notify
        if winsound:
            try:
                winsound.Beep(1000, 450)
                winsound.Beep(1400, 400)
                winsound.Beep(800, 600)
            except Exception:
                pass
        QMessageBox.information(self, "Timer", "Time's up!")
        self.save_state()

    # ---------- actions ----------
    def start(self):
        if self.mode == "up":
            if not self.running:
                # stopwatch: set start_ts so elapsed increments from 0 or from previous seconds
                # retain previous seconds as offset by subtracting it from start
                offset = int(self.seconds) if self.seconds else 0
                self.start_ts = time.time() - offset
                self.running = True
                self.timer.start()
        else:
            if not self.running:
                if self.seconds <= 0:
                    ok = self.set_seconds_dialog()
                    if not ok:
                        return
                self.remaining = int(self.seconds)
                self.end_ts = time.time() + self.remaining
                self.running = True
                self.timer.start()
        self.update_label()

    def pause(self):
        if self.running:
            self.running = False
            self.timer.stop()
            if self.mode == "down":
                # compute precise remaining
                if self.end_ts is not None:
                    self.remaining = max(0, int(self.end_ts - time.time()))
            else:
                # stopwatch: store elapsed in self.seconds
                if self.start_ts is not None:
                    self.seconds = int(time.time() - self.start_ts)
        self.update_label()
        self.save_state()

    def reset(self):
        self.running = False
        self.timer.stop()
        if self.mode == "down":
            self.remaining = int(self.seconds)
            self.update_label()
        else:
            self.start_ts = None
            self.seconds = 0
            self.update_label()
        self.update()
        self.save_state()

    def toggle_mode(self):
        was_running = self.running
        self.pause()
        self.mode = "up" if self.mode == "down" else "down"
        if self.mode == "down":
            self.remaining = int(self.seconds)
        else:
            # stopwatch reset view
            self.seconds = 0
        self.update_label()
        self.save_state()
        # don't auto-start after switching
        self.update()

    def set_seconds_dialog(self):
        value, ok = QInputDialog.getInt(self, "Set seconds", "Seconds:", value=max(1, int(self.seconds)), min=1)
        if ok:
            self.seconds = int(value)
            self.remaining = self.seconds
            self.save_state()
            self.update_label()
            return True
        return False

    # ---------- context menu ----------
    def open_context_menu(self, global_pos):
        menu = QMenu(self)
        start_act = QAction("Start", self); start_act.triggered.connect(self.start)
        pause_act = QAction("Pause", self); pause_act.triggered.connect(self.pause)
        reset_act = QAction("Reset", self); reset_act.triggered.connect(self.reset)
        set_act = QAction("Set Seconds...", self); set_act.triggered.connect(lambda: (self.set_seconds_dialog(), self.update()))
        mode_label = "Countdown" if self.mode == "down" else "Stopwatch"
        mode_act = QAction(f"Switch Mode (now: {mode_label})", self); mode_act.triggered.connect(self.toggle_mode)

        theme_menu = QMenu("Theme", self)
        for tname in THEMES.keys():
            act = QAction(tname, self)
            act.triggered.connect(lambda checked=False, tn=tname: (self.apply_theme(tn), self.save_state()))
            theme_menu.addAction(act)

        hide_act = QAction("Hide (to tray)", self); hide_act.triggered.connect(self.toggle_visibility)
        quit_act = QAction("Quit", self); quit_act.triggered.connect(QApplication.quit)

        menu.addAction(start_act)
        menu.addAction(pause_act)
        menu.addAction(reset_act)
        menu.addSeparator()
        menu.addAction(set_act)
        menu.addAction(mode_act)
        menu.addMenu(theme_menu)
        menu.addSeparator()
        menu.addAction(hide_act)
        menu.addAction(quit_act)

        menu.exec_(self.mapToGlobal(global_pos))

    # ---------- tray ----------
    def toggle_visibility(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def on_tray_activated(self, reason):
        # double-click to toggle
        if reason == QSystemTrayIcon.DoubleClick:
            self.toggle_visibility()

    # ---------- mouse events: drag & double-click ----------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPos() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        event.accept()

    def mouseDoubleClickEvent(self, event):
        # double-click toggles start/pause
        if self.running:
            self.pause()
        else:
            self.start()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Circular Floating Timer")
    # set default window/tray icon using system icon
    app.setWindowIcon(app.style().standardIcon(QStyle.SP_ComputerIcon))
    w = CircularTimer()
    sys.exit(app.exec_())
