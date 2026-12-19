# 会员空间平台 · 标志标准制图

ClawHunt 工单 #2705 的示例交付。品牌「会员空间平台」及全部文案均为虚构，
不含真实客户、人名、电话、邮箱或公司信息。

本仓库交付真实 Figma 页面（`.fig` 本地副本、从页面导出的 3 页 PDF、原始运行报告与截图）以及同参数的可编辑矢量源文件 + 一键重建脚本：

- 真实 Figma 文件的一页「01 标志制图」含 3 张规范图，另一页「02 主组件」含 5 个原生主组件；规范页内的 5 个原生实例引用主组件，21 条原生文字标注沿用 `spec/geometry.json`
- 01 构成网格：X 基准、0.5X 网格、图形与字标的 0.42X / 0.35X / 0.24X / 0.12X 关系
- 02 安全空间：四边各 0.5X，总外框 5.01X
- 03 最小尺寸：印刷 28 mm / 10 mm，屏幕 96 px / 24 px，并给出 16 / 24 / 32 px 三版
- 从 Figma 页面导出的 3 页规范页 PDF（`spec/figma-page-01-logo-construction.pdf`），以及由构建脚本生成的 5 页 PDF（封面 + 3 张规范图 + 参数表）与 1280 × 2260 的 SVG 规范页

## 仓库结构

    logo/master-combo.svg              标准组合（纯矢量，无位图、无活字）
    logo/master-mark.svg               纯图形标志
    logo/small-16.svg                  16 px 简化版（2 px 笔画、整数像素）
    logo/small-24.svg                  24 px 简化版
    logo/small-32.svg                  32 px 简化版
    spec/page-01-logo-construction.svg 既有可编辑 SVG 规范页：3 帧 + symbol/use 实例
    spec/construct.pdf                 既有 5 页规范册（与 SVG 同源生成，保持原样）
    spec/figma-page-01-logo-construction.pdf  真实 Figma 从「01 标志制图」页导出的 3 页规范页 PDF
    spec/geometry.json                 全部 X 参数、颜色变量、实例与标注清单（Figma 与 SVG 共用）
    figma/2705-logo-construction.fig  真实 Figma Desktop 保存的本地副本（ZIP：canvas.fig、meta.json、thumbnail.png、images/）
    figma/plugin/manifest.json         本地开发插件清单（Figma Desktop 导入）
    figma/plugin/code.js               自包含生成器（内嵌 geometry.json 与 5 个 logo SVG）
    figma/plugin/src/runtime.js        数据注入前的可读插件源码
    tools/build_figma_plugin.py        由源码与数据重建 code.js（支持 --check）
    tools/check_figma_plugin.mjs       插件代码模型回归 135 项（内存 Figma API 替身，不是运行时证据）
    tools/figma_mock.mjs               上述模型回归使用的替身，不渲染、不产出 .fig/PDF
    tools/check_figma_evidence.py      真实 Figma 产物 90 项校验（原始报告、.fig、PDF、PNG、哈希）
    docs/screenshots/figma-page-01-overview.png    真实 Figma 总览截图（2560 × 1440）
    docs/screenshots/figma-master-component.png    02 主组件页选中 master-combo 的截图
    docs/screenshots/figma-instance-reference.png  01 页选中组件实例引用的截图
    docs/screenshots/figma-min-size.png            03 最小尺寸帧近景截图
    docs/checks/figma-real-run.json    插件成功面板原样取出的运行报告 JSON
    docs/checks/figma-artifacts.json   Figma Desktop 版本、操作方式、截图说明与各产物字节数/SHA-256
    docs/checks/figma-evidence.json    真实 Figma 证据校验逐项结果
    docs/checks/figma-plugin-mock.json 插件代码模型回归报告（非真实运行证据）
    docs/FIGMA-RUNBOOK.md              插件导入、运行、保存、导出与证据回灌手册
    previews/small-16@1x.png           1:1 位图预览（16 × 16）
    previews/small-24@1x.png           1:1 位图预览（24 × 24）
    previews/small-32@1x.png           1:1 位图预览（32 × 32）
    previews/small-versions@1x.png     三版 1:1 拼版（128 × 56）
    previews/small-versions@8x-check.png  最近邻 8 倍放大，用于人工看硬边
    tools/build.py                     一键重建全部 SVG / PDF / PNG / JSON
    tools/check.py                     49 项既有验收校验（仅标准库）
    tools/normalize.py                 矢量规范化统计，输出 evidence/normalize.log
    tools/raster.py                    标准库 1:1 栅格化器（偶奇填充，无抗锯齿）
    tests/test_acceptance.py           校验脚本的 unittest 包装
    docs/checks/report.json            最近一次既有校验的逐项实测值
    assets/font/                       子集化 Noto Sans SC 与 OFL 许可

