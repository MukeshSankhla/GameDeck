#include <Arduino.h>
#include <EEPROM.h>
#include <HID.h>
#include <Joystick.h>
#include <Keyboard.h>
#include <Mouse.h>

#include "types.h"
#include "defaults.h"

// ============================================================================
// GAMEDECK HID FIRMWARE v6.5  -  LattePanda onboard ATmega32U4 (Leonardo)
// ============================================================================
// Every mode is a data-driven profile stored in EEPROM and edited live by the
// GameDeck app over USB serial:  0 Ubuntu  1 Steam  2 Keyboard game  3 PS2
//
// Works without the app too:
//   VOL tap / hold ......... volume            VOL double-tap .. next/prev mode
//   Both VOL tapped ........ mute              Both VOL 1.2 s .. back to Ubuntu
//
// Serial protocol (115200, one ASCII command per line, hex payloads):
//   I                 -> I <fw> <proto> <mode> <profile size> <macro size> <globals size>
//   G <slot>          -> G <slot> <hex>          read a profile
//   B <off> <hex>     -> OK                      fill the staging buffer
//   A <slot> <crc>    -> OK                      apply staging live (not saved)
//   C <slot> <crc>    -> OK                      apply and save to EEPROM
//   D <slot>          -> OK                      restore one factory profile
//   M <slot>          -> M <slot>                switch mode (also sent on change)
//   N <i> / n <i> <crc>                          read / write (staged) macro
//   O / o <crc>                                  read / write (staged) globals
//   T <0|1>           -> T ...                   telemetry, expires after 5 s
//   H <0|1>           -> OK                      hold outputs, expires after 5 s
//   K <0|1>           -> OK                      store / forget stick centres
//   X                 -> OK                      factory reset
// ============================================================================

#define FW_VERSION "6.5"
const uint8_t PROTO_VERSION = 1;

// --- Pins (unchanged from v5) ------------------------------------------------
const uint8_t ROW_PINS[3] = {0, 1, 2};
const uint8_t COL_PINS[4] = {3, 4, 5, 6};
const uint8_t LEFT_SW_PIN = 7, RIGHT_SW_PIN = 11;
const uint8_t VOL_PINS[2] = {22, 21}; // up (A4), down (A3)
const uint8_t LED_PIN = 13;

// Button order: R ZR L ZL A B X Y UP RIGHT DOWN LEFT J1(right click) J2(left click)
const uint8_t BUTTON_COUNT = 14, BTN_J1 = 12, BTN_J2 = 13;
const uint8_t MODE_COUNT = 4;

// --- Timing ------------------------------------------------------------------
const uint8_t TICK_MS = 4; // 250 Hz
const uint16_t VOL_DOUBLE_MS = 240, VOL_HOLD_MS = 300, VOL_REPEAT_MS = 75, EMERGENCY_MS = 1200;
const uint8_t TAP_PULSE_MS = 45, TURBO_MS = 45, CONSUMER_PULSE_MS = 15, TELEMETRY_MS = 33;
const uint16_t SYSTEM_CHORD_MS = 600, SESSION_TIMEOUT_MS = 5000;
const int16_t AXIS_MAX = 1000;
const uint8_t SENS_PERCENT[4] = {64, 100, 145, 218};

// --- EEPROM layout -------------------------------------------------------------
const uint8_t EE_MAGIC = 0xD7, EE_MAGIC_6_0 = 0xD6;
const int EE_GLOBALS = 0, EE_MACROS = 32, EE_PROFILES = 160;
static_assert(sizeof(Profile) == 148 && sizeof(Macro) == 24 && sizeof(Globals) == 20, "wire format");
static_assert(EE_PROFILES + MODE_COUNT * sizeof(Profile) <= 1024, "EEPROM full");

Globals g;
Profile P;       // active profile
Profile staging; // receives serial uploads

// ============================================================================
// USB OUTPUT
// ============================================================================
static const uint8_t consumerDesc[] PROGMEM = {
    0x05, 0x0C, 0x09, 0x01, 0xA1, 0x01, 0x85, 0x05, 0x15, 0x00, 0x26, 0xFF, 0x03,
    0x19, 0x00, 0x2A, 0xFF, 0x03, 0x75, 0x10, 0x95, 0x01, 0x81, 0x00, 0xC0};
struct ConsumerControl {
  ConsumerControl() {
    static HIDSubDescriptor node(consumerDesc, sizeof(consumerDesc));
    HID().AppendDescriptor(&node);
  }
} consumerControl;

const uint16_t CC_VOL_UP = 0xE9, CC_VOL_DOWN = 0xEA, CC_MUTE = 0xE2;
bool consumerDown = false;
uint32_t consumerReleaseAt = 0;

