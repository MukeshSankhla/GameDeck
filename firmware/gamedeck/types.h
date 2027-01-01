// Shared types. Kept in a header because the Arduino build generates function
// prototypes above the sketch body.
//
// Profile, Macro and Globals are the EEPROM *and* serial wire format. They are
// mirrored byte-for-byte in app/gamedeck/protocol.py - change both together
// and bump PROTO_VERSION.
#pragma once
#include <Arduino.h>

// A 16-bit "action": what a button, stick direction, chord or macro step does.
//   KEY / TURBO_KEY   [type:4][mods:4][HID usage:8]  mods: 1 ctrl 2 shift 4 alt 8 super
//   everything else   [type:4][value:12]
typedef uint16_t Action;
enum ActionType : uint8_t {
  ACT_NONE = 0,
  ACT_KEY = 1,
  ACT_MOUSE = 2,    // 1 left, 2 right, 4 middle
  ACT_WHEEL = 3,    // 1 up, 2 down
  ACT_PAD = 4,      // gamepad button 0..12
  ACT_HAT = 5,      // 0 up, 1 right, 2 down, 3 left
  ACT_CONSUMER = 6, // USB consumer usage
  ACT_SYSTEM = 7,   // see SystemAction
  ACT_MACRO = 8,    // macro slot 0..3
  ACT_TURBO_KEY = 9,
  ACT_TURBO_MOUSE = 10,
  ACT_TURBO_PAD = 11,
};
enum SystemAction : uint8_t { SYS_NEXT_MODE = 0, SYS_PREV_MODE = 1, SYS_CYCLE_SENS = 2, SYS_SET_MODE = 16 };

enum StickRole : uint8_t {
  ROLE_NONE = 0, ROLE_MOUSE = 1, ROLE_SCROLL = 2, ROLE_KEYS = 3, ROLE_PAD_LEFT = 4, ROLE_PAD_RIGHT = 5
};

struct __attribute__((packed)) StickCfg { // 22 bytes
  uint8_t role;
  uint8_t deadzone;  // raw ADC units
  uint8_t outer;     // raw ADC units / 2: deflection treated as 100 %
  uint8_t linear;    // % linear share of the response curve (rest is quadratic)
  uint8_t speed;     // mouse: px/s / 10.  scroll: % of normal rate
  uint8_t yScale;    // % vertical speed
  uint8_t flags;     // 1 invert X, 2 invert Y
  uint8_t anti;      // % anti-deadzone (gamepad roles)
  uint8_t smoothing; // % weight of a new sample; 100 = raw
  uint8_t keyOn;     // % deflection that presses a direction key
  uint8_t outerOn;   // % deflection that presses the outer-ring action
  uint8_t reserved;
  Action dir[4];     // up, right, down, left
  Action outerAct;   // e.g. sprint
};
struct __attribute__((packed)) ButtonCfg { Action tap, hold, dbl; };
struct __attribute__((packed)) ChordCfg { uint8_t a, b; Action act; };

struct __attribute__((packed)) Profile { // 148 bytes
  StickCfg stick[2];   // left, right
  uint8_t hold10;      // long-press threshold, ms / 10
  uint8_t dbl10;       // double-tap window, ms / 10
  ButtonCfg btn[14];
  ChordCfg chord[4];
  uint8_t reserved;
  uint8_t check;       // crc8 of everything above
};
struct __attribute__((packed)) MacroStep { Action act; uint8_t wait10; };
struct __attribute__((packed)) Macro { MacroStep step[8]; }; // 24 bytes

struct __attribute__((packed)) Globals { // 20 bytes
  uint8_t magic;
  uint8_t mode;       // last active profile
  uint8_t bootMode;   // 0..3 fixed, 255 = last used
  uint8_t cycleMask;  // profiles reachable with the volume double-tap
  uint8_t debounce;   // ms
  uint8_t flags;      // see GlobalFlag
  uint8_t sens[4];    // sensitivity level per profile, 0..3
  int16_t centre[4];  // lx ly rx ry
  uint8_t reserved, check;
};

enum GlobalFlag : uint8_t {
  FLAG_LED = 1,
  FLAG_STORED_CENTRE = 2,
  // How the parts sit in the shell. Applied before anything else sees the input.
  FLAG_DPAD_TURNED = 4,
  FLAG_STICKS_SWAPPED = 8,
  FLAG_LEFT_TURNED = 16, // directions of whichever stick ends up on the left
  FLAG_RIGHT_TURNED = 32,
  FLAG_CLICKS_SWAPPED = 64 // stick clicks J1 and J2, on top of FLAG_STICKS_SWAPPED
};

struct ButtonState {
  bool pressed, lastRaw, justPressed, justReleased;
  uint32_t lastChange, pressStart;
};
struct Stick {
  uint8_t pinX, pinY;
  bool swapXY, invX, invY;
  float cx, cy, fx, fy;
};
struct Held { // one output that is currently being driven
  Action act;
  bool turboOn;
  uint16_t since; // ms, low 16 bits; drives turbo and auto-repeat
};
struct ButtonRun {
  uint8_t phase;
  bool tapPending;
  uint32_t t; // release time of a pending tap, or end of a pulse
};
struct PadState {
  uint16_t buttons;
  int16_t axis[4];
  int16_t hat;
};
struct VolumeState {
  ButtonState b;
  bool tapPending, repeated, consumed;
  uint32_t releaseTime, lastRepeat;
};