## 复现命令

需要 Python 3.11+；重建仅依赖 fonttools 与 reportlab，校验只用标准库。
字体子集已随仓库提供，重建过程不联网、不访问任何外部服务。

    python -m pip install fonttools reportlab
    python tools/build.py
    python tools/check.py
    python tools/normalize.py
    python -m unittest discover -s tests -v
    python tools/build_figma_plugin.py --check
    node --check figma/plugin/code.js
    node tools/check_figma_plugin.mjs
    python tools/check_figma_evidence.py

预期结果：build 输出 5 个 SVG、3 个 1:1 PNG、1 个拼版、5 页 PDF 和 geometry.json；
check 输出 “49 checks, 0 failed -> PASS” 并写 docs/checks/report.json；
unittest 输出 “Ran 7 tests ... OK”；build_figma_plugin 输出 “plugin code.js in sync”（65769 字节）；
node --check 无输出且退出 0；mock 回归输出 “135/135 passed, 0 failed -> PASS”；
真实 Figma 证据校验输出 “90/90 passed, 0 failed -> PASS” 并写 docs/checks/figma-evidence.json。

真实证据校验读取已随仓库提供的原始产物，不启动 Figma、不修改任何证据二进制；Python 侧使用 PyMuPDF（若未安装则回退 pypdf）。
模型回归需要 Node.js，只证明插件代码逻辑，不产生也不代替真实运行证据。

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
| 1 | Figma 页面「01 标志制图」含构成网格、安全空间、最小尺寸 3 张规范图；主稿为组件、规范图用实例引用 | 真实插件报告与校验：2 页、规范页 3 帧、5 主组件、5 实例（01/02 引用 master-combo，03 引用 small-16/24/32）、21 条标注等于 geometry.json；Figma 页导出 PDF 3 页；既有 SVG 页仍为 3 个 data-frame 帧、旧 PDF 5 页 |
| 2 | 16/24/32 px 三版 SVG + 1:1 预览，边缘无半像素模糊 | 三份 SVG 整数节点；PNG 仅 0/255 alpha、仅令牌色 |
| 3 | 无 image 位图、无未转曲 text | 6 个 SVG 全扫描，text/image/tspan 计数为 0 |
| 4 | 标注均为 X 倍数或具体 mm/px | SVG 21 条 data-dim 全部匹配；Figma 规范页 21 条原生 TEXT 标注逐值等于 geometry.json；参数表覆盖印刷/屏幕 |

逐项实测值见 docs/checks/report.json、docs/checks/figma-evidence.json 与 docs/checks/figma-real-run.json；命令与输出摘录见 docs/FIGMA-RUNBOOK.md 第 8 节及交付说明。

## Figma 页面、组件实例与获取方式

规范页的主交付是真实 Figma Desktop 126.12.8（Windows zh-CN）在个人免费版新建的 `Untitled` 文件中生成的 Figma 页面。操作方式：Ctrl+N 新建空白 Design 文件，Main menu → Plugins → Development → Import plugin from manifest… 导入 `figma/plugin/manifest.json`，运行本地开发插件「ClawHunt 2705 · 标志标准制图生成器」；随后 File → Save local copy… 保存 `figma/2705-logo-construction.fig`，并在停留在「01 标志制图」页时 File → Export frames to PDF… 导出 `spec/figma-page-01-logo-construction.pdf`。完整步骤与实测记录见 `docs/FIGMA-RUNBOOK.md`。

真实 Figma 文件的结构（以插件成功面板原样报告 `docs/checks/figma-real-run.json` 为准）：

