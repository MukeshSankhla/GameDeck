"""Turns the gamepad into key presses for the app's own window.

In modes where the D-pad already types arrow keys Qt sees real key events. In
gamepad modes the same events are made from controller telemetry, so the app is
usable from the deck in every mode. Moving the focus itself happens in Nav.qml.
"""
import time

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QKeyEvent

from . import protocol as p


class Navigator(QObject):
    def __init__(self, window, device):
        super().__init__(window)
        self.window, self.device = window, device
        self._held, self._next = None, 0.0
        self._last = 0
        self._armed = False
        window.activeChanged.connect(self._active)
        device.inputChanged.connect(self._input)
        self._repeat = QTimer(self, interval=40)
        self._repeat.timeout.connect(self._tick)
        self._active()

    def _active(self):
        on = self.window.isActive()
        self.device.want_telemetry(on)
        self._armed = False  # ignore whatever is already held when focus arrives
        if not on:
            self._held = None
            self._repeat.stop()

    # ------------------------------------------------------------ gamepad
    def _emulate(self):
        """Only when the active profile does not already send keys."""
        d = self.device
        up = d.profile_of(d.mode)["buttons"][p.BUTTON_INDEX["Up"]]["tap"]
        return d.status == "ready" and not d.testing and up >> 12 == p.HAT

    def _input(self):
        bits, axes = self.device.buttons, self.device.axes
        new, self._last = bits & ~self._last, bits
        if not self.window.isActive() or not self._emulate():
            self._held = None
            return
        if not self._armed:
            self._armed = bits == 0
            return

        def down(name, b=None):
            return (bits if b is None else b) >> p.BUTTON_INDEX[name] & 1
        for name, key in (("A", Qt.Key.Key_Return), ("B", Qt.Key.Key_Escape), ("L", Qt.Key.Key_PageUp),
                          ("R", Qt.Key.Key_PageDown)):
            if down(name, new):
                self._send(key)
        roles = [s["role"] for s in self.device.profile_of(self.device.mode)["sticks"]]
        move = p.ROLES.index("pad_left")
        i = roles.index(move) * 2 if move in roles else 0  # the stick that moves in games moves here too
        x, y = axes[i], axes[i + 1]
        key = (Qt.Key.Key_Up if down("Up") or y < -260 and abs(y) > abs(x) else
               Qt.Key.Key_Down if down("Down") or y > 260 and abs(y) > abs(x) else
               Qt.Key.Key_Left if down("Left") or x < -260 else
               Qt.Key.Key_Right if down("Right") or x > 260 else None)
        if key != self._held:
            self._held = key
            if key:
                self._send(key)
                self._next = time.monotonic() + 0.38
                self._repeat.start()
            else:
                self._repeat.stop()

    def _tick(self):
        if self._held and time.monotonic() >= self._next:
            self._next = time.monotonic() + 0.09
            self._send(self._held)

    def _send(self, key):
        for t in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            event = QKeyEvent(t, key, Qt.KeyboardModifier.NoModifier)
            QCoreApplication.sendEvent(self.window, event)
