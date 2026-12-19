# Figma 本地开发插件运行与取证手册（#2705 · 返修 1）

 > 当前状态：主会话已于 2026-12-19 在真实 Figma Desktop 126.12.8 中运行本插件并导出 `.fig`、规范页 PDF 与截图；交付子代理已按原字节回灌到第 5–7 节固定路径并写入哈希记录，`python tools/check_figma_evidence.py` 实测 **90/90 PASS**，详见第 8 节。本手册仍不把 mock 结果当作真实运行证据。

本次返修只补 Figma 可交付物：页面「01 标志制图」、原生主组件与组件实例、与 `spec/geometry.json` 同值的 21 条标注、`.fig` 源文件，以及从该页面导出的 3 页规范 PDF。既有几何、21 条 SVG 标注、16/24/32 px SVG/PNG 与 `spec/construct.pdf` 均不改。

## 1. 文件与角色

| 路径 | 作用 |
| --- | --- |
| `figma/plugin/manifest.json` | Figma Desktop 可导入的本地开发清单：`editorType=[figma]`、`documentAccess=dynamic-page`、`networkAccess.allowedDomains=[none]` |
| `figma/plugin/code.js` | 自包含入口，由生成器输出；内嵌 geometry.json 与 5 个既有 logo SVG，无需打包器或联网 |
| `figma/plugin/src/runtime.js` | 可读插件源码（数据注入前）；只通过 Figma Plugin API 建原生节点 |
| `tools/build_figma_plugin.py` | 生成 `code.js`；`--check` 仅比对不写入 |
| `tools/check_figma_plugin.mjs` | 模型/mock 检查：在 Node 中用内存版 Figma API 替身执行真实 `code.js`，不是运行时证据 |
| `tools/figma_mock.mjs` | 上述测试替身；不会渲染、不会生成 .fig 或 PDF |
| `docs/checks/figma-plugin-mock.json` | 模型检查报告（135 项，绑定 code.js 的 SHA-256） |
| `tools/check_figma_evidence.py` | 真实产物校验：原始运行报告、.fig 容器、Figma 导出 PDF、PNG 截图与哈希；产物缺失时退出码 2，不声称通过 |
| `figma/2705-logo-construction.fig` | 真实实跑后由主会话保存的本地副本 |
| `spec/figma-page-01-logo-construction.pdf` | 真实实跑后从「01 标志制图」页导出的 3 页 PDF（新增文件，不覆盖旧 PDF） |
| `docs/screenshots/figma-*.png` | 真实实跑的原始截图 |
| `docs/checks/figma-real-run.json` | 从插件成功面板复制的原始运行报告 JSON |
| `docs/checks/figma-artifacts.json` | 运行环境、操作方式、截图说明与产物哈希绑定记录 |
| `docs/checks/figma-evidence.json` | 由证据校验脚本生成的逐项校验结果 |

## 2. 生成与运行前检查

```bash
python tools/build_figma_plugin.py --check
node --check figma/plugin/code.js
python tools/check_figma_plugin.mjs
python tools/check.py
python -m unittest discover -s tests -v
```

预期：`plugin code.js in sync`；模型检查 `135/135 passed -> PASS`；既有检查 `49 checks, 0 failed -> PASS`；`Ran 7 tests ... OK`。修改 `src/runtime.js` 或数据后运行 `python tools/build_figma_plugin.py` 重建，不手改 `code.js`。

## 3. Figma Desktop 导入与运行（主会话执行）

1. 在 Figma Desktop 新建空白设计文件（建议标题保持 Untitled，页面为默认空白 Page 1）。
2. 顶部 Main menu → Plugins → Development → Import plugin from manifest…，选择仓库内 `figma/plugin/manifest.json`。插件名：**ClawHunt 2705 · 标志标准制图生成器**。这是本地开发插件，不发布 Community、不需要云分享授权。
3. 从 Plugins → Development 运行该插件，等待数秒。成功时会 `figma.notify` 并保持一个报告面板：标题含「2705 完成」、3 张规范图、5 个主组件、5 个组件实例、21 条标注；下面是本次运行的完整 JSON。点「复制完整 JSON」（或点文本框 Ctrl+A / Ctrl+C），保存为 `docs/checks/figma-real-run.json`。该 JSON 是原始运行报告，请勿手改。
4. 失败时插件会弹红色错误面板并写 `figma.root` 的 `2705.status=error`；请截图并回传红色原文，不继续声明完成。
5. 插件只清空并重建自己拥有的页面（页面 pluginData 标记 `2705.owner=clawhunt-2705/1`）。全新空文档里会复用唯一的空白默认页为「01 标志制图」并新建「02 主组件」；已有非空无关页不会被删除或改名，插件会另建两页。重复运行是幂等的：同一文件仍是两页、3 个规范帧、5 个组件、5 个实例、21 条标注，不重复堆积。

