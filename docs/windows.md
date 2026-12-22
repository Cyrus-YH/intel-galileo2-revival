# Windows 上的串口与固件

[回到首页](../README.md) · [Linux 与 SSH](linux.md) · [引脚测试的范围](measurements.md)

## 准备

在 Windows PowerShell 5.1 中打开项目根目录。安装 Arduino CLI，确认 `arduino-cli version` 可以执行。若使用 Arduino IDE 内置的 CLI，脚本会尝试常见安装目录。也可以用下面的方式选择文件，路径只在本次 PowerShell 会话生效。

```powershell
$env:ARDUINO_CLI = Read-Host 'arduino-cli.exe 的完整路径'
.\tools\windows\arduino.ps1 -Install
```

首次安装使用 [Revived Intel i586 Boards 索引](https://raw.githubusercontent.com/maxgerhardt/arduino-Intel-i586-revive/refs/heads/main/package_inteli586_index.json)。本项目验证时使用 Arduino CLI 1.5.1、Intel i586 `1.6.7+1.0`、编译器和上传工具包 `1.6.3+1.0`。下载和构建文件默认位于 `.local/arduino/`，脚本退出时恢复相关环境变量。旧工具对长路径和空格较敏感，建议使用路径短、无空格的工作目录。

在 VS Code 中打开仓库根目录，按 Ctrl+Shift+B 可编译 BlinkSerial。其余操作见 [Tasks 配置](../.vscode/tasks.json)。默认构建不访问串口。只有明确标出 `Upload` 的任务会替换板上程序。

## 选择固件

| 编译命令 | 功能 | 支持的目标 |
| --- | --- | --- |
| `.\tools\windows\arduino.ps1 -Sketch Blink` | D13 每秒翻转 | Gen 2 |
| `.\tools\windows\arduino.ps1 -Sketch BlinkSerial` | LED、固定系统查询 | Gen 2，默认 |
| `.\tools\windows\arduino.ps1 -Sketch SerialCheck` | 带匹配码的 PING/PONG | Gen 2，第一代可加 `-Board Gen1` |
| `.\tools\windows\arduino.ps1 -Sketch G2Test` | 空载引脚和控制器测试 | Gen 2 |

Gen 2 使用 `Intel:i586:izmir_fg`，第一代使用 `Intel:i586:izmir_fd`。USB 硬件 ID 无法区分两代。默认脚本只接受一个已就绪的 Galileo USB CLIENT 串口，识别 `8086:BABE` 或 `8086:DEAD` 的 `MI_00` 接口。多板连接时，上传命令可以加 `-Port` 和相应的 COM 端口名。其余交互工具请一次只接一块板。

先核对开发板供电、数据线和板型，关闭占用端口的监视器。下列第一条命令只测试端口能否连续打开三次。待命时接收 0 字节是正常情况。

```powershell
.\tools\windows\test.ps1
.\tools\windows\arduino.ps1 -Sketch BlinkSerial -Upload
.\tools\windows\test-blink-serial.ps1 -Command STATUS
```

**上传会覆盖当前 sketch。** 请提前保存原程序，不要依赖旧版上传器生成备份。上传后等几秒再发起测试。用串口收到的实际回复确认程序已运行。

## BlinkSerial 命令

通过 USB CLIENT 发送大写 ASCII 字符，115200 波特，8N1。每行最多 31 个可打印字符，结尾可用 LF、CR 或 CRLF。

| 命令 | 作用 |
| --- | --- |
| `ON` / `OFF` | 常亮或熄灭，停止定时翻转 |
| `BLINK 250` | 立即点亮，之后每 250 毫秒翻转一次，可用范围 20–60000 |
| `STATUS` | 返回模式、翻转间隔、D13 读数及最近一次模式切换后的翻转次数 |
| `INFO` | 返回 [LinuxReport.h](../firmware/BlinkSerial/LinuxReport.h) 中的固定查询，在执行期间 LED 更新可能延后 |

```powershell
.\tools\windows\test-blink-serial.ps1 -Command "BLINK 100"
.\tools\windows\test-blink-serial.ps1
.\tools\windows\linux-report.ps1
```

不带参数的 LED 测试会检查正常命令、错误处理和定时，结束时恢复 `BLINK 1000`。`INFO` 报告保存在 `.local/reports/linux-report.txt`，下次会覆盖。分享报告前请删除地址、主机名和设备标识。

## 可选 USB 终端

默认固件拒绝 `CONSOLE` 和 `TTY`。确需使用时，只在可信电脑直连的情况下显式编译并上传下列版本。**连接 USB 的人无需口令就可以启动板端 Shell**，进程降权为 UID/GID 65534，仍可执行命令及写入部分临时目录。

```powershell
.\tools\windows\arduino.ps1 -EnableConsole -Upload
.\tools\windows\usb-tty.ps1
```

在板端输入 `exit`，看到 `END CONSOLE` 之后才能使用 LED 或 INFO 命令。Ctrl+] 只断开电脑端，再用 `.\tools\windows\usb-tty.ps1 -Resume` 附加。交互模式会将终端控制字符传给本机，请只连接可信设备。

