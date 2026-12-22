#pragma once
// Minimal host-side test double for BlinkSerial and SerialCheck.
#include <assert.h>
#include <stdio.h>
#include <string.h>

enum { LED_BUILTIN = 13, OUTPUT = 1, HIGH = 1, LOW = 0 };
static unsigned long ticks;
static int led;
static unsigned long millis() { return ticks; }
static void delay(unsigned long ms) { ticks += ms; }
static void pinMode(int pin, int mode) {
  assert(pin == LED_BUILTIN && mode == OUTPUT);
}
static void digitalWrite(int pin, int level) {
  assert(pin == LED_BUILTIN);
  led = level;
}
static int digitalRead(int pin) {
  assert(pin == LED_BUILTIN);
  return led;
}

struct MockSerial {
  const char* input = "";
  char output[2048] = {};
  void begin(int baud) { assert(baud == 115200); }
  bool available() const { return *input != 0; }
  int read() { return *input ? (unsigned char)*input++ : -1; }
  void print(const char* value) {
    assert(strlen(output) + strlen(value) < sizeof(output));
    strcat(output, value);
  }
  void print(unsigned long value) {
    char buffer[32];
    snprintf(buffer, sizeof(buffer), "%lu", value);
    print(buffer);
  }
  void println(const char* text) { print(text); print("\r\n"); }
  void println(unsigned long value) { print(value); print("\r\n"); }
};
static MockSerial Serial;
