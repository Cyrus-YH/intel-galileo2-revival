# 板端 Linux 与 SSH

[回到首页](../README.md) · [Windows 串口](windows.md) · [性能与散热](measurements.md)

## 确认从哪套系统启动

项目实测环境为 Galileo Gen 2、Intel IoT DevKit 3.5 和 Linux 3.8.7。板载系统和 microSD 系统可能提供不同的工具及可写空间。先通过可信的本地控制台运行以下命令。

```sh
uname -srm
cat /etc/os-release
cat /proc/cmdline
df -h /
cat /proc/mounts | head
```

样板从 `/dev/mmcblk0p2` 启动，根文件系统为 ext3。若看到 `root=/dev/ram0`，请先核对启动介质。电脑通过 USB CLIENT 看见的共享分区无法代表整张卡，不要在板子运行期间修改该分区。离线检查和扩容见 [microSD 工具](../tools/microsd/README.md)。

## 配置受信任的 SSH 连接

旧镜像应保持在受信任的隔离网络。先在本地控制台确认账户已有合适的登录保护，再连接网络。以下工具只接受私有或链路本地 IPv4 地址，不会修改账户、系统服务或全局 SSH 配置。

1. 在板端本地控制台运行 `ip -4 addr show` 和 `cat /etc/ssh/ssh_host_ed25519_key.pub`，核对设备身份。只使用带 `.pub` 后缀的公钥。不要复制对应的私钥。
2. 在电脑仓库根目录下新建 `.local/known_hosts`，保存为纯 ASCII 或无 BOM 的 UTF-8。写入一行，格式为 `galileo-gen2 ssh-ed25519 <公钥第二列的完整内容>`。将尖括号部分替换为本地控制台读到的值。重装或换卡后需要重新核对。
3. 准备系统 OpenSSH 客户端和 Python 3.11+。命令会要求主机密钥匹配，并使用 OpenSSH 的本地身份或交互式登录提示，不接收命令行口令。

```powershell
$board = Read-Host '开发板 IPv4'
python tools/remote.py shell --address $board
```

默认板端账户为 `xuser`，其他账户使用 `--user` 指定。工具使用项目内的 `known_hosts` 和固定别名，忽略个人 SSH 配置。若主机身份不符，请重新从可信本地控制台确认原因，保留严格检查。

## 从板端运行

通过已验证的文件传输通道将 [board](../board/) 目录复制到自己的工作目录。在板端进入 `board` 目录，按需执行。

```sh
sh inventory.sh
sh sample-sketch.sh > sketch.txt
sh sample-services.sh > services.txt
python profile_g2.py 60
```

- `inventory.sh` 只读已有的系统和控制器属性。不同内核可能缺少部分文件。
- `sample-sketch.sh` 要求只有一个 `sketch.elf` 进程，采集约 120 秒。`sample-services.sh` 采集约 45 秒的整机计数，不会启停服务。
- `profile_g2.py` 可用原系统 Python 2 或用户安装的 Python 3 运行。脚本列出温度、常驻内存及进程 CPU 占比。进程信息可能涉及个人环境，请留在本机。

将两份计数文件放回电脑的 `.local/`，用以下命令分析。样板的 `getconf CLK_TCK` 返回 100，若目标值不同，请调整 `--hz`。

```sh
python tools/results.py thermal .local/sketch.txt --hz 100
python tools/results.py services .local/services.txt
```

## Python 3 自检与存储测试

以下示例假定 Python 3.11+ 位于 `~/py312/bin/python3`。安装步骤见 [i586 构建说明](../tools/python/README.md)。使用系统自带的 Python 3 时可改为 `python3`。

```sh
~/py312/bin/python3 selfcheck.py
~/py312/bin/python3 performance/bench.py
```

这两个脚本默认不执行存储写入。先用 `df -h "$HOME"` 确认目录确实位于要测的卡上且空间充足，再按需添加 `--storage-dir "$HOME"`。自检会写入和读回一个 4 MiB 临时文件，跑分会写入和读取 32 MiB。测试结束时临时文件自动关闭。存储跑分还会读取 `mmcblk0` 的扇区计数。

## 远程跑分

在电脑上可复用刚才的 `$board`。CPU 和风扇测试要求板上有 GCC 与开发头文件。程序在临时目录编译，退出后移除测试程序。TCP 测试要求板上有 Python 3，优先使用 `~/py312/bin/python3`。

```powershell
python tools/remote.py cpu --address $board
python tools/remote.py tcp --address $board
python tools/remote.py fan --address $board
```

- `cpu` 运行约 20 秒。`tcp` 在 SSH 到达的板端 IPv4 地址上监听一个临时端口，只接收一次连接，并核对来源地址。两个方向各传 32 MiB 合成数据。测速流量走独立的明文 TCP 连接，请在隔离局域网内使用。
- `fan` 包括 15 秒空闲、900 秒负载和 60 秒恢复。请保持供电和散热正常并在场观察。测试代码将传感器失效、读数异常或达到 65 °C 作为停止条件，这个数值是本项目的测试设置。
- 完整 CSV 保存在 `.local/results/`。中断时可能只留下 `.partial`，不要将其当作完整样本。使用 `python tools/results.py fan 文件路径` 复算。
