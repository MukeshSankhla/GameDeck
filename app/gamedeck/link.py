"""Blocking request/response link to the firmware, plus a simulator for --demo and tests."""
import math
import queue
import time

from . import protocol as p

USB_IDS = {(0x2341, 0x8036), (0x2341, 0x0036), (0x2A03, 0x8036), (0x2A03, 0x0036), (0x3343, 0x803A)}


class LinkError(Exception):
    pass


def find_port():
    from serial.tools import list_ports
    for c in list_ports.comports():
        if (c.vid, c.pid) in USB_IDS:
            return c.device
    return None


class Link:
    """`push` receives unsolicited lines: telemetry ("T ...") and mode changes ("M n")."""

    def __init__(self, port, push):
        self.port, self.push = port, push
        self.buf = b""

    def pump(self, wait=0.02):
        """Read whatever arrived and return non-telemetry lines."""
        self.port.timeout = wait
        self.buf += self.port.read(max(1, self.port.in_waiting))
        *lines, self.buf = self.buf.split(b"\n")
        out = []
        for raw in lines:
            s = raw.decode("ascii", "replace").strip()
            if s.startswith("T "):
                self.push(s)
            elif s:
                out.append(s)
        return out

    def ask(self, line, expect, timeout=1.5):
        self.port.write(line.encode() + b"\n")
        end = time.monotonic() + timeout
        found = None
        while time.monotonic() < end:
            for s in self.pump():
                if found is None and s.startswith(expect):
                    found = s
                elif found is None and s == "ERR " + line[0]:
                    raise LinkError(f"Controller rejected '{line[:12]}'")
                elif s.startswith("M "):
                    self.push(s)
            if found is not None:
                return found
        raise LinkError("Controller did not answer")

    # -- commands
    def info(self):
        v = self.ask("I", "I ", 0.8).split()
        if len(v) != 7:
            raise LinkError("Unexpected reply")
        return {"fw": v[1], "proto": int(v[2]), "mode": int(v[3]), "sizes": tuple(map(int, v[4:7]))}

    def _read(self, line, size):
        data = bytes.fromhex(self.ask(line, line.split()[0] + " ").split()[2])
        if len(data) != size:
            raise LinkError("Short reply")
        return data

    def _stage(self, data):
        for off in range(0, len(data), 30):
            self.ask(f"B {off} {data[off:off + 30].hex()}", "OK B")

    def read_profile(self, slot):
        return p.unpack_profile(self._read(f"G {slot}", p.PROFILE_SIZE))

    def write_profile(self, slot, profile, save):
        data = p.pack_profile(profile)
        self._stage(data)
        c = "C" if save else "A"
        self.ask(f"{c} {slot} {data[-1]}", "OK " + c, 3)

    def read_macro(self, i):
        return p.unpack_macro(self._read(f"N {i}", p.MACRO_SIZE))

    def write_macro(self, i, steps):
        data = p.pack_macro(steps)
        self._stage(data)
        self.ask(f"n {i} {p.crc8(data)}", "OK n")

    def read_globals(self):
        return p.unpack_globals(self._read("O", p.GLOBALS_SIZE))

    def write_globals(self, g):
        data = p.pack_globals(g)
        self._stage(data)
        self.ask(f"o {data[-1]}", "OK o")

    def set_mode(self, slot):
        self.push(self.ask(f"M {slot}", "M "))

    def factory_slot(self, slot):
        self.ask(f"D {slot}", "OK D", 3)

    def factory_reset(self):
        self.ask("X", "OK X", 8)

    def calibrate(self, on):
        self.ask(f"K {int(on)}", "OK K", 3)

    def telemetry(self, on):
        self.ask(f"T {int(on)}", "OK T")

    def hold(self, on):
        self.ask(f"H {int(on)}", "OK H")


class FakePort:
    """In-memory controller speaking the v6 protocol."""

    def __init__(self):
        self.q = queue.Queue()
        self.timeout = 0.02
        self.mode = 0
        self.profiles = [p.pack_profile(x) for x in p.DEFAULT_PROFILES]
        self.macros = [p.pack_macro(m) for m in p.DEFAULT_MACROS]
        self.globals = p.pack_globals(p.DEFAULT_GLOBALS)
        self.stage = bytearray(p.PROFILE_SIZE)
        self.tele_until = 0
        self.last = 0
        self.rx = b""
        self.pressed = 0

    in_waiting = 4096

    def _say(self, s):
        self.q.put(s.encode() + b"\r\n")

    def write(self, data):
        self.rx += data
        *lines, self.rx = self.rx.split(b"\n")
        for raw in lines:
            s = raw.decode()
            assert len(s) < 72, "line longer than the firmware buffer"
            c, args = s[0], s[1:].split()
            a = int(args[0]) if args else 0
            if c == "I":
                self._say(f"I 6.5 1 {self.mode} 148 24 20")
            elif c == "G":
                self._say(f"G {a} {self.profiles[a].hex().upper()}")
            elif c == "B":
                d = bytes.fromhex(args[1])
                self.stage[a:a + len(d)] = d
                self._say("OK B")
            elif c in "AC":
                if p.crc8(self.stage[:147]) != int(args[1]):
                    self._say("ERR " + c)
                    continue
                self.profiles[a] = bytes(self.stage)
                self._say("OK " + c)
            elif c == "D":
                self.profiles[a] = p.pack_profile(p.DEFAULT_PROFILES[a])
                self._say("OK D")
            elif c == "M":
                self.mode = a
                self._say(f"M {a}")
            elif c == "N":
                self._say(f"N {a} {self.macros[a].hex()}")
            elif c == "n":
                self.macros[a] = bytes(self.stage[:24])
                self._say("OK n")
            elif c == "O":
                self._say(f"O 0 {self.globals.hex()}")
            elif c == "o":
                self.globals = bytes(self.stage[:20])
                self._say("OK o")
            else:
                if c == "T":
                    self.tele_until = time.monotonic() + 5 if a else 0
                if c == "X":
                    self.__init__()
                self._say("OK " + c)

    def read(self, _n):
        now = time.monotonic()
        if now < self.tele_until and now - self.last > 0.033:
            self.last = now
            r = 300 * abs(math.sin(now / 3))
            self._say(f"T {self.pressed:04X} {int(r * math.cos(now))} {int(r * math.sin(now))} 0 0")
        try:
            return self.q.get(timeout=self.timeout or 0.001)
        except queue.Empty:
            return b""

    def close(self):
        pass
