#ifndef GALILEO_NATIVE
#include <Arduino.h>
#include <string.h>
#endif

static char line[14];
static unsigned int used = 0;

void setup() { Serial.begin(115200); }

void loop() {
  while (Serial.available() > 0) {
    int c = Serial.read();
    if (c < 0) break;
    if (c == '\r') continue;
    if (c == '\n') {
      if (used == 13 && !memcmp(line, "PING ", 5)) {
        line[13] = 0;
        Serial.print("PONG ");
        Serial.println(line + 5);
      }
      used = 0;
    } else if (used < sizeof(line)) {
      line[used++] = (char)c;
    }
  }
  delay(1);
}