## 4. 预期结构（模型已断言）

### 4.1 页面与规范帧

- `01 标志制图`：第 1 页，背景浅灰；顶层恰好 3 个 FRAME，另有标题、副标题、标注等原生 TEXT 与规则线 RECTANGLE。
- `02 主组件`：组件库页，不参与规范页 PDF 导出。

| Figma 帧名 | 位置 x,y | 尺寸 | 内容 |
| --- | --- | --- | --- |
| `01 构成网格` | 40, 40 | 1200 × 700 | 0.5X 网格、字标/图形比例标注、对齐参考线 |
| `02 安全空间` | 40, 780 | 1200 × 700 | 四边 0.5X 留白外框、外接框、1X 图形高、5.01X 总宽 |
| `03 最小尺寸` | 40, 1520 | 1200 × 700 | 印刷/屏幕最小宽度表 + 16/24/32 px 小尺寸版 5 倍实例 |

### 4.2 主组件（`02 主组件` 页，均为 COMPONENT）

| 组件名 | 来源 | 原生尺寸 | 库内位置 | 角色 |
| --- | --- | --- | --- | --- |
| `master-combo · 主标志组合` | `logo/master-combo.svg` | 4010 × 1070 | 80, 180 | 主稿；01/02 两处实例的共同主组件 |
| `master-mark · 纯图形主稿` | `logo/master-mark.svg` | 1000 × 1000 | 80, 1420 | 纯图形母稿备用；规范页不放置 |
| `small-16 · 小尺寸 16 px` | `logo/small-16.svg` | 16 × 16 | 1200, 1420 | 小尺寸优化主组件，原生 1× |
| `small-24 · 小尺寸 24 px` | `logo/small-24.svg` | 24 × 24 | 1500, 1420 | 小尺寸优化主组件，原生 1× |
| `small-32 · 小尺寸 32 px` | `logo/small-32.svg` | 32 × 32 | 1800, 1420 | 小尺寸优化主组件，原生 1× |

每个组件由 `figma.createNodeFromSvg` 解析对应 SVG 后，把矢量图层移入新的 Component；送入 Figma 前会剥离 SVG 的 `<style>`、`<title>`、`role`/`aria-label`/`data-token` 辅助属性，19/2/1/2/4 条路径的 `d` 与字面色值保持逐字一致，避免无关 CSS 变量干扰导入。组件无背景填充、无位图。小尺寸版路径已简化，故为独立主组件，不是 master-combo 的变体。

### 4.3 组件实例（规范页内，均为 INSTANCE）

| 所在帧 | 引用主组件 | 缩放 | 实例尺寸 | 实例位置（帧内 x,y） |
| --- | --- | --- | --- | --- |
| 01 构成网格 | `master-combo · 主标志组合` | 0.21 | 842.1 × 224.7 | 150, 250 |
| 02 安全空间 | `master-combo · 主标志组合` | 0.20 | 802 × 214 | 200, 280 |
| 03 最小尺寸 | `small-16 · 小尺寸 16 px` | 5 | 80 × 80 | 750, 390 |
| 03 最小尺寸 | `small-24 · 小尺寸 24 px` | 5 | 120 × 120 | 860, 350 |
| 03 最小尺寸 | `small-32 · 小尺寸 32 px` | 5 | 160 × 160 | 1000, 310 |

共 5 个实例。01/02 两处引用同一个 master-combo 主组件；修改该主组件即可同步两处规范图的标志。规范页内不存在 COMPONENT、裸矢量或位图标志。