void consumerRaw(uint16_t k) { HID().SendReport(5, &k, 2); }
void consumerTap(uint16_t k) {
  if (consumerDown) consumerRaw(0); // host must see a fresh press
  consumerDown = true;
  consumerReleaseAt = millis() + CONSUMER_PULSE_MS;
  consumerRaw(k);
}

Joystick_ Gamepad(JOYSTICK_DEFAULT_REPORT_ID, JOYSTICK_TYPE_GAMEPAD, 13, 1, true, true, false,
                  true, true, false, false, false, false, false, false);
PadState pad = {0, {0, 0, 0, 0}, -1}, padSent = pad;
uint8_t hatBits = 0; // up right down left

void sendPad() {
  for (uint8_t i = 0; i < 13; i++) Gamepad.setButton(i, (pad.buttons >> i) & 1);
  Gamepad.setXAxis(pad.axis[0]);
  Gamepad.setYAxis(pad.axis[1]);
  Gamepad.setRxAxis(pad.axis[2]);
  Gamepad.setRyAxis(pad.axis[3]);
  Gamepad.setHatSwitch(0, pad.hat);
  Gamepad.sendState();
  padSent = pad;
}

int16_t hatAngle(uint8_t b) {
  int8_t y = (int8_t)((b >> 2) & 1) - (int8_t)(b & 1);        // opposing directions cancel
  int8_t x = (int8_t)((b >> 1) & 1) - (int8_t)((b >> 3) & 1);
  static const int16_t t[3][3] PROGMEM = {{315, 0, 45}, {270, -1, 90}, {225, 180, 135}};
  return (int16_t)pgm_read_word(&t[y + 1][x + 1]);
}

// ============================================================================
// LED
// ============================================================================
uint8_t ledToggles = 0;
uint32_t ledAt = 0;
void blink(uint8_t n) {
  if (!(g.flags & 1)) return;
  ledToggles = n * 2;
  ledAt = millis();
  digitalWrite(LED_PIN, HIGH);
}
void updateLed(uint32_t now) {
  if (!ledToggles || now - ledAt < 90) return;
  ledAt = now;
  ledToggles--;
  digitalWrite(LED_PIN, ledToggles && !(ledToggles & 1) ? HIGH : LOW);
}

// ============================================================================
// PERSISTENCE
// ============================================================================
uint8_t crc8(const uint8_t *p, uint8_t n) {
  uint8_t c = 0x5A;
  while (n--) {
    c ^= *p++;
    for (uint8_t i = 0; i < 8; i++) c = (c & 0x80) ? (c << 1) ^ 0x07 : c << 1;
  }
  return c;
}
int profileAddr(uint8_t slot) { return EE_PROFILES + slot * (int)sizeof(Profile); }
void saveGlobals() {
  g.check = crc8((uint8_t *)&g, sizeof(g) - 1);
  EEPROM.put(EE_GLOBALS, g); // put() only writes bytes that changed
}
void factoryProfile(uint8_t slot, Profile &p) { memcpy_P(&p, &DEFAULT_PROFILES[slot], sizeof(Profile)); }
void readProfile(uint8_t slot, Profile &p) {
  EEPROM.get(profileAddr(slot), p);
  if (crc8((uint8_t *)&p, sizeof(Profile) - 1) != p.check) factoryProfile(slot, p);
}
void factoryReset() {
  memcpy_P(&g, &DEFAULT_GLOBALS, sizeof(g));
  saveGlobals();
  for (uint8_t i = 0; i < MODE_COUNT; i++) {
    factoryProfile(i, staging);
    EEPROM.put(profileAddr(i), staging);
  }
  for (uint8_t i = 0; i < sizeof(DEFAULT_MACROS); i++)
    EEPROM.update(EE_MACROS + i, pgm_read_byte((const uint8_t *)DEFAULT_MACROS + i));
}
void sanitizeGlobals() {
  if (g.mode >= MODE_COUNT) g.mode = 0;
  for (uint8_t i = 0; i < 4; i++)
    if (g.sens[i] > 3) g.sens[i] = 1;
  if (!(g.cycleMask & 15)) g.cycleMask = 15;
  g.debounce = constrain(g.debounce, 1, 40);
}
void loadGlobals() {
  EEPROM.get(EE_GLOBALS, g);
  const bool valid = crc8((uint8_t *)&g, sizeof(g) - 1) == g.check;
  if (valid && g.magic == EE_MAGIC_6_0) { // 6.0 had no mounting flags: add them, keep the rest
    g.magic = EE_MAGIC;
    g.flags |= FLAG_DPAD_TURNED | FLAG_STICKS_SWAPPED;
    saveGlobals();
  } else if (!valid || g.magic != EE_MAGIC) factoryReset();
  sanitizeGlobals();
  if (g.bootMode < MODE_COUNT) g.mode = g.bootMode;
}