- 页面「01 标志制图」：3 个 1200 × 700 原生 FRAME——01 构成网格、02 安全空间、03 最小尺寸；页面内共 5 个原生 INSTANCE 和 21 条原生可编辑 TEXT 标注。
- 页面「02 主组件」：5 个原生 COMPONENT——`master-combo · 主标志组合`（4010 × 1070）、`master-mark · 纯图形主稿`（1000 × 1000，库内备用）、`small-16`、`small-24`、`small-32`（16/24/32 px）。
- 实例引用：01 构成网格与 02 安全空间各放 1 个 `master-combo` 实例（缩放 0.21 / 0.20）；03 最小尺寸放 `small-16`、`small-24`、`small-32` 各 1 个实例（5 倍）。修改 `master-combo` 主组件即可同步前两张规范图的标志。
- 标注：21 条（01 帧 8 条、02 帧 6 条、03 帧 7 条；neutral 14、print 2、screen 5）的值、顺序与区域逐条等于 `spec/geometry.json` 的 `annotations`；字体为 Noto Sans SC（`fallback=false`）。

获取方式：

1. `.fig` 本地副本：仓库内 `figma/2705-logo-construction.fig`（172514 字节）。在 Figma Desktop 中用 File 菜单打开本地副本即可查看两页、主组件与实例；该文件是 Figma 直接导出的 ZIP 容器（含 `canvas.fig`、`meta.json`、`thumbnail.png`、`images/`），元数据 exported_at 为 2026-12-19T13:23:43.741Z。
2. 规范页 PDF：仓库内 `spec/figma-page-01-logo-construction.pdf`（345555 字节），由 Figma 在「01 标志制图」页经 Export frames to PDF 导出，3 页，creator/producer 均为 Figma，中文文本层可检索，含三个标题与全部 21 条标注值。旧的 `spec/construct.pdf`（5 页）保持原样，未被覆盖。
3. 截图与证据：`docs/screenshots/figma-*.png` 为 2560 × 1440 原始全屏截图；`docs/checks/figma-real-run.json` 是原始运行报告，`docs/checks/figma-artifacts.json` 记录环境、操作方式、各产物字节数与 SHA-256，`docs/checks/figma-evidence.json` 是校验脚本输出。运行 `python tools/check_figma_evidence.py` 实测 `90/90 passed, 0 failed -> PASS`。

边界：本轮未发布云分享链接，新建的 `Untitled` 云草稿仅作为运行现场；交付物是真实 `.fig` 本地副本、页面导出 PDF、原始报告与截图。`.fig` 的 `canvas.fig` 是 Figma 私有 fig-kiwi 二进制，校验脚本只验证 ZIP 完整性、条目、魔数与元数据，不解码内部图层；页面/组件/实例/标注结构由 Figma 内插件生成的原始报告断言，并附真实截图供人工核对。

既有的 `spec/page-01-logo-construction.svg` 仍保留为可编辑的静态矢量参考页（`<symbol>`/`<use>`），与 Figma 页面共用 `spec/geometry.json` 的数值；它不再被描述为 Figma 的替代品。`figma/plugin/code.js` 与模型回归（135 项）只用于说明插件代码可复现，mock 结果不作为 Figma 运行证据。

## 字体与许可

assets/font/NotoSansSC-Regular-subset.ttf 由 Noto Sans SC 可变字体实例化为 400 字重后
按本仓库用字子集化，许可为 SIL Open Font License 1.1，全文见 assets/font/OFL.txt，
版权归 Noto Project Authors。修改说明：仅做字重实例化与字符子集化，未改字形。

## 已知边界

- Figma 交付为本地 `.fig` 副本与页面导出 PDF，未发布云分享链接；`.fig` 内部私有二进制图层不由脚本解码，结构由原始插件报告与截图佐证。
- Figma 文件中的主稿是需求允许的示意几何图形与字标（`master-combo` 等组件由仓库 logo SVG 生成）；品牌定稿后可在 Figma 中替换主组件，或替换源 SVG 后重建插件与文件。
- 品牌与文案为示意，母稿定稿后只需替换 tools/build.py 顶部的几何常量即可重建。
- 16 px 版按小尺寸惯例去掉中心菱形与角点强调，只保留双括号骨架，保证 2 px 笔画落整像素。
- 规范页 SVG 中的网格与标注线是构造线，因此保留 stroke；logo/ 下的 5 个交付 SVG 全部为填充路径，0 描边。
