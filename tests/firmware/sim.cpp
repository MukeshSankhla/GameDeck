// Runs firmware/gamedeck/gamedeck.ino on a PC.
//   c++ -std=c++17 -Imock -I../../firmware/gamedeck sim.cpp -o sim && ./sim
#include "Arduino.h"
#include "types.h"
#include <EEPROM.h>
#include <HID.h>
#include <Joystick.h>
#include <Keyboard.h>
#include <Mouse.h>
uint32_t simNow = 1000;
uint16_t simButtons = 0;
int simAdc[4] = {512, 512, 512, 512}, simRow = -1, simMouseX = 0, simMouseY = 0;
std::vector<std::string> simLog;
SerialMock Serial;
EEPROMMock EEPROM;
KeyboardMock Keyboard;
MouseMock Mouse;
JoyState simPad;
void note(const char *f, int a, int b, int c) { char s[64]; snprintf(s, 64, f, a, b, c); simLog.push_back(s); }
// prototypes the Arduino build would generate
void sendPad(); void setMode(uint8_t m, uint8_t blinks); void blink(uint8_t); void resetOutputs();
#include "gamedeck.ino"

int failed = 0;
#define CHECK(x) do { if (!(x)) { failed++; printf("FAIL line %d: %s | log:", __LINE__, #x); for (auto &l : simLog) printf(" [%s]", l.c_str()); puts(""); } } while (0)
void ms(int n) { while (n--) { simNow++; loop(); } }
enum { R, ZR, L, ZL, A, B, X, Y, D_UP, D_RIGHT, D_DOWN, D_LEFT, J1, J2, VU, VD };
void press(int b) { simButtons |= 1 << b; }
void lift(int b) { simButtons &= ~(1 << b); }
void tap(int b, int t = 60) { press(b); ms(t); lift(b); ms(20); }
void fresh() { simButtons = 0; ms(700); simLog.clear(); simMouseX = simMouseY = 0; Serial.out.clear(); }
std::string cmd(const std::string &s) { Serial.out.clear(); Serial.in = s + "\n"; ms(5); return Serial.out; }
bool is(std::vector<std::string> v) { return simLog == v; }
void mode(int m) { cmd("M " + std::to_string(m)); fresh(); }

