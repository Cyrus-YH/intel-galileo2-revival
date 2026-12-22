#define GALILEO_NATIVE
// Minimal Linux i386 ABI for Galileo USB serial only.
static int sys(int n, long a = 0, long b = 0, long c = 0) {
  int r;
  asm volatile("int $0x80"
               : "=a"(r)
               : "a"(n), "b"(a), "c"(b), "d"(c)
               : "memory", "cc");
  return r;
}
static int memcmp(const char *a, const char *b, unsigned n) {
  while (n--)
    if (*a++ != *b++) return 1;
  return 0;
}
static void delay(int ms) {
  long ts[] = {ms / 1000, ms % 1000 * 1000000};
  sys(162, (long)ts);
}
static struct {
  int fd;
  unsigned char ch;
  void begin(int) {
    // TCSETS, B115200 | CS8 | CLOCAL | CREAD, VMIN=1
    unsigned flags[9] = {0, 0, 0x18b2, 0};
    ((unsigned char *)flags)[23] = 1;
    sys(54, fd, 0x5402, (long)flags);
  }
  bool available() { return sys(3, fd, (long)&ch, 1) == 1; }
  int read() { return ch; }
  void print(const char *p) {
    int n = 0;
    while (p[n]) ++n;
    while (n) {
      int r = sys(4, fd, (long)p, n);
      if (r <= 0) return;
      n -= r;
      p += r;
    }
  }
  void println(const char *p) {
    print(p);
    print("\r\n");
  }
} Serial;
#include "../SerialCheck/SerialCheck.ino"

extern "C" void run(char *tty) {
  if (!tty || tty[0] != '/') tty = (char *)"/dev/ttyGS0";
  Serial.fd = sys(5, (long)tty, 0x802);
  if (Serial.fd < 0) sys(1, 1);
  setup();
  for (;;) loop();
}
asm(".global _start\n_start:\nmov 8(%esp),%eax\nand $-16,%esp\nsub "
    "$12,%esp\npush %eax\ncall run\n");
