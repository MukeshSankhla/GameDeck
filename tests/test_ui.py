"""Drives the real interface against the simulated controller."""
import os
import pathlib
import sys
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
try:
    from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow  # noqa: F401  (gives the window its real type)
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    raise unittest.SkipTest("PySide6 is not installed")
from gamedeck import main as m, protocol as p  # noqa: E402
from gamedeck.link import Link  # noqa: E402


class Ui(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.tmp = tempfile.TemporaryDirectory()
        games = pathlib.Path(cls.tmp.name) / "games"
        games.mkdir()
        for n in ("Alpha (USA).iso", "Beta (Europe).iso"):
            with open(games / n, "wb") as f:
                f.truncate(21 * 2**20)
        cls.store = m.Store(pathlib.Path(cls.tmp.name) / "cfg")
        cls.store["game_dirs"] = [str(games)]
        cls.deck = m.Device(cls.store, demo=True)
        cls.ports = []
        opened = cls.deck._open
        cls.deck._open = lambda: (cls.ports.append(opened()), cls.ports[-1])[1]
        cls.sys = m.System(cls.store)
        cls.lib = m.Library(cls.store, cls.deck, cls.sys)
        cls.rules = m.Rules(cls.store, cls.deck, cls.lib)
        cls.ui = m.App(cls.store, cls.deck)
        cls.engine = QQmlApplicationEngine()
        cls.warnings = []
        cls.engine.warnings.connect(lambda ws: cls.warnings.extend(w.toString() for w in ws))
        ctx = cls.engine.rootContext()
        for k, v in {"Ui": cls.ui, "Deck": cls.deck, "Sys": cls.sys, "Lib": cls.lib, "Rules": cls.rules,
                     "startHidden": False, "startWindowed": True}.items():
            ctx.setContextProperty(k, v)
        cls.engine.load(QUrl.fromLocalFile(str(m.HERE / "qml/Main.qml")))
        cls.win = cls.engine.rootObjects()[0]
        cls.nav = m.Navigator(cls.win, cls.deck)
        cls.deck.start()
        cls.win.requestActivate()
        cls.wait(lambda: cls.deck.status == "ready" and len(cls.lib.games) == 2 and cls.win.isActive())

    @classmethod
    def tearDownClass(cls):
        cls.deck.shutdown()
        del cls.engine
        cls.tmp.cleanup()

    @classmethod
    def wait(cls, cond, secs=4):
        end = time.monotonic() + secs
        while not cond():
            if time.monotonic() > end:
                raise AssertionError("timed out")
            QTest.qWait(15)

    @property
    def port(self):
        return self.ports[-1][0]

    def key(self, *keys):
        for k in keys:
            QTest.keyClick(self.win, k)
        QTest.qWait(20)

    def focus_text(self):
        return self.win.property("focusLabel")

    def test_1_arrows_move_focus(self):
        self.win.setProperty("page", 0)
        play = next(c for c in self.win.findChildren(QObject)
                    if c.metaObject().className().startswith("PlayPage"))
        QMetaObject.invokeMethod(play, "focusFirst")
        self.assertEqual(self.focus_text(), "Play")
        self.key(Qt.Key.Key_Right)
        self.assertEqual(self.focus_text(), "Options")
        self.key(Qt.Key.Key_Left, Qt.Key.Key_Down)
        self.assertNotEqual(self.focus_text(), "Play")

    def test_1b_top_bar_is_reachable(self):
        self.win.setProperty("page", 0)
        seen = set()
        for k in [Qt.Key.Key_Up] * 4 + [Qt.Key.Key_Right] * 9:
            self.key(k)
            seen.add(self.focus_text())
        self.assertLessEqual({"Minimize", "Quit"}, seen)

    def test_2_pages_and_sheets(self):
        self.key(Qt.Key.Key_PageDown)
        self.assertEqual(self.win.property("page"), 1)
        self.key(Qt.Key.Key_PageDown)
        self.assertEqual(self.win.property("page"), 2)
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(self.win.property("page"), 0)

    def test_3_edit_is_saved_to_controller(self):
        self.deck.edit(3)
        self.deck.setButton(4, "tap", p.act(p.KEY, p.K["a"], p.CTRL))
        self.deck.setStick(0, "speed", 90)
        want = self.deck.profile_of(3)
        self.wait(lambda: p.unpack_profile(self.port.profiles[3]) == want)

    def test_3b_presets(self):
        self.ui.savePreset("Mine")
        mine = self.deck.profile_of(3)
        for i, (_, prof) in enumerate(p.PRESETS):
            self.ui.loadPreset(i)
            self.assertEqual(self.deck.profile_of(3), prof)
        self.ui.loadPreset(len(p.PRESETS))
        self.assertEqual(self.deck.profile_of(3), mine)
        self.ui.deletePreset(len(p.PRESETS))
        self.assertEqual(self.store["presets"], [])

    def test_4_mode_switch(self):
        self.deck.setMode(1)
        self.wait(lambda: self.deck.mode == 1 and self.port.mode == 1)

    def test_5_gamepad_navigation(self):
        self.win.setProperty("page", 0)
        self.wait(lambda: self.deck.mode == 1)
        self.port.pressed = 0
        QTest.qWait(150)
        self.port.pressed = 1 << p.BUTTON_INDEX["R"]  # right shoulder = next page
        self.wait(lambda: self.win.property("page") == 1)
        self.port.pressed = 0

    def test_6_test_mode_has_a_way_out(self):
        self.deck.testing = True
        QTest.qWait(150)
        self.port.pressed = 1 << p.BUTTON_INDEX["B"]
        self.wait(lambda: not self.deck.testing, 5)
        self.port.pressed = 0

    def test_7_options_and_macros(self):
        self.deck.setOption("debounce", 11)
        self.deck.setMacro(2, [{"act": 0x1004, "wait": 50}])
        self.wait(lambda: p.unpack_globals(self.port.globals)["debounce"] == 11)
        self.wait(lambda: p.unpack_macro(self.port.macros[2]) == [{"act": 0x1004, "wait": 50}])

    def test_8_play_explains_missing_emulator(self):
        said = []
        self.ui.notify.connect(said.append)
        self.lib.message.connect(said.append)
        self.lib.refreshEmulator = lambda: None
        self.lib._cmd = None
        self.lib.play(self.lib.games[0]["path"], "")
        self.assertIn("PCSX2", said[0])

    def test_8a_quitting_restores_the_mode(self):
        self.deck.setMode(0)
        self.wait(lambda: self.deck.mode == 0)
        self.lib._start(sys.executable, ["-c", "import time; time.sleep(20)"], "app:test", 2, {})
        self.wait(lambda: self.deck.mode == 2)
        self.lib.shutdown()
        self.wait(lambda: self.deck.mode == 0)
        self.assertEqual(self.lib.running, "")

    def test_8b_navigation_survives_heavy_use(self):
        """Walking live items from Python used to segfault within seconds."""
        self.win.setProperty("page", 0)
        k, end = Qt.Key, time.monotonic() + 3
        while time.monotonic() < end:
            for key in (k.Key_PageDown, k.Key_Down, k.Key_Right, k.Key_Down, k.Key_Up):
                self.nav._send(key)
            QTest.qWait(1)
        self.assertTrue(self.win.property("focusUsable"))

    def test_8c_open_sheet_keeps_focus(self):
        sheet = next(c for c in self.win.findChildren(QObject) if c.property("title") == "Combos and timing")
        QMetaObject.invokeMethod(sheet, "show")
        self.assertEqual(self.focus_text(), "Close")
        self.key(Qt.Key.Key_Down)
        self.assertNotEqual(self.focus_text(), "Close")
        self.key(*[Qt.Key.Key_Up] * 12)
        self.assertEqual(self.focus_text(), "Close")
        self.key(Qt.Key.Key_Escape)
        self.assertFalse(sheet.property("open"))

    def test_9_no_qml_warnings(self):
        self.assertEqual(self.warnings, [])


if __name__ == "__main__":
    unittest.main()
