"""Settings on disk. One JSON file, written atomically."""
import json
import os
import pathlib
import tempfile

CONFIG = pathlib.Path(os.environ.get("GAMEDECK_HOME", pathlib.Path.home() / ".config/gamedeck"))

DEFAULTS = {
    "game_dirs": [str(pathlib.Path.home() / "Games/PS2")],
    "launchers": [],
    "games": {},            # path -> per-game record
    "emulator": {"renderer": "auto", "scale": 1, "aspect": "16:9", "preset": "balanced", "widescreen": True,
                 "fast_boot": True, "show_fps": False, "vsync": False},
    "emulator_path": "",
    "ps2_slot": 3,
    "ps2_by_position": True,
    "rules": [],            # {"process": "steam", "slot": 1}
    "macro_names": ["Show all apps", "Macro 2", "Macro 3", "Macro 4"],
    "slot_names": ["Ubuntu", "Steam", "Keyboard", "PS2"],
    "presets": [],          # {"name":, "profile":}
    "shell": "orange",
    "scale": 1.14,
    "fullscreen": True,
    "background": True,
    "boost": True,
}


class Store:
    def __init__(self, root=CONFIG):
        self.root = pathlib.Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "settings.json"
        self.data = json.loads(json.dumps(DEFAULTS))
        try:
            loaded = json.loads(self.path.read_text("utf-8"))
            for k, v in loaded.items():
                if isinstance(self.data.get(k), dict) and isinstance(v, dict):
                    self.data[k].update(v)
                else:
                    self.data[k] = v
        except FileNotFoundError:
            pass
        except (ValueError, OSError):  # keep the damaged file for inspection, start clean
            self.path.replace(self.path.with_suffix(".damaged.json"))

    def __getitem__(self, k):
        return self.data[k]

    def __setitem__(self, k, v):
        self.data[k] = v
        self.save()

    def save(self):
        fd, tmp = tempfile.mkstemp(dir=self.root, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def game(self, path):
        return self.data["games"].setdefault(path, {"seconds": 0, "last": 0, "favourite": False, "settings": {}})
