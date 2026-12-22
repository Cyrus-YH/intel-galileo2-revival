<div align="center">

# Intel Galileo Gen 2 Revival

**让一块经典的 x86 嵌入式开发板重新运转。**

从 Arduino 固件、USB 串口与 Linux 工具，到 Python 3、硬件诊断、性能测试与可打印外壳：  
一份可以动手复现、测量和继续改造的 Galileo Gen 2 复活记录。

[English](README.en.md) · [快速上手](#快速上手) · [实测数据](#实测数据) · [3D 打印外壳](enclosure/README.md) · [贡献指南](CONTRIBUTING.md)

</div>

<p align="center">
  <img src="docs/galileo-gen2.png" alt="Intel Galileo Gen 2 开发板" width="600">
</p>

## 项目亮点

| 能力 | 你可以做什么 |
| --- | --- |
| 固件与串口 | 使用 Arduino 工具链烧录示例，通过 USB CLIENT 控制 D13 LED 并查询状态 |
| Linux 与 Python | 检查板端系统与存储，通过 SSH 管理，按文档为 i586 系统构建 Python 3 |
| 硬件诊断 | 使用 GPIO / PWM 回读、CPU、microSD、TCP 和温度采样工具 |
| 3D 打印外壳 | V6.1 两件式外壳，适配 30 × 30 × 10 mm 风扇，提供 FreeCAD 源模型、STL 和接口试件 |

**不需要开发板也能开始。** 仓库内附样例记录和离线测试，可用 Python 3.11+ 复算实测数据：

```sh
python tools/results.py
python -m unittest discover -s tests -v
```

这两条命令不打开串口，也不会连接实际开发板。

## 快速上手

| 你手边有什么 | 第一步 | 可以看到什么 |
| --- | --- | --- |
| 只有电脑 | 用 Python 3.11+ 运行 `python tools/results.py` | 从仓库样例复算 GPIO、CPU、网络和散热结果 |
| 一块 Gen 2 和 Windows 电脑 | [编译 BlinkSerial](docs/windows.md) | 串口回复 D13 电平、闪烁间隔和翻转次数 |
| 已从 microSD 启动的开发板 | [检查系统和存储](docs/linux.md) | 内核、根文件系统、内存和设备状态 |
| 一台 3D 打印机 | 先打印 [接口试件](enclosure/print/PortCheck.stl) | 用自己的网线和 USB 插头检查开孔 |

## 用 USB 控制指示灯

准备 Windows PowerShell 5.1、Arduino CLI 和支持数据传输的 USB 线。首次编译需要下载旧版 Intel i586 核心及工具链。也可以使用[经过校验的本地缓存](docs/windows.md#离线缓存)。

在项目根目录执行以下命令。编译时无需连接开发板。

```powershell
.\tools\windows\arduino.ps1 -Install
```

确认板型为 **Gen 2**，接好独立电源和 USB CLIENT，关闭其他串口监视器。**上传会替换当前 sketch**，请先保存需要保留的程序。

```powershell
.\tools\windows\arduino.ps1 -Upload
.\tools\windows\test-blink-serial.ps1 -Command "BLINK 250"
.\tools\windows\test-blink-serial.ps1 -Command STATUS
```

`BLINK 250` 表示每 250 毫秒切换一次，完整亮灭周期为 500 毫秒。刚设置时预期收到下面的回复。

```text
MODE=BLINK MS=250 D13=1 EDGES=0
```

默认构建关闭 USB Shell。`INFO` 会返回固定的 Linux 查询结果，其中可能含网络地址。报告写入本地 `.local/`，不要提交到公开仓库。旧版系统只宜在受信任的隔离网络中使用。

## 实测数据

以下结果来自同一块运行 Intel IoT DevKit 3.5 的 Galileo Gen 2。数据和方法见[实测记录](docs/measurements.md)，可以用 [样例文件](samples/) 独立复算。

| 项目 | 本次记录 |
| --- | ---: |
| GPIO 自读 / PWM 驱动回读 | 20/20 · 6/6 |
| C 无符号整数累加 | 49.031 百万次迭代/秒 |
| Python 3.12 整数累加 | 202,690 次迭代/秒 |
| microSD 顺序读取 / 写入 | 20.80 / 11.74 MiB/s |
| 有线网络接收 / 发送 | 94.68 / 94.65 Mbit/s |
| 15 分钟 CPU 满载 | 180 个负载采样点均为 46 °C |

满载测试只记录了片上传感器读数。没有对照风扇、环境温度或转速数据，因此无法据此比较风扇性能。

## 3D 打印外壳

<p align="center">
  <img src="enclosure/images/Preview.png" alt="V6.1 Galileo Gen 2 外壳装配渲染" width="47%">
  <img src="enclosure/images/Exploded.png" alt="外壳爆炸视图" width="47%">
</p>

[查看 V6.1 外壳设计、打印文件与装配说明](enclosure/README.md)。

## 项目目录

| 路径 | 内容 |
| --- | --- |
| [firmware](firmware/) | Blink、BlinkSerial、SerialCheck、G2Test 和 Zig 原生串口示例 |
| [tools/windows](tools/windows/) | 编译、上传、USB 检查、串口控制、可选终端 |
| [board](board/) | 板端硬件清单、CPU 与存储测试、温度采样 |
| [tools/microsd](tools/microsd/README.md) | 只读检查镜像、在 Linux 上生成扩容副本 |
| [tools/python](tools/python/README.md) | 为指定 i586 系统交叉编译 CPython 的步骤 |
| [enclosure](enclosure/README.md) | 可编辑的 FreeCAD 模型、打印件、试件与重建脚本 |
| [tests](tests/) | 无需实板的样例、协议、镜像与发布文件检查 |

仓库不附带系统镜像、工具链、登录信息或个人备份。[本地验证说明](CONTRIBUTING.md)列出测试命令和提交前检查项。

## 许可证与第三方依赖

本项目为独立的 Galileo Gen 2 复活项目。原创内容采用以下两种许可证：

- **软件与原创文档：** [MIT License](LICENSE)。
- **原创外壳设计：** [CERN-OHL-P-2.0](LICENSE-CERN-OHL-P-2.0)，适用于 `enclosure/cad/Galileo_Gen2_V6_1_3010.FCStd` 和 `enclosure/print/` 内的 STL 设计文件。

© 2026 Cyrus-YH。第三方软件、工具链和依赖不在上述授权范围内，仍遵循各自的许可证。具体来源见各模块说明。

**板卡图片：** [IntelGalileoGen2.png](https://commons.wikimedia.org/wiki/File:IntelGalileoGen2.png)，Mwilde2，依据 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 授权，原图未修改，不属于本仓库的 MIT 或 CERN-OHL-P 授权范围。

## 支持这个项目

如果这个项目对你有帮助，欢迎在 GitHub 点一个 **⭐ Star**。这将帮助更多对经典嵌入式硬件感兴趣的朋友发现它，也欢迎通过 [Issues](https://github.com/Cyrus-YH/intel-galileo2-revival/issues) 分享你的复活经验、反馈问题或提出改进建议。

