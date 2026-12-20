"""The kiosk notices a locked session: on KDE, with hypridle, and in device mode."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
#: The kiosk runs on the system's Python: that is where PySide6 is.
PYTHON = "/usr/bin/python3"


def can_run() -> bool:
    return bool(shutil.which("dbus-run-session")) and Path(PYTHON).exists() and subprocess.run(
        [PYTHON, "-c", "import PySide6.QtDBus, PySide6.QtWebSockets"], capture_output=True).returncode == 0


#: A screen locker and the kiosk's bridge, in processes of their own on a bus of
#: their own. argv: the paths ActiveChanged is sent from.
SCRIPT = '''
import subprocess, sys
from PySide6.QtCore import ClassInfo, QCoreApplication, QObject, QSocketNotifier, QTimer, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage

NAME = "org.freedesktop.ScreenSaver"

@ClassInfo({"D-Bus Interface": NAME})
class Locker(QObject):
    active = False
    @Slot(result=bool)
    def GetActive(self):
        return self.active

def locker(paths):
    bus, me = QDBusConnection.sessionBus(), Locker()
    for path in ("/ScreenSaver", "/org/freedesktop/ScreenSaver"):
        bus.registerObject(path, me, QDBusConnection.RegisterOption.ExportAllSlots)
    assert bus.registerService(NAME)
    print("ready", flush=True)
    def change():
        me.active = sys.stdin.readline().strip() == "lock"
        for path in paths:
            signal = QDBusMessage.createSignal(path, NAME, "ActiveChanged")
            signal.setArguments([me.active])
            bus.send(signal)
    orders = QSocketNotifier(sys.stdin.fileno(), QSocketNotifier.Type.Read)
    orders.activated.connect(change)
    app.exec()

def kiosk(paths):
    from bridge import Bridge
    other = subprocess.Popen([sys.executable, __file__, "locker", *paths], text=True,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert other.stdout.readline() == "ready\\n"
    bridge, seen = Bridge(url="ws://127.0.0.1:9/ws"), []
    seen.append(bridge.locked)
    bridge.lockChanged.connect(lambda: seen.append(bridge.locked))
    def say(word):
        other.stdin.write(word + "\\n")
        other.stdin.flush()
    QTimer.singleShot(100, lambda: say("lock"))
    QTimer.singleShot(700, lambda: say("unlock"))
    QTimer.singleShot(1300, app.quit)
    app.exec()
    other.kill()
    print("seen", *seen)

app = QCoreApplication(sys.argv)
{"locker": locker, "kiosk": kiosk}[sys.argv[1]](sys.argv[2:])
'''


@pytest.mark.skipif(not can_run(), reason="needs dbus-run-session and the system's PySide6")
@pytest.mark.parametrize("paths", [
    pytest.param(["/ScreenSaver"], id="kde"),
    pytest.param(["/org/freedesktop/ScreenSaver"], id="hypridle"),
    pytest.param(["/ScreenSaver", "/org/freedesktop/ScreenSaver"], id="both"),
])
def test_lock_and_unlock_are_noticed_once(tmp_path, paths):
    script = tmp_path / "lock_signal.py"
    script.write_text(SCRIPT)
    env = {**os.environ, "PYTHONPATH": str(ROOT / 'shell/qml_kiosk'), "QT_QPA_PLATFORM": "offscreen"}
    run = subprocess.run(["dbus-run-session", "--", PYTHON, str(script), "kiosk", *paths],
                         env=env, capture_output=True, text=True, timeout=30)
    assert "seen False True False" in run.stdout, run.stdout + run.stderr


#: The kiosk's bridge, and the file that device mode's lock watcher keeps while the
#: session is locked. Every step waits for the one before. argv: "locked" to start so.
FILE_SCRIPT = '''
import os, pathlib, sys
from PySide6.QtCore import QCoreApplication, QTimer

from bridge import Bridge

app = QCoreApplication(sys.argv)
file = pathlib.Path(os.environ["XDG_RUNTIME_DIR"], "edge-device", "locked")
if "locked" in sys.argv:
    file.parent.mkdir()
    file.touch()
bridge = Bridge(url="ws://127.0.0.1:9/ws")
seen = [bridge.locked]

def changed():
    seen.append(bridge.locked)
    if bridge.locked:
        file.unlink()
    else:
        app.quit()

bridge.lockChanged.connect(changed)
QTimer.singleShot(0, file.unlink if bridge.locked else file.touch)
QTimer.singleShot(10_000, app.quit)
app.exec()
print("seen", *seen)
'''


@pytest.mark.skipif(not can_run(), reason="needs dbus-run-session and the system's PySide6")
@pytest.mark.parametrize(("start", "expected"), [
    pytest.param([], "seen False True False", id="locks"),
    pytest.param(["locked"], "seen True False", id="starts locked"),
])
def test_device_modes_lock_file_is_followed(tmp_path, start, expected):
    script = tmp_path / "lock_file.py"
    script.write_text(FILE_SCRIPT)
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    env = {**os.environ, "PYTHONPATH": str(ROOT / "shell/qml_kiosk"), "QT_QPA_PLATFORM": "offscreen",
           "XDG_RUNTIME_DIR": str(runtime)}
    run = subprocess.run(["dbus-run-session", "--", PYTHON, str(script), *start],
                         env=env, capture_output=True, text=True, timeout=30)
    assert expected in run.stdout, run.stdout + run.stderr
