// Intel Galileo Gen 2: onboard LED on digital pin 13.
const unsigned long intervalMs = 1000;

void setup() { pinMode(LED_BUILTIN, OUTPUT); }

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  delay(intervalMs);
  digitalWrite(LED_BUILTIN, LOW);
  delay(intervalMs);
}
