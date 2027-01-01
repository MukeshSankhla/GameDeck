#pragma once
#include "Arduino.h"
struct EEPROMMock {
  uint8_t mem[1024];
  EEPROMMock() { memset(mem, 0xFF, 1024); }
  void update(int a, uint8_t v) { mem[a] = v; }
  template <class T> void get(int a, T &t) { memcpy((void *)&t, mem + a, sizeof t); }
  template <class T> void put(int a, const T &t) { memcpy(mem + a, (const void *)&t, sizeof t); }
};
extern EEPROMMock EEPROM;
