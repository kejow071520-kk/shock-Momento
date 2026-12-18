"""
拾刻 (SHIKE 2.0) — Windows 桌面悬浮定时备忘插件
特性：
- 严格 10 条记录上限（满 10 条须先删旧记录才能新增），本地 JSON 持久化
- 桌面悬浮常驻小组件 + 双击展开主面板双形态，支持自由拖拽与置顶
- 真实 Windows 窗口物理震动提醒 + 清脆提示音 + 推迟 5 分钟
- 真实 Windows 开机自启动（注册表 HKCU\\...\\Run），开机自动 Q 弹浮现
- 系统托盘常驻 + 单实例防多开
"""

from __future__ import annotations

import json
import math
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from typing import Any

# Windows Administrator 环境下 QtWebEngine 需关闭 Chromium 嵌套沙箱才能稳定渲染本地 UI
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

from PyQt6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPropertyAnimation,
    QRect,
    QTimer,
    QUrl,
    Qt,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtGui import QAction, QColor, QIcon
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon

try:
    import winreg
except ImportError:
    winreg = None

try:
    import winsound
except ImportError:
    winsound = None

APP_NAME = "ShikeDesktopNotes"
SINGLE_INSTANCE_KEY = "ShikeDesktopNotes_SingleInstance_v2"
MAX_NOTES = 10

IS_FROZEN = getattr(sys, "frozen", False)

def _pick_writable_dir(candidates: list[str]) -> str:
    """按顺序挑第一个真正能写入的数据目录，避免权限受限的电脑直接崩溃"""
    import tempfile
    for d in candidates:
        if not d:
            continue
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".write_test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return d
        except OSError:
            continue
    return os.path.join(tempfile.gettempdir(), "Shike")


if IS_FROZEN:
    # 打包后：资源在 PyInstaller 解压目录，数据优先存到用户自己的 %APPDATA%\Shike
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    DATA_DIR = _pick_writable_dir([
        os.path.join(os.environ.get("APPDATA", ""), "Shike") if os.environ.get("APPDATA") else "",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Shike") if os.environ.get("LOCALAPPDATA") else "",
        os.path.join(os.path.expanduser("~"), ".shike"),
        os.path.join(os.path.dirname(sys.executable), "data"),
    ])
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "data")

ASSETS_DIR = os.path.join(BASE_DIR, "assets")
UI_HTML_PATH = os.path.join(BASE_DIR, "ui", "index.html")
DATA_FILE = os.path.join(DATA_DIR, "shike_data.json")
ICON_PNG_PATH = os.path.join(ASSETS_DIR, "shike.png")
ICON_ICO_PATH = os.path.join(ASSETS_DIR, "shike.ico")

WIDGET_SIZE = (352, 316)
EXPANDED_SIZE = (900, 700)


def get_pythonw_path() -> str:
    """获取无黑框运行的 pythonw.exe 路径"""
    exe_dir = os.path.dirname(sys.executable)
    candidate = os.path.join(exe_dir, "pythonw.exe")
    if os.path.exists(candidate):
        return candidate
    return sys.executable


def is_autostart_enabled() -> bool:
    if winreg is None:
        return False
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_READ,
        )
        try:
            winreg.QueryValueEx(key, APP_NAME)
            return True
        except FileNotFoundError:
            return False
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False


def set_autostart_registry(enabled: bool) -> bool:
    """写入或移除 Windows 开机自启注册表项"""
    if winreg is None:
        return False
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        try:
            if enabled:
                if IS_FROZEN:
                    cmd = f'"{sys.executable}" --startup'
                else:
                    pyw = get_pythonw_path()
                    script = os.path.abspath(__file__)
                    cmd = f'"{pyw}" "{script}" --startup'
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
            return True
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False


def play_alarm_sound_async(enabled: bool = True) -> None:
    """后台线程播放清脆的青绿风格三连提示音，绝不阻塞 UI"""
    if not enabled or winsound is None:
        return

    def _run() -> None:
        try:
            for freq, dur in ((880, 120), (1175, 120), (1397, 220)):
                winsound.Beep(freq, dur)
                time.sleep(0.05)
        except RuntimeError:
            try:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                pass

    threading.Thread(target=_run, daemon=True).start()


