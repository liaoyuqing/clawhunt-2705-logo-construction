# 会员空间平台 · 标志标准制图

ClawHunt 工单 #2705 的示例交付。品牌「会员空间平台」及全部文案均为虚构，
不含真实客户、人名、电话、邮箱或公司信息。

本仓库用可编辑矢量源文件 + 一键重建脚本，交付一套可复核的标志标准制图：

- 01 构成网格：X 基准、0.5X 网格、图形与字标的 0.42X / 0.35X / 0.24X / 0.12X 关系
- 02 安全空间：四边各 0.5X，总外框 5.01X
- 03 最小尺寸：印刷 28 mm / 10 mm，屏幕 96 px / 24 px，并给出 16 / 24 / 32 px 三版
- 5 页 PDF（封面 + 3 张规范图 + 参数表）与一张 1280 × 2260 的 SVG 规范页

## 仓库结构

    logo/master-combo.svg              标准组合（纯矢量，无位图、无活字）
    logo/master-mark.svg               纯图形标志
    logo/small-16.svg                  16 px 简化版（2 px 笔画、整数像素）
    logo/small-24.svg                  24 px 简化版
    logo/small-32.svg                  32 px 简化版
    spec/page-01-logo-construction.svg 页面「01 标志制图」：3 帧 + symbol/use 实例
    spec/construct.pdf                 5 页规范册（与 SVG 同源生成）
    spec/geometry.json                 全部 X 参数、颜色变量、实例与标注清单
    previews/small-16@1x.png           1:1 位图预览（16 × 16）
    previews/small-24@1x.png           1:1 位图预览（24 × 24）
    previews/small-32@1x.png           1:1 位图预览（32 × 32）
    previews/small-versions@1x.png     三版 1:1 拼版（128 × 56）
    previews/small-versions@8x-check.png  最近邻 8 倍放大，用于人工看硬边
    tools/build.py                     一键重建全部 SVG / PDF / PNG / JSON
    tools/check.py                     49 项验收校验（仅标准库）
    tools/normalize.py                 矢量规范化统计，输出 evidence/normalize.log
    tools/raster.py                    标准库 1:1 栅格化器（偶奇填充，无抗锯齿）
    tests/test_acceptance.py           校验脚本的 unittest 包装
    docs/checks/report.json            最近一次校验的逐项实测值
    assets/font/                       子集化 Noto Sans SC 与 OFL 许可

## 复现命令

需要 Python 3.11+；重建仅依赖 fonttools 与 reportlab，校验只用标准库。
字体子集已随仓库提供，重建过程不联网、不访问任何外部服务。

    python -m pip install fonttools reportlab
    python tools/build.py
    python tools/check.py
    python tools/normalize.py
    python -m unittest discover -s tests -v

预期结果：build 输出 5 个 SVG、3 个 1:1 PNG、1 个拼版、5 页 PDF 和 geometry.json；
check 输出 “49 checks, 0 failed -> PASS” 并写 docs/checks/report.json。

如要从原始可变字体重新生成子集（通常不需要）：

    python tools/build.py --font path/to/NotoSansSC-VF.ttf

## 基准与数值

X = 标志图形高度，母稿以 1000 单位表示 1X。所有标注都是 X 的倍数/分数，
或明确的 mm / px 数值，没有「约」「略」这类不可判定的措辞。

| 项目 | 数值 |
| --- | --- |
| 图形宽 / 高 | 1X / 1X |
| 中文字标高 | 0.42X |
| 图形右缘到字标 | 0.35X |
| 英文字标高 | 0.24X |
| 中英字标间距 | 0.12X |
| 组合版总宽 / 总高 | 4.01X / 1.07X |
| 安全空间（四边） | 0.5X |
| 安全空间外框总宽 | 5.01X |
| 印刷最小宽度（组合 / 纯图形） | 28 mm / 10 mm |
| 屏幕最小宽度（组合 / 纯图形） | 96 px / 24 px |

颜色以设计变量命名，SVG 中每个着色元素同时带十六进制值与 data-token 引用，
spec/geometry.json 的 colorTokens 是唯一色值表：

| token | 值 | 用途 |
| --- | --- | --- |
| --brand-ink | #16232E | 图形与字标主色 |
| --brand-accent | #0E7A6A | 中心菱形 |
| --paper | #FFFFFF | 底色 |
| --grid | #C9D2D8 | 构成网格 |
| --redline | #B0453A | 尺寸标注 |
| --muted | #6B7780 | 辅助说明 |

## 与验收条目对应的自检

| AC | 判据 | 证据 |
| --- | --- | --- |
| 1 | 页面含构成网格、安全空间、最小尺寸 3 张规范图 | page-01-logo-construction.svg 的 3 个 data-frame 帧；PDF 5 页 |
| 2 | 16/24/32 px 三版 SVG + 1:1 预览，边缘无半像素模糊 | 三份 SVG 整数节点；PNG 仅 0/255 alpha、仅令牌色 |
| 3 | 无 image 位图、无未转曲 text | 6 个 SVG 全扫描，text/image/tspan 计数为 0 |
| 4 | 标注均为 X 倍数或具体 mm/px | 21 条 data-dim 全部匹配；参数表覆盖印刷/屏幕 |

逐项实测值见 docs/checks/report.json；命令与输出摘录见同批提交的 SOLUTION.md 与 REVIEW.md。

## 说明：源文件替代 Figma 组件

需求描述提到 Figma 页面。本交付没有使用 Figma，也没有声称使用 Figma；而是用
SVG 的 symbol/use 机制复刻「页面 - 组件 - 实例」结构：3 个帧对应 3 张规范图，
master-combo、master-mark、small-16/24/32 是组件，帧内的 use 是实例。
这样任何人 clone 后都能用文本 diff 复核改动，且不依赖 Figma 账号与云端文件。

## 字体与许可

assets/font/NotoSansSC-Regular-subset.ttf 由 Noto Sans SC 可变字体实例化为 400 字重后
按本仓库用字子集化，许可为 SIL Open Font License 1.1，全文见 assets/font/OFL.txt，
版权归 Noto Project Authors。修改说明：仅做字重实例化与字符子集化，未改字形。

## 已知边界

- 品牌与文案为示意，母稿定稿后只需替换 tools/build.py 顶部的几何常量即可重建。
- 16 px 版按小尺寸惯例去掉中心菱形与角点强调，只保留双括号骨架，保证 2 px 笔画落整像素。
- 规范页 SVG 中的网格与标注线是构造线，因此保留 stroke；logo/ 下的 5 个交付 SVG 全部为填充路径，0 描边。