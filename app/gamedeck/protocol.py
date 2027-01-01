"""Wire format shared with the firmware (firmware/gamedeck/types.h).

Profiles are plain JSON-friendly dicts in the app and packed structs on the
device. Keep both sides in step and bump PROTO_VERSION on any layout change.
"""
import copy
import struct

PROTO_VERSION = 1
SLOTS = ["Ubuntu", "Steam", "Keyboard game", "PS2"]

# Firmware button order
BUTTONS = ["R", "ZR", "L", "ZL", "A", "B", "X", "Y", "Up", "Right", "Down", "Left", "RS", "LS"]
BUTTON_INDEX = {b: i for i, b in enumerate(BUTTONS)}

NONE, KEY, MOUSE, WHEEL, PAD, HAT, CONSUMER, SYSTEM, MACRO, TKEY, TMOUSE, TPAD = range(12)
CTRL, SHIFT, ALT, SUPER = 1, 2, 4, 8

ROLES = ["none", "mouse", "scroll", "keys", "pad_left", "pad_right"]


def act(kind, value=0, mods=0):
    if kind in (KEY, TKEY):
        return kind << 12 | (mods & 15) << 8 | value & 0xFF
    return kind << 12 | value & 0xFFF


# ---------------------------------------------------------------- action catalogue
_USAGE = {chr(97 + i): 4 + i for i in range(26)}
_USAGE.update({str((i + 1) % 10): 30 + i for i in range(10)})
_NAMED = {
    "Enter": 40, "Esc": 41, "Backspace": 42, "Tab": 43, "Space": 44, "-": 45, "=": 46, "[": 47, "]": 48,
    "\\": 49, ";": 51, "'": 52, "`": 53, ",": 54, ".": 55, "/": 56, "Caps Lock": 57,
    **{f"F{i}": 57 + i for i in range(1, 13)},
    "Print Screen": 70, "Scroll Lock": 71, "Pause": 72, "Insert": 73, "Home": 74, "Page Up": 75,
    "Delete": 76, "End": 77, "Page Down": 78, "→": 79, "←": 80, "↓": 81, "↑": 82,
}
KEY_NAMES = {v: k.upper() if len(k) == 1 else k for k, v in {**_USAGE, **_NAMED}.items()}
K = {**_USAGE, **_NAMED}

MOUSE_NAMES = {1: "Left click", 2: "Right click", 4: "Middle click"}
WHEEL_NAMES = {1: "Scroll up", 2: "Scroll down"}
PAD_NAMES = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "Select", "Start", "L3", "R3", "Guide"]
HAT_NAMES = ["D-pad up", "D-pad right", "D-pad down", "D-pad left"]
CONSUMER_NAMES = {
    0xE9: "Volume up", 0xEA: "Volume down", 0xE2: "Mute", 0xCD: "Play / pause", 0xB5: "Next track",
    0xB6: "Previous track", 0x6F: "Brightness up", 0x70: "Brightness down", 0x223: "Browser home",
}
SYSTEM_NAMES = {0: "Next mode", 1: "Previous mode", 2: "Cycle sensitivity", 16: "Ubuntu mode",
                17: "Steam mode", 18: "Keyboard mode", 19: "PS2 mode"}
MOD_NAMES = [(CTRL, "Ctrl"), (SHIFT, "Shift"), (ALT, "Alt"), (SUPER, "Super")]