def default_state() -> dict[str, Any]:
    now_str = datetime.now().strftime("%H:%M")
    return {
        "notes": [
            {
                "id": int(time.time() * 1000) - 2000,
                "text": "双击桌面悬浮挂件，随时打开记下重要事项",
                "createdAt": now_str,
                "alarmIso": None,
                "alarmDisplay": None,
                "fired": False,
            },
            {
                "id": int(time.time() * 1000) - 1000,
                "text": "点击「定个时」试试到点窗口物理震动提醒",
                "createdAt": now_str,
                "alarmIso": None,
                "alarmDisplay": None,
                "fired": False,
            },
        ],
        "settings": {
            "theme": "light",
            "alwaysOnTop": True,
            "soundEnabled": True,
            "autostart": is_autostart_enabled(),
            "widgetPos": None,
        },
    }


def load_state() -> dict[str, Any]:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DATA_FILE):
        state = default_state()
        save_state(state)
        return state
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "notes" not in data or not isinstance(data["notes"], list):
            data["notes"] = []
        data["notes"] = data["notes"][:MAX_NOTES]
        settings = data.setdefault("settings", {})
        settings.setdefault("theme", "light")
        settings.setdefault("alwaysOnTop", True)
        settings.setdefault("soundEnabled", True)
        settings["autostart"] = is_autostart_enabled()
        settings.setdefault("widgetPos", None)
        return data
    except Exception:
        state = default_state()
        save_state(state)
        return state


