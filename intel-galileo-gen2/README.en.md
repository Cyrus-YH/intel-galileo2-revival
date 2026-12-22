# Intel Galileo Gen 2

[简体中文](README.md) · [Firmware](firmware/) · [Board tools](board/) · [Measurements](docs/measurements.md) · [Enclosure](enclosure/README.md)

Use the Galileo Gen 2 USB CLIENT port to test serial communication, control the D13 LED and inspect the Linux system. The project also includes board diagnostics, performance measurements and a printable two-piece case with a 30 × 30 × 10 mm fan mount.

<p align="center">
  <img src="enclosure/images/Preview.png" alt="Assembled V6.1 case" width="47%">
  <img src="enclosure/images/Exploded.png" alt="Vented lid and tray" width="47%">
</p>

## Try it without hardware

Run these commands at the repository root with Python 3.11 or newer. Both use only the standard library.

```sh
python tools/results.py
python -m unittest discover -s tests -v
```

The first command checks the saved hardware responses and recalculates the [recorded measurements](samples/). The second runs offline tests. Neither command opens a serial port or connects to a board.

## Build and upload

On Windows, install Arduino CLI and use Windows PowerShell 5.1. Put `arduino-cli.exe` on PATH or set `$env:ARDUINO_CLI` to its full path. For the first build, run the following command without a board attached.

```powershell
.\tools\windows\arduino.ps1 -Install
```

The script uses Intel i586 core `1.6.7+1.0` from the [revived package index](https://github.com/maxgerhardt/arduino-Intel-i586-revive). Old downloads may be unavailable. The [Windows guide](docs/windows.md) covers cache layout, USB detection and the optional Zig build.

Power the board, connect USB CLIENT and close other serial monitors. **Uploading replaces the current sketch.** Back it up first and confirm the board is Gen 2.

```powershell
.\tools\windows\arduino.ps1 -Upload
.\tools\windows\test-blink-serial.ps1 -Command "BLINK 250"
.\tools\windows\test-blink-serial.ps1 -Command STATUS
```

The LED toggles every 250 ms. A successful setup reply reads `MODE=BLINK MS=250 D13=1 EDGES=0`. Other commands include `ON`, `OFF` and `BLINK 20` through `BLINK 60000`. The serial link uses 115200 baud, 8N1.

| Sketch | Purpose |
| --- | --- |
| [Blink](firmware/Blink/Blink.ino) | Toggle the built-in LED once per second. |
| [BlinkSerial](firmware/BlinkSerial/BlinkSerial.ino) | Control D13, query `STATUS` and retrieve a fixed `INFO` report. |
| [SerialCheck](firmware/SerialCheck/SerialCheck.ino) | Verify matching PING/PONG identifiers. Use `test.ps1 -Ping`. |
| [G2Test](firmware/G2Test/G2Test.ino) | Drive signal pins for a one-shot test. Disconnect every shield and signal wire first. |

USB shell support is disabled by default. Building with `-EnableConsole` gives a physically connected user an unauthenticated shell as UID 65534. Keep the legacy board on an isolated network. System reports may contain network identifiers. Keep captures and verified SSH keys in the ignored `.local/` directory.

## Measurements and mechanical files

The [recording set](samples/performance/) shows 20.80 MiB/s sequential reads, 11.74 MiB/s writes and 94.68/94.65 Mbit/s TCP receive/send throughput on a single board. All 180 load samples in the [15-minute run](samples/performance/fan.csv) read 46 °C. There was no controlled fan comparison.

Print the [port gauge](enclosure/print/PortCheck.stl) first. The [base](enclosure/print/Base.stl) and [lid](enclosure/print/Cover.stl) are oriented for printing at 100% scale in millimetres. The [FreeCAD model](enclosure/cad/Galileo_Gen2_V6_1_3010.FCStd) is editable. The [assembly guide](enclosure/README.md) lists fasteners and clearances.

[Linux and SSH](docs/linux.md) · [Offline image inspection](tools/microsd/README.md) · [Python cross-build](tools/python/README.md) · [Local checks](CONTRIBUTING.md)

This independent project includes no OS images, bundled toolchains, private backups or open-source license.
