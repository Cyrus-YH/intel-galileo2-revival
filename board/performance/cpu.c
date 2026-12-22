// Ten alternating two-second windows, five per operation.
#include "common.h"

int main(void) {
  printf("start %d C\n", temperature());
  for (int j = 0; j < 10; ++j) {
    double start = now();
    unsigned long long count = 0;
    do {
      if (j % 2)
        double_loop();
      else
        integer_loop();
      count += 50000;
    } while (now() - start < 2);
    double rate = count / 1e6 / (now() - start);
    printf("%s %.3f million iterations/s %d C\n",
           j % 2 ? "double mul+add" : "uint sum volatile", rate, temperature());
    fflush(stdout);
  }
  return 0;
}