def save_state(state: dict[str, Any]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_file = DATA_FILE + ".tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, DATA_FILE)


class ShikeBridge(QObject):
    """JS <-> Python 双向通信桥"""

    stateChanged = pyqtSignal(str)
    modeChanged = pyqtSignal(str)
    alarmTriggered = pyqtSignal(str)

    def __init__(self, window: "ShikeWindow") -> None:
        super().__init__(window)
        self.win = window

    @pyqtSlot(result=str)
    def getInitialPayload(self) -> str:
        return json.dumps(
            {
                "state": self.win.state,
                "mode": self.win.mode,
                "maxNotes": MAX_NOTES,
            },
            ensure_ascii=False,
        )

    @pyqtSlot(str, str, result=str)
    def addNote(self, text: str, alarm_iso: str) -> str:
        clean = text.strip()
        if not clean:
            return json.dumps({"ok": False, "error": "empty"}, ensure_ascii=False)
        if len(self.win.state["notes"]) >= MAX_NOTES:
            return json.dumps({"ok": False, "error": "full"}, ensure_ascii=False)

        iso_val = alarm_iso.strip() or None
        display_val = self.win.format_alarm_display(iso_val) if iso_val else None

        note = {
            "id": int(time.time() * 1000),
            "text": clean[:120],
            "createdAt": datetime.now().strftime("%H:%M"),
            "alarmIso": iso_val,
            "alarmDisplay": display_val,
            "fired": False,
        }
        self.win.state["notes"].insert(0, note)
        save_state(self.win.state)
        self.push_state()
        return json.dumps({"ok": True, "note": note}, ensure_ascii=False)

    @pyqtSlot(str, result=str)
    def deleteNote(self, note_id_str: str) -> str:
        try:
            nid = int(note_id_str)
        except ValueError:
            return json.dumps({"ok": False})
        self.win.state["notes"] = [
            n for n in self.win.state["notes"] if int(n.get("id", -1)) != nid
        ]
        save_state(self.win.state)
        self.push_state()
        return json.dumps({"ok": True})

    @pyqtSlot(str, str, result=str)
    def updateNoteText(self, note_id_str: str, new_text: str) -> str:
        clean = new_text.strip()
        if not clean:
            return json.dumps({"ok": False})
        try:
            nid = int(note_id_str)
        except ValueError:
            return json.dumps({"ok": False})
        for n in self.win.state["notes"]:
            if int(n.get("id", -1)) == nid:
                n["text"] = clean[:120]
                break
        save_state(self.win.state)
        self.push_state()
        return json.dumps({"ok": True})

    @pyqtSlot(str, str, result=str)
    def setNoteAlarm(self, note_id_str: str, alarm_iso: str) -> str:
        try:
            nid = int(note_id_str)
        except ValueError:
            return json.dumps({"ok": False})
        iso_val = alarm_iso.strip() or None
        display_val = self.win.format_alarm_display(iso_val) if iso_val else None
        for n in self.win.state["notes"]:
            if int(n.get("id", -1)) == nid:
                n["alarmIso"] = iso_val
                n["alarmDisplay"] = display_val
                n["fired"] = False
                break
        save_state(self.win.state)
        self.push_state()
        return json.dumps({"ok": True})

    @pyqtSlot(str, int, result=str)
    def snoozeNote(self, note_id_str: str, minutes: int) -> str:
        try:
            nid = int(note_id_str)
        except ValueError:
            return json.dumps({"ok": False})
        target = datetime.now() + timedelta(minutes=max(1, minutes))
        iso_val = target.isoformat(timespec="seconds")
        display_val = self.win.format_alarm_display(iso_val)
        for n in self.win.state["notes"]:
            if int(n.get("id", -1)) == nid:
                n["alarmIso"] = iso_val
                n["alarmDisplay"] = display_val
                n["fired"] = False
                break
        self.win.stop_vibration()
        save_state(self.win.state)
        self.push_state()
        return json.dumps({"ok": True})

    @pyqtSlot()
    def dismissAlarm(self) -> None:
        self.win.stop_vibration()

    @pyqtSlot(str)
    def testAlarm(self, note_id_str: str) -> None:
        target = None
        if note_id_str:
            try:
                nid = int(note_id_str)
                for n in self.win.state["notes"]:
                    if int(n.get("id", -1)) == nid:
                        target = n
                        break
            except ValueError:
                pass
        if target is None:
            alarmed = [n for n in self.win.state["notes"] if n.get("alarmIso")]
            target = alarmed[0] if alarmed else (
                self.win.state["notes"][0]
                if self.win.state["notes"]
                else {
                    "id": 0,
                    "text": "这是一条定时震动提醒测试！",
                    "alarmDisplay": datetime.now().strftime("%H:%M"),
                }
            )
        self.win.fire_alarm_visuals(target)

    @pyqtSlot(str)
    def setMode(self, mode: str) -> None:
        if mode in ("widget", "expanded"):
            self.win.switch_mode(mode, animate=True)

    @pyqtSlot()
    def hideToTray(self) -> None:
        self.win.hide()

    @pyqtSlot()
    def quitApp(self) -> None:
        self.win.force_quit()

    @pyqtSlot()
    def startDrag(self) -> None:
        wh = self.win.windowHandle()
        if wh is not None:
            wh.startSystemMove()

    @pyqtSlot(str, result=str)
    def updateSettings(self, settings_json: str) -> str:
        try:
            patch = json.loads(settings_json)
        except Exception:
            return json.dumps({"ok": False})

        settings = self.win.state["settings"]
        if "theme" in patch and patch["theme"] in ("light", "dark"):
            settings["theme"] = patch["theme"]
        if "soundEnabled" in patch:
            settings["soundEnabled"] = bool(patch["soundEnabled"])
        if "alwaysOnTop" in patch:
            settings["alwaysOnTop"] = bool(patch["alwaysOnTop"])
            self.win.apply_window_flags(keep_visible=True)
        if "autostart" in patch:
            desired = bool(patch["autostart"])
            set_autostart_registry(desired)
            settings["autostart"] = is_autostart_enabled()

        save_state(self.win.state)
        self.win.sync_tray_checks()
        self.push_state()
        return json.dumps({"ok": True, "settings": settings}, ensure_ascii=False)

    def push_state(self) -> None:
        self.stateChanged.emit(json.dumps(self.win.state, ensure_ascii=False))


class ShikeWindow(QMainWindow):
    """无边框透明圆角桌面主窗体（支持悬浮挂件 / 主面板切换、物理震动、开机浮现）"""

    def __init__(self, start_mode: str = "widget", is_startup_boot: bool = False) -> None:
        super().__init__()
        self.state = load_state()
        self.mode = start_mode
        self.is_startup_boot = is_startup_boot
        self._quitting = False
        self._anim: QPropertyAnimation | None = None

        # 物理震动状态
        self._vib_timer = QTimer(self)
        self._vib_timer.setInterval(28)
        self._vib_timer.timeout.connect(self._on_vibrate_step)
        self._vib_step = 0
        self._vib_max_steps = 110  # ~3.1 秒高频物理震动
        self._vib_origin: QPoint | None = None

        self.setWindowTitle("拾刻 · 桌面定时备忘")
        if os.path.exists(ICON_PNG_PATH):
            self.setWindowIcon(QIcon(ICON_PNG_PATH))

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.apply_window_flags(keep_visible=False)

        # WebEngineView 承载高颜值青绿 Q 弹界面
        self.web = QWebEngineView(self)
        self.web.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.web.setStyleSheet("background: transparent;")
        self.web.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

        ws = self.web.settings()
        ws.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        ws.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)

        self.bridge = ShikeBridge(self)
        self.channel = QWebChannel(self.web.page())
        self.channel.registerObject("shikeBridge", self.bridge)
        self.web.page().setWebChannel(self.channel)
        self.setCentralWidget(self.web)

        self.web.load(QUrl.fromLocalFile(UI_HTML_PATH))

        # 初始定位
        self._place_initial_geometry()

        # 系统托盘
        self._init_tray()

        # 后台每秒精确检查定时提醒
        self._alarm_timer = QTimer(self)
        self._alarm_timer.setInterval(1000)
        self._alarm_timer.timeout.connect(self._check_alarms)
        self._alarm_timer.start()

    def apply_window_flags(self, keep_visible: bool = False) -> None:
        was_visible = self.isVisible()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if self.state["settings"].get("alwaysOnTop", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if keep_visible and was_visible:
            self.show()
            self.raise_()

    def _screen_avail(self) -> QRect:
        scr = QApplication.primaryScreen()
        return scr.availableGeometry() if scr else QRect(0, 0, 1440, 900)

    def _widget_target_rect(self) -> QRect:
        avail = self._screen_avail()
        w, h = WIDGET_SIZE
        saved = self.state["settings"].get("widgetPos")
        if isinstance(saved, list) and len(saved) == 2:
            x = max(avail.left() + 8, min(int(saved[0]), avail.right() - w - 8))
            y = max(avail.top() + 8, min(int(saved[1]), avail.bottom() - h - 8))
        else:
            # 默认稳稳停在屏幕右上角，一眼就能注意到
            x = avail.right() - w - 24
            y = avail.top() + 28
        return QRect(x, y, w, h)

    def _expanded_target_rect(self) -> QRect:
        avail = self._screen_avail()
        w = min(EXPANDED_SIZE[0], avail.width() - 40)
        h = min(EXPANDED_SIZE[1], avail.height() - 48)
        x = avail.left() + (avail.width() - w) // 2
        y = avail.top() + (avail.height() - h) // 2
        return QRect(x, y, w, h)

    def _place_initial_geometry(self) -> None:
        target = (
            self._widget_target_rect()
            if self.mode == "widget"
            else self._expanded_target_rect()
        )
        if self.is_startup_boot and self.mode == "widget":
            # 开机启动时从屏幕顶部外侧 Q 弹滑入，极具存在感
            start_rect = QRect(target.x(), target.y() - 90, target.width(), target.height())
            self.setGeometry(start_rect)
            QTimer.singleShot(280, lambda: self._animate_geometry(target, duration=580))
        else:
            self.setGeometry(target)

    def _animate_geometry(self, target: QRect, duration: int = 380) -> None:
        if self._anim is not None:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(target)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._anim.start()

    def switch_mode(self, new_mode: str, animate: bool = True) -> None:
        if self.mode == "widget":
            self.state["settings"]["widgetPos"] = [self.x(), self.y()]
            save_state(self.state)

        self.mode = new_mode
        target = (
            self._widget_target_rect()
            if new_mode == "widget"
            else self._expanded_target_rect()
        )
        if not self.isVisible():
            self.show()
        self.raise_()
        self.activateWindow()

        if animate:
            self._animate_geometry(target, duration=360)
        else:
            self.setGeometry(target)

        self.bridge.modeChanged.emit(new_mode)

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        # 记住用户拖动后的桌面悬浮位置（震动期间不覆盖）
        if self.mode == "widget" and not self._vib_timer.isActive() and self.isVisible():
            self.state["settings"]["widgetPos"] = [self.x(), self.y()]

    def closeEvent(self, event) -> None:
        if not self._quitting:
            event.ignore()
            save_state(self.state)
            self.hide()
        else:
            save_state(self.state)
            event.accept()

    def _init_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        if os.path.exists(ICON_PNG_PATH):
            self.tray.setIcon(QIcon(ICON_PNG_PATH))
        self.tray.setToolTip("拾刻 · 桌面定时备忘 (双击打开)")

        menu = QMenu()
        act_open = QAction("展开主记录面板", self)
        act_open.triggered.connect(lambda: self.switch_mode("expanded", animate=True))
        menu.addAction(act_open)

        act_widget = QAction("切换为桌面悬浮挂件", self)
        act_widget.triggered.connect(lambda: self.switch_mode("widget", animate=True))
        menu.addAction(act_widget)

        act_vib = QAction("⚡ 立即测试窗口震动提醒", self)
        act_vib.triggered.connect(lambda: self.bridge.testAlarm(""))
        menu.addAction(act_vib)

        menu.addSeparator()

        self.act_autostart = QAction("开机自动启动", self)
        self.act_autostart.setCheckable(True)
        self.act_autostart.setChecked(self.state["settings"].get("autostart", False))
        self.act_autostart.triggered.connect(self._toggle_autostart_from_tray)
        menu.addAction(self.act_autostart)

        self.act_top = QAction("窗口桌面置顶", self)
        self.act_top.setCheckable(True)
        self.act_top.setChecked(self.state["settings"].get("alwaysOnTop", True))
        self.act_top.triggered.connect(self._toggle_top_from_tray)
        menu.addAction(self.act_top)

        menu.addSeparator()

        act_quit = QAction("退出拾刻", self)
        act_quit.triggered.connect(self.force_quit)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def sync_tray_checks(self) -> None:
        if hasattr(self, "act_autostart"):
            self.act_autostart.setChecked(bool(self.state["settings"].get("autostart", False)))
        if hasattr(self, "act_top"):
            self.act_top.setChecked(bool(self.state["settings"].get("alwaysOnTop", True)))

    def _toggle_autostart_from_tray(self, checked: bool) -> None:
        self.bridge.updateSettings(json.dumps({"autostart": checked}))

    def _toggle_top_from_tray(self, checked: bool) -> None:
        self.bridge.updateSettings(json.dumps({"alwaysOnTop": checked}))

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            if self.isVisible() and self.mode == "expanded":
                self.switch_mode("widget", animate=True)
            else:
                self.switch_mode("expanded", animate=True)

    @staticmethod
    def format_alarm_display(iso_str: str | None) -> str | None:
        if not iso_str:
            return None
        try:
            dt = datetime.fromisoformat(iso_str)
            now = datetime.now()
            hm = dt.strftime("%H:%M")
            if dt.date() == now.date():
                return f"今天 {hm}"
            if dt.date() == (now + timedelta(days=1)).date():
                return f"明天 {hm}"
            return dt.strftime("%m/%d %H:%M")
        except ValueError:
            return iso_str

    def _check_alarms(self) -> None:
        now = datetime.now()
        changed = False
        for note in self.state["notes"]:
            iso_val = note.get("alarmIso")
            if not iso_val or note.get("fired"):
                continue
            try:
                dt = datetime.fromisoformat(iso_val)
            except ValueError:
                continue
            if now >= dt:
                note["fired"] = True
                changed = True
                self.fire_alarm_visuals(note)
                break
        if changed:
            save_state(self.state)
            self.bridge.push_state()

    def fire_alarm_visuals(self, note: dict[str, Any]) -> None:
        """唤醒窗口、执行物理震动、播放提示音、点亮前端响铃横幅"""
        if not self.isVisible():
            self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()

        play_alarm_sound_async(self.state["settings"].get("soundEnabled", True))
        self.start_vibration()
        self.bridge.alarmTriggered.emit(json.dumps(note, ensure_ascii=False))

    def start_vibration(self) -> None:
        if self._vib_timer.isActive() and self._vib_origin is not None:
            self.move(self._vib_origin)
        self._vib_origin = self.pos()
        self._vib_step = 0
        self._vib_timer.start()

    def stop_vibration(self) -> None:
        if self._vib_timer.isActive():
            self._vib_timer.stop()
        if self._vib_origin is not None:
            self.move(self._vib_origin)
            self._vib_origin = None

    def _on_vibrate_step(self) -> None:
        if self._vib_origin is None:
            self._vib_timer.stop()
            return
        self._vib_step += 1
        if self._vib_step >= self._vib_max_steps:
            self.stop_vibration()
            return

        # Q 弹高频衰减物理窗口震动（前 75% 强劲有力，后 25% 平滑回稳）
        progress = self._vib_step / self._vib_max_steps
        amp = 13.0 if progress < 0.72 else 13.0 * (1.0 - (progress - 0.72) / 0.28)
        dx = int(round(math.sin(self._vib_step * 2.1) * amp))
        dy = int(round(math.cos(self._vib_step * 1.7) * (amp * 0.42)))
        self.move(self._vib_origin.x() + dx, self._vib_origin.y() + dy)

    def force_quit(self) -> None:
        self._quitting = True
        self.stop_vibration()
        save_state(self.state)
        self.tray.hide()
        QApplication.quit()


def main() -> None:
    is_startup = "--startup" in sys.argv
    start_mode = "widget" if ("--widget" in sys.argv or is_startup) else "expanded"

    # 让任务栏显示拾刻自己的图标，而不是 Python 图标
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Shike.DesktopNotes.2")
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    if os.path.exists(ICON_ICO_PATH):
        app.setWindowIcon(QIcon(ICON_ICO_PATH))

    # 打包自检模式：加载界面 → 确认 JS 桥接通 → 把结果写到 %TEMP%\shike_selftest.txt 后退出
    if "--selftest" in sys.argv:
        out_path = os.path.join(os.environ.get("TEMP", BASE_DIR), "shike_selftest.txt")
        window = ShikeWindow(start_mode="expanded")
        window.show()

        def write_result(value: Any) -> None:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(f"{value}")
            window.force_quit()

        def probe_js(ok: bool) -> None:
            if not ok:
                write_result("LOAD_FAILED")
                return
            js = (
                "(function(){return ((typeof bridge !== 'undefined' && bridge) ? 'BRIDGE_OK' : 'NO_BRIDGE') + '|' + "
                "document.getElementById('cap-ratio').textContent;})()"
            )
            QTimer.singleShot(2500, lambda: window.web.page().runJavaScript(js, write_result))

        window.web.loadFinished.connect(probe_js)
        QTimer.singleShot(30000, lambda: write_result("TIMEOUT"))
        sys.exit(app.exec())

    # 单实例检查：如果已经在运行，唤醒已有窗口并直接展开记录面板
    probe = QLocalSocket()
    probe.connectToServer(SINGLE_INSTANCE_KEY)
    if probe.waitForConnected(200):
        probe.write(b"OPEN_EXPANDED")
        probe.flush()
        probe.waitForBytesWritten(200)
        probe.disconnectFromServer()
        sys.exit(0)

    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer()
    server.listen(SINGLE_INSTANCE_KEY)

    window = ShikeWindow(start_mode=start_mode, is_startup_boot=is_startup)

    def on_new_instance() -> None:
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.waitForReadyRead(200)
            conn.close()
        window.switch_mode("expanded", animate=True)

    server.newConnection.connect(on_new_instance)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    # 出错时把详细原因写到 %APPDATA%\Shike\crash.log，方便朋友电脑上排查问题
    _crash_log = os.path.join(DATA_DIR, "crash.log")
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        import faulthandler
        _fh = open(_crash_log, "a", encoding="utf-8")
        faulthandler.enable(file=_fh)
    except Exception:
        pass
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        try:
            with open(_crash_log, "a", encoding="utf-8") as f:
                f.write(f"\n==== {datetime.now().isoformat()} ====\n")
                f.write(traceback.format_exc())
        except OSError:
            pass
        raise