// ============================================================================
// ACTIONS
// ============================================================================
bool outputsHeld = false; // app is testing / capturing inputs
int8_t pendingMode = -1;  // applied between ticks, never inside the engine
int8_t macroSlot = -1;
uint8_t macroStep = 0;
bool macroDown = false;
uint32_t macroAt = 0;

inline uint8_t typeOf(Action a) { return a >> 12; }

void keyAction(Action a, bool down) {
  const uint8_t mods = (a >> 8) & 15, usage = a & 0xFF;
  if (down)
    for (uint8_t i = 0; i < 4; i++)
      if (mods & (1 << i)) Keyboard.press(0x80 + i);
  // The Keyboard library sends codes >= 136 as raw HID usages, which keeps
  // this independent of any keyboard layout table.
  if (usage && usage < 120) down ? Keyboard.press(136 + usage) : Keyboard.release(136 + usage);
  if (!down)
    for (uint8_t i = 0; i < 4; i++)
      if (mods & (1 << i)) Keyboard.release(0x80 + i);
}

void cycleMode(int8_t dir) {
  uint8_t m = g.mode;
  do m = (m + MODE_COUNT + dir) % MODE_COUNT;
  while (!(g.cycleMask & (1 << m)) && m != g.mode);
  pendingMode = m;
}

// Drive one output. Turbo types are driven as their base type.
void drive(Action a, bool down) {
  const uint16_t v = a & 0x0FFF;
  switch (typeOf(a)) {
  case ACT_KEY:
  case ACT_TURBO_KEY: keyAction(a, down); break;
  case ACT_MOUSE:
  case ACT_TURBO_MOUSE: down ? Mouse.press(v & 7) : Mouse.release(v & 7); break;
  case ACT_WHEEL:
    if (down) Mouse.move(0, 0, v == 2 ? -1 : 1);
    break;
  case ACT_PAD:
  case ACT_TURBO_PAD:
    if (v < 13) down ? pad.buttons |= 1u << v : pad.buttons &= ~(1u << v);
    break;
  case ACT_HAT:
    down ? hatBits |= 1 << (v & 3) : hatBits &= ~(1 << (v & 3));
    break;
  case ACT_CONSUMER:
    if (down) consumerTap(v);
    break;
  case ACT_MACRO:
    if (down && macroSlot < 0 && v < 4) {
      macroSlot = v;
      macroStep = 0;
      macroDown = false;
      macroAt = millis();
    }
    break;
  case ACT_SYSTEM:
    if (!down) break;
    if (v == SYS_NEXT_MODE) cycleMode(1);
    else if (v == SYS_PREV_MODE) cycleMode(-1);
    else if (v == SYS_CYCLE_SENS) {
      g.sens[g.mode] = (g.sens[g.mode] + 1) & 3;
      saveGlobals();
      blink(g.sens[g.mode] + 1);
    } else if (v >= SYS_SET_MODE && v < SYS_SET_MODE + MODE_COUNT) pendingMode = v - SYS_SET_MODE;
    break;
  }
}

// Everything that can be held down: 14 buttons, 2 x 5 stick directions, 4 chords
const uint8_t HELD_STICK = BUTTON_COUNT, HELD_CHORD = HELD_STICK + 10, HELD_COUNT = HELD_CHORD + 4;
Held held[HELD_COUNT];

void release(uint8_t i) {
  Held &h = held[i];
  if (!h.act) return;
  const Action a = h.act;
  h.act = 0;
  // Another control may still be holding the same output
  for (uint8_t k = 0; k < HELD_COUNT; k++)
    if (held[k].act == a) return;
  drive(a, false);
}
void hold(uint8_t i, Action a) {
  Held &h = held[i];
  if (h.act == a) return;
  release(i);
  if (!a) return;
  h.act = a;
  h.turboOn = true;
  h.since = millis();
  drive(a, true);
}

// Turbo toggling and auto-repeat (volume, wheel) of whatever is held
void updateHeld(uint16_t now) {
  for (uint8_t i = 0; i < HELD_COUNT; i++) {
    Held &h = held[i];
    const uint8_t t = typeOf(h.act);
    if (t >= ACT_TURBO_KEY && t <= ACT_TURBO_PAD) {
      if ((uint16_t)(now - h.since) < TURBO_MS) continue;
      h.since = now;
      h.turboOn = !h.turboOn;
      drive(h.act, h.turboOn);
    } else if (t == ACT_WHEEL || h.act == (ACT_CONSUMER << 12 | CC_VOL_UP) ||
               h.act == (ACT_CONSUMER << 12 | CC_VOL_DOWN)) {
      const uint16_t wait = h.turboOn ? VOL_HOLD_MS : VOL_REPEAT_MS; // turboOn = first repeat
      if ((uint16_t)(now - h.since) < wait) continue;
      h.since = now;
      h.turboOn = false;
      drive(h.act, true);
    }
  }
}

