# microSD 镜像检查与离线扩容

[回到首页](../../README.md) · [确认实际启动分区](../../docs/linux.md)

这些工具只处理本地的普通镜像文件。仓库不附带镜像、整卡备份、硬盘编号、卡片标识或写卡脚本。操作时请保留原件，将所有个人镜像、校验文件和临时输出放在仓库外或 `.local/` 下。

## 确认输入

项目使用 Intel IoT DevKit 3.5 的 Galileo 版本。历史下载目录为 [Intel IoT DevKit 3.5 Galileo](https://iotdk.intel.com/images/3.5/galileo/)，原始归档名为 `iot-devkit-prof-dev-image-galileo-20160606.zip`。该旧站点的可用性未确认。以下校验值来自项目当时保存的参考文件。

| 文件 | SHA-256 |
| --- | --- |
| 原始 ZIP | `8af4097ced0b92c4885d670166fe94c8b473b70357f971bbac8886b4b55d386b` |
| 解压出的整盘 `.direct`，仅改名为 `.img` | `333aa6d205be2f80736e02eff3525b6bf8fa65b354983e4175be46524eebde15` |

从项目根目录用 Python 3.11+ 运行检查。普通检查读取启动区和 ext 超级块。`--full` 还会遍历完整数据流、核对长度并计算未压缩内容的 SHA-256，原厂大小的文件还会比对参考值。对 `.img.gz` 使用 `--full` 才会完成整个 gzip 流的 CRC 校验。

```sh
python tools/microsd/check_image.py .local/Galileo-Gen2-IoT-3.5.img --full
```

| 区域 | 起始扇区 | 原始扇区数 | 扩容后扇区数 |
| --- | ---: | ---: | ---: |
| FAT32 启动区 | 2,048 | 104,448 | 104,448 |
| ext3 根分区 | 106,496 | 3,446,784 | 62,248,960 |

扇区大小为 512 字节。原厂文件在第二分区后另有 2 个扇区，总长 **1,819,280,384 字节**。完整原卡备份的参考长度为 **31,927,042,048 字节**。这里的规则只适用于这两种原始布局和下述扩容格式，同样标称 32 GB 的其他卡可能有不同容量。

## 从原厂镜像生成副本

使用 Linux 或 WSL，准备 Python 3.11+ 和 e2fsprogs。建议将输出及临时目录放在有足够空间的 Linux 文件系统中。输出目录必须支持硬链接。临时根分区的逻辑大小约为 30 GiB，还要为压缩和验证副本留出空间。普通用户即可运行，无需挂载磁盘。

```sh
mkdir -p "$HOME/galileo-images"
python3 tools/microsd/expand_copy.py .local/Galileo-Gen2-IoT-3.5.img \
  --output-dir "$HOME/galileo-images"
python3 tools/microsd/check_image.py "$HOME/galileo-images/Factory-Galileo-G2-30447MiB.img.gz" \
  --original .local/Galileo-Gen2-IoT-3.5.img --full
```

工具验证输入摘要和分区结构，在临时副本上运行 `e2fsck -p`、`resize2fs` 和 `e2fsck -fn`，随后核对文件系统标识、完整解压结果和输出副本摘要。第二分区起点不变，扩容后的根文件系统为 7,781,120 个 4 KiB 块。扩容镜像未压缩时共 31,925,993,472 字节，给参考卡尾部留下 1 MiB。每次文件系统维护都可能产生不同的时间戳，请用本次生成的 `.sha256` 文件核验压缩包。

## 从个人备份生成副本

只有布局完全相符的未扩容备份才可用。先通过独立来源核对备份文件和 SHA-256，再给 `--backup-sha256` 传入已确认的摘要。不得公开个人备份或其派生镜像。

```sh
python3 tools/microsd/expand_copy.py .local/card-backup.img \
  --backup-sha256 "$VERIFIED_BACKUP_SHA256" --output-dir "$HOME/galileo-images"
```

输出文件名前缀为 `FromBackup`。程序不保留原卡分区表之外的未分配空间，扩容文件不能代替完整原卡备份。检测到日志待恢复、已有同名输出或布局不符时，程序会停止。`.partial` 文件不能当作完成的镜像使用。

本次用参考原厂镜像在 WSL 中验证了副本扩容、完整解压和启动区比对。没有向物理卡写入，也没有验证该新副本的实机启动。
