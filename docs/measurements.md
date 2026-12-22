# 实板记录与复算方法

[回到首页](../README.md) · [硬件检查步骤](windows.md#空载硬件检查) · [板端测试命令](linux.md)

2026 年 12 月 14 日至 15 日，在一块 Intel Galileo Gen 2 上采集。样板运行 Intel IoT DevKit 3.5、Linux 3.8.7，CPU 报告为 i586、399.076 MHz，系统可见内存 `MemTotal` 为 236880 KiB。根目录在扩容后的 microSD 第二分区。以下数据保留测量单位和测试边界，供重复实验时参考。

使用 Python 3.11+ 从仓库根目录复算。

```sh
python tools/results.py
python tools/results.py pins
python tools/results.py bench
python tools/results.py fan
```

## 硬件自检

测试时未连接扩展板或外部信号。下载 [引脚记录](../samples/hardware/pins.txt)、[内存及存储记录](../samples/hardware/memory-sd.txt) 和 [SSH 回传记录](../samples/hardware/network.txt) 可直接查看读数。

| 检查项 | 当次结果 | 测量边界 |
| --- | --- | --- |
| 数字 GPIO | D0–D13、A0–A5 共 20 路都自读到 `010` | 未测焊盘电压、输入灵敏度或负载能力 |
| PWM | D3、D5、D6、D9、D10、D11 共 6 路，周期 2,048,000 ns | 驱动回读约 25% 和 75%，没有示波器波形 |
| ADC | A0–A5 各返回 4 个样本 | 输入悬空，12 位返回格式无法证明有效精度 |
| EEPROM | 两次只读 1,024 字节，内容相同，其后到达 EOF | 没有写入，不公开 EEPROM 内容 |
| SPI | SPI1 在 500 kHz 完成 4 字节事务 | 未核验外设响应和 ICSP 接触 |
| UART | ttyS0 内部回环收发各 4 字节，内容一致 | 未测外部引脚，未占用 ttyS1 |
| 内存 | 16 MiB 缓冲区写入 55/AA 两种十六进制模式后比对通过 | 只覆盖本次分配的缓冲区 |
| microSD | 临时文件 4 MiB，刷新后读取并比对 SHA-256 | 无全卡寿命或坏块结论 |
| Ethernet | SSH 往返 262,144 字节一致 | 下表的 TCP 测速另行采集 |

USB-A 主机端口、Mini PCIe 插槽、外接 I²C、PoE、JTAG 和 RTC 断电保持未做外设验证。`tools/results.py` 只验证已有记录，无法代替另一块实板的验收。

## 性能

| 负载 | 结果 | 如何计算 |
| --- | ---: | --- |
| C 无符号整数累加 | 49.031 百万次迭代/秒 | 5 个两秒窗口的中位数，累加器使用 `volatile` |
| C 双精度乘法后加法 | 11.225 百万次迭代/秒 | 5 个两秒窗口的中位数，循环存在数据依赖 |
| Python 3.12.16 整数累加 | 202,689.827 次迭代/秒 | 3 轮的中位数 |
| 复制 8 MiB 缓冲区 | 38.289 MiB/s | 3 轮的中位数 |
| SHA-256 | 4.218 MiB/s | 3 轮的中位数 |
| microSD 读取 / 写入 | 20.797 / 11.738 MiB/s | 32 MiB 顺序操作，写入含 `fsync`，读取前请求释放缓存 |
| TCP 接收 / 发送 | 94.682 / 94.651 Mbit/s | 每方向 32 MiB，电脑端计时，方向以板子为准 |

原始测量行见 [C 循环](../samples/performance/cpu.txt)、[Python 与存储](../samples/performance/bench.txt)、[TCP](../samples/performance/tcp.txt)。这些数值对应特定代码、解释器、编译选项和卡片，不能换算成通用 MIPS、FLOPS 或跨语言加速比。

## 满载与恢复

![满载前后片上温度、CPU 忙碌率和成对循环吞吐量](../samples/performance/fan.png)

[完整 CSV](../samples/performance/fan.csv) 包含 1 行起始值、3 次空闲、180 次负载和 12 次恢复采样。图中横轴以负载开始为零，CSV 时间以采样开始为零，两者相差约 15 秒。每一对迭代包含一次整数累加和一次双精度乘加。

| 满载指标 | 结果 |
| --- | ---: |
| 时长 | 900 秒 |
| 平均 CPU 忙碌率 | 100.00% |
| 最低及最高传感器读数 | 46 / 46 °C |
| 首分钟平均处理速度 | 9.1277 百万对/秒 |
| 末分钟平均处理速度 | 9.1281 百万对/秒 |

首末分钟的吞吐量接近。开始记录时读数为 47 °C，随后所有负载采样均为 46 °C。未记录室温、风扇转速、耗电量和其他器件温度。只有这一组负载数据，无法判断更换风扇带来的降温幅度，也无法确认传感器在这一温度范围的分辨能力。

## 空闲轮询与后台服务

第一组对照保持 LED 每 1000 ms 翻转一次。调整后的 BlinkSerial 在等待串口时最多休眠 16 ms，USB 终端接管后最多休眠 40 ms，临近翻转时缩短等待。两次分别采样 25 点，间隔约 5 秒。

| 指标 | [原版](../samples/thermal/before.txt) | [调整后](../samples/thermal/after.txt) |
| --- | ---: | ---: |
| 整机 CPU 忙碌率 | 7.31% | 2.65% |
| sketch 进程 CPU 占用 | 7.00% | 0.57% |
| 主线程每秒自愿切换次数 | 873.7 | 62.0 |
| 平均片上温度 | 48.04 °C | 49.00 °C |

整机统计使用 `/proc/stat`，去掉空闲和 I/O 等待。进程统计使用 `/proc/PID/stat` 的用户态与内核态计数、经过时间及每秒 100 个时钟滴答。短测中进程负载下降，温度没有同步下降。

第二组为独立的服务精简记录。样板上停用 Redis、XDK 和两项 Wyliodrin 服务后，整机忙碌率从 2.33% 变为 1.29%，`MemFree + Buffers + Cached` 的均值从 190.23 变为 205.46 MiB。该和数包含可回收缓存，不能直接当作可用内存。每组仅 10 个采样点，见[调整前](../samples/services/before.txt)和[调整后](../samples/services/after.txt)。公开脚本只读计数，不改动服务。