void updateMacro(uint32_t now) {
  if (macroSlot < 0 || (int32_t)(now - macroAt) < 0) return;
  MacroStep s;
  EEPROM.get(EE_MACROS + macroSlot * (int)sizeof(Macro) + macroStep * (int)sizeof(MacroStep), s);
  if (typeOf(s.act) == ACT_MACRO) s.act = 0; // no recursion
  if (!macroDown) {
    if (!s.act && !s.wait10) { // empty step ends the macro
      macroSlot = -1;
      return;
    }
    drive(s.act, true);
    macroDown = true;
    macroAt = now + (s.act ? 30 : 0);
  } else {
    drive(s.act, false);
    macroDown = false;
    macroAt = now + s.wait10 * 10 + 8;
    if (++macroStep >= 8) macroSlot = -1;
  }
}

// ============================================================================
// STICKS
// ============================================================================
Stick sticks[2] = {{A8, A9, true, true, false, 512, 512, 0, 0},
                   {A10, A11, true, false, true, 512, 512, 0, 0}};
float mouseAccX = 0, mouseAccY = 0;
uint32_t lastScroll = 0;

int readAxis(uint8_t pin) {
  analogRead(pin); // discard the first read after the mux switch
  return (analogRead(pin) + analogRead(pin)) / 2;
}
void readStick(const Stick &s, int &x, int &y) {
  const int ax = readAxis(s.pinX), ay = readAxis(s.pinY);
  x = s.swapXY ? ay : ax;
  y = s.swapXY ? ax : ay;
  if (s.invX) x = 1023 - x;
  if (s.invY) y = 1023 - y;
}
// Sticks must be at rest. An implausible centre means the stick was being held.
void measureCentre(Stick &s) {
  long sx = 0, sy = 0;
  for (uint8_t i = 0; i < 32; i++) {
    int x, y;
    readStick(s, x, y);
    sx += x;
    sy += y;
  }
  s.cx = sx / 32.0f;
  s.cy = sy / 32.0f;
  if (fabs(s.cx - 512) > 120) s.cx = 512;
  if (fabs(s.cy - 512) > 120) s.cy = 512;
  s.fx = s.fy = 0;
}
void initCentres() {
  for (uint8_t i = 0; i < 2; i++) {
    if (g.flags & 2) {
      sticks[i].cx = g.centre[i * 2];
      sticks[i].cy = g.centre[i * 2 + 1];
    } else measureCentre(sticks[i]);
  }
}

// Logical stick (0 left, 1 right) -> the stick wired there, and its direction
Stick &stickAt(uint8_t i) { return sticks[g.flags & FLAG_STICKS_SWAPPED ? 1 - i : i]; }
int8_t stickSign(uint8_t i) { return g.flags & (FLAG_LEFT_TURNED << i) ? -1 : 1; }

void processStick(uint8_t i, uint32_t now, float dt) {
  Stick &s = stickAt(i);
  const StickCfg &c = P.stick[i];
  int rx, ry;
  readStick(s, rx, ry);
  const float w = constrain(c.smoothing, 5, 100) / 100.0f;
  s.fx += (rx - s.cx - s.fx) * w;
  s.fy += (ry - s.cy - s.fy) * w;
  if (outputsHeld || c.role == ROLE_NONE) return;

  // Radial deadzone, rescaled so output starts at 0 just outside it
  const float mag = sqrt(s.fx * s.fx + s.fy * s.fy);
  const float outer = max(c.outer * 2, c.deadzone + 20);
  float m = 0, ux = 0, uy = 0;
  if (mag > c.deadzone) {
    m = min((mag - c.deadzone) / (outer - c.deadzone), 1.0f);
    ux = s.fx / mag * stickSign(i);
    uy = s.fy / mag * stickSign(i);
    if (c.flags & 1) ux = -ux;
    if (c.flags & 2) uy = -uy;
  }
  const float lin = c.linear / 100.0f;
  const float curve = lin * m + (1 - lin) * m * m;

  switch (c.role) {
  case ROLE_MOUSE: {
    if (m == 0) break;
    // Sub-pixel remainder is carried, so slow aim stays smooth
    const float px = c.speed * 10.0f * SENS_PERCENT[g.sens[g.mode]] / 100.0f * curve * dt;
    mouseAccX += ux * px;
    mouseAccY += uy * px * c.yScale / 100.0f;
    const int ix = constrain((int)mouseAccX, -127, 127), iy = constrain((int)mouseAccY, -127, 127);
    mouseAccX -= ix;
    mouseAccY -= iy;
    if (ix || iy) Mouse.move(ix, iy, 0);
    break;
  }
  case ROLE_SCROLL: {
    const float a = fabs(uy * m);
    if (a < 0.02f) break;
    const float interval = (110.0f - a * 90.0f) * 100.0f / max(c.speed, (uint8_t)10);
    if (now - lastScroll >= (uint32_t)interval) {
      lastScroll = now;
      Mouse.move(0, 0, uy < 0 ? 1 : -1);
    }
    break;
  }
  case ROLE_KEYS: {
    const float v[4] = {-uy * m, ux * m, uy * m, -ux * m};
    const uint8_t base = HELD_STICK + i * 5;
    const float on = c.keyOn / 100.0f;
    for (uint8_t d = 0; d < 4; d++) {
      const bool was = held[base + d].act != 0; // hysteresis stops chatter
      hold(base + d, v[d] > (was ? on * 0.67f : on) ? c.dir[d] : 0);
    }
    const bool was = held[base + 4].act != 0;
    hold(base + 4, m > (c.outerOn - (was ? 10 : 0)) / 100.0f ? c.outerAct : 0);
    break;
  }
  case ROLE_PAD_LEFT:
  case ROLE_PAD_RIGHT: {
    const float anti = c.anti / 100.0f;
    const float out = m > 0 ? (anti + (1 - anti) * curve) * AXIS_MAX : 0;
    const uint8_t k = c.role == ROLE_PAD_LEFT ? 0 : 2;
    pad.axis[k] = ux * out;
    pad.axis[k + 1] = uy * out;
    break;
  }
  }
}

