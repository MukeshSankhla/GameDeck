"""PCSX2 integration: discovery, configuration, save states, covers, game index."""
import json
import os
import pathlib
import re
import shutil
import urllib.request
import zipfile

HOME = pathlib.Path.home()
DATA = pathlib.Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "gamedeck"
EXTENSIONS = {".iso", ".chd", ".cso", ".zso", ".gz", ".bin", ".mdf", ".nrg", ".img"}
REPO_API = "https://api.github.com/repos/PCSX2/pcsx2/releases/latest"
COVERS = "https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/default/{}.jpg"
FLATPAK = "net.pcsx2.PCSX2"

# Speed hacks per preset. EE cycle skipping trades accuracy for speed on weak CPUs.
PRESETS = {
    "accurate": {"EECycleRate": 0, "EECycleSkip": 0, "vuThread": "false"},
    "balanced": {"EECycleRate": 0, "EECycleSkip": 0, "vuThread": "true"},
    "fast": {"EECycleRate": -1, "EECycleSkip": 1, "vuThread": "true"},
    "fastest": {"EECycleRate": -2, "EECycleSkip": 2, "vuThread": "true"},
}
RENDERERS = {"auto": -1, "vulkan": 14, "opengl": 12, "software": 13}


# ------------------------------------------------------------------ discovery
def flatpak_installed():
    if not shutil.which("flatpak"):
        return False
    return any((base / "app" / FLATPAK).exists() for base in (HOME / ".local/share/flatpak", pathlib.Path("/var/lib/flatpak")))


def find_emulator(override=""):
    """Command list that starts PCSX2, or None. A path set by the user wins, then the Flatpak."""
    if override and os.access(override, os.X_OK):
        return [override]
    if flatpak_installed():
        return ["flatpak", "run", FLATPAK]
    for name in ("pcsx2-qt", "pcsx2", "PCSX2"):
        if shutil.which(name):
            return [shutil.which(name)]
    for d in (DATA, HOME / "Applications", HOME / "AppImages", HOME / "Downloads", HOME / "Desktop", HOME, pathlib.Path("/opt")):
        try:
            hits = sorted(x for x in d.iterdir() if re.match(r"(?i)pcsx2.*\.appimage$", x.name))
        except OSError:
            continue
        for x in reversed(hits):
            if os.access(x, os.X_OK):
                return [str(x)]
    return None


def launch_command(cmd, mapping, folders, path, state=""):
    """(program, args) for one game. The Flatpak sandbox cannot see the game folders unless told to,
    so each launch grants read-only access to them, and nothing is changed permanently."""
    cmd = list(cmd)
    if cmd[0] == "flatpak":
        grants = {os.path.dirname(os.path.abspath(path))} | {os.path.abspath(os.path.expanduser(f)) for f in folders}
        grants = [g for g in sorted(grants) if os.path.isdir(g) and ":" not in g and g not in ("/", str(HOME))]
        cmd[2:2] = ["--env=SDL_GAMECONTROLLERCONFIG=" + mapping] + [f"--filesystem={g}:ro" for g in grants]
    return cmd[0], cmd[1:] + ["-batch", "-fullscreen"] + (["-statefile", state] if state else []) + ["--", path]


def config_dir(cmd):
    if cmd and cmd[0] == "flatpak":
        return HOME / ".var/app" / FLATPAK / "config/PCSX2"
    return pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "PCSX2"


def find_bios(folder):
    """PS2 BIOS dumps are 4 MB ROMs with a ROMDIR table near the start."""
    out = []
    try:
        files = sorted(folder.iterdir())
    except OSError:
        return out
    for f in files:
        try:
            if f.is_file() and 2 * 2**20 <= f.stat().st_size <= 8 * 2**20:
                with f.open("rb") as h:
                    if b"ROMDIR" in h.read(512 * 1024):
                        out.append(f.name)
        except OSError:
            continue
    return out


