"""Check Galileo recordings offline. No serial, SSH or device access is needed."""

import argparse
import csv
import math
import re
import statistics
from pathlib import Path

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_pins(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    require(lines[:1] == ["START G2"] and lines[-1:] == ["DONE G2"], "Incomplete G2 capture")
    for expected in ("UART0 internal tx=4 rx=4 match=1", "SPI bytes=4 errno=0",
                     "EEPROM 1024 1024 same=1 eof=0"):
        require(lines.count(expected) == 1, f"Missing or duplicate result: {expected}")
    gpio = [s for s in lines if s.startswith("GPIO ")]
    require(gpio == [f"GPIO {pin} 010" for pin in range(20)], "GPIO readback mismatch")
    pins = []
    for line in (s for s in lines if s.startswith("PWM ")):
        match = re.fullmatch(r"PWM (\d+) 1 (\d+) (\d+) (\d+) off=0", line)
        require(match, f"PWM setup or cleanup failed: {line}")
        pin, period, low, high = map(int, match.groups())
        require(period > 0 and abs(low / period - 0.25) < 0.01 and
                abs(high / period - 0.75) < 0.01, f"PWM duty mismatch on D{pin}")
        pins.append(pin)
    require(sorted(pins) == [3, 5, 6, 9, 10, 11], "Missing or duplicate PWM pin")
    adc = [list(map(int, s.split()[1:])) for s in lines if s.startswith("ADC ")]
    require(len(adc) == 6, "Expected six ADC channels")
    for channel, row in enumerate(adc):
        require(len(row) == 5 and row[0] == channel and all(0 <= v <= 4095 for v in row[1:]),
                f"Invalid data for A{channel}")
    return "GPIO 20/20, PWM 6/6, ADC 6/6, UART0 loopback, SPI transaction, EEPROM read"


def fan_summary(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        require(reader.fieldnames == ["elapsed_s", "phase", "temp_C", "busy_pct", "million_pairs_s"],
                "Unexpected fan CSV header")
        rows = list(reader)
    phases = [r["phase"] for r in rows]
    require(phases == ["start"] + ["idle"] * 3 + ["load"] * 180 + ["cool"] * 12,
            "Incomplete or out-of-order load test")
    previous = -1.0
    for index, row in enumerate(rows):
        elapsed, temperature = float(row["elapsed_s"]), float(row["temp_C"])
        require(None not in row and math.isfinite(elapsed) and math.isfinite(temperature)
                and elapsed > previous, f"Invalid fan sample {index}")
        if index:
            busy, rate = float(row["busy_pct"]), float(row["million_pairs_s"])
            require(-2 <= busy <= 102 and math.isfinite(rate) and
                    (rate > 0 if row["phase"] == "load" else rate == 0),
                    f"Invalid load metrics at {elapsed} s")
        previous = elapsed
    load = [row for row in rows if row["phase"] == "load"]
    temps = [float(row["temp_C"]) for row in load]
    rates = [float(row["million_pairs_s"]) for row in load]
    return {
        "samples": len(load),
        "seconds": float(load[-1]["elapsed_s"]) - float(rows[3]["elapsed_s"]),
        "minimum": min(temps),
        "maximum": max(temps),
        "busy": statistics.mean(float(row["busy_pct"]) for row in load),
        "first_minute": statistics.mean(rates[:12]),
        "last_minute": statistics.mean(rates[-12:]),
    }


def thermal_summary(path, services=False, hz=100):
    """Read cumulative counters from board/sample-{sketch,services}.sh."""
    rows = []
    for text in path.read_text(encoding="utf-8-sig").splitlines():
        if not text.strip():
            continue
        parts = text.split()
        if services:
            require(parts[0] == "sample", "Expected a service sample")
            parts = parts[1:]
        row = list(map(float, parts))
        require(len(row) == (10 if services else 12) and all(map(math.isfinite, row)),
                f"Invalid columns in {path.name}")
        require(not rows or row[0] > rows[-1][0], "Sample time did not advance")
        rows.append(row)
    require(len(rows) == (10 if services else 25), "Incomplete thermal capture")
    delta = [end - start for start, end in zip(rows[0], rows[-1])]
    total = sum(delta[2:9])
    require(total > 0 and hz > 0, "Invalid CPU counters")
    summary = {
        "cpu": 100 * (total - delta[5] - delta[6]) / total,
        "temp": statistics.mean(row[1] / 1000 for row in rows),
    }
    if services:
        summary["free_buffers_cached_mib"] = statistics.mean(row[-1] for row in rows) / 1024
    else:
        require(min(delta[9:]) >= 0, "Sketch counters restarted during capture")
        summary["sketch_cpu"] = 100 * (delta[9] + delta[10]) / delta[0] / hz
        summary["switches_per_second"] = delta[11] / delta[0]
    return summary


def quick_benchmarks(folder):
    cpu = (folder / "cpu.txt").read_text(encoding="ascii")
    bench = (folder / "bench.txt").read_text(encoding="ascii")
    tcp = (folder / "tcp.txt").read_text(encoding="ascii")

    def extract(text, pattern, count=1):
        values = [float(v) for v in re.findall(pattern, text, flags=re.MULTILINE)]
        require(len(values) == count and all(v > 0 and math.isfinite(v) for v in values),
                f"Unexpected results for {pattern}")
        return statistics.median(values)

    return {
        "uint_Miter_s": extract(cpu, r"^uint sum volatile ([\d.]+) million", 5),
        "double_Miter_s": extract(cpu, r"^double mul\+add ([\d.]+) million", 5),
        "python_iter_s": extract(bench, r"^Python sum iterations/s .* median ([\d.]+) "),
        "copy_MiB_s": extract(bench, r"^copy MiB/s .* median ([\d.]+) "),
        "sha256_MiB_s": extract(bench, r"^SHA256 MiB/s .* median ([\d.]+) "),
        "write_MiB_s": extract(bench, r"^SD write fsync MiB/s ([\d.]+) "),
        "read_MiB_s": extract(bench, r"^SD read MiB/s ([\d.]+) "),
        "receive_Mbps": extract(tcp, r"^PC to board Mbps ([\d.]+)"),
        "send_Mbps": extract(tcp, r"^board to PC Mbps ([\d.]+)"),
    }


def show(label, data):
    fields = []
    for key, value in data.items():
        formatted = str(value) if isinstance(value, int) else f"{value:.4f}"
        fields.append(f"{key}={formatted}")
    print(label, " ".join(fields))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["all", "pins", "fan", "thermal", "services", "bench"],
                        nargs="?", default="all")
    parser.add_argument("path", nargs="?", type=Path, help="Custom file, or folder for bench/all")
    parser.add_argument("--hz", type=int, default=100, help="getconf CLK_TCK on the board")
    args = parser.parse_args()
    location = args.path
    if args.kind == "all":
        root = location or SAMPLES
        hardware = root / "hardware"
        print("Pins", check_pins((hardware / "pins.txt").read_text(encoding="ascii")))
        checks = (hardware / "memory-sd.txt").read_text(encoding="ascii")
        for marker in ("PASS integer float SHA256", "PASS RAM 16 MiB 55/AA", "PASS SD 4MiB fsync SHA256"):
            require(marker in checks, f"Missing {marker}")
        require((hardware / "network.txt").read_text(encoding="ascii").startswith(
            "PASS wired SSH roundtrip 262144 bytes "), "Missing wired SSH round trip")
        print("PASS recorded CPU, RAM, storage and wired SSH checks")
        show("Bench", quick_benchmarks(root / "performance"))
        show("Fan", fan_summary(root / "performance/fan.csv"))
        for kind in ("thermal", "services"):
            for name in ("before", "after"):
                show(f"{kind}/{name}", thermal_summary(root / kind / f"{name}.txt",
                                                      kind == "services", args.hz))
    elif args.kind == "pins":
        print(check_pins((location or SAMPLES / "hardware/pins.txt").read_text(encoding="utf-8-sig")))
    elif args.kind == "fan":
        show("Fan", fan_summary(location or SAMPLES / "performance/fan.csv"))
    elif args.kind == "bench":
        show("Bench", quick_benchmarks(location or SAMPLES / "performance"))
    else:
        show(args.kind, thermal_summary(location or SAMPLES / args.kind / "after.txt",
                                        args.kind == "services", args.hz))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError) as error:
        raise SystemExit(f"Recording check failed: {error}") from error