def describe(a, macro_names=None):
    """Short human label for an action."""
    kind, v = a >> 12, a & 0xFFF
    if kind in (KEY, TKEY):
        parts = [n for bit, n in MOD_NAMES if v >> 8 & bit]
        if v & 0xFF:
            parts.append(KEY_NAMES.get(v & 0xFF, f"Key {v & 0xFF}"))
        text = "+".join(parts) or "None"
    elif kind in (MOUSE, TMOUSE):
        text = MOUSE_NAMES.get(v, "Mouse")
    elif kind == WHEEL:
        text = WHEEL_NAMES.get(v, "Scroll")
    elif kind in (PAD, TPAD):
        text = "Pad " + PAD_NAMES[v] if v < len(PAD_NAMES) else "Pad"
    elif kind == HAT:
        text = HAT_NAMES[v & 3]
    elif kind == CONSUMER:
        text = CONSUMER_NAMES.get(v, f"Media {v:#x}")
    elif kind == SYSTEM:
        text = SYSTEM_NAMES.get(v, "System")
    elif kind == MACRO:
        names = macro_names or []
        text = names[v] if v < len(names) else f"Macro {v + 1}"
    else:
        return "None"
    return "Turbo " + text if kind in (TKEY, TMOUSE, TPAD) else text


def catalogue():
    """Groups for the action picker: [{name, items: [{label, value}]}]."""
    def group(name, items):
        return {"name": name, "items": [{"label": l, "value": v} for l, v in items]}
    return [
        group("Gamepad", [(n, act(PAD, i)) for i, n in enumerate(PAD_NAMES)] +
              [(n, act(HAT, i)) for i, n in enumerate(HAT_NAMES)]),
        group("Keyboard", [(KEY_NAMES[u], act(KEY, u)) for u in KEY_NAMES] +
              [(n, act(KEY, 0, bit)) for bit, n in MOD_NAMES]),
        group("Mouse", [(n, act(MOUSE, v)) for v, n in MOUSE_NAMES.items()] +
              [(n, act(WHEEL, v)) for v, n in WHEEL_NAMES.items()]),
        group("Media", [(n, act(CONSUMER, v)) for v, n in CONSUMER_NAMES.items()]),
        group("System", [(n, act(SYSTEM, v)) for v, n in SYSTEM_NAMES.items()]),
        group("Macros", [(f"Macro {i + 1}", act(MACRO, i)) for i in range(4)]),
    ]


# ---------------------------------------------------------------- packing
_STICK = struct.Struct("<12B4HH")
STICK_FIELDS = ["role", "deadzone", "outer", "linear", "speed", "yscale", "flags", "anti",
                "smoothing", "key_on", "outer_on", "_r"]
PROFILE_SIZE, MACRO_SIZE, GLOBALS_SIZE = 148, 24, 20
# Bits of Globals.flags (GlobalFlag in types.h)
FLAGS = {"led": 1, "stored_centre": 2, "dpad_turned": 4, "sticks_swapped": 8, "left_turned": 16, "right_turned": 32,
         "clicks_swapped": 64}
_GLOBALS = struct.Struct("<6B4B4h2B")


def crc8(data):
    c = 0x5A
    for byte in data:
        c ^= byte
        for _ in range(8):
            c = (c << 1 ^ 0x07) & 0xFF if c & 0x80 else c << 1
    return c


