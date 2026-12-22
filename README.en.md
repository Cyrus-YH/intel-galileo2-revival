<div align="center">

# Intel Galileo Gen 2 Revival

**Bringing a classic x86 development board back to life.**

Arduino firmware · USB serial · Linux tools · Python 3 · Hardware diagnostics · Benchmarks · 3D-printable enclosure

[简体中文](README.md) · [Quick start](#quick-start) · [Measured results](#measured-results) · [Enclosure](enclosure/README.md) · [Contributing](CONTRIBUTING.md)

</div>

<p align="center">
  <img src="docs/galileo-gen2.png" alt="Intel Galileo Gen 2 development board" width="600">
</p>

## Project highlights

| Area | What you can do |
| --- | --- |
| Firmware & serial | Build Arduino sketches, control the D13 LED through USB CLIENT and query its status |
| Linux & Python | Inspect the board, work over SSH and follow the Python 3 cross-build guide for i586 |
| Hardware diagnostics | Check GPIO/PWM readback, CPU, microSD, TCP throughput and temperature |
| 3D-printable enclosure | Explore the V6.1 case for a 30 × 30 × 10 mm fan, with editable FreeCAD source, STL files and fit-test parts |

## Quick start

### Try it without hardware

Run these commands at the repository root with Python 3.11 or newer. Both use only the standard library.

```sh
python tools/results.py
python -m unittest discover -s tests -v
```

The first command checks the saved hardware responses and recalculates the [recorded measurements](samples/). The second runs offline tests. Neither command opens a serial port or connects to a board.

### Build and upload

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

USB shell support is disabled by default. Building with `-EnableConsole` gives a physically connected user an unauthenticated shell as UID 65534. Keep the legacy board on an isolated network. System reports may contain network identifiers. Keep captures and verified SSH keys in your local `.local/` directory; do not commit them to the public repository.

## Measured results

The following measurements come from a single Galileo Gen 2 running Intel IoT DevKit 3.5. See the [measurement notes](docs/measurements.md) and [recording set](samples/) for methods, data and limitations.

| Measurement | Recorded result |
| --- | ---: |
| GPIO self-read / PWM drive readback | 20/20 · 6/6 |
| C unsigned-integer accumulation | 49.031 million iterations/s |
| Python 3.12 integer accumulation | 202,690 iterations/s |
| Sequential microSD read / write | 20.80 / 11.74 MiB/s |
| Wired TCP receive / send | 94.68 / 94.65 Mbit/s |
| [15-minute CPU load test](samples/performance/fan.csv) | 46 °C across 180 samples |

Only the on-chip temperature sensor was recorded. There was no controlled fan comparison, ambient-temperature reading or fan-speed measurement.

## 3D-printable enclosure

<p align="center">
  <img src="enclosure/images/Preview.png" alt="Assembled V6.1 enclosure render" width="47%">
  <img src="enclosure/images/Exploded.png" alt="Exploded enclosure render" width="47%">
</p>

Print the [port gauge](enclosure/print/PortCheck.stl) first. The [base](enclosure/print/Base.stl) and [lid](enclosure/print/Cover.stl) are oriented for printing at 100% scale in millimetres. The [FreeCAD model](enclosure/cad/Galileo_Gen2_V6_1_3010.FCStd) is editable. The [assembly guide](enclosure/README.md) lists fasteners and clearances.

[Linux and SSH](docs/linux.md) · [Offline image inspection](tools/microsd/README.md) · [Python cross-build](tools/python/README.md) · [Local checks](CONTRIBUTING.md)

## License and third-party dependencies

Original project materials are licensed as follows:

- **Software and original documentation:** [MIT License](LICENSE).
- **Original enclosure designs:** [CERN-OHL-P-2.0](LICENSE-CERN-OHL-P-2.0), covering `enclosure/cad/Galileo_Gen2_V6_1_3010.FCStd` and the STL design files in `enclosure/print/`.

Copyright © 2026 Cyrus-YH. Third-party software, toolchains and dependencies retain their own licenses; see the relevant module guides for sources. No OS images, bundled toolchains or private backups are included.

**Board photograph:** [IntelGalileoGen2.png](https://commons.wikimedia.org/wiki/File:IntelGalileoGen2.png) by Mwilde2, licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), used unmodified and excluded from this repository’s MIT and CERN-OHL-P license grants.

## Support this project

If this project helped you bring your Galileo back to life, please consider giving it a **⭐ Star** on GitHub. It helps other enthusiasts discover the project. Feel free to share feedback, restoration experiences or suggestions in [Issues](https://github.com/Cyrus-YH/intel-galileo2-revival/issues).

