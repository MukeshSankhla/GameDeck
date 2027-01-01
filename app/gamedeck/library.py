"""Games, launching, play time."""
import os
import pathlib
import shlex
import shutil
import threading
import time
import zlib

from PySide6.QtCore import Property, QObject, QProcess, QProcessEnvironment, QUrl, Signal, Slot

from . import pcsx2


class Library(QObject):
    changed = Signal()
    runningChanged = Signal()
    emulatorChanged = Signal()
    message = Signal(str)
    _bg = Signal(str, object)

    def __init__(self, store, device, system):
        super().__init__()
        self.store, self.device, self.system = store, device, system
        self._games, self._busy, self._running, self._install = [], False, "", -1.0
        self._index = None
        self._cmd, self._bios = None, []
        self._proc = None
        self._started = 0.0
        self._return_slot = None
        self._bg.connect(self._on_bg)
        self.refreshEmulator()
        self.rescan()

    # ------------------------------------------------------------ properties
    games = Property("QVariantList", lambda s: s._games, notify=changed)
    busy = Property(bool, lambda s: s._busy, notify=changed)
    running = Property(str, lambda s: s._running, notify=runningChanged)
    installProgress = Property(float, lambda s: s._install, notify=emulatorChanged)
    emulator = Property(str, lambda s: " ".join(s._cmd) if s._cmd else "", notify=emulatorChanged)
    bios = Property("QStringList", lambda s: s._bios, notify=emulatorChanged)
    biosFolder = Property(str, lambda s: str(pcsx2.config_dir(s._cmd) / "bios"), notify=emulatorChanged)
    folders = Property("QStringList", lambda s: s.store["game_dirs"], notify=changed)
    defaults = Property("QVariantMap", lambda s: s.store["emulator"], notify=changed)

    @Property("QVariantList", notify=changed)
    def launchers(self):
        found = []
        if shutil.which("steam"):
            found.append({"name": "Steam", "command": "steam steam://open/bigpicture", "slot": 1, "fixed": True})
        return found + [{**x, "fixed": False} for x in self.store["launchers"]]

    # ------------------------------------------------------------ scanning
    @Slot()
    def refreshEmulator(self):
        self._cmd = pcsx2.find_emulator(self.store["emulator_path"])
        self._bios = pcsx2.find_bios(pcsx2.config_dir(self._cmd) / "bios")
        self.emulatorChanged.emit()

    @Slot()
    def rescan(self):
        if self._busy:
            return
        self._busy = True
        self.changed.emit()
        threading.Thread(target=self._scan, daemon=True).start()

    def _index_path(self):
        """GameIndex.yaml from the installed emulator; AppImages are unpacked once."""
        local = pcsx2.DATA / "GameIndex.yaml"
        if local.exists():
            return local
        flat = "app/" + pcsx2.FLATPAK + "/current/active/files/bin/resources/GameIndex.yaml"
        for p in ("/usr/share/PCSX2/resources/GameIndex.yaml", "/usr/lib/PCSX2/resources/GameIndex.yaml",
                  "/var/lib/flatpak/" + flat, str(pcsx2.HOME / ".local/share/flatpak" / flat)):
            if os.path.exists(p):
                return p
        if self._cmd and self._cmd[0].lower().endswith(".appimage"):
            import subprocess
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                # The path must be exact: this AppImage runtime does not match wildcards across folders
                subprocess.run([self._cmd[0], "--appimage-extract", "usr/bin/resources/GameIndex.yaml"], cwd=tmp,
                               timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                hit = next(pathlib.Path(tmp).rglob("GameIndex.yaml"), None)
                if hit:
                    local.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(hit, local)
                    return local
        return None

    def _scan(self):
        try:
            games = pcsx2.scan(self.store["game_dirs"])
            need = any("serial" not in self.store["games"].get(g["path"], {}) for g in games)
            if need and not (self._index and self._index.by_name):
                path = self._index_path()
                self._index = pcsx2.GameIndex(path) if path else None
            serials = {}
            for g in games:
                known = self.store["games"].get(g["path"], {}).get("serial")
                if not known:
                    known = pcsx2.iso_serial(g["path"]) if g["format"] in ("ISO", "BIN", "IMG") else ""
                    known = known or (self._index.serial(g["title"], g["region"]) if self._index else "")
                serials[g["path"]] = known
            self._bg.emit("scan", (games, serials))
        except Exception as e:  # a bad folder must not leave the library stuck on "busy"
            self._bg.emit("scan_failed", str(e))

    def _cover(self, g):
        base = pathlib.Path(g["path"])
        names = [base.with_suffix(x) for x in (".jpg", ".png")]
        names.append(self.store.root / "covers" / f"{zlib.crc32(g['path'].encode()):08x}.jpg")
        hit = next((n for n in names if n.exists()), None)
        return QUrl.fromLocalFile(str(hit)).toString() + f"?{int(hit.stat().st_mtime)}" if hit else ""

    def _rebuild(self, games=None):
        out = []
        for g in games if games is not None else self._games:
            r = self.store.game(g["path"])
            out.append({**g, "serial": r.get("serial", ""), "seconds": r["seconds"], "last": r["last"],
                        "favourite": r["favourite"], "settings": r["settings"], "cover": self._cover(g),
                        "title": r.get("title") or g["title"]})
        # Most recently played first, then favourites, then by name
        out.sort(key=lambda g: (-g["last"], not g["favourite"], g["title"].lower()))
        self._games = out
        self.changed.emit()

    def _on_bg(self, kind, v):
        if kind == "scan":
            games, serials = v
            for path, serial in serials.items():
                if serial:
                    self.store.game(path)["serial"] = serial
            self._busy = False
            self.store.save()
            self._rebuild(games)
        elif kind == "scan_failed":
            self._busy = False
            self.changed.emit()
            self.message.emit("Could not read the game folders. " + v)
        elif kind == "progress":
            self._install = v
            self.emulatorChanged.emit()
        elif kind == "installed":
            self._install = -1.0
            self.refreshEmulator()
            self.rescan()
            self.message.emit(v)
        elif kind == "cover":
            self._rebuild()
            self.message.emit(v)

    # ------------------------------------------------------------ editing
    def _record(self, path):
        return self.store.game(path)

    @Slot(str)
    def toggleFavourite(self, path):
        r = self._record(path)
        r["favourite"] = not r["favourite"]
        self.store.save()
        self._rebuild()

    @Slot(str, str)
    def rename(self, path, title):
        self._record(path)["title"] = title.strip()
        self.store.save()
        self._rebuild()

    @Slot(str, str, "QVariant")
    def setGameSetting(self, path, key, value):
        """Per-game override; an empty path edits the defaults. None clears an override."""
        target = self._record(path)["settings"] if path else self.store["emulator"]
        if value is None:
            target.pop(key, None)
        else:
            target[key] = value
        self.store.save()
        self._rebuild()

    @Slot(str)
    def addFolder(self, url):
        d = QUrl(url).toLocalFile() if url.startswith("file:") else url.strip()
        if not os.path.isdir(os.path.expanduser(d)):
            self.message.emit("That folder does not exist")
            return
        if d not in self.store["game_dirs"]:
            self.store["game_dirs"] = self.store["game_dirs"] + [d]
        self.rescan()

    @Slot(str)
    def removeFolder(self, d):
        self.store["game_dirs"] = [x for x in self.store["game_dirs"] if x != d]
        self.rescan()

    @Slot(str, str, int)
    def addLauncher(self, name, command, slot):
        if not name.strip() or not command.strip():
            self.message.emit("A launcher needs a name and a command")
            return
        self.store["launchers"] = self.store["launchers"] + [
            {"name": name.strip(), "command": command.strip(), "slot": slot}]
        self.changed.emit()

    @Slot(str)
    def removeLauncher(self, name):
        self.store["launchers"] = [x for x in self.store["launchers"] if x["name"] != name]
        self.changed.emit()

    @Slot(str, result="QVariantList")
    def states(self, path):
        serial = self._record(path).get("serial", "")
        return pcsx2.save_states(pcsx2.config_dir(self._cmd), serial, self.store.root / "shots")

    @Slot(str)
    def fetchCover(self, path):
        serial = self._record(path).get("serial")
        if not serial:
            self.message.emit("This disc's serial is unknown, so no cover can be matched")
            return
        target = self.store.root / "covers" / f"{zlib.crc32(path.encode()):08x}.jpg"

        def work():
            try:
                pcsx2.fetch_cover(serial, target)
                self._bg.emit("cover", "Cover added")
            except Exception as e:
                self._bg.emit("cover", f"No cover found for {serial} ({e})")
        threading.Thread(target=work, daemon=True).start()

    @Slot()
    def installEmulator(self):
        if self._install >= 0:
            return
        self._bg.emit("progress", 0.0)

        def work():
            try:
                pcsx2.install(lambda f: self._bg.emit("progress", f))
                self._bg.emit("installed", "PCSX2 installed")
            except Exception as e:
                self._bg.emit("installed", f"Install failed. {e}")
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ playing
    @Slot(str, str)
    def play(self, path, state=""):
        if self._running:
            self.message.emit("Something is already running")
            return
        self.refreshEmulator()
        if not self._cmd:
            self.message.emit("Install PCSX2 first, under System")
            return
        if not self._bios:
            self.message.emit("PCSX2 needs a PS2 BIOS, see System")
            return
        settings = {**self.store["emulator"], **self._record(path)["settings"]}
        positional = self.store["ps2_by_position"]
        try:
            pcsx2.write_config(pcsx2.config_dir(self._cmd), self._bios, settings, positional)
        except OSError as e:
            self.message.emit(f"Could not write the PCSX2 settings. {e}")
            return
        mapping = pcsx2.sdl_mapping(positional)
        program, args = pcsx2.launch_command(self._cmd, mapping, self.store["game_dirs"], path, state)
        self._start(program, args, path, self.store["ps2_slot"], {"SDL_GAMECONTROLLERCONFIG": mapping})

    @Slot(str, str, int)
    def launch(self, name, command, slot):
        if self._running:
            self.message.emit("Something is already running")
            return
        try:
            parts = shlex.split(command)
        except ValueError:
            parts = []
        if parts:
            self._start(parts[0], parts[1:], "app:" + name, slot, {})

    def _start(self, program, args, key, slot, extra_env):
        env = QProcessEnvironment.systemEnvironment()
        for k, v in extra_env.items():
            env.insert(k, v)
        for k in ("QT_QPA_PLATFORM", "QT_QUICK_CONTROLS_STYLE"):
            env.remove(k)
        proc = QProcess(self)
        proc.setProcessEnvironment(env)
        proc.setStandardOutputFile(str(self.store.root / "last-run.log"))
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.finished.connect(lambda code, _s: self._ended(code))
        proc.errorOccurred.connect(lambda e: self._ended(-1)
                                   if e == QProcess.ProcessError.FailedToStart else None)
        self._proc, self._running, self._started = proc, key, time.time()
        self._return_slot = None
        if slot >= 0 and self.device.status == "ready" and slot != self.device.mode:
            self._return_slot = self.device.mode
            self.device.setMode(slot)
        if self.store["boost"]:
            self.system.boost(True)
        self.runningChanged.emit()
        proc.start(program, args)

    def _ended(self, code):
        if not self._running:
            return
        key, played = self._running, time.time() - self._started
        self._running = ""
        self.runningChanged.emit()
        self.system.boost(False)
        if self._return_slot is not None:
            self.device.setMode(self._return_slot)
        if not key.startswith("app:") and played > 20:
            r = self._record(key)
            r["seconds"] += int(played)
            r["last"] = int(time.time())
            r["serial"] = pcsx2.logged_serial(pcsx2.config_dir(self._cmd), key) or r.get("serial", "")
            self.store.save()
        if code and played < 20:
            self.message.emit(f"It closed right away (code {code}). See {self.store.root / 'last-run.log'}")
        self._rebuild()

    @Slot()
    def stop(self):
        if self._proc and not pcsx2.stop(self._proc.processId()):
            self._proc.terminate()

    def shutdown(self):
        """Quitting closes what was started here, then restores the mode and power profile."""
        if self._running:
            self.stop()
            if not self._proc.waitForFinished(4000):
                self._proc.kill()
                self._proc.waitForFinished(1000)
            self._ended(0)  # does nothing if the finished signal already arrived
