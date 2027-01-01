#pragma once
#include "Arduino.h"
#define JOYSTICK_DEFAULT_REPORT_ID 3
#define JOYSTICK_TYPE_GAMEPAD 5
struct JoyState { int b, ax[4], hat; };
extern JoyState simPad;
struct Joystick_ {
  JoyState s{};
  Joystick_(int, int, int, int, bool, bool, bool, bool, bool, bool, bool, bool, bool, bool, bool) {}
  void begin(bool) {}
  void setButton(int i, int v) { v ? s.b |= 1 << i : s.b &= ~(1 << i); }
  void setXAxis(int v) { s.ax[0] = v; } void setYAxis(int v) { s.ax[1] = v; }
  void setRxAxis(int v) { s.ax[2] = v; } void setRyAxis(int v) { s.ax[3] = v; }
  void setXAxisRange(int, int) {} void setYAxisRange(int, int) {} void setRxAxisRange(int, int) {} void setRyAxisRange(int, int) {}
  void setHatSwitch(int, int v) { s.hat = v; }
  void sendState() { simPad = s; }
};
