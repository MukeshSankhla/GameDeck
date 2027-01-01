"""Controller state for the UI. A worker thread owns the serial port."""
import copy
import queue
import threading
import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from . import flasher, protocol as p
from .link import FakePort, Link, LinkError, find_port


class Device(QObject):
    changed = Signal()
    modeChanged = Signal()
    profileChanged = Signal()
    inputChanged = Signal()
    macrosChanged = Signal()
    optionsChanged = Signal()
    testingChanged = Signal()
    message = Signal(str)
    _event = Signal(str, object)

    def __init__(self, store, demo=False):
        super().__init__()
        self.store, self.demo = store, demo
        self._status, self._fw, self._mode, self._edit = "searching", "", 0, 0
        self._profiles = [p.default_profile(i) for i in range(4)]
        self._macros = copy.deepcopy(p.DEFAULT_MACROS)
        self._options = dict(p.DEFAULT_GLOBALS)
        self._buttons, self._axes = 0, [0, 0, 0, 0]
        self._testing = False
        self._want_telemetry = False
        self._test_idle = 0.0
        self._b_since = 0.0
        self._jobs = queue.Queue()
        self._stop = threading.Event()
        self._event.connect(self._on_event)
        self._save_timer = QTimer(self, singleShot=True, interval=700)
        self._save_timer.timeout.connect(self._save_profile)
        self._dirty = set()
        self._live_timer = QTimer(self, singleShot=True, interval=90)
        self._live_timer.timeout.connect(self._live_profile)
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def shutdown(self):
        self._save_profile()
        self._jobs.put(lambda link: link.hold(False) if self._testing else None)
        self._stop.set()
        self._thread.join(3)

    # ------------------------------------------------------------ worker thread
    def _emit(self, kind, value=None):
        self._event.emit(kind, value)

    def _push(self, line):
        v = line.split()
        try:
            if v[0] == "M":
                self._emit("mode", int(v[1]))
            elif len(v) == 6:
                self._emit("input", (int(v[1], 16), [int(x) for x in v[2:6]]))
        except ValueError:
            pass

    def _open(self):
        if self.demo:
            return FakePort(), None
        import serial
        name = find_port()
        if not name:
            return None, None
        return serial.Serial(name, 115200, timeout=0.02, write_timeout=1, exclusive=True), name

    def _run(self):
        last_status = None

        def status(s, fw=""):
            nonlocal last_status
            if (s, fw) != last_status:
                last_status = (s, fw)
                self._emit("status", (s, fw))

        while not self._stop.is_set():
            port = name = None
            try:
                port, name = self._open()
                if not port:
                    status("missing")
                    self._drain_offline(None)
                    self._stop.wait(1.5)
                    continue
                link = Link(port, self._push)
                try:
                    info = link.info()
                except LinkError:
                    try:
                        info = link.info()
                    except LinkError:
                        info = None
                sizes = (p.PROFILE_SIZE, p.MACRO_SIZE, p.GLOBALS_SIZE)
                if not info or info["proto"] != p.PROTO_VERSION or info["sizes"] != sizes:
                    status("outdated", info["fw"] if info else "5 or older")
                    port.close()
                    self._drain_offline(name)
                    self._stop.wait(4)
                    continue
                self._emit("loaded", {
                    "profiles": [link.read_profile(i) for i in range(4)],
                    "macros": [link.read_macro(i) for i in range(4)],
                    "options": link.read_globals()})
                self._emit("mode", info["mode"])
                status("ready", info["fw"])
                self._serve(link, port, name)
            except (OSError, LinkError, ValueError, IndexError) as e:
                denied = getattr(e, "errno", None) == 13 or "Permission" in str(e)
                status("denied" if denied else "missing")
                self._stop.wait(1.5)
            finally:
                if port:
                    try:
                        port.close()
                    except OSError:
                        pass

    def _drain_offline(self, name):
        """With no working link only a firmware flash can run."""
        while True:
            try:
                job = self._jobs.get_nowait()
            except queue.Empty:
                return
            if job == "flash":
                self._flash(name)

    def _flash(self, name):
        if not name:
            self._emit("flash", "No controller found")
            return
        try:
            flasher.flash(name, lambda s: self._emit("flash", s))
            self._emit("flash", "Firmware updated")
        except Exception as e:  # shown to the user; the worker must survive
            self._emit("flash", f"Update failed. {e}")

    def _serve(self, link, port, name):
        keepalive = 0.0
        tele_on = held = False
        while not self._stop.is_set() or not self._jobs.empty():
            try:
                job = self._jobs.get_nowait()
            except queue.Empty:
                job = None
            if job == "flash":
                port.close()
                self._flash(name)
                return
            if job:
                try:
                    job(link)
                except LinkError as e:
                    self._emit("error", str(e))
                    link.info()  # raises if the controller is really gone
            now = time.monotonic()
            if now - keepalive > 2 or tele_on != self._want_telemetry or held != self._testing:
                keepalive = now
                if self._want_telemetry or tele_on:
                    tele_on = self._want_telemetry
                    link.telemetry(tele_on)
                if self._testing or held:
                    held = self._testing
                    link.hold(held)
                if not tele_on and not held:
                    link.info()
            for s in link.pump(0.01 if tele_on else 0.05):
                if s.startswith("M "):
                    self._push(s)

    # ------------------------------------------------------------ main thread
    def _on_event(self, kind, v):
        if kind == "status":
            self._status, self._fw = v
            if self._status != "ready":
                self._buttons, self._axes = 0, [0, 0, 0, 0]
                self._set_testing(False)
                self.inputChanged.emit()
            self.changed.emit()
        elif kind == "mode":
            if v != self._mode:
                self._mode = v
                self.modeChanged.emit()
        elif kind == "input":
            if (self._buttons, self._axes) != v:
                moved = self._buttons != v[0]
                self._buttons, self._axes = v
                self.inputChanged.emit()
                if moved:
                    self._test_idle = time.monotonic()
            self._check_test_exit()
        elif kind == "loaded":
            self._profiles, self._macros, self._options = v["profiles"], v["macros"], v["options"]
            self._dirty.clear()
            self.profileChanged.emit()
            self.macrosChanged.emit()
            self.optionsChanged.emit()
        elif kind == "flash":
            self.message.emit(v)
        elif kind == "error":
            self.message.emit(v)

    def _check_test_exit(self):
        """Testing mutes the pad, so there must always be a way out without a mouse."""
        if not self._testing:
            return
        now = time.monotonic()
        if self._buttons & 1 << p.BUTTON_INDEX["B"]:
            self._b_since = self._b_since or now
            if now - self._b_since > 1.2:
                self._set_testing(False)
        else:
            self._b_since = 0
        if now - self._test_idle > 45:
            self._set_testing(False)

    def _set_testing(self, on):
        if on != self._testing:
            self._testing, self._b_since, self._test_idle = on, 0, time.monotonic()
            self.testingChanged.emit()

    status = Property(str, lambda s: s._status, notify=changed)
    firmware = Property(str, lambda s: s._fw, notify=changed)
    mode = Property(int, lambda s: s._mode, notify=modeChanged)
    buttons = Property(int, lambda s: s._buttons, notify=inputChanged)
    axes = Property("QVariantList", lambda s: s._axes, notify=inputChanged)
    editSlot = Property(int, lambda s: s._edit, notify=profileChanged)
    macros = Property("QVariantList", lambda s: s._macros, notify=macrosChanged)
    options = Property("QVariantMap", lambda s: s._options, notify=optionsChanged)
    testing = Property(bool, lambda s: s._testing, lambda s, v: s._set_testing(v), notify=testingChanged)

    @Property("QVariantMap", notify=profileChanged)
    def profile(self):
        return self._profiles[self._edit]

    def want_telemetry(self, on):
        self._want_telemetry = on

    def profile_of(self, slot):
        return self._profiles[slot]

    def _job(self, fn):
        if self._status == "ready":
            self._jobs.put(fn)
        else:
            self.message.emit("Controller is not connected")

    @Slot(int)
    def setMode(self, slot):
        if 0 <= slot < 4:
            self._job(lambda link: link.set_mode(slot))

    @Slot(int)
    def edit(self, slot):
        self._live_timer.stop()
        self._save_profile()
        self._edit = slot
        self.profileChanged.emit()

    def _touch(self):
        self._dirty.add(self._edit)
        self.profileChanged.emit()
        self._live_timer.start()
        self._save_timer.start()

    def _live_profile(self):
        """Feel slider changes immediately without wearing the EEPROM."""
        if self._edit == self._mode and self._edit in self._dirty and self._status == "ready":
            slot, prof = self._edit, copy.deepcopy(self._profiles[self._edit])
            self._jobs.put(lambda link: link.write_profile(slot, prof, False))

    def _save_profile(self):
        self._save_timer.stop()
        for slot in list(self._dirty):
            self._dirty.discard(slot)
            prof = copy.deepcopy(self._profiles[slot])
            self._job(lambda link, s=slot, x=prof: link.write_profile(s, x, True))

    @Slot(int, str, "QVariant")
    def setStick(self, i, field, value):
        s = self._profiles[self._edit]["sticks"][i]
        if field.startswith("dir"):
            s["dirs"][int(field[3:])] = int(value)
        else:
            s[field] = int(value)
        self._touch()

    @Slot(int, str, int)
    def setButton(self, i, field, value):
        self._profiles[self._edit]["buttons"][i][field] = value
        self._touch()

    @Slot(int, str, int)
    def setChord(self, i, field, value):
        self._profiles[self._edit]["chords"][i][field] = value
        self._touch()

    @Slot(str, int)
    def setTiming(self, field, value):
        self._profiles[self._edit][field] = value
        self._touch()

    def load_profile(self, prof):
        self._profiles[self._edit] = p.unpack_profile(p.pack_profile(prof))  # validates and clamps
        self._touch()

    @Slot()
    def swapSticks(self):
        self.load_profile(p.swap_sticks(self._profiles[self._edit]))

    @Slot()
    def resetProfile(self):
        self.load_profile(p.default_profile(self._edit))

    @Slot(int)
    def copyFrom(self, slot):
        self.load_profile(copy.deepcopy(self._profiles[slot]))

    @Slot(str, "QVariant")
    def setOption(self, field, value):
        cur = self._options[field]
        self._options[field] = bool(value) if isinstance(cur, bool) else int(value)
        self._push_options()

    @Slot(int, int)
    def setSensitivity(self, slot, level):
        self._options["sens"][slot] = level
        self._push_options()

    def _push_options(self):
        self.optionsChanged.emit()
        g = copy.deepcopy(self._options)
        self._job(lambda link: link.write_globals(g))

    @Slot(int, "QVariantList")
    def setMacro(self, i, steps):
        self._macros[i] = [{"act": int(s["act"]), "wait": int(s["wait"])} for s in steps[:8]]
        self.macrosChanged.emit()
        data = copy.deepcopy(self._macros[i])
        self._job(lambda link: link.write_macro(i, data))

    def _reload(self, link):
        self._emit("loaded", {"profiles": [link.read_profile(i) for i in range(4)],
                              "macros": [link.read_macro(i) for i in range(4)], "options": link.read_globals()})

    @Slot(bool)
    def calibrate(self, on):
        def job(link):
            link.calibrate(on)
            self._emit("loaded", {"profiles": self._profiles, "macros": self._macros,
                                  "options": link.read_globals()})
            self._emit("error", "Stick centres saved" if on else "Centres are measured at every start again")
        self._job(job)

    @Slot()
    def factoryReset(self):
        def job(link):
            link.factory_reset()
            self._reload(link)
            self._emit("error", "Controller restored to factory settings")
        self._dirty.clear()
        self._job(job)

    @Slot()
    def updateFirmware(self):
        if self.demo:
            self.message.emit("Demo controller has no firmware to update")
            return
        self._jobs.put("flash")