### 4.4 标注（原生可编辑 TEXT，逐条来自 geometry.json）

| 帧 | 条数 | 值（按创建顺序） | 区域 |
| --- | ---: | --- | --- |
| 01 构成网格 | 8 | `1X`、`0.35X`、`0.42X`、`0.24X`、`0.12X`、`4.01X`、`1.07X`、`0X` | neutral |
| 02 安全空间 | 6 | `0.5X` × 4（上/下/左/右）、`1X`、`5.01X` | neutral |
| 03 最小尺寸 | 7 | `28 mm`、`10 mm`、`96 px`、`24 px`、`16 px`、`24 px`、`32 px` | print 2 / screen 5 |

共 21 条：neutral 14、print 2、screen 5。每条为红色 `--redline` 的 Figma TEXT，图层名 `标注 NN / 值`，带 pluginData `2705.value/area/frameId`。值、顺序、区域与 `spec/geometry.json` 的 `annotations` 深比较一致；图形内的尺寸标注均由这些原生文字承担，非位图。说明性文案（标题、副标题、两行脚注）不计入这 21 条。字体优先 Noto Sans SC；报告 `fonts.fallback=true` 时表示退到 Inter，按未完成中文取证处理。

## 5. 保存源文件并导出规范页 PDF（主会话执行）

1. 保存 `.fig`：切到「01 标志制图」页，Main menu → File → Save local copy…，保存到 `figma/2705-logo-construction.fig`。这是真实本地副本，不声称云分享链接。
2. 导出 PDF：当前页保持「01 标志制图」，按 Esc 取消选择，Main menu → File → Export frames to PDF…，保存到 `spec/figma-page-01-logo-construction.pdf`。该命令导出当前页的顶层 frame：本页恰好 3 个，按阅读顺序为 01、02、03，共 3 页。组件库在另一页，不会进入本 PDF。
3. 核对点：PDF 为 3 页、元数据含 Figma、每页中文可检索；文本含三张图标题、全部 21 个标注值；无 undefined/NaN。`.fig` 应是 ZIP 容器，含 `canvas.fig`（`fig-kiwi` 头）、`meta.json`、`thumbnail.png`。
4. `spec/construct.pdf` 是既有 build.py 生成的 5 页参考册，本次不动；新增的 Figma 页面导出文件单独命名。

## 6. 截图清单（真实屏幕原始 PNG）

放到 `docs/screenshots/`，不要缩放、裁改或合成：

| 文件名 | 必须可辨认 |
| --- | --- |
| `figma-page-01-overview.png` | Pages 面板显示「01 标志制图」；画布总览可见 01 构成网格、02 安全空间、03 最小尺寸 三张规范图 |
| `figma-master-component.png` | 「02 主组件」页选中 master-combo；右侧 Inspector 可读出 Component（主组件）及名称/尺寸 |
| `figma-instance-reference.png` | 「01 标志制图」页选中 01 或 02 内的 master-combo 实例；Layers 可见实例标记，右侧可辨认 Instance / 主组件引用（Go to main component） |
| `figma-min-size.png` | 03 最小尺寸近景：印刷 28 mm / 10 mm、屏幕 96 px / 24 px 的表格，以及 16/24/32 px 三枚实例与标签 |
| `figma-run-report.png`（可选） | 插件成功面板摘要：3 张规范图、5 个主组件、5 个实例、21 条标注 |

## 7. 真实证据回灌与校验

回传文件放齐后由交付子代理计算并写入 `docs/checks/figma-artifacts.json`（运行环境、Figma Desktop 版本、操作方式、截图说明、每个产物的字节数与 SHA-256）与 `docs/checks/figma-real-run.json`（原始运行报告）。校验命令：

```bash
python tools/check_figma_evidence.py
```

