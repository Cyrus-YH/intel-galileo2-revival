// Single-core Galileo Gen 2: 15 s idle, 15 min loaded, 60 s recovery.
#include "common.h"
#include <unistd.h>

static double idle_seconds(void) {
  FILE *f = fopen("/proc/uptime", "r");
  double uptime, idle;
  if (!f || fscanf(f, "%lf %lf", &uptime, &idle) != 2) {
    fputs("Cannot read /proc/uptime\n", stderr);
    exit(3);
  }
  fclose(f);
  return idle;
}

int main(void) {
  setbuf(stdout, NULL);
  puts("elapsed_s,phase,temp_C,busy_pct,million_pairs_s");
  double start = now(), last = start, previous_idle = idle_seconds();
  printf("0,start,%d,,\n", temperature());
  for (int j = -3; j < 192; ++j) {
    unsigned long blocks = 0;
    int load = j >= 0 && j < 180;
    if (load) {
      double guard = now() + 1;
      do {
        integer_loop();
        double_loop();
        ++blocks;
        if (now() >= guard) {
          temperature();
          guard += 1;
        }
      } while (now() < start + 5 * (j + 4));
    } else {
      sleep(5);
    }
    double current = now(), idle = idle_seconds(), dt = current - last;
    if (dt <= 0) return 3;
    printf("%.3f,%s,%d,%.2f,%.4f\n", current - start,
           j < 0 ? "idle" : load ? "load" : "cool", temperature(),
           100 * (1 - (idle - previous_idle) / dt), blocks * 0.05 / dt);
    last = current;
    previous_idle = idle;
  }
  return 0;
}