// ============================================================================
// BUTTONS
// ============================================================================
ButtonState btn[BUTTON_COUNT];
ButtonRun run[BUTTON_COUNT];
uint32_t chordSince[4];
uint8_t chordState = 0; // bit per chord: fired
enum Phase : uint8_t { IDLE, DOWN, HOLDING, PULSE, CONSUMED };

void debounce(ButtonState &b, bool raw, uint32_t now) {
  if (raw != b.lastRaw) {
    b.lastRaw = raw;
    b.lastChange = now;
  } else if (raw != b.pressed && now - b.lastChange >= g.debounce) {
    b.pressed = raw;
    if (raw) {
      b.justPressed = true;
      b.pressStart = now;
    } else b.justReleased = true;
  }
}
void scanMatrix(uint32_t now) {
  for (uint8_t r = 0; r < 3; r++) {
    pinMode(ROW_PINS[r], OUTPUT);
    digitalWrite(ROW_PINS[r], LOW);
    delayMicroseconds(10);
    for (uint8_t c = 0; c < 4; c++) {
      uint8_t i = r * 4 + c;
      if (r == 2 && (g.flags & FLAG_DPAD_TURNED)) i ^= 2; // up <-> down, left <-> right
      debounce(btn[i], !digitalRead(COL_PINS[c]), now);
    }
    pinMode(ROW_PINS[r], INPUT);
  }
  const bool swap = !(g.flags & FLAG_STICKS_SWAPPED) != !(g.flags & FLAG_CLICKS_SWAPPED);
  debounce(btn[BTN_J1], !digitalRead(swap ? LEFT_SW_PIN : RIGHT_SW_PIN), now);
  debounce(btn[BTN_J2], !digitalRead(swap ? RIGHT_SW_PIN : LEFT_SW_PIN), now);
}

// A button with only a tap action follows the finger with zero added latency.
// Once it also has a hold or double action, taps are decided on release.
void processButton(uint8_t i, uint32_t now) {
  const ButtonCfg &c = P.btn[i];
  ButtonState &b = btn[i];
  ButtonRun &r = run[i];

  if (r.phase == PULSE && (int32_t)(now - r.t) >= 0) {
    release(i);
    r.phase = IDLE;
  }
  if (b.justPressed) {
    if (r.phase == PULSE) release(i);
    if (r.tapPending) {
      r.tapPending = false;
      r.phase = HOLDING;
      hold(i, c.dbl);
    } else if (!c.hold && !c.dbl) {
      r.phase = HOLDING;
      hold(i, c.tap);
    } else r.phase = DOWN;
  }
  if (r.phase == DOWN && b.pressed && now - b.pressStart >= P.hold10 * 10u) {
    r.phase = HOLDING;
    hold(i, c.hold ? c.hold : c.tap);
  }
  if (b.justReleased) {
    if (r.phase == HOLDING) {
      if (now - b.pressStart < 20) { // never shorter than the host can see
        r.phase = PULSE;
        r.t = now + 20;
      } else {
        release(i);
        r.phase = IDLE;
      }
    } else if (r.phase == DOWN) {
      if (c.dbl) {
        r.tapPending = true;
        r.t = now;
        r.phase = IDLE;
      } else {
        hold(i, c.tap);
        r.phase = PULSE;
        r.t = now + TAP_PULSE_MS;
      }
    } else if (r.phase == CONSUMED) r.phase = IDLE;
  }
  if (r.tapPending && now - r.t > P.dbl10 * 10u) {
    r.tapPending = false;
    hold(i, c.tap);
    r.phase = PULSE;
    r.t = now + TAP_PULSE_MS;
  }
}

