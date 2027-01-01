#pragma once
#include "Arduino.h"
struct HIDSubDescriptor { HIDSubDescriptor(const void *, int) {} };
struct HIDMock { void AppendDescriptor(HIDSubDescriptor *) {} void SendReport(int, const void *d, int) { int k = *(const uint16_t *)d; if (k) note("media %x", k); } };
inline HIDMock &HID() { static HIDMock h; return h; }