def install(progress):
    """Fetch the newest stable AppImage from the PCSX2 project's GitHub releases."""
    req = urllib.request.Request(REPO_API, headers={"User-Agent": "gamedeck"})
    rel = json.load(urllib.request.urlopen(req, timeout=20))
    asset = next(a for a in rel["assets"] if a["name"].lower().endswith("x64-qt.appimage"))
    DATA.mkdir(parents=True, exist_ok=True)
    target, part = DATA / asset["name"], DATA / "pcsx2.part"
    with urllib.request.urlopen(asset["browser_download_url"], timeout=30) as r, part.open("wb") as f:
        got = 0
        while chunk := r.read(1 << 18):
            f.write(chunk)
            got += len(chunk)
            progress(got / asset["size"])
    if got != asset["size"]:
        raise OSError("Download was incomplete")
    part.chmod(0o755)
    part.replace(target)
    return str(target)


def stop(pid):
    """Ask PCSX2 itself to close. Ending only the Flatpak wrapper would leave the game running."""
    import psutil
    try:
        hits = [c for c in psutil.Process(pid).children(recursive=True) if c.name().lower().startswith("pcsx2")]
        for c in hits:
            c.terminate()
        return bool(hits)
    except psutil.Error:
        return False


# ------------------------------------------------------------------ ini editing
class Ini:
    """Line-preserving editor; PCSX2 repeats keys, which configparser would drop."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        try:
            self.lines = self.path.read_text("utf-8").splitlines()
        except FileNotFoundError:
            self.lines = []

    def _span(self, section):
        start = next((i for i, l in enumerate(self.lines) if l.strip() == f"[{section}]"), None)
        if start is None:
            return None
        end = next((i for i in range(start + 1, len(self.lines)) if self.lines[i].startswith("[")), len(self.lines))
        return start + 1, end

    def get(self, section, key, default=None):
        span = self._span(section)
        for l in self.lines[slice(*span)] if span else []:
            k, eq, v = l.partition("=")
            if eq and k.strip() == key:
                return v.strip()
        return default

    def set(self, section, key, value):
        values = value if isinstance(value, (list, tuple)) else [value]
        new = [f"{key} = {v}" for v in values]
        span = self._span(section)
        if not span:
            self.lines += ["", f"[{section}]", *new]
            return
        a, b = span
        body = self.lines[a:b]
        at = next((i for i, l in enumerate(body) if l.partition("=")[0].strip() == key), None)
        body = [l for l in body if l.partition("=")[0].strip() != key]
        if at is None:
            at = len(body)
            while at and not body[at - 1].strip():
                at -= 1
        self.lines[a:b] = body[:at] + new + body[at:]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".gamedeck.tmp")
        tmp.write_text("\n".join(self.lines) + "\n", "utf-8")
        tmp.replace(self.path)


# ------------------------------------------------------------------ configuration
def sdl_mapping(by_position):
    """Describe the deck to SDL as a standard controller.

    The A button sits on the right and B at the bottom. By position gives the
    PlayStation layout (bottom = Cross); by label makes A = Cross.
    """
    face = "a:b1,b:b0,x:b3,y:b2" if by_position else "a:b0,b:b1,x:b2,y:b3"
    rest = ("back:b8,start:b9,guide:b12,leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,"
            "leftstick:b10,rightstick:b11,dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8,"
            "leftx:a0,lefty:a1,rightx:a2,righty:a3")
    # SDL GUID: bus 3, vendor, product, version, each little endian and padded.
    # Cover both Leonardo vendor ids and the versions Linux may report.
    return "\n".join(f"03000000{vid}{pid}{ver}0000,GameDeck,{face},{rest},platform:Linux,"
                     for vid, pid in (("41230000", "36800000"), ("032a0000", "36800000"))
                     for ver in ("0101", "0001", "1001", "1101"))


def write_config(cfg_dir, bios, s, by_position, pad="SDL-0"):
    ini = Ini(cfg_dir / "inis/PCSX2.ini")
    backup = ini.path.with_name("PCSX2.before-gamedeck.ini")
    if ini.lines and not backup.exists():
        shutil.copy2(ini.path, backup)
    b = lambda v: "true" if v else "false"  # noqa: E731
    ini.set("UI", "SettingsVersion", 1)
    ini.set("UI", "SetupWizardIncomplete", "false")
    ini.set("UI", "ConfirmShutdown", "false")
    if bios and ini.get("Filenames", "BIOS") not in bios:
        ini.set("Filenames", "BIOS", bios[0])
    ini.set("InputSources", "SDL", "true")
    ini.set("InputSources", "Keyboard", "true")
    ini.set("EmuCore", "EnableWideScreenPatches", b(s["widescreen"]))
    ini.set("EmuCore", "EnableFastBoot", b(s["fast_boot"]))
    for k, v in PRESETS[s["preset"]].items():
        ini.set("EmuCore/Speedhacks", k, v)
    gs = "EmuCore/GS"
    ini.set(gs, "Renderer", RENDERERS[s["renderer"]])
    ini.set(gs, "upscale_multiplier", s["scale"])
    ini.set(gs, "AspectRatio", {"4:3": "4:3", "16:9": "16:9", "stretch": "Stretch"}[s["aspect"]])
    ini.set(gs, "VsyncEnable", b(s["vsync"]))
    for k in ("OsdShowFPS", "OsdShowSpeed", "OsdShowCPU", "OsdShowGPU"):
        ini.set(gs, k, b(s["show_fps"]))
    ini.set("Pad1", "Type", "DualShock2")
    binds = {"Cross": f"{pad}/FaceSouth", "Circle": f"{pad}/FaceEast", "Square": f"{pad}/FaceWest",
             "Triangle": f"{pad}/FaceNorth", "Up": f"{pad}/DPadUp", "Right": f"{pad}/DPadRight",
             "Down": f"{pad}/DPadDown", "Left": f"{pad}/DPadLeft", "Select": f"{pad}/Back",
             "Start": f"{pad}/Start", "L1": f"{pad}/LeftShoulder", "R1": f"{pad}/RightShoulder",
             "L2": f"{pad}/+LeftTrigger", "R2": f"{pad}/+RightTrigger", "L3": f"{pad}/LeftStick",
             "R3": f"{pad}/RightStick"}
    for side, axis in (("L", "Left"), ("R", "Right")):
        binds |= {side + "Up": f"{pad}/-{axis}Y", side + "Down": f"{pad}/+{axis}Y",
                  side + "Left": f"{pad}/-{axis}X", side + "Right": f"{pad}/+{axis}X"}
    for k, v in binds.items():
        ini.set("Pad1", k, v)
    ini.set("Hotkeys", "OpenPauseMenu", ["Keyboard/Escape", f"{pad}/Guide"])
    ini.save()


# ------------------------------------------------------------------ library
def clean_title(stem):
    region = re.search(r"\((USA|Europe|Japan|World|Korea|Asia)[^)]*\)", stem, re.I)
    title = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", stem).replace("_", " ").strip(" .-")
    title = re.sub(r"^(.*), (The|A|An)\b", r"\2 \1", title)
    return title or stem, region.group(1) if region else ""


def _norm(s):
    s = re.sub(r"^the | the\b|[^a-z0-9 ]", " ", s.lower().replace("&", " and ").replace("'", ""))
    return " ".join(s.split())


class GameIndex:
    """Serial lookup by title, from the GameIndex.yaml that ships with PCSX2."""

    def __init__(self, path):
        self.by_name = {}
        try:
            serial = None
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if m := re.match(r"^([A-Z]{4}-\d{5}):", line):
                        serial = m.group(1)
                    elif serial and (m := re.match(r'^  name: "?(.*?)"?\s*(?:#.*)?$', line)):
                        self.by_name.setdefault(_norm(m.group(1)), []).append(serial)
                        serial = None
        except OSError:
            pass

    def serial(self, title, region):
        hits = self.by_name.get(_norm(title), [])
        want = {"usa": ("SCUS", "SLUS"), "europe": ("SCES", "SLES"), "japan": ("SLPS", "SLPM", "SCPS")}
        codes = want.get(region.lower(), ())
        return next((s for s in hits if s.startswith(codes)), hits[0] if hits else "") if codes else (hits or [""])[0]


def iso_serial(path):
    """Read SYSTEM.CNF from a plain ISO 9660 image."""
    try:
        with open(path, "rb") as f:
            f.seek(16 * 2048)
            pvd = f.read(2048)
            if pvd[1:6] != b"CD001":
                return ""
            f.seek(int.from_bytes(pvd[158:162], "little") * 2048)
            root = f.read(min(int.from_bytes(pvd[166:170], "little"), 65536))
            i = root.find(b"SYSTEM.CNF")
            if i < 33:
                return ""
            f.seek(int.from_bytes(root[i - 31:i - 27], "little") * 2048)
            m = re.search(rb"([A-Z]{4})[_-](\d{3})\.?(\d{2})", f.read(2048))
            return f"{m[1].decode()}-{m[2].decode()}{m[3].decode()}" if m else ""
    except OSError:
        return ""


def scan(dirs):
    found = {}
    for d in dirs:
        for root, subdirs, files in os.walk(os.path.expanduser(d)):
            subdirs[:] = [x for x in subdirs if not x.startswith(".")]
            for n in files:
                stem, ext = os.path.splitext(n)
                full = os.path.join(root, n)
                if ext.lower() not in EXTENSIONS or full in found:
                    continue
                try:
                    size = os.path.getsize(full)
                except OSError:
                    continue
                if size < 20 * 2**20:
                    continue
                title, region = clean_title(stem)
                found[full] = {"path": full, "title": title, "region": region, "size": size,
                               "format": ext[1:].upper()}
    return sorted(found.values(), key=lambda g: g["title"].lower())


def logged_serial(cfg_dir, game):
    """The disc's real serial, as PCSX2 logged it in its last run. Titles alone can match another region."""
    try:
        log = (cfg_dir / "logs/emulog.txt").read_text("utf-8", "replace")
    except OSError:
        return ""
    at = log.rfind(f"Disc changed to {pathlib.Path(game).name}.")
    m = re.search(r"Serial: ([A-Z]{4}-\d{5})", log[at:at + 300]) if at >= 0 else None
    return m[1] if m else ""


def save_states(cfg_dir, serial, cache):
    """Newest first. PCSX2 embeds a screenshot in each state; extract it once."""
    out = []
    if not serial:
        return out
    for f in (cfg_dir / "sstates").glob(f"{serial} (*).p2s"):
        m = re.search(r"\.(\d+|resume)\.p2s$", f.name)
        if not m:
            continue
        mtime = f.stat().st_mtime
        shot = cache / f"{f.stem}-{int(mtime)}.png"
        if not shot.exists():
            try:
                with zipfile.ZipFile(f) as z:
                    cache.mkdir(parents=True, exist_ok=True)
                    shot.write_bytes(z.read("Screenshot.png"))
            except (KeyError, OSError, zipfile.BadZipFile, NotImplementedError):
                shot = None
        out.append({"path": str(f), "slot": "Resume" if m[1] == "resume" else f"Slot {int(m[1])}",
                    "time": mtime, "shot": shot.as_uri() if shot else ""})
    return sorted(out, key=lambda s: -s["time"])


def fetch_cover(serial, target):
    req = urllib.request.Request(COVERS.format(serial), headers={"User-Agent": "gamedeck"})
    data = urllib.request.urlopen(req, timeout=20).read(8 << 20)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
