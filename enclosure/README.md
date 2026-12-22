# V6.1 外壳 · Galileo Gen 2

[返回项目](../README.md) · [可编辑 FreeCAD 模型](cad/Galileo_Gen2_V6_1_3010.FCStd) · [打印底座](print/Base.stl) · [打印上盖](print/Cover.stl)

<p align="center">
  <img src="images/Exploded.png" alt="通风上盖与带定位边的底座" width="48%">
  <img src="images/inside.png" alt="上盖内侧的风扇支座、螺丝柱与接口开窗" width="48%">
</p>

适配 Galileo Gen 2 板框和 30 × 30 × 10 mm 风扇。以 PCB 元件面朝上、网口在左上方为准。尺寸单位为毫米，外壳合拢后约 **130.6 × 78.8 × 35.9**，不含突出紧固件。风扇的实际出风方向、外壳形状和线缆护套仍需用手头的零件试装。

## 先用小样核对尺寸

| 打印件 | 用途 |
| --- | --- |
| [PortCheck](print/PortCheck.stl) | 对照网口、Micro USB、USB-A、电源和 microSD 开口 |
| [SampleBase](print/SampleBase.stl) 与 [SampleCover](print/SampleCover.stl) | 试配左前角的定位边和盖槽 |
| [CornerBase](print/CornerBase.stl) 与 [CornerCover](print/CornerCover.stl) | 验证右下角轮廓、螺栓通孔和六角螺母槽。试锁时用 1.6 mm 厚带孔垫片模拟 PCB |
| [Base](print/Base.stl) 与 [Cover](print/Cover.stl) | 实际装配的两个壳体，直接使用导出方向打印 |

<p align="center">
  <img src="images/base.png" alt="底座内侧的承托面和进风孔" width="48%">
  <img src="images/joint.png" alt="底座和上盖接缝试件" width="48%">
</p>

## 紧固件和安装顺序

1. 以 100% 比例打印试件，检查首层扩张和接缝毛边。底座底面朝下，上盖外表面朝下。定位凸边高 3.6，槽深 3.9，单边横向和纵向装配余量各 0.30。
2. 风扇安装孔距为 24 × 24，使用对角两孔，壳体孔径 3.5。风扇能穿过 M3 时，可用两颗 M3 × 18 低头螺钉由内向外装配，螺母置于外侧。选头高不超过 2、头径不超过 6.4 的螺钉。支座垫高 1.2，按模型估算局部余量约 1.8。
3. 将板子放上四个承托面。壳体通过左上和右下两个通孔连接，安装孔中心距按 113.8 × 63.5 建模。两颗 M3 × 35 盘头螺钉从上方穿过上盖、PCB 和底座，底面使用两颗普通 M3 六角螺母。槽对边 5.9，深 3.8。
4. 先确认螺丝自由穿过、接口能插拔、风扇及紧固件未触碰元件，再交替轻锁。若板子弯曲或孔位不合，请停止装配并修正模型。所有余量均为名义值。

## 接口尺寸

原点为元件面左下角。背边接口按 X 坐标定位，左侧接口按 Y 坐标定位。高度从 PCB 元件面起算。

| 接口 | 中心 | 开口净宽 | 上沿高度 |
| --- | ---: | ---: | ---: |
| RJ45 | X 18.00 | 17.20 | 14.20 |
| Micro USB | X 43.00 | 13.00 | 5.20 |
| USB-A | X 62.00 | 16.80 | 9.00 |
| DC | Y 43.25 | 11.60 | 12.00 |
| microSD | Y 27.50 | 15.00 | 3.60 |

V6.1 的网口开口范围为 X 9.4–26.6。宽 16 的插头居中时每侧有 0.6 的名义余量。板框与接口建模参考样板量测和 [Adafruit 2188](https://www.adafruit.com/product/2188) 的产品图。仓库只提供本项目的模型和渲染。

## 从脚本重建

在仓库根目录使用带 FreeCAD、Part、Mesh 和 MeshPart 模块的 Python。当前模型用 FreeCAD 1.1.4 复核。普通 CPython 环境不能直接代替 FreeCAD 的解释器。

```powershell
$fc = Read-Host 'FreeCAD 的 bin 目录中 python.exe 的完整路径'
& $fc enclosure/cad/verify_port.py
& $fc enclosure/cad/model.py
& $fc enclosure/cad/corner.py
& $fc enclosure/cad/verify_port.py --rebuilt
```

脚本只向 `enclosure/build/` 输出本地模型、网格和校验结果。不要使用 `python -O`，几何断言需要启用。验证包含闭合网格、壳体干涉、安装孔、风扇、接口包络和合盖路径。实际打印偏差以及未建模元件仍需试装。

如需重新渲染，另用装有 NumPy 和 Pillow 9.1+ 的 Python 执行 `python enclosure/cad/render.py`。默认读取仓库内的网格，添加 `--rebuilt` 使用本地重建的网格，图片写入 `enclosure/build/images/`。

## 许可 / License

© 2026 Cyrus-YH. 原创 V6.1 外壳的 [FreeCAD 源模型](cad/Galileo_Gen2_V6_1_3010.FCStd) 和 [STL 设计文件](print/) 依据 [CERN Open Hardware Licence Version 2 – Permissive (CERN-OHL-P-2.0)](../LICENSE-CERN-OHL-P-2.0) 发布。模型重建脚本和原创文档依据 [MIT](../LICENSE) 发布。原有第三方权利与许可不变。

The original V6.1 FreeCAD model and STL design files are licensed under CERN-OHL-P-2.0; the build scripts and original documentation are MIT-licensed. Third-party rights and licenses are unchanged.
