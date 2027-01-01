"""Host status and controls: load, temperature, volume, brightness, power."""
import os
import pathlib
import re
import shutil
import subprocess
import time

import psutil
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot


def run(*cmd, timeout=3):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


class System(QObject):
    changed = Signal()
    levelsChanged = Signal()
    message = Signal(str)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self._s = {"cpu": 0, "temp": 0, "ram": 0, "disk": 0, "battery": -1, "charging": False, "time": "", "net": ""}
        self._volume, self._brightness, self._muted = -1, -1, False
        self._before_boost = ""
        back = sorted(pathlib.Path("/sys/class/backlight").glob("*")) if os.path.isdir("/sys/class/backlight") else []
        self._backlight = back[0] if back else None
        self._profiles = re.findall(r"^\*?\s*([\w-]+):$", run("powerprofilesctl", "list"), re.M)
        self._profile = run("powerprofilesctl", "get") if self._profiles else ""
        self._tick = QTimer(self, interval=2000)
        self._tick.timeout.connect(self._poll)
        self._tick.start()
        psutil.cpu_percent()
        self._poll()
        self.readLevels()

    def _poll(self):
        s = {"cpu": round(psutil.cpu_percent()), "ram": round(psutil.virtual_memory().percent),
             "disk": round(psutil.disk_usage(str(pathlib.Path.home())).free / 1e9),
             "time": time.strftime("%H:%M"), "temp": 0, "battery": -1, "charging": False, "net": ""}
        temps = getattr(psutil, "sensors_temperatures", dict)()
        for name in ("coretemp", "k10temp", "cpu_thermal", "acpitz"):
            if temps.get(name):
                s["temp"] = round(max(t.current for t in temps[name]))
                break
        b = psutil.sensors_battery()
        if b:
            s["battery"], s["charging"] = round(b.percent), bool(b.power_plugged)
        up = [n for n, x in psutil.net_if_stats().items() if x.isup and not n.startswith(("lo", "docker", "veth", "br-"))]
        s["net"] = "Online" if up else "Offline"
        if s != self._s:
            self._s = s
            self.changed.emit()

    stats = Property("QVariantMap", lambda s: s._s, notify=changed)
    volume = Property(int, lambda s: s._volume, notify=levelsChanged)
    muted = Property(bool, lambda s: s._muted, notify=levelsChanged)
    brightness = Property(int, lambda s: s._brightness, notify=levelsChanged)
    powerProfiles = Property("QStringList", lambda s: s._profiles, constant=True)
    powerProfile = Property(str, lambda s: s._profile, notify=levelsChanged)

    @Slot()
    def readLevels(self):
        m = re.search(r"([\d.]+)", run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"))
        if m:
            self._volume = round(float(m[1]) * 100)
        else:
            m = re.search(r"(\d+)%", run("pactl", "get-sink-volume", "@DEFAULT_SINK@"))
            self._volume = int(m[1]) if m else -1
        if self._backlight:
            try:
                cur, top = (int((self._backlight / f).read_text()) for f in ("brightness", "max_brightness"))
                self._brightness = round(cur * 100 / top)
            except (OSError, ValueError):
                self._brightness = -1
        self.levelsChanged.emit()

    @Slot(int)
    def setVolume(self, v):
        self._volume = v
        if shutil.which("wpctl"):
            subprocess.Popen(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%"])
        elif shutil.which("pactl"):
            subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{v}%"])
        self.levelsChanged.emit()

    @Slot(int)
    def setBrightness(self, v):
        if not self._backlight:
            return
        self._brightness = max(5, v)  # never fully dark
        top = int((self._backlight / "max_brightness").read_text())
        subprocess.Popen(["busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto",
                          "org.freedesktop.login1.Session", "SetBrightness", "ssu", "backlight",
                          self._backlight.name, str(top * self._brightness // 100)])
        self.levelsChanged.emit()

    @Slot(str)
    def setPowerProfile(self, name):
        if name in self._profiles:
            run("powerprofilesctl", "set", name)
            self._profile = run("powerprofilesctl", "get")
            self.levelsChanged.emit()

    def boost(self, on):
        """Performance profile while a game runs, then back to what it was."""
        if on and "performance" in self._profiles and self._profile != "performance":
            self._before_boost = self._profile
            self.setPowerProfile("performance")
        elif not on and self._before_boost:
            self.setPowerProfile(self._before_boost)
            self._before_boost = ""

    @Slot(str)
    def power(self, what):
        if what in ("suspend", "reboot", "poweroff"):
            subprocess.Popen(["systemctl", what])


class Rules(QObject):
    """Switch mode while a chosen program is running, then switch back."""
    changed = Signal()

    def __init__(self, store, device, library):
        super().__init__()
        self.store, self.device, self.library = store, device, library
        self._active = None
        self._back = 0
        self._tick = QTimer(self, interval=2500)
        self._tick.timeout.connect(self._poll)
        self._tick.start()

    rules = Property("QVariantList", lambda s: s.store["rules"], notify=changed)
    active = Property(str, lambda s: s._active or "", notify=changed)

    @Slot(str, int)
    def add(self, process, slot):
        process = process.strip().lower()
        if process:
            self.store["rules"] = [r for r in self.store["rules"] if r["process"] != process] + [
                {"process": process, "slot": slot}]
            self.changed.emit()

    @Slot(str)
    def remove(self, process):
        self.store["rules"] = [r for r in self.store["rules"] if r["process"] != process]
        self.changed.emit()

    def _poll(self):
        rules = self.store["rules"]
        if not rules and not self._active or self.device.status != "ready" or self.library.running:
            return
        names = {(x.info["name"] or "").lower() for x in psutil.process_iter(["name"])}
        hit = next((r for r in rules if r["process"] in names or r["process"] + ".exe" in names), None)
        if hit and self._active != hit["process"]:
            if not self._active:
                self._back = self.device.mode
            self._active = hit["process"]
            self.device.setMode(hit["slot"])
            self.changed.emit()
        elif not hit and self._active:
            self._active = None
            self.device.setMode(self._back)
            self.changed.emit()
