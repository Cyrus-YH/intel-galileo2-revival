# 为 Galileo Gen 2 交叉编译 CPython 3.12

[回到首页](../../README.md) · [镜像要求](../microsd/README.md) · [板端自检](../../docs/linux.md)

这是针对 Intel IoT DevKit 3.5 和 i586 的可选构建。用电脑编译，生成以 `py312/` 为根目录的用户运行包，目标前缀为 `/home/xuser/py312`。脚本不会安装到电脑、连接开发板或替换系统 Python 2。

## 所需文件

从可信来源准备以下文件，放在本机的 `.local/` 目录。脚本在解包前会逐一比对 [固定的 SHA-256](build-galileo.sh)。

- `Galileo-Gen2-IoT-3.5.img`，从[原始系统镜像](../microsd/README.md)提取构建所用的头文件和库。请勿改用整卡备份。
- [Python-3.12.16.tar.xz](https://www.python.org/ftp/python/3.12.16/Python-3.12.16.tar.xz)
- [openssl-3.5.10.tar.gz](https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz)

构建需要 x86_64 Linux 或 WSL、支持 `-m32` 的 GCC、GNU Make、binutils、Perl、Bash、tar、gzip、xz、e2fsprogs 和可用于构建宿主 CPython 的开发环境。编译目录需要 Linux 文件系统、可执行权限和不含空格的绝对路径。默认使用 `/tmp`。输出目录需支持硬链接。

## 构建

在项目根目录执行。首次运行可保持默认的 4 个并行任务，通过 `JOBS` 调整。`GALILEO_OUT` 指向一个可写入的输出目录，默认是项目的 `.local/python/`。

```bash
export GALILEO_OUT="$HOME/galileo-build"
bash tools/python/build-galileo.sh \
  .local/Galileo-Gen2-IoT-3.5.img \
  .local/Python-3.12.16.tar.xz \
  .local/openssl-3.5.10.tar.gz
(cd "$GALILEO_OUT" && sha256sum -c Python-3.12.16-Galileo-i586.tar.gz.sha256)
```

每次运行会打印独立的构建目录并保留日志供排错。已有同名包或未完成的输出时，脚本会停止。OpenSSL 静态链接到 `_ssl` 和 `_hashlib` 扩展。如果需要单独的 CA 根证书包，可在构建前设置 `CA_BUNDLE` 指向经核实的 PEM 文件。默认不打包额外证书。联网之前请检查系统时间和信任库，不要关闭证书验证。

## 在板上验证

通过已验证的通道把生成的运行包和校验文件放到目标用户的家目录。下面的命令假定用户目录为 `/home/xuser`，且之前没有安装过 `py312`。先检查可用空间。若同名目录已存在，请先保留现有安装。

```sh
cd "$HOME"
sha256sum -c Python-3.12.16-Galileo-i586.tar.gz.sha256 &&
  test ! -e py312 &&
  tar xzf Python-3.12.16-Galileo-i586.tar.gz
~/py312/bin/python3 -V
~/py312/bin/python3 -c 'import ctypes, hashlib, sqlite3, ssl; print(ssl.OPENSSL_VERSION)'
~/py312/bin/python3 -m ensurepip
```

优先使用明确的解释器路径，不需要修改 `/usr/bin/python`。包中省略开发头文件、静态 libpython 和测试模块。桌面 x86_64 或 i686 扩展不能直接视为 i586 可用。

本次已在 WSL 完成构建，检查了 gzip、SHA-256、主程序和 68 个动态扩展的 ELF32 x86 格式。扩展名集合与此前在样板上使用的包相同。本次的新包未在开发板上重新执行。
