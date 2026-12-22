#ifndef GALILEO_BENCHMARK_COMMON_H
#define GALILEO_BENCHMARK_COMMON_H

#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double now(void) {
  struct timespec ts;
  if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
    perror("clock_gettime");
    exit(3);
  }
  return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static int temperature(void) {
  const char *path = "/sys/class/thermal/thermal_zone0/temp";
  FILE *f = fopen(path, "r");
  int value;
  if (!f || fscanf(f, "%d", &value) != 1 || value <= 0 || value >= 65000) {
    fputs("Test stopped: missing/invalid sensor or temperature >= 65 C.\n", stderr);
    exit(2);
  }
  fclose(f);
  return value / 1000;
}

static void integer_loop(void) {
  volatile unsigned sum = 0;
  for (unsigned k = 0; k < 50000; ++k) sum += k;
  if (sum != 1249975000U) exit(1);
}

static void double_loop(void) {
  double x = 1;
  for (int k = 0; k < 50000; ++k) x = x * 1.000001 + 0.000001;
  volatile double result = x;
  if (!(result > 1.10 && result < 1.11)) exit(1);
}

#endif