- 缺 `figma-artifacts.json` 或原始运行报告时退出码 2，输出 `EVIDENCE NOT RECORDED`，不会伪造通过。
- 产物齐全且全部通过时退出码 0，并将逐项结果写到 `docs/checks/figma-evidence.json`，含 .fig 容器元数据、PDF 元数据/逐页文本/CJK 数、PNG 尺寸、所有哈希。
- 校验绑定：当前 code.js 的 LF 字节 SHA-256 与模型报告一致；运行报告逐条等于 geometry.json、实例都引用报告里的对应 COMPONENT；`.fig` 的 `meta.json` 导出时间不早于插件完成时间；PDF 的 3 页文本与截图/哈希记录一致。
- 边界：`.fig` 的 `canvas.fig` 是 Figma 私有 fig-kiwi 二进制，本仓库只验证 ZIP 完整性、必要条目、魔数与元数据，不声称解码了内部图层；页面/组件/实例/标注结构由 Figma 内插件生成的原始运行报告断言，并以截图供人工查看。校验脚本不启动 Figma，也不修改任何证据二进制。

## 8. 本次真实实跑记录

回填日期 2026-12-19。原始证据原件由主会话在真实 Figma Desktop 中产生，保存在工作目录 `figma-real/`；交付子代理按字节原样复制到下列仓库路径（未修改、未重编码），并据实写入 `docs/checks/figma-artifacts.json`。

### 8.1 环境与操作

| 项 | 实测 |
| --- | --- |
| 应用 | Figma Desktop 126.12.8，Windows zh-CN |
| 文件 | Ctrl+N 新建空白 Design 文件 `Untitled`，Drafts / Free（个人免费版）；文档内为「01 标志制图」「02 主组件」两页 |
| 插件 | Main menu → Plugins → Development → Import plugin from manifest… 导入 `figma/plugin/manifest.json`，运行「ClawHunt 2705 · 标志标准制图生成器」 |
| 运行时间 | 报告 generatedAt `2026-12-19T13:21:24.311Z`，finishedAt `2026-12-19T13:21:26.324Z` |
| 字体 | Noto Sans SC Regular / Bold，`fallback=false` |
| 保存 .fig | File → Save local copy…；`meta.json` 的 exported_at `2026-12-19T13:23:43.741Z` |
| 导出 PDF | 停留在「01 标志制图」页，File → Export frames to PDF…（sRGB，Quality Medium）；PyMuPDF 读出 3 页、creator/producer `Figma`、creationDate `D:20261219132523Z` |
| 截图 | Shift+1 总览、选中主组件/实例/03 帧后，由 Pillow ImageGrab 截取 2560×1440 原始全屏 PNG，未缩放裁改 |
| 未使用 | 未用 Figma MCP 或远程 MCP；mock 只做代码回归，未产出任何本表证据 |
| 分享状态 | 未发布云分享链接；以 `.fig` 本地副本 + 页面导出 PDF + 截图/报告交付 |

### 8.2 产物字节数与 SHA-256

| 仓库路径 | 字节数 | SHA-256 | 实测要点 |
| --- | ---: | --- | --- |
| `figma/2705-logo-construction.fig` | 172514 | `bc3bc4bbf5c2885abefa90ead7e4ebacd817e90b65e44573f749c7f504da2509` | ZIP CRC 正常；条目 `canvas.fig`、`thumbnail.png`、`meta.json`、`images/`；`canvas.fig` 164279 字节、头 `fig-kiwi`；缩略图 220×400；`meta.json` 的 file_name 为 `Untitled`，exported_at 为 2026-12-19T13:23:43.741Z |
| `spec/figma-page-01-logo-construction.pdf` | 345555 | `7c9f7bfc696fa1001e1c2579791cef01edf50b6aa65f50b1c67287c490251926` | PDF 1.7，3 页，creator/producer 均为 `Figma`；PyMuPDF 1.26.5 按 UTF-8 提取文本正常，三页 CJK 字符数 43 / 24 / 60，含三个标题与 21 条标注值，无 undefined/NaN |
| `docs/checks/figma-real-run.json` | 15939 | `48cdedc68930235be36de224f5cd8a77f3467905edb95a30c326f5ee6dbd93bd` | 从插件成功报告文本框原样取出的完整 JSON；schema `clawhunt-2705-figma-build/1`，ok=true，specFrameCount=3、componentCount=5、componentInstanceCount=5、annotationCount=21，annotationsMatchGeometry=true、instancesMatchGeometry=true |
| `docs/screenshots/figma-page-01-overview.png` | 344035 | `e114f7d08681cc85400002be4ae48fdee20a4261a15eecb8446733719fae1c06` | 2560×1440 RGB PNG（位深 8）；Shift+1 总览 |
| `docs/screenshots/figma-master-component.png` | 360208 | `e6d0f5260f349f6f39faee132ac6c5551431cdb11534c7a6e38a7403fd88eb67` | 2560×1440 RGB PNG；选中 `master-combo · 主标志组合` |
| `docs/screenshots/figma-instance-reference.png` | 374776 | `cc2329e8f2d8f6e0f10460e25ffa71744f22f624bc1445aa3b6c55c6ee66ab1e` | 2560×1440 RGB PNG；选中 `实例 / master-combo / 01 构成网格` |
| `docs/screenshots/figma-min-size.png` | 355336 | `0d0551365ac071aa0810d5c03b100a1317005afe2d4458f0aea14f8ac9444e7b` | 2560×1440 RGB PNG；03 最小尺寸近景 |