void processChords(uint32_t now) {
  for (uint8_t k = 0; k < 4; k++) {
    const ChordCfg &c = P.chord[k];
    if (!c.act || c.a >= BUTTON_COUNT || c.b >= BUTTON_COUNT || c.a == c.b) continue;
    const uint8_t bit = 1 << k;
    if (btn[c.a].pressed && btn[c.b].pressed) {
      if (!chordSince[k]) {
        // Both already spent (e.g. still held from before a mode change)
        if (run[c.a].phase == CONSUMED && run[c.b].phase == CONSUMED) continue;
        chordSince[k] = now | 1;
        const uint8_t ids[2] = {c.a, c.b};
        for (uint8_t j = 0; j < 2; j++) { // the chord takes over both buttons
          release(ids[j]);
          run[ids[j]].phase = CONSUMED;
          run[ids[j]].tapPending = false;
          btn[ids[j]].justPressed = false;
        }
      }
      const uint16_t wait = typeOf(c.act) == ACT_SYSTEM ? SYSTEM_CHORD_MS : 0;
      if (!(chordState & bit) && now - chordSince[k] >= wait) {
        chordState |= bit;
        hold(HELD_CHORD + k, c.act);
      }
    } else if (chordSince[k]) {
      chordSince[k] = 0;
      chordState &= ~bit;
      release(HELD_CHORD + k);
    }
  }
}

// ============================================================================
// MODES
// ============================================================================
void resetOutputs() {
  macroSlot = -1;
  memset(held, 0, sizeof(held));
  memset(run, 0, sizeof(run));
  memset(chordSince, 0, sizeof(chordSince));
  chordState = 0;
  // A button still down during a mode change must be released before it acts
  for (uint8_t i = 0; i < BUTTON_COUNT; i++)
    if (btn[i].pressed) run[i].phase = CONSUMED;
  Keyboard.releaseAll();
  Mouse.release(MOUSE_LEFT | MOUSE_RIGHT | MOUSE_MIDDLE);
  mouseAccX = mouseAccY = 0;
  hatBits = 0;
  pad = {0, {0, 0, 0, 0}, -1};
  sendPad();
  consumerDown = false;
  consumerRaw(0);
}
void reportMode() {
  Serial.print(F("M "));
  Serial.println(g.mode);
}
void setMode(uint8_t m, uint8_t blinks) {
  resetOutputs();
  g.mode = m;
  readProfile(m, P);
  saveGlobals();
  blink(blinks);
  reportMode();
}

// ============================================================================
// VOLUME BUTTONS (global)
// ============================================================================
VolumeState vol[2];
uint32_t bothStart = 0;
bool bothActive = false, bothHandled = false;

void scanVolume(uint32_t now) {
  for (uint8_t i = 0; i < 2; i++) debounce(vol[i].b, !digitalRead(VOL_PINS[i]), now);
  if (vol[0].b.pressed && vol[1].b.pressed) {
    if (!bothActive) {
      bothActive = true;
      bothHandled = false;
      bothStart = now;
    } else if (!bothHandled && now - bothStart >= EMERGENCY_MS) {
      bothHandled = true;
      outputsHeld = false;
      setMode(0, 5);
    }
    for (uint8_t i = 0; i < 2; i++) {
      vol[i].consumed = true;
      vol[i].tapPending = false;
      vol[i].b.justPressed = vol[i].b.justReleased = false;
    }
    return;
  }
  if (bothActive) {
    bothActive = false;
    if (!bothHandled) {
      consumerTap(CC_MUTE);
      blink(1);
    }
    for (uint8_t i = 0; i < 2; i++) vol[i].b.justPressed = vol[i].b.justReleased = false;
  }
  for (uint8_t i = 0; i < 2; i++) {
    VolumeState &v = vol[i];
    const uint16_t key = i ? CC_VOL_DOWN : CC_VOL_UP;
    if (v.b.justPressed) {
      v.b.justPressed = false;
      if (v.tapPending && now - v.releaseTime <= VOL_DOUBLE_MS) {
        v.tapPending = false;
        v.consumed = true;
        cycleMode(i ? -1 : 1);
        continue;
      }
      v.consumed = v.repeated = false;
      v.lastRepeat = now;
      consumerTap(key);
    }
    if (v.b.pressed && !v.consumed && now - v.b.pressStart >= VOL_HOLD_MS &&
        now - v.lastRepeat >= VOL_REPEAT_MS) {
      v.lastRepeat = now;
      v.repeated = true;
      consumerTap(key);
    }
    if (v.b.justReleased) {
      v.b.justReleased = false;
      v.tapPending = !v.consumed && !v.repeated;
      v.releaseTime = now;
      v.consumed = v.repeated = false;
    }
    if (v.tapPending && now - v.releaseTime > VOL_DOUBLE_MS) v.tapPending = false;
  }
}