int main() {
  setup();
  CHECK(g.mode == 0);
  g.flags = FLAG_LED | FLAG_STICKS_SWAPPED; // J2 and its stick on the right; other mounting options at the end
  fresh();
  // --- Ubuntu
  tap(A); ms(100);
  CHECK(is({"key+ 128", "key+ 6", "key- 6", "key- 128"})); // Ctrl+C
  fresh(); press(A); ms(900); lift(A); ms(50);
  CHECK(simLog.size() > 3 && simLog[0] == "media e9" && simLog.back() == "media e9"); // repeats, no Ctrl+C
  fresh(); press(R); ms(500);
  CHECK(is({"mouse+ 1"})); // drag
  lift(R); ms(30);
  CHECK(is({"mouse+ 1", "mouse- 1"}));
  fresh(); tap(R); ms(400);
  CHECK(is({"mouse+ 1", "mouse- 1"}));
  fresh(); tap(R); tap(R); ms(400);
  CHECK(is({"key+ 131", "key+ 14", "key- 14", "key- 131"})); // Super+K only
  fresh(); tap(J2); ms(400);
  CHECK(is({"key+ 131", "key- 131", "key+ 131", "key- 131"})); // macro
  fresh(); press(D_UP); ms(50);
  CHECK(is({"key+ 82"}));
  lift(D_UP); ms(30);
  CHECK(simLog.size() == 2);
  // stick: swapXY means X comes from A9, inverted
  fresh(); simAdc[1] = 0; ms(300);
  CHECK(simMouseX > 300 && abs(simMouseY) < 5);
  simAdc[1] = 512; ms(100); simMouseX = 0; ms(200);
  CHECK(simMouseX == 0);
  // --- volume keys
  fresh(); tap(VU, 40); ms(300);
  CHECK(is({"media e9"}));
  CHECK(g.mode == 0);
  fresh(); tap(VU, 40); tap(VU, 40); ms(50);
  CHECK(g.mode == 1);
  // --- Steam
  fresh(); press(A); ms(20);
  CHECK(simPad.b == 1);
  press(D_UP); press(D_RIGHT); ms(20);
  CHECK(simPad.hat == 45);
  simButtons = 0; ms(40);
  CHECK(simPad.b == 0 && simPad.hat == -1);
  tap(J1, 100);
  CHECK(simPad.b == 1 << 11);
  ms(60); CHECK(simPad.b == 0);
  press(J1); ms(560);
  CHECK(simPad.b == 1 << 9); // Start while held
  lift(J1); ms(30); CHECK(simPad.b == 0);
  press(J1); press(J2); ms(40);
  CHECK(simPad.b == 1 << 12);
  lift(J1); ms(700); CHECK(simPad.b == 0); // no stray L3/Select
  lift(J2); ms(60); CHECK(simPad.b == 0);
  simAdc[1] = 0; ms(120); CHECK(simPad.ax[0] >= 995);
  simAdc[1] = 512; ms(120); CHECK(simPad.ax[0] == 0);
  // --- Keyboard game
  mode(2);
  simAdc[0] = 300; ms(100); // gentle push on Y
  CHECK(simLog.size() == 1);
  simAdc[0] = 0; ms(100); // full push adds sprint
  CHECK(simLog.size() == 2 && simLog[1] == "key+ 129");
  simAdc[0] = 512; ms(100); CHECK(simLog.size() == 4);
  fresh(); press(D_UP); press(D_DOWN); ms(900);
  CHECK(g.sens[2] == 2);
  simButtons = 0; ms(50);
  // --- PS2: both clicks reach the game, Start / Select / menu are combos
  mode(3);
  press(J2); ms(20); CHECK(simPad.b == 1 << 10); // L3 at once, no hold or tap delay
  press(J1); ms(20); CHECK(simPad.b == (1 << 10 | 1 << 11)); ms(900); CHECK(simPad.b == (1 << 10 | 1 << 11));
  simButtons = 0; ms(40); CHECK(simPad.b == 0);
  press(D_LEFT); press(D_RIGHT); ms(30); CHECK(simPad.b == 1 << 9 && simPad.hat == -1); simButtons = 0; ms(40); CHECK(simPad.b == 0);
  press(D_UP); press(D_DOWN); ms(30); CHECK(simPad.b == 1 << 8 && simPad.hat == -1); simButtons = 0; ms(40);
  press(D_UP); press(J2); ms(30); CHECK(simPad.b == 1 << 12 && simPad.hat == -1); simButtons = 0; ms(40); CHECK(simPad.b == 0);
  press(D_LEFT); ms(30); CHECK(simPad.hat == 270); simButtons = 0; ms(40);
  // --- emergency
  press(VU); press(VD); ms(1300); simButtons = 0; ms(50);
  CHECK(g.mode == 0);
  // --- protocol: upload a turbo button, live then saved
  CHECK(cmd("I").rfind("I 6.5 1 0 148 24 20", 0) == 0);
  Profile q = P;
  q.btn[X] = {ACT_TURBO_KEY << 12 | 4, 0, 0};
  q.check = crc8((uint8_t *)&q, 147);
  auto upload = [&](const void *d, int n) {
    for (int i = 0; i < n; i += 30) {
      std::string s = "B " + std::to_string(i) + " ";
      for (int k = i; k < n && k < i + 30; k++) { char h[3]; snprintf(h, 3, "%02x", ((const uint8_t *)d)[k]); s += h; }
      CHECK(cmd(s) == "OK B\r\n");
    }
  };
  upload(&q, 148);
  CHECK(cmd("A 0 " + std::to_string((uint8_t)(q.check + 1))) == "ERR A\r\n");
  CHECK(cmd("A 0 " + std::to_string(q.check)) == "OK A\r\n");
  fresh(); press(X); ms(400); lift(X); ms(50);
  CHECK(simLog.size() >= 8 && simLog.back() == "key- 4");
  setMode(1, 0); setMode(0, 0);
  CHECK(P.btn[X].tap != q.btn[X].tap); // "A" was not persisted
  upload(&q, 148); cmd("C 0 " + std::to_string(q.check));
  setMode(1, 0); setMode(0, 0);
  CHECK(P.btn[X].tap == q.btn[X].tap);
  // --- output hold expires on its own
  cmd("H 1"); fresh(); press(B); ms(100);
  CHECK(simLog.empty());
  lift(B); ms(5200); tap(D_UP);
  CHECK(simLog.size() == 2);
  CHECK(cmd("T 1") == "OK T\r\n" || Serial.out.find("OK T") != std::string::npos);
  Serial.out.clear(); ms(50); CHECK(Serial.out.find("T 0000 0 0 0 0") != std::string::npos);
  CHECK(cmd("Z").find("ERR Z") != std::string::npos);
  CHECK(cmd(std::string(200, 'B')).find("ERR ?") != std::string::npos);
  cmd("T 0");
  // mode chord fires once and never chains
  Profile c = P; c.chord[0] = {D_UP, D_DOWN, ACT_SYSTEM << 12 | SYS_NEXT_MODE}; c.check = crc8((uint8_t *)&c, 147);
  upload(&c, 148); cmd("A 0 " + std::to_string(c.check));
  fresh(); press(D_UP); press(D_DOWN); ms(2500); CHECK(g.mode == 1);
  simButtons = 0; ms(50);
  // --- factory reset and settings survive a reboot
  cmd("X"); CHECK(g.mode == 0 && P.btn[X].tap != q.btn[X].tap);
  cmd("M 3"); setup(); CHECK(g.mode == 3);
  // --- how the parts are mounted
  g.mode = 1; setMode(1, 0); g.flags = FLAG_LED | FLAG_DPAD_TURNED | FLAG_STICKS_SWAPPED; fresh();
  press(D_UP); ms(30); CHECK(simPad.hat == 180); lift(D_UP); ms(30);
  press(D_DOWN); ms(30); CHECK(simPad.hat == 0); lift(D_DOWN); ms(30);
  press(D_LEFT); ms(30); CHECK(simPad.hat == 90); lift(D_LEFT); ms(30);
  press(D_RIGHT); ms(30); CHECK(simPad.hat == 270); lift(D_RIGHT); ms(30);
  simAdc[1] = 0; ms(120); // the stick on A8/A9 is now the right one, same direction
  CHECK(simPad.ax[0] >= 995 && simPad.ax[1] == 0 && simPad.ax[2] == 0);
  g.flags |= FLAG_RIGHT_TURNED; ms(50); CHECK(simPad.ax[0] <= -995);
  simAdc[1] = 512; ms(120);
  press(J2); ms(600); CHECK(simPad.b == 1 << 8); lift(J2); ms(40); // its click moved with it: Select
  g.flags |= FLAG_CLICKS_SWAPPED; fresh(); // clicks exchanged, sticks untouched
  press(J2); ms(600); CHECK(simPad.b == 1 << 9); lift(J2); ms(40); // Start
  press(J1); ms(600); CHECK(simPad.b == 1 << 8); lift(J1); ms(40); // Select
  simAdc[1] = 0; ms(120); CHECK(abs(simPad.ax[0]) >= 995 && simPad.ax[2] == 0); simAdc[1] = 512; ms(120);
  // --- updating from 6.0 keeps edits and adds the flags
  upload(&q, 148); cmd("C 0 " + std::to_string(q.check));
  g.magic = 0xD6; g.flags = 1; g.debounce = 9; saveGlobals(); setup();
  CHECK(g.flags == 13 && g.debounce == 9 && EEPROM.mem[0] == 0xD7);
  setMode(0, 0); CHECK(P.btn[X].tap == q.btn[X].tap);
  puts(failed ? "FAILED" : "firmware simulation OK");
  return failed != 0;
}
