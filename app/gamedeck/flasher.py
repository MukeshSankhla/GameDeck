"""Flash the bundled firmware onto the onboard 32U4 (caterina bootloader, avrdude)."""
import pathlib
import shutil
import subprocess
import time

HEX = pathlib.Path(__file__).resolve().parent / "firmware.hex"


def flash(port, log):
    import serial
    from serial.tools import list_ports
    if not shutil.which("avrdude"):
        raise RuntimeError("avrdude is not installed (sudo apt install avrdude)")
    if not HEX.exists():
        raise RuntimeError("firmware.hex is missing from the app folder")
    log("Restarting controller")
    # Opening at 1200 baud and closing asks the sketch to jump to the bootloader
    s = serial.Serial(port, 1200)
    s.dtr = False
    s.close()
    gone, boot, end = False, None, time.monotonic() + 9
    while time.monotonic() < end and not boot:
        time.sleep(0.1)
        ports = {c.device: c.pid for c in list_ports.comports() if c.vid}
        if port not in ports:
            gone = True
        for dev, pid in ports.items():
            if pid in (0x0036, 0x0037) or (gone and dev == port):
                boot = dev
    if not boot:
        raise RuntimeError("Bootloader did not appear")
    time.sleep(0.4)  # udev permissions
    backup = pathlib.Path.home() / ".local/share/gamedeck" / time.strftime("firmware-before-%Y%m%d-%H%M%S.hex")
    backup.parent.mkdir(parents=True, exist_ok=True)
    log("Backing up, then writing firmware")  # avrdude stops at the first step that fails
    r = subprocess.run(["avrdude", "-p", "atmega32u4", "-c", "avr109", "-P", boot, "-b", "57600", "-D",
                        "-U", f"flash:r:{backup}:i", "-U", f"flash:w:{HEX}:i"], capture_output=True, text=True, timeout=90)
    if r.returncode:
        raise RuntimeError("avrdude: " + (r.stderr.strip().splitlines() or ["failed"])[-1])
    log("Waiting for controller")
    time.sleep(2.5)
