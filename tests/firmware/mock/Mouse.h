#pragma once
#include "Arduino.h"
enum { MOUSE_LEFT = 1, MOUSE_RIGHT = 2, MOUSE_MIDDLE = 4 };
extern int simMouseX, simMouseY;
struct MouseMock { void begin() {} void press(int b) { note("mouse+ %d", b); } void release(int b) { if (b != 7) note("mouse- %d", b); } void move(int x, int y, int w) { simMouseX += x; simMouseY += y; if (w) note("wheel %d", w); } };
extern MouseMock Mouse;
