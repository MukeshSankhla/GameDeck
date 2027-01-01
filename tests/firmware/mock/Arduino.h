// Just enough Arduino to run the sketch on a PC with simulated pins and USB.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#define PROGMEM
#define PSTR(s) s
#define F(s) s
#define pgm_read_byte(p) (*(const uint8_t *)(p))
#define pgm_read_word(p) (*(const uint16_t *)(p))
#define memcpy_P memcpy
#define snprintf_P snprintf
#define constrain(v, a, b) ((v) < (a) ? (a) : (v) > (b) ? (b) : (v))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
enum { INPUT, OUTPUT, INPUT_PULLUP, LOW = 0, HIGH = 1, A8 = 100, A9, A10, A11 };
extern uint32_t simNow;
extern uint16_t simButtons; // bits 0..13 buttons, 14/15 volume up/down
extern int simAdc[4];
extern int simRow;
extern std::vector<std::string> simLog;
void note(const char *fmt, int a = 0, int b = 0, int c = 0);
inline uint32_t millis() { return simNow; }
inline void delay(int ms) { simNow += ms; }
inline void delayMicroseconds(int) {}
inline void pinMode(int p, int m) { if (p < 3) simRow = m == OUTPUT ? p : -1; }
inline void digitalWrite(int, int) {}
inline int analogRead(int p) { return simAdc[p - A8]; }
inline int digitalRead(int p) {
  int bit = p == 11 ? 12 : p == 7 ? 13 : p == 22 ? 14 : p == 21 ? 15 : simRow >= 0 ? simRow * 4 + p - 3 : -1;
  return bit >= 0 && (simButtons >> bit & 1) ? LOW : HIGH;
}
struct SerialMock {
  std::string in, out;
  void begin(long) {}
  int available() { return in.size(); }
  int availableForWrite() { return 64; }
  int read() { int c = in[0]; in.erase(0, 1); return c; }
  void write(char c) { out += c; }
  void write(const char *s) { out += s; }
  void print(const char *s) { out += s; }
  void print(char c) { out += c; }
  void println(char c) { out += c; println(); }
  void print(size_t v) { out += std::to_string(v); }
  void print(int v) { out += std::to_string(v); }
  void println() { out += "\r\n"; }
  void println(const char *s) { out += s; println(); }
  void println(size_t v) { print(v); println(); }
  void println(int v) { print(v); println(); }
};
extern SerialMock Serial;
