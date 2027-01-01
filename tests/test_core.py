"""Run with: python -m unittest discover tests   (no hardware or display needed)"""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
from gamedeck import pcsx2, protocol as p  # noqa: E402
from gamedeck.link import FakePort, Link  # noqa: E402


class Protocol(unittest.TestCase):
    def test_round_trips(self):
        for prof in p.DEFAULT_PROFILES:
            self.assertEqual(p.unpack_profile(p.pack_profile(prof)), prof)
        self.assertEqual(p.unpack_globals(p.pack_globals(p.DEFAULT_GLOBALS)), p.DEFAULT_GLOBALS)

    def test_firmware_defaults_in_sync(self):
        text = (pathlib.Path(__file__).parent.parent / "firmware/gamedeck/defaults.h").read_text()
        for prof in p.DEFAULT_PROFILES:
            row = ", ".join(f"0x{b:02X}" for b in p.pack_profile(prof)[:16])
            self.assertIn(row, text)

    def test_swap_sticks(self):
        for i in range(4):
            d = p.default_profile(i)
            s = p.swap_sticks(d)
            self.assertEqual(s["sticks"], d["sticks"][::-1])
            self.assertEqual((s["buttons"][12], s["buttons"][13]), (d["buttons"][13], d["buttons"][12]))
            self.assertEqual(s["buttons"][:12], d["buttons"][:12])
            self.assertEqual(p.swap_sticks(s), d)
        self.assertEqual([p.ROLES[s["role"]] for s in p.default_profile(0)["sticks"]], ["scroll", "mouse"])
        d["chords"][1] = {"a": 12, "b": 0, "act": 5}
        self.assertEqual(p.swap_sticks(d)["chords"][1]["a"], 13)

    def test_ps2_layout(self):
        b = p.default_profile(3)
        pad = {n: p.act(p.PAD, i) for i, n in enumerate(p.PAD_NAMES)}
        self.assertEqual([b["buttons"][12], b["buttons"][13]],
                         [{"tap": pad["L3"], "hold": 0, "double": 0}, {"tap": pad["R3"], "hold": 0, "double": 0}])
        self.assertEqual({c["act"] for c in b["chords"][:3]}, {pad["Start"], pad["Select"], pad["Guide"]})
        self.assertFalse(any({c["a"], c["b"]} == {12, 13} for c in b["chords"]))

    def test_link(self):
        link = Link(FakePort(), lambda s: None)
        self.assertEqual(link.info()["sizes"], (148, 24, 20))
        prof = p.default_profile(2)
        prof["buttons"][4]["tap"] = p.act(p.KEY, 4, p.CTRL)
        link.write_profile(3, prof, True)
        self.assertEqual(link.read_profile(3), prof)
        steps = [{"act": 0x1004, "wait": 100}]
        link.write_macro(1, steps)
        self.assertEqual(link.read_macro(1), steps)
        g = dict(p.DEFAULT_GLOBALS, debounce=9)
        link.write_globals(g)
        self.assertEqual(link.read_globals()["debounce"], 9)


class Pcsx2(unittest.TestCase):
    def test_titles(self):
        self.assertEqual(pcsx2.clean_title("God of War II (USA)"), ("God of War II", "USA"))
        self.assertEqual(pcsx2.clean_title("Warriors, The (Europe) (En,Fr)"), ("The Warriors", "Europe"))

    def test_ini_keeps_repeats_and_unknown_lines(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "inis/PCSX2.ini"
            f.parent.mkdir()
            f.write_text("[GameList]\nRecursivePaths = /a\nRecursivePaths = /b\n\n[UI]\nTheme = dark\n")
            s = dict(renderer="vulkan", scale=2, aspect="16:9", preset="fast", widescreen=True, fast_boot=True,
                     show_fps=True, vsync=False)
            pcsx2.write_config(pathlib.Path(d), ["bios.bin"], s, True)
            pcsx2.write_config(pathlib.Path(d), ["bios.bin"], s, True)
            t = f.read_text()
            self.assertIn("RecursivePaths = /a\nRecursivePaths = /b", t)
            self.assertIn("Theme = dark", t)
            self.assertEqual(t.count("Cross = "), 1)
            self.assertEqual(t.count("[Pad1]"), 1)
            self.assertEqual(pcsx2.Ini(f).get("EmuCore/GS", "Renderer"), "14")

    def test_flatpak_is_preferred_and_gets_the_game_folders(self):
        from unittest import mock
        with mock.patch.object(pcsx2, "flatpak_installed", return_value=True):
            self.assertEqual(pcsx2.find_emulator(""), ["flatpak", "run", pcsx2.FLATPAK])
        with tempfile.TemporaryDirectory() as d:
            game = d + "/g.chd"
            prog, args = pcsx2.launch_command(["flatpak", "run", pcsx2.FLATPAK], "MAP", [d], game, "/s.p2s")
            self.assertEqual(prog, "flatpak")
            app = args.index(pcsx2.FLATPAK)
            self.assertEqual(args[0], "run")
            if ":" not in os.path.abspath(d):  # Flatpak cannot take a colon in a path (only a Windows drive has one)
                self.assertLess(args.index(f"--filesystem={os.path.abspath(d)}:ro"), app)  # options come before the app id
            self.assertLess(args.index("--env=SDL_GAMECONTROLLERCONFIG=MAP"), app)
            self.assertEqual(args[app + 1:], ["-batch", "-fullscreen", "-statefile", "/s.p2s", "--", game])
            self.assertEqual(pcsx2.launch_command(["/x.AppImage"], "MAP", [d], game),
                             ("/x.AppImage", ["-batch", "-fullscreen", "--", game]))

    @unittest.skipIf(os.name == "nt", "needs a POSIX shell")
    def test_stop_reaches_the_program_inside_a_wrapper(self):
        import shutil
        import subprocess
        import time
        import psutil
        with tempfile.TemporaryDirectory() as d:
            real = d + "/pcsx2-real"
            shutil.copy2(sys.executable, real)
            wrapper = subprocess.Popen(["/bin/sh", "-c", f'"{real}" -c "import time; time.sleep(20)"; exit 0'])
            time.sleep(0.5)
            kids = psutil.Process(wrapper.pid).children(recursive=True)
            self.assertTrue(pcsx2.stop(wrapper.pid))
            self.assertEqual(wrapper.wait(3), 0)
            self.assertFalse(any(k.is_running() for k in kids))
            self.assertFalse(pcsx2.stop(wrapper.pid))

    def test_sdl_guid(self):
        for line in pcsx2.sdl_mapping(True).splitlines():
            self.assertRegex(line, r"^[0-9a-f]{32},GameDeck,a:b1")

    def test_serial_comes_from_the_log(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = pathlib.Path(d)
            self.assertEqual(pcsx2.logged_serial(cfg, "/g/Call of Duty 3.chd"), "")
            (cfg / "logs").mkdir()
            (cfg / "logs/emulog.txt").write_text(
                "[    0.8428] Disc changed to Call of Duty 3.chd.\n[    0.8428]   Serial: SLUS-21426\n")
            self.assertEqual(pcsx2.logged_serial(cfg, "/g/Call of Duty 3.chd"), "SLUS-21426")
            self.assertEqual(pcsx2.logged_serial(cfg, "/g/Other.chd"), "")

    def test_index(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "i.yaml"
            f.write_text('SCES-54206:\n  name: "God of War II"\nSCUS-97481:\n  name: "God of War II"\n')
            self.assertEqual(pcsx2.GameIndex(f).serial("God of War II", "USA"), "SCUS-97481")


if __name__ == "__main__":
    unittest.main()