def pack_profile(p):
    out = b""
    for s in p["sticks"]:
        head = [max(0, min(255, int(s.get(f, 0)))) for f in STICK_FIELDS]
        out += _STICK.pack(*head, *s["dirs"], s["outer_act"])
    out += bytes([p["hold_ms"] // 10, p["double_ms"] // 10])
    for b in p["buttons"]:
        out += struct.pack("<3H", b["tap"], b["hold"], b["double"])
    for c in (p["chords"] + [{"a": 0, "b": 0, "act": 0}] * 4)[:4]:
        out += struct.pack("<2BH", c["a"], c["b"], c["act"])
    out += b"\0"
    return out + bytes([crc8(out)])


def unpack_profile(data):
    if len(data) != PROFILE_SIZE:
        raise ValueError("profile size")
    p = {"sticks": [], "buttons": [], "chords": []}
    for i in range(2):
        v = _STICK.unpack_from(data, i * 22)
        s = dict(zip(STICK_FIELDS, v))
        s.pop("_r")
        s["dirs"], s["outer_act"] = list(v[12:16]), v[16]
        p["sticks"].append(s)
    p["hold_ms"], p["double_ms"] = data[44] * 10, data[45] * 10
    for i in range(14):
        t, h, d = struct.unpack_from("<3H", data, 46 + i * 6)
        p["buttons"].append({"tap": t, "hold": h, "double": d})
    for i in range(4):
        a, b, x = struct.unpack_from("<2BH", data, 130 + i * 4)
        p["chords"].append({"a": a, "b": b, "act": x})
    return p


def pack_macro(steps):
    out = b"".join(struct.pack("<HB", s["act"], min(255, s["wait"] // 10)) for s in steps[:8])
    return out.ljust(MACRO_SIZE, b"\0")


def unpack_macro(data):
    steps = [struct.unpack_from("<HB", data, i * 3) for i in range(8)]
    out = []
    for a, w in steps:
        if not a and not w:
            break
        out.append({"act": a, "wait": w * 10})
    return out


def pack_globals(g):
    out = _GLOBALS.pack(0xD7, g["mode"], g["boot_mode"], g["cycle_mask"], g["debounce"],
                        sum(bit for name, bit in FLAGS.items() if g[name]),
                        *g["sens"], *g["centre"], 0, 0)[:-1]
    return out + bytes([crc8(out)])


def unpack_globals(data):
    v = _GLOBALS.unpack(data)
    return {"mode": v[1], "boot_mode": v[2], "cycle_mask": v[3], "debounce": v[4], **{name: bool(v[5] & bit) for name, bit in FLAGS.items()},
            "sens": list(v[6:10]), "centre": list(v[10:14])}


# ---------------------------------------------------------------- factory profiles
def _stick(role, **kw):
    s = dict(role=ROLES.index(role), deadzone=50, outer=230, linear=100, speed=110, yscale=100, flags=0,
             anti=0, smoothing=60, key_on=30, outer_on=85, dirs=[0, 0, 0, 0], outer_act=0)
    s.update(kw)
    return s


def _profile(left, right, buttons, chords=(), hold=300, double=240):
    rows = [{"tap": 0, "hold": 0, "double": 0} for _ in BUTTONS]
    for name, acts in buttons.items():
        acts = acts if isinstance(acts, tuple) else (acts,)
        rows[BUTTON_INDEX[name]] = dict(zip(("tap", "hold", "double"), acts + (0,) * (3 - len(acts))))
    ch = [{"a": BUTTON_INDEX[a], "b": BUTTON_INDEX[b], "act": x} for a, b, x in chords]
    ch += [{"a": 0, "b": 0, "act": 0} for _ in range(4 - len(ch))]
    return {"sticks": [left, right], "hold_ms": hold, "double_ms": double, "buttons": rows, "chords": ch}


def _k(name, mods=0, kind=KEY):
    return act(kind, K[name], mods)


_ARROWS = {"Up": _k("↑"), "Right": _k("→"), "Down": _k("↓"), "Left": _k("←")}
_PADS = {n: act(PAD, i) for i, n in enumerate(PAD_NAMES)}
_STEAM_BUTTONS = {
    "A": _PADS["A"], "B": _PADS["B"], "X": _PADS["X"], "Y": _PADS["Y"], "L": _PADS["LB"], "R": _PADS["RB"],
    "ZL": _PADS["LT"], "ZR": _PADS["RT"], "LS": (_PADS["L3"], _PADS["Select"]),
    "RS": (_PADS["R3"], _PADS["Start"]),
    "Up": act(HAT, 0), "Right": act(HAT, 1), "Down": act(HAT, 2), "Left": act(HAT, 3),
}

def swap_sticks(prof):
    """Exchange what the two sticks do: movement, click and any combo that uses a click."""
    prof = copy.deepcopy(prof)
    left, right = BUTTON_INDEX["LS"], BUTTON_INDEX["RS"]
    other = {left: right, right: left}
    prof["sticks"].reverse()
    b = prof["buttons"]
    b[left], b[right] = b[right], b[left]
    for c in prof["chords"]:
        if {c["a"], c["b"]} != {left, right}:
            c["a"], c["b"] = other.get(c["a"], c["a"]), other.get(c["b"], c["b"])
    return prof


_LAYOUTS = [
    _profile(  # Ubuntu
        _stick("mouse", deadzone=70, linear=15, speed=175),
        _stick("scroll", deadzone=95, speed=100),
        {"L": (act(MOUSE, 2), 0, _k("Esc")), "ZL": (_k("Backspace"), 0, _k("Esc")),
         "R": (act(MOUSE, 1), act(MOUSE, 1), _k("k", SUPER)), "ZR": (_k("Enter"), 0, _k("t", CTRL | ALT)),
         "A": (_k("c", CTRL), act(CONSUMER, 0xE9)), "B": (_k("v", CTRL), act(CONSUMER, 0xEA)),
         "X": (_k("Esc"), _k("F4", ALT)), "Y": (_k("Tab"), _k("Print Screen")),
         "RS": act(KEY, 0, SUPER), "LS": act(MACRO, 0), **_ARROWS}),
    _profile(  # Steam
        _stick("pad_left"), _stick("pad_right"), _STEAM_BUTTONS,
        [("RS", "LS", _PADS["Guide"])], hold=500),
    _profile(  # Keyboard game (Far Cry layout)
        _stick("keys", deadzone=60, dirs=[_k("w"), _k("d"), _k("s"), _k("a")], outer_act=act(KEY, 0, SHIFT)),
        _stick("mouse", deadzone=45, linear=40, speed=110, yscale=80),
        {"L": act(MOUSE, 2), "R": act(MOUSE, 1), "ZL": _k("x"), "ZR": act(WHEEL, 1),
         "Y": _k("Esc"), "X": _k("m"), "A": _k("z"), "B": _k("f"),
         "Up": _k("q"), "Left": _k("r"), "Right": _k("e"), "Down": _k("v"),
         "RS": _k("Space"), "LS": act(KEY, 0, CTRL)},
        [("Up", "Down", act(SYSTEM, 2))]),
    _profile(  # PS2: clicks are plain L3 and R3, so both together reach the game. Start and Select sit on
        # opposite D-pad directions, which a real pad cannot press at once, so no game uses them.
        _stick("pad_left"), _stick("pad_right"), {**_STEAM_BUTTONS, "LS": _PADS["L3"], "RS": _PADS["R3"]},
        [("Left", "Right", _PADS["Start"]), ("Up", "Down", _PADS["Select"]), ("Up", "LS", _PADS["Guide"])]),
    _profile(  # Extra preset: gamepad with mouse aim
        _stick("pad_left"), _stick("mouse", deadzone=45, linear=40, speed=110, yscale=80), _STEAM_BUTTONS,
        [("RS", "LS", _PADS["Guide"])], hold=500),
]
# Written above the usual way round; on this deck the right stick moves and the left one looks.
PRESETS = list(zip(["Ubuntu desktop", "Gamepad", "Keyboard shooter", "PS2", "Gamepad, mouse aim"],
                   [swap_sticks(x) for x in _LAYOUTS]))
DEFAULT_PROFILES = [x for _, x in PRESETS[:4]]
DEFAULT_MACROS = [
    [{"act": act(KEY, 0, SUPER), "wait": 80}, {"act": act(KEY, 0, SUPER), "wait": 0}], [], [], []]
DEFAULT_MACRO_NAMES = ["Show all apps", "Macro 2", "Macro 3", "Macro 4"]
DEFAULT_GLOBALS = {"mode": 0, "boot_mode": 255, "cycle_mask": 15, "debounce": 6, "led": True,
                   "stored_centre": False,
                   # How the parts are mounted in this deck's shell
                   "dpad_turned": True, "sticks_swapped": True, "clicks_swapped": False,
                   "left_turned": False, "right_turned": False,
                   "sens": [1, 1, 1, 1], "centre": [512, 512, 512, 512]}


def default_profile(slot):
    return copy.deepcopy(DEFAULT_PROFILES[slot])