// ============================================================================
// SERIAL PROTOCOL
// ============================================================================
char line[72];
uint8_t lineLen = 0;
bool lineOverflow = false, telemetry = false;
uint32_t telemetryUntil = 0, holdUntil = 0, lastTelemetry = 0;

void hexByte(uint8_t b) {
  Serial.write("0123456789ABCDEF"[b >> 4]);
  Serial.write("0123456789ABCDEF"[b & 15]);
}
void hexDump(char tag, uint8_t idx, const void *p, uint8_t n) {
  Serial.write(tag);
  Serial.write(' ');
  Serial.print(idx);
  Serial.write(' ');
  for (uint8_t i = 0; i < n; i++) hexByte(((const uint8_t *)p)[i]);
  Serial.println();
}
int8_t nibble(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  c |= 32;
  return c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
}
void ok(char c) {
  Serial.print(F("OK "));
  Serial.println(c);
}
void err(char c) {
  Serial.print(F("ERR "));
  Serial.println(c);
}
bool stageHex(const char *p, int off) {
  for (; p[0] && p[1]; p += 2, off++) {
    const int8_t h = nibble(p[0]), l = nibble(p[1]);
    if (h < 0 || l < 0 || off < 0 || off >= (int)sizeof(staging)) return false;
    ((uint8_t *)&staging)[off] = h << 4 | l;
  }
  return !p[0];
}

void handleLine(uint32_t now) {
  const char c = line[0];
  char *p = line + 1;
  const int a = strtol(p, &p, 10);
  while (*p == ' ') p++;
  const int b = atoi(p); // second number (crc); ignored by commands without one
  switch (c) {
  case 'I':
    Serial.print(F("I " FW_VERSION " "));
    Serial.print(PROTO_VERSION); Serial.write(' ');
    Serial.print(g.mode); Serial.write(' ');
    Serial.print(sizeof(Profile)); Serial.write(' ');
    Serial.print(sizeof(Macro)); Serial.write(' ');
    Serial.println(sizeof(Globals));
    return;
  case 'G':
    if (a < 0 || a >= MODE_COUNT) break;
    if (a == g.mode) hexDump('G', a, &P, sizeof(P));
    else {
      readProfile(a, staging);
      hexDump('G', a, &staging, sizeof(staging));
    }
    return;
  case 'B':
    if (!stageHex(p, a)) break;
    return ok(c);
  case 'A':
  case 'C':
    if (a < 0 || a >= MODE_COUNT || crc8((uint8_t *)&staging, sizeof(Profile) - 1) != b) break;
    staging.check = b;
    if (c == 'C') EEPROM.put(profileAddr(a), staging);
    if (a == g.mode) {
      resetOutputs();
      P = staging;
    }
    return ok(c);
  case 'D':
    if (a < 0 || a >= MODE_COUNT) break;
    factoryProfile(a, staging);
    EEPROM.put(profileAddr(a), staging);
    if (a == g.mode) {
      resetOutputs();
      P = staging;
    }
    return ok(c);
  case 'M':
    if (a < 0 || a >= MODE_COUNT) break;
    if (a == g.mode) reportMode();
    else setMode(a, a + 1);
    return;
  case 'N': {
    if (a < 0 || a > 3) break;
    Macro m;
    EEPROM.get(EE_MACROS + a * (int)sizeof(Macro), m);
    hexDump('N', a, &m, sizeof(m));
    return;
  }
  case 'n':
    if (a < 0 || a > 3 || crc8((uint8_t *)&staging, sizeof(Macro)) != b) break;
    macroSlot = -1;
    EEPROM.put(EE_MACROS + a * (int)sizeof(Macro), *(Macro *)&staging);
    return ok(c);
  case 'O':
    hexDump('O', 0, &g, sizeof(g));
    return;
  case 'o': {
    if (crc8((uint8_t *)&staging, sizeof(Globals) - 1) != a) break;
    const uint8_t mode = g.mode;
    resetOutputs(); // the layout may change under a held control
    g = *(Globals *)&staging;
    g.magic = EE_MAGIC;
    g.mode = mode; // only M changes the mode
    sanitizeGlobals();
    saveGlobals();
    return ok(c);
  }
  case 'T':
    telemetry = a;
    telemetryUntil = now + SESSION_TIMEOUT_MS;
    return ok(c);
  case 'H':
    if (outputsHeld != (a != 0)) {
      resetOutputs();
      outputsHeld = a;
    }
    holdUntil = now + SESSION_TIMEOUT_MS;
    return ok(c);
  case 'K':
    if (a) {
      for (uint8_t i = 0; i < 2; i++) {
        measureCentre(sticks[i]);
        g.centre[i * 2] = sticks[i].cx + 0.5f;
        g.centre[i * 2 + 1] = sticks[i].cy + 0.5f;
      }
      g.flags |= 2;
    } else {
      g.flags &= ~2;
      initCentres();
    }
    saveGlobals();
    return ok(c);
  case 'X':
    factoryReset();
    setMode(0, 5);
    initCentres();
    return ok(c);
  }
  err(c);
}

