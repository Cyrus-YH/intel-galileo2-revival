# 本地验证与提交

[项目首页](README.md) · [实板测试的范围](docs/measurements.md) · [外壳重建](enclosure/README.md)

## 无需开发板

在仓库根目录运行 Python 3.11 或更新版本。脚本只依赖标准库。

```sh
python -B -m unittest discover -s tests -v
python -B tools/results.py
```

测试会校验历史记录、异常输入、镜像布局、VS Code 入口、文档链接、CAD 元数据和 STL 的尺寸及边配对。Windows 用户还可运行以下命令，检查 PowerShell 语法、参数匹配和拒绝条件。

```powershell
.\tests\check-windows.ps1
```

Linux 上可额外用 C++11 编译器运行串口测试。该测试将两个真实 sketch 与模拟时钟、GPIO 和串口一起编译，不发送真实命令。

```sh
mkdir -p build
g++ -std=c++11 -Wall -Wextra -Werror -Itests/stub tests/protocol.cpp -o build/protocol
./build/protocol
for entry in board/*.sh; do sh -n "$entry" || exit 1; done
bash -n tools/python/build-galileo.sh
```

## 复核变更

- 固件变更请注明板型、系统、编译选项和实测过的命令。只做了编译或离线测试时，请直接说明。引脚测试前断开所有外设。
- 机械变更请在单独的 `enclosure/build/` 中重建，核对网格、接口和小样。改变标称尺寸时一并更新试件、测试和尺寸说明。
- 新增数据请记录采样方法、条件、单位和局限。原始报告留在 `.local/`，只提交脱敏的必要字段。不要粘贴完整 `INFO`、网络配置、EEPROM 内容、主机密钥、私钥、口令或磁盘备份。

## 发布前检查

分批暂存准备公开的文件，人工审阅变更，再检查暂存区中的实际内容。`check_release.py` 会拒绝常见凭据、私有地址、磁盘镜像、编译产物、未审查的原始记录和超出本项目常规体积的单个文件。规则只能发现部分敏感信息。

```sh
git diff --cached --stat
git diff --cached --check
python -B tools/check_release.py
```

提交完成后从 Git 对象创建源码包，避免把本地配置和忽略目录一起打包。使用一个尚未存在的输出文件名。

```sh
git archive --format=zip --prefix=intel-galileo-gen2/ -o ../intel-galileo-gen2.zip HEAD
python -B tools/check_release.py --zip ../intel-galileo-gen2.zip
```
