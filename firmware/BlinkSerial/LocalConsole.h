#pragma once
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

// Hand the physical sketch UART to a local BusyBox session. No network
// listener.
static pid_t consolePid = -1;
static int consoleFd = -1;
static struct termios originalTty;

static void returnToSketch() {
  tcsetattr(consoleFd, TCSANOW, &originalTty);
  close(consoleFd);
  consoleFd = -1;
  consolePid = -1;
  Serial.begin(115200);
  Serial.println("END CONSOLE");
}

static void openConsole(bool interactive = false, int cols = 80,
                        int rows = 24) {
  // Galileo launcher supplies Serial's device path as argv[1].
  char args[256] = {};
  int fd = open("/proc/self/cmdline", O_RDONLY);
  int n = fd < 0 ? -1 : read(fd, args, sizeof(args) - 1);
  if (fd >= 0) close(fd);
  const char *path = args + strlen(args) + 1;
  if (n <= 0 || path >= args + n || strncmp(path, "/dev/", 5)) {
    Serial.println("ERR TTY PATH");
    return;
  }
  consoleFd = open(path, O_RDWR | O_NOCTTY);
  if (consoleFd < 0 || tcgetattr(consoleFd, &originalTty)) {
    if (consoleFd >= 0) close(consoleFd);
    Serial.println("ERR TTY OPEN");
    return;
  }
  Serial.println("BEGIN CONSOLE");
  delay(20);
  Serial.end();
  struct termios tty = originalTty;
  tty.c_lflag = ICANON | ISIG | IEXTEN;
  if (interactive) tty.c_lflag |= ECHO | ECHOE | ECHOK | ECHOCTL | ECHOKE;
  tty.c_cc[VINTR] = 3;
  tty.c_cc[VQUIT] = 28;
  tty.c_cc[VSUSP] = 26;
  tty.c_cc[VKILL] = 21;
  tty.c_cc[VWERASE] = 23;
  tty.c_cc[VREPRINT] = 18;
  tty.c_cc[VLNEXT] = 22;
  tty.c_cc[VMIN] = 1;
  struct winsize ws = {};
  ws.ws_col = cols;
  ws.ws_row = rows;
  ioctl(consoleFd, TIOCSWINSZ, &ws);
  tty.c_iflag = ICRNL;
  tty.c_oflag = OPOST | ONLCR;
  tty.c_cc[VEOF] = 4;
  tty.c_cc[VERASE] = 127;
  if (tcsetattr(consoleFd, TCSANOW, &tty)) {
    returnToSketch();
    return;
  }
  consolePid = fork();
  if (consolePid < 0) {
    returnToSketch();
    return;
  }
  if (consolePid == 0) {
    for (int i = 0; i < 3; ++i)
      if (dup2(consoleFd, i) < 0) _exit(120);
    for (int i = 3; i < 1024; ++i) close(i);
    if (setgroups(0, NULL) || setgid(65534) || setuid(65534) ||
        prctl(38, 1UL, 0UL, 0UL, 0UL) || chdir("/")) {
      const char msg[] = "ERR CONSOLE PERMISSIONS\n";
      write(2, msg, sizeof(msg) - 1);
      _exit(121);
    }
    if (setsid() < 0 || ioctl(0, TIOCSCTTY, 0) < 0 ||
        tcsetpgrp(0, getpgrp()) < 0) {
      const char msg[] = "WARN no controlling tty\n";
      write(2, msg, sizeof(msg) - 1);
    }
    sigset_t empty;
    sigemptyset(&empty);
    sigprocmask(SIG_SETMASK, &empty, NULL);
    const int signals[] = {SIGCHLD, SIGINT,  SIGQUIT, SIGTSTP,
                           SIGTTIN, SIGTTOU, SIGHUP,  SIGPIPE};
    for (unsigned i = 0; i < sizeof(signals) / sizeof(signals[0]); i++)
      signal(signals[i], SIG_DFL);
    char *const env[] = {(char *)"PATH=/bin:/sbin:/usr/bin:/usr/sbin",
                         (char *)"HOME=/tmp",
                         (char *)(interactive ? "TERM=xterm" : "TERM=dumb"),
                         (char *)"PS1=galileo$ ",
                         (char *)"PS2=more> ",
                         NULL};
    execle("/bin/sh", "sh", "-i", (char *)NULL, env);
    _exit(122);
  }
}

static bool consoleActive() {
  if (consolePid <= 0) return false;
  int status;
  pid_t p = waitpid(consolePid, &status, WNOHANG);
  if (p == 0 || (p < 0 && errno == EINTR)) return true;
  returnToSketch();
  return false;
}