void pollSerial(uint32_t now) {
  for (uint8_t n = 0; n < 64 && Serial.available(); n++) {
    const char c = Serial.read();
    if (c == '\n' || c == '\r') {
      line[lineLen] = 0;
      if (lineOverflow) err('?');
      else if (lineLen) handleLine(now);
      lineLen = 0;
      lineOverflow = false;
    } else if (lineLen < sizeof(line) - 1) line[lineLen++] = c;
    else lineOverflow = true;
  }
  if (telemetry && (int32_t)(now - telemetryUntil) > 0) telemetry = false;
  if (outputsHeld && (int32_t)(now - holdUntil) > 0) {
    outputsHeld = false;
    resetOutputs();
  }
}

// T <buttons hex> <lx> <ly> <rx> <ry>   bits 14/15 = volume up/down
void sendTelemetry(uint32_t now) {
  if (!telemetry || now - lastTelemetry < TELEMETRY_MS) return;
  if (Serial.availableForWrite() < 40) return; // never block the input loop
  lastTelemetry = now;
  uint16_t bits = 0;
  for (uint8_t i = 0; i < BUTTON_COUNT; i++)
    if (btn[i].pressed) bits |= 1u << i;
  if (vol[0].b.pressed) bits |= 1u << 14;
  if (vol[1].b.pressed) bits |= 1u << 15;
  char out[40];
  snprintf_P(out, sizeof(out), PSTR("T %04X %d %d %d %d\r\n"), bits, (int)stickAt(0).fx * stickSign(0),
             (int)stickAt(0).fy * stickSign(0), (int)stickAt(1).fx * stickSign(1),
             (int)stickAt(1).fy * stickSign(1));
  Serial.write(out);
}

// ============================================================================
void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  for (uint8_t r = 0; r < 3; r++) pinMode(ROW_PINS[r], INPUT);
  for (uint8_t c = 0; c < 4; c++) pinMode(COL_PINS[c], INPUT_PULLUP);
  pinMode(LEFT_SW_PIN, INPUT_PULLUP);
  pinMode(RIGHT_SW_PIN, INPUT_PULLUP);
  for (uint8_t i = 0; i < 2; i++) {
    pinMode(VOL_PINS[i], INPUT_PULLUP);
    vol[i].b.lastRaw = vol[i].b.pressed = !digitalRead(VOL_PINS[i]);
  }
  delay(20); // let the analog rails settle
  loadGlobals();
  initCentres();
  Gamepad.begin(false);
  Gamepad.setXAxisRange(-AXIS_MAX, AXIS_MAX);
  Gamepad.setYAxisRange(-AXIS_MAX, AXIS_MAX);
  Gamepad.setRxAxisRange(-AXIS_MAX, AXIS_MAX);
  Gamepad.setRyAxisRange(-AXIS_MAX, AXIS_MAX);
  Keyboard.begin();
  Mouse.begin();
  setMode(g.mode, g.mode + 1);
}

void loop() {
  const uint32_t now = millis();
  scanMatrix(now);
  scanVolume(now);
  pollSerial(now);
  if (pendingMode >= 0) {
    const uint8_t m = pendingMode;
    pendingMode = -1;
    if (m != g.mode) setMode(m, m + 1);
  }
  updateMacro(now);
  updateLed(now);
  if (consumerDown && (int32_t)(now - consumerReleaseAt) >= 0) {
    consumerDown = false;
    consumerRaw(0);
  }

  static uint32_t lastTick = 0;
  const uint32_t elapsed = now - lastTick;
  if (elapsed < TICK_MS) return;
  lastTick = now;
  const float dt = min(elapsed, (uint32_t)TICK_MS * 4) / 1000.0f;

  processStick(0, now, dt);
  processStick(1, now, dt);
  if (!outputsHeld) {
    processChords(now);
    for (uint8_t i = 0; i < BUTTON_COUNT; i++) processButton(i, now);
    updateHeld(now);
    pad.hat = hatAngle(hatBits);
    if (memcmp(&pad, &padSent, sizeof(pad))) sendPad();
  }
  for (uint8_t i = 0; i < BUTTON_COUNT; i++) btn[i].justPressed = btn[i].justReleased = false;
  sendTelemetry(now);
}
