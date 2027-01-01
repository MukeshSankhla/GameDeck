# GameDeck

GameDeck turns a 3D-printed handheld, built around a LattePanda 3 Delta running Ubuntu, into a small games console. One app plays your PS2 games and decides what every button and stick does.

![The Play page](docs/play.png)

**Contents**

- [In simple words](#in-simple-words)
- [Controls](#controls)
- [Install](#install)
- [Using the app](#using-the-app)
- [Architecture in depth](#architecture-in-depth)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Known limits](#known-limits)

---

## In simple words

There are three parts:

| Part | What it is | What it does |
| --- | --- | --- |
| **Firmware** | A program on the small Arduino chip inside the LattePanda | Reads the buttons and sticks, and pretends to be a USB mouse, keyboard and gamepad |
| **GameDeck app** | The program you see on the screen | Lists your games, starts them, and changes how the controls behave |
| **PCSX2** | A separate, open source PS2 emulator | Actually runs the PS2 games |

GameDeck is **not an emulator**. It sets PCSX2 up and starts it for you.

**What happens when you press Play:**

1. GameDeck writes your speed, picture and button settings into PCSX2's settings file.
2. It tells the controller chip to switch to PS2 mode.
3. It starts PCSX2, full screen, with your game.
4. When the game closes, the controller goes back to the mode you were in.

**The controls live on the chip, not in the app.** All four modes are stored in the chip's own memory. They keep working when the app is closed, and after a restart.

---

## Controls

The deck has 16 buttons (counting the two stick clicks and two volume keys) and two sticks. These are the factory settings. Everything in the tables can be changed on the **Controls** page.

### Ubuntu mode: use the desktop

| Control | Tap | Hold | Double tap |
| --- | --- | --- | --- |
| Right stick | Move the mouse | | |
| Left stick | Scroll | | |
| R | Left click | Keep held to drag | Super + K |
| L | Right click | | Esc |
| ZR | Enter | | Open a terminal (Ctrl + Alt + T) |
| ZL | Backspace | | Esc |
| A | Copy (Ctrl + C) | Volume up | |
| B | Paste (Ctrl + V) | Volume down | |
| X | Esc | Close window (Alt + F4) | |
| Y | Tab | Print Screen | |
| D-pad | Arrow keys | Repeats | |
| Right stick click | Show all apps | | |
| Left stick click | Super | | |

### Steam and PS2 modes: a gamepad

| Control | Steam mode | PS2 mode |
| --- | --- | --- |
| Right stick | Left stick (movement) | Left stick (movement) |
| Left stick | Right stick (camera) | Right stick (camera) |
| L / R | LB / RB | L1 / R1 |
| ZL / ZR | LT / RT | L2 / R2 |
| A / B / X / Y | A / B / X / Y | Circle / Cross / Triangle / Square |
| D-pad | D-pad | D-pad |
| Right stick click | L3, hold for Select | L3 |
| Left stick click | R3, hold for Start | R3 |
| Both stick clicks | Guide | L3 + R3 |
| D-pad Left + Right | | **Start** (pause in the game) |
| D-pad Up + Down | | **Select** |
| D-pad Up + right stick click | | **PCSX2 menu** (pause, save states, close) |

- The sticks are crossed over on purpose: on this deck the right stick moves and the left one looks. **Controls > Presets > Swap** gives one mode the usual layout.
- Start and Select sit on opposite D-pad directions because a real PS2 pad can't press those together, so no game needs them.
- The PlayStation names above are for **By position**. **System > Emulator > PlayStation buttons** can switch to **By letter** (A is Cross, B is Circle, X is Square, Y is Triangle).

### Keyboard mode: PC shooters

| Control | Sends | Control | Sends |
| --- | --- | --- | --- |
| Right stick | W A S D, full push adds Shift | Left stick | Mouse look |
| R | Left click | L | Right click |
| ZR | Scroll up | ZL | X |
| A / B | Z / F | X / Y | M / Esc |
| D-pad Up / Down | Q / V | D-pad Left / Right | R / E |
| Right stick click | Ctrl | Left stick click | Space |
| D-pad Up + Down, held | Next sensitivity level | | |

### Volume keys: the same in every mode

| Press | Result |
| --- | --- |
| Tap or hold | Volume up or down |
| Double tap up / down | Next / previous mode |
| Both together | Mute |
| **Both for 1.2 seconds** | **Back to Ubuntu mode.** Use this if the mouse stops responding |

---

## Install

You need Ubuntu on the deck and an internet connection.

```
./install.sh           # everything; asks for sudo
./install.sh --user    # only the app, for updates; no sudo
```

Then open **GameDeck** from the app menu:

1. **Controller:** if it says the firmware is too old, press **System > Controller > Install firmware 6**. This takes about 15 seconds.
2. **PCSX2:** either `flatpak install flathub net.pcsx2.PCSX2`, or press **System > Emulator > Install PCSX2** to download the AppImage.
3. **BIOS:** PCSX2 needs the BIOS dumped from your own PS2. **System > Emulator** shows the folder to put it in.
4. **Games:** put disc images of games you own in `~/Games/PS2`. ISO, CHD, CSO, ZSO, GZ, BIN, MDF, NRG and IMG files of at least 20 MB are listed.

What the full installer changes on the system:

| Change | Why |
| --- | --- |
| Packages `python3-venv avrdude libxcb-cursor0 libegl1 libopengl0`, and FUSE 2 if available | Running the app, writing firmware, running the PCSX2 AppImage |
| `/etc/udev/rules.d/70-gamedeck.rules` | Lets your user open the controller, and keeps ModemManager away from it |
| Adds your user to the `dialout` group | Serial port access |

---

## Using the app

| Page | What you can do |
| --- | --- |
| **Play** | Start a game, resume the newest save state, set options per game, mark favourites, get cover art, start Steam or your own app tiles |
| **Controls** | Change any button's tap, hold and double tap; stick behaviour and response curve; combos; macros; presets; a live input test |
| **System** | Controller, emulator, automatic mode switching, sound and power, app settings and backup |

![The Controls page](docs/controls.png)

![The System page](docs/system.png)

- **Top bar:** the mode switch, temperature, clock, minimize and quit. Closing the window leaves the app running in the background, unless you turn that off. The × button really quits.
- **Quitting during a game closes the game too**, and puts your mode back. Save first.
- **Input test:** **Controls > Test** lights up what you press and mutes the controls meanwhile. Hold B for about a second to leave.
- **Auto switch:** **System > Auto switch** changes mode when a chosen program starts, and changes back when it closes.
- **Backup:** **System > App > Export** writes all modes, macros and presets to `~/gamedeck-profiles.json`.

---

## Architecture in depth

### The whole system

```
   Buttons, sticks, volume keys
               |
               v
 +-----------------------------------+
 |  ATmega32U4 (Arduino Leonardo)    |   firmware/gamedeck/
 |  scan > debounce > profile > USB  |
 |  4 modes + 4 macros in EEPROM     |
 +-----------------------------------+
      |                        ^
      | USB HID                | USB serial, 115200 baud
      | mouse, keyboard,       | settings, mode changes,
      | media keys, gamepad    | live input
      v                        v
 +-----------+        +--------------------------------+
 |  Linux    |        |  GameDeck app                  |   app/gamedeck/
 |  input    |        |  QML screens                   |
 |  system   |        |  Python objects (the backend)  |
 +-----------+        |  serial worker thread          |
      |               +--------------------------------+
      |                   |  writes PCSX2.ini,
      v                   |  starts and stops it
 +-----------+            |
 |  PCSX2    | <----------+
 +-----------+
```

Two separate paths leave the chip. **Input** goes over USB HID straight to Linux, so the app adds no delay to it. **Settings** go over USB serial, and only while the app is open.

There is no server, database or account. The "backend" is the Python half of the app, running in the same process as the screens.

### Technology

| Layer | Used |
| --- | --- |
| Firmware | Arduino C++, with the Joystick, Keyboard, Mouse, HID and EEPROM libraries |
| App logic | Python 3, PySide6 (Qt 6), pyserial, psutil |
| Screens | QML (Qt Quick) |
| Emulator | PCSX2, as Flatpak, AppImage or system package |
| Firmware writing | avrdude |
| Desktop integration | wpctl or pactl, powerprofilesctl, systemd |

### Firmware

The ATmega32U4 is tiny (32 KB flash, 2.5 KB RAM, 1 KB EEPROM), so modes are data rather than code. Adding an action or changing a mode does not need new firmware.

**Each pass of the main loop:**

1. Scan the 3 × 4 button matrix, the stick clicks and the volume keys, and debounce them (6 ms by default).
2. Read and run serial commands.
3. Every 4 ms (250 times a second), turn the input into output:
   sticks, then combos, then buttons, then turbo and repeat, then send the gamepad state if it changed.

**Wiring**

| Part | Pins |
| --- | --- |
| Matrix rows | 0, 1, 2 |
| Matrix columns | 3, 4, 5, 6 |
| Stick J2 | A8, A9; click on 7 |
| Stick J1 | A10, A11; click on 11 |
| Volume up / down | 22 / 21 |
| Light | 13 |

Row 0 is R, ZR, L, ZL. Row 1 is A, B, X, Y. Row 2 is Up, Right, Down, Left.

**Mounting options** correct how the parts sit in the shell, before anything else sees the input: sticks swapped, clicks swapped, D-pad turned, either stick turned. They are switches in **System > Controller**. This deck uses *sticks swapped* and *D-pad turned*.

**Actions.** Everything a control can do is one 16-bit number: 4 bits of type and 12 bits of value. Types are key, mouse button, wheel, gamepad button, D-pad, media key, system (change mode or sensitivity), macro, and turbo versions of key, mouse and gamepad buttons.

**Buttons.** A button that only has a tap action follows your finger with no added wait. Once it also has a hold or double-tap action, the tap has to be decided on release.

**Sticks.** Raw reading, minus the centre, smoothing, round dead zone, outer limit, response curve (a mix of linear and squared), then the stick's role: mouse, scroll, four keys with an outer ring, or a gamepad stick.

**EEPROM layout (1024 bytes)**

| Address | Content | Size |
| --- | --- | --- |
| 0 | Global settings | 20 bytes |
| 32 | 4 macros of up to 8 steps | 4 × 24 bytes |
| 160 | 4 modes | 4 × 148 bytes |

Modes and global settings carry a checksum (CRC-8). If the global settings are damaged, the chip falls back to factory settings.

### Serial protocol

Plain text, one command per line, with binary data written as hex.

| Command | Meaning |
| --- | --- |
| `I` | Firmware version, protocol version, current mode, data sizes |
| `M <mode>` | Change mode. The chip also sends this when you change it with the volume keys |
| `G <mode>` | Read a mode |
| `B <offset> <hex>` | Upload a piece of data to the staging area |
| `A <mode> <crc>` | Try the uploaded mode now, without saving |
| `C <mode> <crc>` | Apply it and save it |
| `D <mode>` | Put one mode back to factory settings |
| `N` / `n` | Read / write a macro |
| `O` / `o` | Read / write the global settings |
| `T 1` | Send live input, about 28 times a second |
| `H 1` | Mute the outputs, for the input test |
| `K` | Save or forget the stick centres |
| `X` | Factory reset |

Three choices make this safe:

- Uploads only take effect after the checksum matches, so a broken transfer changes nothing.
- `T` and `H` switch themselves off after 5 seconds unless repeated. If the app crashes during a test, your controls come back.
- Moving a slider uses `A`. `C` follows once you stop for 0.7 seconds, which saves wear on the EEPROM.

### The app

| File | Responsibility |
| --- | --- |
| `main.py` | Starts everything, single instance, tray icon, presets, backup |
| `device.py` | The controller as the screens see it. Owns the serial worker thread |
| `link.py` | Sends commands and waits for answers. Also contains the simulated controller |
| `protocol.py` | Data format, list of actions, factory modes |
| `flasher.py` | Backs up and writes the firmware |
| `library.py` | Game list, covers, starting and stopping games |
| `pcsx2.py` | Finds PCSX2, edits its settings, builds its command line, reads save states |
| `system.py` | Temperature, volume, brightness, power; the auto switch rules |
| `navigation.py` | Lets the gamepad move around the app in the gamepad modes |
| `store.py` | Settings file |
| `qml/` | The screens. `Main.qml` holds the three pages, `Nav.qml` moves the focus |

**How the screens and Python talk.** `main.py` gives QML five objects: `Ui`, `Deck`, `Sys`, `Lib` and `Rules`. QML reads their properties and calls their functions. When a value changes, Python emits a signal and the screen updates itself.

**Threads.** The screens run on the main thread. One worker thread owns the serial port and takes jobs from a queue, so the window never waits for the controller. Scanning games, fetching covers and downloading PCSX2 each use their own short-lived thread. Results return to the main thread as Qt signals.

**Connection states**

| State | Meaning |
| --- | --- |
| `searching`, `missing` | No controller on USB; it looks again every 1.5 seconds |
| `denied` | Found, but your user may not open the port |
| `outdated` | Connected, but the firmware doesn't match this app |
| `ready` | Everything was read from the chip and can be edited |

### Starting a PS2 game

1. **Find PCSX2:** a path set in `settings.json`, then the Flatpak, then a system package, then an AppImage.
2. **Check** that the BIOS folder holds a PS2 BIOS, by looking inside the files.
3. **Merge settings:** the defaults, plus that game's own options.
4. **Edit `PCSX2.ini`.** Only GameDeck's own keys change. The first time, your original is kept as `PCSX2.before-gamedeck.ini`.
5. **Describe the controller** to SDL, the input library PCSX2 uses, so it knows which button is which.
6. **Start it** with `-batch -fullscreen`. The Flatpak is sandboxed, so each launch also gives it read-only access to your game folders.
7. **Switch** to the chosen mode, and to the performance power profile if the system has one.
8. **Afterwards**, restore both and add the play time.

What the **Speed** option changes in PCSX2:

| Speed | EE cycle rate | EE cycle skip | Multi-threaded VU1 |
| --- | --- | --- | --- |
| Accurate | 0 | 0 | Off |
| Balanced | 0 | 0 | On |
| Fast | -1 | 1 | On |
| Fastest | -2 | 2 | On |

Fast and Fastest skip some of the PS2's work. They can help a slow game, or make it stutter or glitch. With Call of Duty 3 on this deck, only Fastest removed the slowdowns: a steady 20 pictures a second instead of swinging between 18 and 30.

### Writing firmware

The app opens the serial port at 1200 baud and closes it, which restarts the chip into its bootloader. `avrdude` then reads the old firmware to a backup file and writes the new one. If the backup fails, nothing is written. Your modes are in EEPROM, which is not touched.

### Where things are stored

| What | Where |
| --- | --- |
| Modes, macros, mounting options | On the controller chip |
| App settings, play time, custom covers | `~/.config/gamedeck/` |
| Output of the last game started | `~/.config/gamedeck/last-run.log` |
| The app itself | `~/.local/share/gamedeck/app/` |
| Firmware backups | `~/.local/share/gamedeck/firmware-before-*.hex` |
| PCSX2 settings, BIOS, save states (Flatpak) | `~/.var/app/net.pcsx2.PCSX2/config/PCSX2/` |
| The same, for other PCSX2 versions | `~/.config/PCSX2/` |

### Internet use

GameDeck goes online only when you ask it to: **Install PCSX2** downloads from the PCSX2 project on GitHub, and **Get cover** sends the disc's serial number to a community cover collection on GitHub. There is no tracking.

---

## Development

```
app/gamedeck/        the app, its screens and the compiled firmware.hex
firmware/gamedeck/   the Arduino sketch
tools/               generates the firmware's factory modes
tests/               app tests, and a PC simulation of the firmware
docs/                pictures for this file
```

**Run without a controller**

```
PYTHONPATH=app python -m gamedeck --demo --windowed
```

**Test**

```
python -m unittest discover tests

cd tests/firmware
c++ -std=c++17 -w -Imock -I../../firmware/gamedeck sim.cpp -o sim && ./sim
```

The first command runs the app against a simulated controller. The second runs the real sketch on a PC with fake pins, buttons and USB.

**Change the factory modes or the data format**

1. Edit `app/gamedeck/protocol.py`. For a format change, edit `firmware/gamedeck/types.h` to match and raise `PROTO_VERSION` in `protocol.py` and `gamedeck.ino`.
2. Run `python tools/gen_defaults.py`.
3. Build for `arduino:avr:leonardo` and copy the result to `app/gamedeck/firmware.hex`.
4. Run both test suites, then `./install.sh --user`, then **System > Controller > Reinstall firmware**.

A controller keeps the modes it already has. To get the new ones, load them from **Controls > Presets** or do a factory reset.

**Rules learned the hard way**

- Never hold or walk live QML items from Python; it crashes. Focus handling stays in `Nav.qml`.
- Stopping the Flatpak wrapper leaves the game running. Use `pcsx2.stop()`, which closes PCSX2 itself.
- The chip has little flash left (the build uses about 90 %).

---

## Troubleshooting

| Problem | Try |
| --- | --- |
| The mouse doesn't move on the desktop | You're in a gamepad mode. Hold both volume keys for 1.2 seconds |
| A control does the wrong thing | **Controls > Test**. If the wrong part lights up, use the switches in **System > Controller**. If the right part lights up, change its action in **Controls** |
| A stick drifts | Let go of both sticks, then **System > Controller > Save centres** |
| One press counts twice | Raise the debounce in **System > Controller** |
| "This user may not open it" | Run `./install.sh` again, then log out and back in |
| "No BIOS yet" | Put your dump straight into the folder shown, not in a zip or subfolder, then **Check again** |
| A game closes right away | Read `~/.config/gamedeck/last-run.log` |
| A game is slow | Keep **Resolution** at 1×, then try **Speed: Fastest** for that game. Turn on **Show speed in game** to measure |
| PCSX2 settings don't stick | Close any PCSX2 you opened yourself; it overwrites the file when it closes |

## Known limits

- L2 and R2 are on/off buttons, not pressure sensitive.
- There is one controller, so PS2 games are single player.
- Not every PS2 game will reach full speed on this processor.
- Save states can stop working after a PCSX2 update. Use the game's own saves for anything important.
