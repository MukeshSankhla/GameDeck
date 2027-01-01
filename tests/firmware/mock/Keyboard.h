#pragma once
#include "Arduino.h"
struct KeyboardMock { void begin() {} void press(int k) { note("key+ %d", k >= 136 ? k - 136 : k); } void release(int k) { note("key- %d", k >= 136 ? k - 136 : k); } void releaseAll() {} };
extern KeyboardMock Keyboard;