### 8.3 截图画面核对记录

| 文件 | 画面中可辨认的内容 |
| --- | --- |
| `figma-page-01-overview.png` | Pages 面板显示「01 标志制图」「02 主组件」；01 页画布总览可见 01 构成网格、02 安全空间、03 最小尺寸三张规范图 |
| `figma-master-component.png` | 「02 主组件」页选中 master-combo；右栏 Properties / Dimensions 可读出 W 4010、H 1070（原生 COMPONENT） |
| `figma-instance-reference.png` | 「01 标志制图」页选中 master-combo 的实例；右栏显示主组件 `master-combo · 主..` 与 `From this file`（原生 INSTANCE，报告 nodeId 1:69） |
| `figma-min-size.png` | 03 最小尺寸帧近景：表格组合版/纯图形版 × 印刷 28 mm / 10 mm、屏幕 96 px / 24 px，以及 16 px / 24 px / 32 px 三枚 5 倍实例与标签 |

### 8.4 校验结果

```text
python tools/check_figma_evidence.py
...
evidence checks: 90/90 passed, 0 failed -> PASS
report: docs/checks/figma-evidence.json
```

- 校验覆盖：记录 schema/环境/方法、插件 `code.js` 与 manifest 实时哈希绑定、运行报告中 21 条标注与 5 个实例逐项等于 `spec/geometry.json`、`.fig` 容器 CRC/魔数/导出时间先后、PDF 3 页元数据与逐页文本、4 张 PNG 尺寸，以及全部产物的字节数与 SHA-256。
- 其他复跑：`python tools/build_figma_plugin.py --check` 输出 `plugin code.js in sync`（65769 字节）；`node --check figma/plugin/code.js` 退出 0；`node tools/check_figma_plugin.mjs` 输出 `mock checks: 135/135 passed, 0 failed -> PASS`（仅代码模型回归）；`python tools/check.py` 输出 `49 checks, 0 failed -> PASS`；`python -m unittest discover -s tests -v` 输出 `Ran 7 tests ... OK`。
- 说明：PowerShell 控制台若未设置 UTF-8 输出，可能把中文打印成乱码；这是终端代码页的显示问题。PDF 原文件文本层由 PyMuPDF 按 UTF-8 读取正常，本次未改动 PDF 字节，也未改动校验脚本的期望值。

### 8.5 边界

- `.fig` 的 `canvas.fig` 是 Figma 私有 fig-kiwi 二进制，校验脚本不解码内部图层；页面/组件/实例/标注结构由 Figma 内插件生成的原始报告断言，并以真实截图供人工核对。
- 未发布云分享链接；交付物为本地 `.fig` 副本、从「01 标志制图」页导出的 PDF、原始报告与截图。新建的 `Untitled` 云草稿仅作为运行现场保留。
- 既有 `spec/construct.pdf`（5 页，由 build.py 生成）保持原样，未被本次 Figma 导出覆盖；新增的 Figma 页面导出为独立文件 `spec/figma-page-01-logo-construction.pdf`。

## 9. 与 Figma 实跑无关的既有自检

`python tools/check.py`：49 项全 PASS；`python -m unittest discover -s tests -v`：7 tests OK。既有几何、21 条 SVG 标注、16/24/32 px SVG/PNG 与旧 PDF 不变。
