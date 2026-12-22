"""Sample Galileo temperature and process CPU use with Python 2.7 or Python 3."""

from __future__ import print_function

import argparse
import glob
import sys
import time


def metrics():
    with open("/proc/stat") as f:
        fields = list(map(int, f.readline().split()[1:9]))
    return sum(fields), sum(fields) - fields[3] - fields[4]


def processes():
    d = {}
    for name in glob.glob("/proc/[0-9]*/stat"):
        try:
            with open(name) as stream:
                row = stream.read()
            before, after = row.rsplit(")", 1)
            record = after.split()
            d[before] = int(record[11]) + int(record[12])
        except (IOError, IndexError, ValueError):
            pass
    return d


def temp():
    with open("/sys/class/thermal/thermal_zone0/temp") as f:
        return float(f.read()) / 1000


def rss():
    with open("/proc/self/status") as f:
        return int(next(x for x in f if x.startswith("VmRSS:")).split()[1])


def report(length):
    print(sys.version.split()[0], "RSS KiB", rss())
    begin = processes()
    start, busy = metrics()
    temperatures = [temp()]
    for _ in range(length):
        time.sleep(1)
        temperatures.append(temp())
    end, active = metrics()
    if end <= start:
        raise RuntimeError("CPU counters did not advance")
    after = processes()
    print(
        "seconds",
        length,
        "C min/mean/max",
        min(temperatures),
        sum(temperatures) / len(temperatures),
        max(temperatures),
        "RSS KiB",
        rss(),
        "system busy %",
        round(100.0 * (active - busy) / (end - start), 2),
    )
    for t, name in sorted(
        [(after[k] - begin[k], k) for k in after if k in begin], reverse=True
    )[:7]:
        print(name + ")", round(t * 100.0 / (end - start), 3), "%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seconds", nargs="?", type=int, default=60)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("seconds must be positive")
    report(args.seconds)
