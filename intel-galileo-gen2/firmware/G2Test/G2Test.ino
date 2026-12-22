#include <Arduino.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/spi/spidev.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
#ifndef TIOCM_LOOP
#define TIOCM_LOOP 0x8000
#endif
static bool done;
static int value(const char *name) {
  char s[64] = {0};
  int f = open(name, O_RDONLY);
  if (f < 0) return -1;
  int n = read(f, s, 63);
  close(f);
  return n > 0 ? atoi(s) : -1;
}
static int pwmRead(int id, const char *prop) {
  char path[128];
  snprintf(path, sizeof(path), "/sys/class/pwm/pwmchip0/pwm%d/%s", id, prop);
  return value(path);
}
static void checkGpio() {
  for (int i = 0; i < 20; i++) {
    pinMode(i, OUTPUT);
    digitalWrite(i, LOW);
    delay(5);
    int a = digitalRead(i);
    digitalWrite(i, HIGH);
    delay(5);
    int b = digitalRead(i);
    digitalWrite(i, LOW);
    delay(5);
    int c = digitalRead(i);
    pinMode(i, INPUT);
    Serial.print("GPIO ");
    Serial.print(i);
    Serial.print(" ");
    Serial.print(a);
    Serial.print(b);
    Serial.println(c);
  }
}
static void checkPwm() {
  const int pins[] = {3, 5, 6, 9, 11, 10};
  for (int i = 0; i < 6; i++) {
    int p = pins[i], id = i * 2 + 1;
    pinMode(p, OUTPUT);
    analogWrite(p, 64);
    delay(25);
    int en = pwmRead(id, "enable"), period = pwmRead(id, "period"),
        low = pwmRead(id, "duty_cycle");
    analogWrite(p, 192);
    delay(25);
    int high = pwmRead(id, "duty_cycle");
    pinMode(p, INPUT);
    Serial.print("PWM ");
    Serial.print(p);
    Serial.print(" ");
    Serial.print(en);
    Serial.print(" ");
    Serial.print(period);
    Serial.print(" ");
    Serial.print(low);
    Serial.print(" ");
    Serial.print(high);
    Serial.print(" off=");
    Serial.println(pwmRead(id, "enable"));
  }
}
static void checkEeprom() {
  static unsigned char a[1024], b[1024];
  int fd = open("/sys/bus/i2c/devices/0-0054/eeprom", O_RDONLY);
  if (fd < 0) {
    Serial.println("EEPROM unavailable");
    return;
  }
  int x = read(fd, a, sizeof(a));
  lseek(fd, 0, SEEK_SET);
  int y = read(fd, b, sizeof(b));
  unsigned char extra;
  int end = read(fd, &extra, 1);
  close(fd);
  Serial.print("EEPROM ");
  Serial.print(x);
  Serial.print(" ");
  Serial.print(y);
  Serial.print(" same=");
  Serial.print(x == 1024 && y == x && !memcmp(a, b, 1024));
  Serial.print(" eof=");
  Serial.println(end);
}
static void checkSpi() {
  pinMode(10, OUTPUT);
  digitalWrite(10, HIGH);
  muxSelectSpi(1);
  int f = open("/dev/spidev1.0", O_RDWR);
  if (f < 0) {
    for (int i = 10; i <= 13; i++) pinMode(i, INPUT);
    Serial.println("SPI unavailable");
    return;
  }
  unsigned char tx[] = {0x55, 0xaa, 0xc3, 0x3c}, rx[4] = {0};
  struct spi_ioc_transfer tr;
  memset(&tr, 0, sizeof(tr));
  tr.tx_buf = (unsigned long)tx;
  tr.rx_buf = (unsigned long)rx;
  tr.len = 4;
  tr.speed_hz = 500000;
  tr.bits_per_word = 8;
  digitalWrite(10, LOW);
  int r = ioctl(f, SPI_IOC_MESSAGE(1), &tr);
  int e = errno;
  digitalWrite(10, HIGH);
  close(f);
  Serial.print("SPI bytes=");
  Serial.print(r);
  Serial.print(" errno=");
  Serial.println(r < 0 ? e : 0);
  for (int i = 10; i <= 13; i++) pinMode(i, INPUT);
}
static void checkUart() {
  int fd = open("/dev/ttyS0", O_RDWR | O_NOCTTY | O_NONBLOCK);
  struct termios old, raw;
  int ctrl = 0;
  if (fd < 0 || tcgetattr(fd, &old) || ioctl(fd, TIOCMGET, &ctrl)) {
    if (fd >= 0) close(fd);
    Serial.println("UART unavailable");
    return;
  }
  raw = old;
  cfmakeraw(&raw);
  cfsetispeed(&raw, B9600);
  cfsetospeed(&raw, B9600);
  raw.c_cflag |= CLOCAL | CREAD;
  int flag = TIOCM_LOOP;
  int received = 0, w = -1;
  char in[4] = {0};
  if (tcsetattr(fd, TCSANOW, &raw) == 0 && ioctl(fd, TIOCMBIS, &flag) == 0) {
    w = write(fd, "G2ok", 4);
    tcdrain(fd);
    delay(40);
    received = read(fd, in, 4);
    if (!(ctrl & flag)) ioctl(fd, TIOCMBIC, &flag);
  }
  tcsetattr(fd, TCSANOW, &old);
  close(fd);
  Serial.print("UART0 internal tx=");
  Serial.print(w);
  Serial.print(" rx=");
  Serial.print(received);
  Serial.print(" match=");
  Serial.println(received == 4 && !memcmp(in, "G2ok", 4));
}
void setup() { Serial.begin(115200); }
void loop() {
  if (!done && Serial.available() && Serial.read() == '!') {
    done = true;
    Serial.println("START G2");
    Serial.print("UART types ");
    Serial.print(value("/sys/class/tty/ttyS0/type"));
    Serial.print(" ");
    Serial.println(value("/sys/class/tty/ttyS1/type"));
    char speed[40] = {0};
    int u = open("/sys/class/udc/0000:00:14.2/current_speed", O_RDONLY);
    if (u >= 0) {
      if (read(u, speed, sizeof(speed) - 1) > 0) {
        Serial.print("USB client ");
        Serial.println(speed);
      }
      close(u);
    }
    checkEeprom();
    checkGpio();
    checkPwm();
    analogReadResolution(12);
    for (int i = 0; i < 6; i++) {
      Serial.print("ADC ");
      Serial.print(i);
      for (int k = 0; k < 4; k++) {
        Serial.print(" ");
        Serial.print(analogRead(i));
        delay(8);
      }
      Serial.println();
      pinMode(A0 + i, INPUT);
    }
    checkSpi();
    checkUart();
    Serial.println("DONE G2");
  }
  delay(20);
}
