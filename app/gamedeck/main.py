import json
import os
import pathlib
import sys

from PySide6.QtCore import Property, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow  # noqa: F401  (gives the window its real type)
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import protocol as p
from .device import Device
from .library import Library
from .navigation import Navigator
from .store import Store
from .system import Rules, System

HERE = pathlib.Path(__file__).resolve().parent
AUTOSTART = pathlib.Path.home() / ".config/autostart/gamedeck.desktop"
UI_KEYS = ("shell", "scale", "fullscreen", "background", "boost", "ps2_slot", "ps2_by_position")


class App(QObject):
    """Small helpers and preferences that do not belong to one subsystem."""
    changed = Signal()
    notify = Signal(str)

    def __init__(self, store, device):
        super().__init__()
        self.store, self.device = store, device
        self._catalogue = p.catalogue()

    prefs = Property("QVariantMap", lambda s: {k: s.store[k] for k in UI_KEYS}, notify=changed)
    slotNames = Property("QStringList", lambda s: s.store["slot_names"], notify=changed)
    macroNames = Property("QStringList", lambda s: s.store["macro_names"], notify=changed)
    catalogue = Property("QVariantList", lambda s: s._catalogue, constant=True)
    buttonNames = Property("QStringList", lambda s: p.BUTTONS, constant=True)
    autostart = Property(bool, lambda s: AUTOSTART.exists(), notify=changed)

    @Property("QVariantList", notify=changed)
    def presets(self):
        built = [{"name": n, "builtin": True} for n, _ in p.PRESETS]
        return built + [{"name": x["name"], "builtin": False} for x in self.store["presets"]]

    @Slot(int, result=str)
    def describe(self, action):
        return p.describe(action, self.store["macro_names"])

    @Slot(int, int, result=int)
    def withMods(self, action, mods):
        return p.act(action >> 12, action & 0xFF, mods) if action >> 12 in (p.KEY, p.TKEY) else action

    @Slot(int, bool, result=int)
    def withTurbo(self, action, on):
        base = {p.KEY: p.TKEY, p.MOUSE: p.TMOUSE, p.PAD: p.TPAD}
        kinds = base if on else {v: k for k, v in base.items()}
        return kinds.get(action >> 12, action >> 12) << 12 | action & 0xFFF

    @Slot(str, "QVariant")
    def setPref(self, key, value):
        if key in UI_KEYS:
            self.store[key] = type(self.store[key])(value)
            self.changed.emit()

    @Slot(int, str)
    def renameMacro(self, i, name):
        names = list(self.store["macro_names"])
        names[i] = name.strip() or f"Macro {i + 1}"
        self.store["macro_names"] = names
        self.changed.emit()

    @Slot(int, str)
    def renameSlot(self, i, name):
        names = list(self.store["slot_names"])
        names[i] = name.strip()[:14] or p.SLOTS[i]
        self.store["slot_names"] = names
        self.changed.emit()

    @Slot(str)
    def savePreset(self, name):
        name = name.strip()
        if name:
            self.store["presets"] = [x for x in self.store["presets"] if x["name"] != name] + [
                {"name": name, "profile": json.loads(json.dumps(self.device.profile_of(self.device._edit)))}]
            self.changed.emit()
            self.notify.emit(f"Saved preset {name}")

    @Slot(int)
    def loadPreset(self, i):
        built = len(p.PRESETS)
        prof = p.PRESETS[i][1] if i < built else self.store["presets"][i - built]["profile"]
        self.device.load_profile(json.loads(json.dumps(prof)))

    @Slot(int)
    def deletePreset(self, i):
        keep = list(self.store["presets"])
        del keep[i - len(p.PRESETS)]
        self.store["presets"] = keep
        self.changed.emit()

    @Slot()
    def exportProfiles(self):
        target = pathlib.Path.home() / "gamedeck-profiles.json"
        d = self.device
        target.write_text(json.dumps({"gamedeck": 1, "profiles": d._profiles, "macros": d._macros,
                                      "macro_names": self.store["macro_names"], "presets": self.store["presets"]},
                                     indent=1), "utf-8")
        self.notify.emit(f"Exported to {target}")

    @Slot()
    def importProfiles(self):
        source = pathlib.Path.home() / "gamedeck-profiles.json"
        try:
            data = json.loads(source.read_text("utf-8"))
            profiles = [p.unpack_profile(p.pack_profile(x)) for x in data["profiles"]]
            macros = [p.unpack_macro(p.pack_macro(m)) for m in data["macros"]]
            if len(profiles) != 4 or len(macros) != 4:
                raise ValueError("wrong number of profiles")
        except FileNotFoundError:
            self.notify.emit(f"Put the exported file at {source} first")
            return
        except Exception as e:
            self.notify.emit(f"That file could not be read. {e}")
            return
        self.store["presets"] = data.get("presets", [])
        self.store["macro_names"] = data.get("macro_names", self.store["macro_names"])
        d, back = self.device, self.device._edit
        for i in range(4):
            d.edit(i)
            d.load_profile(profiles[i])
            d.setMacro(i, macros[i])
        d.edit(back)
        self.changed.emit()
        self.notify.emit("Profiles imported")

    @Slot(bool)
    def setAutostart(self, on):
        if on:
            AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
            AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=GameDeck\n"
                                 f"Exec={pathlib.Path.home()}/.local/bin/gamedeck --hidden\nIcon=gamedeck\n")
        else:
            AUTOSTART.unlink(missing_ok=True)
        self.changed.emit()


