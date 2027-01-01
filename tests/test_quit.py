"""Starts the whole app with the simulated controller and leaves it the way a person does."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = """
import sys
sys.argv = ["gamedeck", "--demo", "--windowed"]
from gamedeck import main as m
from PySide6.QtCore import QMetaObject, QObject, Qt, QTimer
make = m.Navigator
def navigator(window, device):
    def press(name):
        QMetaObject.invokeMethod(window.findChild(QObject, name), "clicked")

    def leave():
        print("leaving", flush=True)
        if WAY == "close":
            m.STORE["background"] = False
            window.close()
        elif WAY == "bar":
            press("minimizeButton")
            print("minimized", bool(window.windowStates() & Qt.WindowState.WindowMinimized))
            press("quitButton")
        else:
            page = next(c for c in window.findChildren(QObject) if c.metaObject().className().startswith("SystemPage"))
            QMetaObject.invokeMethod(page, "quit")
    QTimer.singleShot(1200, window, leave)
    return make(window, device)
m.Navigator = navigator
keep = m.Store
def store():
    m.STORE = keep()
    return m.STORE
m.Store = store
print("exit", m.main())
"""


class Quit(unittest.TestCase):
    def leaves(self, way):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, GAMEDECK_HOME=home, PYTHONPATH=str(ROOT / "app"), QT_QPA_PLATFORM="offscreen")
            r = subprocess.run([sys.executable, "-c", f"WAY = {way!r}" + SCRIPT], env=env, timeout=15,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertIn("leaving", r.stdout, r.stderr)
        self.assertIn("exit 0", r.stdout, r.stderr)
        self.assertNotIn("Error", r.stderr)
        return r.stdout

    def test_quit_button(self):
        self.leaves("button")

    def test_top_bar_buttons(self):
        self.assertIn("minimized True", self.leaves("bar"))

    def test_closing_window_without_background(self):
        self.leaves("close")


if __name__ == "__main__":
    unittest.main()
