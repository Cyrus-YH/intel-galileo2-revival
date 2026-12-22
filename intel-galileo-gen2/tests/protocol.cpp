// Compile the real sketches against a deterministic clock, GPIO and serial port.
#include <Arduino.h>
#ifdef NDEBUG
#error This test needs assertions enabled.
#endif

namespace blink {
#include "../firmware/BlinkSerial/BlinkSerial.ino"
}
namespace ping {
#include "../firmware/SerialCheck/SerialCheck.ino"
}

static void exchange(void (*loop)(), const char* incoming, const char* expected) {
  Serial.output[0] = 0;
  Serial.input = incoming;
  for (int i = 0; i < 8 && Serial.available(); ++i) loop();
  assert(!Serial.available());
  if (strcmp(Serial.output, expected) != 0) {
    fprintf(stderr, "Input [%s] expected [%s] received [%s]\n", incoming, expected, Serial.output);
    assert(false);
  }
}

int main() {
  blink::setup();
  exchange(blink::loop, "STATUS\r\n", "MODE=BLINK MS=1000 D13=1 EDGES=0\r\n");
  exchange(blink::loop, "OFF\n", "MODE=OFF MS=0 D13=0 EDGES=0\r\n");
  exchange(blink::loop, "BLINK 19\nBLINK 60001\n", "ERR BLINK 20..60000\r\nERR BLINK 20..60000\r\n");
  exchange(blink::loop, "BLINK 2x\nBLINK -20\n", "ERR BLINK 20..60000\r\nERR BLINK 20..60000\r\n");
  exchange(blink::loop, "CONSOLE\nTTY 80 24\n", "ERR COMMAND\r\nERR COMMAND\r\n");
  exchange(blink::loop, "ON\t\n12345678901234567890123456789012\nSTATUS\n",
           "ERR COMMAND\r\nERR COMMAND\r\nMODE=OFF MS=0 D13=0 EDGES=0\r\n");
  exchange(blink::loop, "O", "");
  exchange(blink::loop, "N\r", "MODE=ON MS=0 D13=1 EDGES=0\r\n");
  exchange(blink::loop, "BLINK 60000\n", "MODE=BLINK MS=60000 D13=1 EDGES=0\r\n");
  ticks = ~0UL - 10;
  exchange(blink::loop, "BLINK 20\n", "MODE=BLINK MS=20 D13=1 EDGES=0\r\n");
  blink::loop();  // The first idle sleep crossed zero. Only 4 ms remain.
  assert(ticks == 9 && led == HIGH);
  exchange(blink::loop, "STATUS\n", "MODE=BLINK MS=20 D13=0 EDGES=1\r\n");
  ping::setup();
  exchange(ping::loop, "PING a1b2c3d4\r\n", "PONG a1b2c3d4\r\n");
  exchange(ping::loop, "PING short\nPING 000000000\nNOPE 01234567\n", "");
  exchange(ping::loop, "PING 0123", "");
  exchange(ping::loop, "4567\n", "PONG 01234567\r\n");
  puts("PASS serial commands, limits, error recovery, timer rollover and PING/PONG");
}