def main():
    args = sys.argv[1:]
    demo = "--demo" in args
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("GameDeck")
    app.setDesktopFileName("gamedeck")
    app.setWindowIcon(QIcon(str(HERE / "icon.svg")))

    # One instance: a second start just raises the first window
    name = f"gamedeck-demo-{os.getpid()}" if demo else "gamedeck"  # demos may run side by side
    probe = QLocalSocket()
    probe.connectToServer(name)
    if probe.waitForConnected(200):
        probe.write(b"show")
        probe.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(name)
    server = QLocalServer()
    server.listen(name)

    families = set(QFontDatabase.families())
    family = next((f for f in ("Ubuntu Sans", "Ubuntu", "Noto Sans", "Segoe UI") if f in families), None)
    if family:
        app.setFont(QFont(family))

    store = Store()
    device = Device(store, demo)
    system = System(store)
    library = Library(store, device, system)
    rules = Rules(store, device, library)
    ui = App(store, device)
    for source in (device, system, library):
        source.message.connect(ui.notify)

    engine = QQmlApplicationEngine()
    ctx = engine.rootContext()
    for k, v in {"Ui": ui, "Deck": device, "Sys": system, "Lib": library, "Rules": rules}.items():
        ctx.setContextProperty(k, v)
    ctx.setContextProperty("startHidden", "--hidden" in args)
    ctx.setContextProperty("startWindowed", "--windowed" in args)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml/Main.qml")))
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]
    window.navigator = Navigator(window, device)

    minimized = [False]

    def minimize():
        minimized[0] = True
        # Add to the state instead of replacing it, so the window comes back full screen
        window.setWindowStates(window.windowStates() | Qt.WindowState.WindowMinimized)

    def active():
        if window.isActive():
            minimized[0] = False
    window.activeChanged.connect(active)

    def show():
        if minimized[0]:  # Wayland does not let a window un-minimize itself, but it may open again
            minimized[0] = False
            window.hide()
        window.showFullScreen() if store["fullscreen"] and "--windowed" not in args else window.show()
        window.raise_()
        window.requestActivate()

    def leave():
        # exit(), not quit(): quit() first asks every window to close and gives up if one objects
        QTimer.singleShot(0, lambda: app.exit(0))

    def incoming():
        c = server.nextPendingConnection()
        c.readyRead.connect(show)
        c.disconnected.connect(c.deleteLater)
    server.newConnection.connect(incoming)

    tray = None
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray = QSystemTrayIcon(app.windowIcon(), app)
        menu = QMenu()
        menu.addAction("Open GameDeck", show)
        menu.addSeparator()
        for i in range(4):
            menu.addAction(store["slot_names"][i] + " mode", lambda i=i: device.setMode(i))
        menu.addSeparator()
        menu.addAction("Quit", leave)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda r: show() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        tray.show()
    app.setQuitOnLastWindowClosed(False)
    window.quitApp.connect(leave)
    window.minimizeApp.connect(minimize)

    device.start()
    if "--size" in args:
        window.resize(*map(int, args[args.index("--size") + 1].split("x")))
    if "--shots" in args:  # render every page for visual checks, then quit
        from .shots import capture
        QTimer.singleShot(1500, lambda: capture(window, pathlib.Path(args[args.index("--shots") + 1]), app))
    code = app.exec()
    library.shutdown()
    device.shutdown()
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
