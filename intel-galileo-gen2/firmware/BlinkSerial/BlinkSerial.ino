#include <Arduino.h>
#include <string.h>

#include "LinuxReport.h"
#if defined(GALILEO_ENABLE_CONSOLE) && GALILEO_ENABLE_CONSOLE
#include "LocalConsole.h"
#else
// The default firmware never hands USB over to an unauthenticated shell.
static const int consolePid = -1;
#endif

static unsigned long intervalMs = 1000, lastMs, edges;
static bool lit = true;
static char line[32];
static unsigned used;
static bool invalid;

void setMode(bool on, unsigned long interval) {
  lit = on;
  intervalMs = interval;
  digitalWrite(LED_BUILTIN, lit ? HIGH : LOW);
  edges = 0;
  lastMs = millis();
}

void reportState() {
  Serial.print("MODE=");
  Serial.print(intervalMs ? "BLINK" : (lit ? "ON" : "OFF"));
  Serial.print(" MS=");
  Serial.print(intervalMs);
  Serial.print(" D13=");
  Serial.print(digitalRead(LED_BUILTIN));
  Serial.print(" EDGES=");
  Serial.println(edges);
}

void interpret() {
#if defined(GALILEO_ENABLE_CONSOLE) && GALILEO_ENABLE_CONSOLE
  int cols, rows;
  char extra;
  if (sscanf(line, "TTY %3d %3d%c", &cols, &rows, &extra) == 2 && cols >= 20 &&
      cols <= 500 && rows >= 5 && rows <= 250) {
    openConsole(true, cols, rows);
    return;
  }
  if (!strcmp(line, "CONSOLE")) {
    openConsole();
    return;
  }
#endif
  if (!strcmp(line, "INFO")) {
    linuxReport();
    return;
  }
  if (!strcmp(line, "ON"))
    setMode(true, 0);
  else if (!strcmp(line, "OFF"))
    setMode(false, 0);
  else if (!strncmp(line, "BLINK ", 6)) {
    unsigned long value = 0;
    for (char *p = line + 6; *p; ++p) {
      if (*p < '0' || *p > '9') {
        value = 0;
        break;
      }
      value = value * 10 + (*p - '0');
      if (value > 60000) break;
    }
    if (value < 20 || value > 60000) {
      Serial.println("ERR BLINK 20..60000");
      return;
    }
    setMode(true, value);
  } else if (strcmp(line, "STATUS")) {
    Serial.println("ERR COMMAND");
    return;
  }
  reportState();
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
  setMode(true, 1000);
}

// Serial RX is buffered by the Galileo core. Yield on idle loops, but
// wake by the next LED deadline even for short BLINK intervals.
static void idleUntilNextEdge(unsigned long limitMs) {
  if (intervalMs) {
    unsigned long elapsed = millis() - lastMs;
    if (elapsed >= intervalMs) return;
    unsigned long remaining = intervalMs - elapsed;
    if (remaining < limitMs) limitMs = remaining;
  }
  delay(limitMs);
}

void loop() {
  unsigned long now = millis();
  if (intervalMs && now - lastMs >= intervalMs) {
    lastMs = now;
    lit = !lit;
    digitalWrite(LED_BUILTIN, lit ? HIGH : LOW);
    ++edges;
  }
#if defined(GALILEO_ENABLE_CONSOLE) && GALILEO_ENABLE_CONSOLE
  if (consoleActive()) {
    idleUntilNextEdge(40);
    return;
  }
#endif
  for (int i = 0; i < 32 && consolePid < 0 && Serial.available(); ++i) {
    int c = Serial.read();
    if (c < 0) break;
    if (c == '\r' || c == '\n') {
      line[used] = 0;
      if (invalid)
        Serial.println("ERR COMMAND");
      else if (used)
        interpret();
      used = 0;
      invalid = false;
    } else if (c < 32 || c > 126 || used >= sizeof(line) - 1)
      invalid = true;
    else
      line[used++] = (char)c;
  }
  if (consolePid < 0 && !Serial.available()) idleUntilNextEdge(16);
}