- `usb-terminal.ps1` 提供逐行模式，每行最多 240 个可打印 ASCII 字符，等待提示符最多 15 秒。
- `usb-tty.ps1 -SelfTest` 检查前后台作业和中断。`usb-terminal.ps1 -SelfTest` 检查身份、工作目录和退出流程。
- 使用结束后执行 `.\tools\windows\arduino.ps1 -Upload` 恢复普通固件。仅退出 Shell 不会移除相关功能。

## 串口回环与原生示例

```powershell
.\tools\windows\arduino.ps1 -Sketch SerialCheck -Upload
.\tools\windows\test.ps1 -Ping
```

测试三次重新打开串口，每次发送 `PING` 加 8 位随机标识，要求 3 秒内收到相同标识的 `PONG`。其他 sketch 不会回复该命令。

[原生示例](../firmware/native/serial.cpp) 直接包含 SerialCheck 的逻辑，可用 Zig 0.13.0 将其编译成静态 i586 Linux ELF。它只实现示例用到的串口和计时接口。将 `zig.exe` 放入 PATH，或设置 `$env:ZIG_EXE` 后执行 `.\tools\windows\native.ps1`。只有加 `-Upload` 时才需要安装 Intel 上传工具，并在上传后自动测试。

## 空载硬件检查

**先断开所有扩展板、信号线和外设。** G2Test 会主动驱动 D0–D13、A0–A5 和 PWM，并发起 SPI 事务。保留开发板所需供电和 USB CLIENT 即可。请在确认接线后才使用 `-NoExternalSignals`。

```powershell
.\tools\windows\arduino.ps1 -Sketch G2Test -Upload -NoExternalSignals
.\tools\windows\read-hardware.ps1 -NoExternalSignals
$latest = Get-ChildItem .\.local\reports\pins-*.txt | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python tools/results.py pins $latest.FullName
.\tools\windows\arduino.ps1 -Sketch BlinkSerial -Upload
```

读取脚本发送一次 `!`，G2Test 每次启动只响应一次。最后一条命令安装普通 BlinkSerial。若测试中断，请在重新接入外设之前恢复所需固件。检查结果仅表示控制器和驱动读回情况。

## 离线缓存

在有完整缓存的电脑上，可将专用缓存放到仓库外，并在 PowerShell 中设置 `$env:GALILEO_CACHE` 指向包含 `data` 的目录。不要把缓存提交到 Git。

```text
data/
  package_inteli586_index.json
  package_index.json
  package_index.json.sig
  library_index.json
  library_index.json.sig
  packages/builtin/tools/
  staging/packages/
    corelibs-galileo-1.6.7.tar.gz
    galileo-toolchain-20150323-windows.zip
    intel-arduino-tools-20150316-windows.zip
```

```powershell
$env:GALILEO_CACHE = Read-Host '本地缓存根目录'
.\tools\windows\arduino.ps1 -Install -Offline
```

`-Offline` 跳过更新索引，检查索引中的 Windows 包和本地文件是否与[脚本固定的 SHA-256](../tools/windows/arduino.ps1) 相符。Arduino CLI 自身依赖匹配的 builtin 工具，缺失时仍可能尝试联网。请使用来自可信来源的完整缓存。已有完整安装时，只需执行编译命令，无需重复安装。
