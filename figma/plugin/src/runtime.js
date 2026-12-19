/*!
 * ClawHunt #2705 · Figma 本地开发插件运行时（可读源码）
 * 由 tools/build_figma_plugin.py 把 spec/geometry.json、logo/*.svg 与清单注入统一数据常量后生成 figma/plugin/code.js。
 * 本插件不联网、不调用 MCP、不改外部文件；只操作当前设计文件，构建「01 标志制图」页与「02 主组件」页。
 */
'use strict';
const DATA = __DATA__;

const OWNER = DATA.owner;
const ROLE = '2705.role';
const VALUE = '2705.value';
const AREA = '2705.area';
const FRAME_ID = '2705.frameId';
const COMP_KEY = '2705.componentKey';
const FONT = { family: null, regular: null, bold: null, fallback: false, attempts: [] };
const FONT_CANDIDATES = [
  { family: 'Noto Sans SC', regular: 'Regular', bold: 'Bold' },
  { family: 'Noto Sans CJK SC', regular: 'Regular', bold: 'Bold' },
  { family: 'Source Han Sans SC', regular: 'Regular', bold: 'Bold' },
  { family: 'Microsoft YaHei', regular: 'Regular', bold: 'Bold' },
  { family: 'PingFang SC', regular: 'Regular', bold: 'Semibold' },
  { family: 'Inter', regular: 'Regular', bold: 'Bold' }
];

function round3(v) { return Math.round(v * 1000) / 1000; }
function rgb(hex) {
  const s = String(hex || '').replace('#', '');
  if (!/^[0-9a-fA-F]{6}$/.test(s)) throw new Error('无效颜色：' + String(hex));
  return { r: parseInt(s.slice(0, 2), 16) / 255, g: parseInt(s.slice(2, 4), 16) / 255, b: parseInt(s.slice(4, 6), 16) / 255 };
}
function solid(hex, opacity) {
  const paint = { type: 'SOLID', color: rgb(hex) };
  if (opacity !== undefined && opacity !== null && opacity !== 1) paint.opacity = opacity;
  return paint;
}
function token(name, opacity) {
  const key = name.indexOf('--') === 0 ? name : '--' + name;
  const hex = DATA.geometry.colorTokens[key];
  if (!/^#[0-9a-fA-F]{6}$/.test(String(hex || ''))) throw new Error('geometry.json 缺少颜色变量 ' + key);
  return solid(hex, opacity);
}

async function loadFonts() {
  for (const cand of FONT_CANDIDATES) {
    FONT.attempts.push(cand.family);
    try {
      await figma.loadFontAsync({ family: cand.family, style: cand.regular });
      FONT.family = cand.family;
      FONT.regular = cand.regular;
      FONT.bold = cand.bold;
      FONT.fallback = cand.family === 'Inter';
      break;
    } catch (error) { /* 尝试下一个候选字体 */ }
  }
  if (!FONT.family) throw new Error('没有可加载的正文字体（尝试：' + FONT.attempts.join('、') + '）');
  try {
    await figma.loadFontAsync({ family: FONT.family, style: FONT.bold });
  } catch (error) {
    FONT.bold = FONT.regular;
  }
  return { family: FONT.family, regular: FONT.regular, bold: FONT.bold, fallback: FONT.fallback, attempts: FONT.attempts.slice() };
}

function addText(parent, o) {
  const size = o.size || 13;
  const weight = o.weight || 'regular';
  const node = figma.createText();
  node.fontName = { family: FONT.family, style: weight === 'bold' ? FONT.bold : FONT.regular };
  node.characters = String(o.text);
  node.fontSize = size;
  node.fills = [token(o.color || 'brand-ink', o.opacity)];
  node.textAutoResize = 'WIDTH_AND_HEIGHT';
  node.lineHeight = { unit: 'PIXELS', value: Math.round(size * 1.35) };
  node.name = o.name || ('文本 / ' + String(o.text).slice(0, 24));
  parent.appendChild(node);
  const anchor = o.anchor || 'start';
  let x = o.x;
  if (anchor === 'middle') x = o.x - node.width / 2;
  else if (anchor === 'end') x = o.x - node.width;
  node.x = x;
  node.y = o.y - size * 0.92;
  if (o.role) node.setPluginData(ROLE, o.role);
  if (o.frameId) node.setPluginData(FRAME_ID, o.frameId);
  return node;
}

function addRect(parent, o) {
  const node = figma.createRectangle();
  parent.appendChild(node);
  node.name = o.name;
  node.resize(Math.max(o.w, 0.01), Math.max(o.h, 0.01));
  node.x = o.x;
  node.y = o.y;
  node.fills = o.fill ? [o.fill] : [];
  if (o.stroke) {
    node.strokes = [o.stroke];
    node.strokeWeight = o.strokeWeight || 1;
    node.strokeAlign = 'INSIDE';
    if (o.dash) {
      try { node.dashPattern = o.dash.slice(); } catch (error) { /* 虚线不可用时保留实线轮廓 */ }
    }
  } else {
    node.strokes = [];
  }
  if (o.role) node.setPluginData(ROLE, o.role);
  if (o.frameId) node.setPluginData(FRAME_ID, o.frameId);
  return node;
}

function lineH(parent, name, x1, x2, y, color, weight, opacity, frameId) {
  const w = weight || 0.8;
  return addRect(parent, { name: name, x: x1, y: y - w / 2, w: x2 - x1, h: w, fill: token(color || 'grid', opacity), role: 'rule', frameId: frameId });
}
function lineV(parent, name, x, y1, y2, color, weight, opacity, frameId) {
  const w = weight || 0.8;
  return addRect(parent, { name: name, x: x - w / 2, y: y1, w: w, h: y2 - y1, fill: token(color || 'grid', opacity), role: 'rule', frameId: frameId });
}

function annotation(ctx, o) {
  const index = ctx.annotations.length + 1;
  const area = o.area || 'neutral';
  const size = o.size || 13;
  const label = String(o.text);
  const name = '标注 ' + String(index).padStart(2, '0') + ' / ' + label;
  const node = addText(ctx.frame, { name: name, x: o.x, y: o.y, text: label, size: size, color: o.color || 'redline', anchor: o.anchor || 'start', role: 'annotation', frameId: ctx.frameId });
  node.setPluginData(VALUE, label);
  node.setPluginData(AREA, area);
  ctx.annotations.push({
    order: index, frameId: ctx.frameId, value: label, area: area, nodeId: node.id, nodeName: node.name,
    characters: node.characters, fontSize: size, anchor: o.anchor || 'start', baselineX: round3(o.x), baselineY: round3(o.y),
    x: round3(node.x), y: round3(node.y), width: round3(node.width), height: round3(node.height)
  });
  return node;
}

function dimH(ctx, x1, x2, y, label, opts) {
  const o = opts || {};
  const size = o.size || 13;
  const area = o.area || 'neutral';
  const fid = ctx.frameId;
  lineH(ctx.frame, '尺寸线微调 / ' + label, x1, x2, y, 'redline', 0.8, 1, fid);
  lineV(ctx.frame, '尺寸界线 / ' + label, x1, y - 4, y + 4, 'redline', 0.8, 1, fid);
  lineV(ctx.frame, '尺寸界线 / ' + label, x2, y - 4, y + 4, 'redline', 0.8, 1, fid);
  return annotation(ctx, { x: (x1 + x2) / 2, y: y - 7, text: label, size: size, color: 'redline', anchor: 'middle', area: area });
}
function dimV(ctx, x, y1, y2, label, opts) {
  const o = opts || {};
  const size = o.size || 13;
  const area = o.area || 'neutral';
  const fid = ctx.frameId;
  lineV(ctx.frame, '尺寸线微调 / ' + label, x, y1, y2, 'redline', 0.8, 1, fid);
  lineH(ctx.frame, '尺寸界线 / ' + label, x - 4, x + 4, y1, 'redline', 0.8, 1, fid);
  lineH(ctx.frame, '尺寸界线 / ' + label, x - 4, x + 4, y2, 'redline', 0.8, 1, fid);
  return annotation(ctx, { x: x + 6, y: (y1 + y2) / 2 + 4, text: label, size: size, color: 'redline', anchor: 'start', area: area });
}

function addInstance(ctx, key, x, y, scale, targetW, targetH) {
  const comp = ctx.components[key];
  if (!comp) throw new Error('缺少主组件：' + key);
  const inst = comp.createInstance();
  ctx.frame.appendChild(inst);
  inst.name = '实例 / ' + key + ' / ' + ctx.frameId + ' ' + ctx.frameName;
  inst.rescale(scale);
  inst.x = x;
  inst.y = y;
  inst.setPluginData(ROLE, 'instance');
  inst.setPluginData(COMP_KEY, key);
  ctx.instances.push({ key: key, node: inst, requestedScale: scale, targetWidth: targetW, targetHeight: targetH, x: x, y: y });
  return inst;
}

function diagramGrid(ctx) {
  const g = DATA.geometry;
  const fid = ctx.frameId;
  const comboW = g.combo.viewBox[2];
  const comboH = g.combo.viewBox[3];
  const xUnit = g.unit.masterUnits;
  const lx = 150, ly = 250, s = 0.21;
  const w = comboW * s;
  const h = comboH * s;
  const xu = xUnit * s;
  const cell = xu * 0.5;
  let xg = lx, vn = 0;
  while (xg <= lx + w + 0.01) { vn += 1; lineV(ctx.frame, '构成网格 / 竖线 ' + vn, xg, ly - 10, ly + h + 10, 'grid', 0.9, 1, fid); xg += cell; }
  let yg = ly, hn = 0;
  while (yg <= ly + h + 0.01) { hn += 1; lineH(ctx.frame, '构成网格 / 横线 ' + hn, lx - 10, lx + w + 10, yg, 'grid', 0.9, 1, fid); yg += cell; }
  addInstance(ctx, 'master-combo', lx, ly, s, w, h);
  const zhTop = ly + 0.29 * xu;
  const zhBot = ly + 0.71 * xu;
  const enTop = ly + 0.83 * xu;
  const enBot = ly + 1.07 * xu;
  dimV(ctx, lx - 34, ly, ly + xu, g.combo.markHeight);
  dimH(ctx, lx + xu, lx + xu + 0.35 * xu, ly - 28, g.combo.zhGap);
  dimV(ctx, lx + w + 12, zhTop, zhBot, g.combo.zhHeight);
  dimV(ctx, lx + w + 12, enTop, enBot, g.combo.enHeight);
  dimV(ctx, lx + w - 24, zhBot, enTop, g.combo.enGap);
  dimH(ctx, lx, lx + w, ly + h + 55, g.combo.totalWidth);
  dimV(ctx, lx + w + 70, ly, ly + h, g.combo.totalHeight);
  // 对齐参考线（用低透明度实线代替 SVG 的 dashed，便于 Figma 原生编辑）
  lineH(ctx.frame, '对齐参考线 / 0.5X 水平中线', lx - 10, lx + w + 10, ly + xu / 2, 'redline', 0.8, 0.55, fid);
  lineV(ctx.frame, '对齐参考线 / 字标左缘', lx + xu + 0.35 * xu, ly - 44, ly + h + 40, 'redline', 0.8, 0.55, fid);
  annotation(ctx, { x: lx + xu + 0.35 * xu + 5, y: ly - 34, text: g.combo.align.zhCenter, size: 13, color: 'redline', anchor: 'start' });
  addText(ctx.frame, { name: '说明 / 对齐', x: 56, y: 640, text: '对齐：字标左缘 = 图形右缘 + 0.35X（偏差 0X）；水平中线 = 0.5X 高度', size: 12, color: 'muted', role: 'caption', frameId: fid });
  addText(ctx.frame, { name: '说明 / 网格单元', x: 56, y: 660, text: '网格单元 0.5X，全部参考线落在 X 的 0.5 倍数上', size: 12, color: 'muted', role: 'caption', frameId: fid });
}

function diagramClear(ctx) {
  const g = DATA.geometry;
  const fid = ctx.frameId;
  const comboW = g.combo.viewBox[2];
  const comboH = g.combo.viewBox[3];
  const xUnit = g.unit.masterUnits;
  const lx = 200, ly = 280, s = 0.20;
  const w = comboW * s;
  const h = comboH * s;
  const xu = xUnit * s;
  const margin = 0.5 * xu;
  const left = lx - margin, top = ly - margin;
  const right = lx + w + margin, bottom = ly + h + margin;
  addRect(ctx.frame, { name: '安全空间 / 外框（四边 ' + g.clearSpace.value + '）', x: left, y: top, w: right - left, h: bottom - top, stroke: token('redline'), strokeWeight: 1.2, dash: [7, 4], role: 'clear-space-outer', frameId: fid });
  addRect(ctx.frame, { name: '安全空间 / 标志外接框', x: lx, y: ly, w: w, h: h, stroke: token('muted'), strokeWeight: 0.8, dash: [2, 3], role: 'clear-space-inner', frameId: fid });
  addInstance(ctx, 'master-combo', lx, ly, s, w, h);
  const midX = (left + right) / 2;
  annotation(ctx, { x: midX, y: top - 10, text: g.clearSpace.value, size: 14, color: 'redline', anchor: 'middle', area: 'neutral' });
  annotation(ctx, { x: midX, y: bottom + 22, text: g.clearSpace.value, size: 14, color: 'redline', anchor: 'middle', area: 'neutral' });
  annotation(ctx, { x: left - 10, y: (top + bottom) / 2 + 5, text: g.clearSpace.value, size: 14, color: 'redline', anchor: 'end', area: 'neutral' });
  annotation(ctx, { x: right + 10, y: (top + bottom) / 2 + 5, text: g.clearSpace.value, size: 14, color: 'redline', anchor: 'start', area: 'neutral' });
  dimV(ctx, lx - 52, ly, ly + xu, g.mark.height);
  dimH(ctx, left, right, bottom + 52, g.clearSpace.totalWidth);
  addText(ctx.frame, { name: '说明 / 留白基准', x: 56, y: 140, text: '留白以标志外接框为基准，四边各 ' + g.clearSpace.value, size: 12, color: 'muted', role: 'caption', frameId: fid });
}

function diagramMin(ctx) {
  const g = DATA.geometry;
  const fid = ctx.frameId;
  const sizes = Object.keys(g.small).map(Number).sort(function (a, b) { return a - b; });
  const headerY = 180, rowH = 64;
  addText(ctx.frame, { name: '表头 / 版式', x: 60, y: headerY, text: '版式', size: 14, color: 'muted', role: 'table-head', frameId: fid });
  addText(ctx.frame, { name: '表头 / 媒介', x: 330, y: headerY, text: '媒介', size: 14, color: 'muted', role: 'table-head', frameId: fid });
  addText(ctx.frame, { name: '表头 / 最小宽度', x: 520, y: headerY, text: '最小宽度', size: 14, color: 'muted', role: 'table-head', frameId: fid });
  lineH(ctx.frame, '表格横线 / 表头', 60, 760, headerY + 12, 'grid', 0.8, 1, fid);
  const rows = [
    { name: '组合版', media: '印刷', label: g.minSize.print.combo, area: 'print' },
    { name: '纯图形版', media: '印刷', label: g.minSize.print.mark, area: 'print' },
    { name: '组合版', media: '屏幕', label: g.minSize.screen.combo, area: 'screen' },
    { name: '纯图形版', media: '屏幕', label: g.minSize.screen.mark, area: 'screen' }
  ];
  rows.forEach(function (row, i) {
    const base = headerY + 48 + i * rowH;
    addText(ctx.frame, { name: '表格 / ' + row.name + ' · ' + row.media, x: 70, y: base, text: row.name, size: 15, color: 'brand-ink', role: 'table-cell', frameId: fid });
    addText(ctx.frame, { name: '表格 / 媒介 · ' + row.media, x: 330, y: base, text: row.media, size: 15, color: 'brand-ink', role: 'table-cell', frameId: fid });
    annotation(ctx, { x: 520, y: base, text: row.label, size: 15, color: 'redline', anchor: 'start', area: row.area });
    lineH(ctx.frame, '表格横线 / 行 ' + (i + 1), 60, 760, base + 20, 'grid', 0.6, 1, fid);
  });
  addText(ctx.frame, { name: '说明 / 低于最小尺寸', x: 60, y: 470, text: '低于最小尺寸仅允许使用纯图形版', size: 12, color: 'muted', role: 'caption', frameId: fid });
  addText(ctx.frame, { name: '小尺寸版 / 标题', x: 760, y: headerY, text: '小尺寸版 5 倍放大', size: 13, color: 'muted', role: 'caption', frameId: fid });
  const placements = { '16': { x: 750, y: 390, size: 80 }, '24': { x: 860, y: 350, size: 120 }, '32': { x: 1000, y: 310, size: 160 } };
  sizes.forEach(function (size) {
    const key = 'small-' + size;
    const spec = g.small[String(size)];
    const place = placements[String(size)];
    if (!spec || !place) throw new Error('geometry.json small 段缺少 ' + size + ' px 参数');
    const scale = place.size / spec.viewBox[2];
    addInstance(ctx, key, place.x, place.y, scale, place.size, place.size);
  });
  const labelCenters = { '16': 790, '24': 920, '32': 1080 };
  sizes.forEach(function (size) {
    annotation(ctx, { x: labelCenters[String(size)], y: 500, text: String(size) + ' px', size: 13, color: 'redline', anchor: 'middle', area: 'screen' });
  });
}

const DIAGRAM_FUNCTIONS = { '01': diagramGrid, '02': diagramClear, '03': diagramMin };
const FRAME_WIDTH = 1200, FRAME_HEIGHT = 700, FRAME_X = 40, FRAME_Y0 = 40, FRAME_STEP_Y = 740;

function createSpecFrame(page, frameDef, index) {
  const frame = figma.createFrame();
  page.appendChild(frame);
  frame.name = frameDef.id + ' ' + frameDef.name;
  frame.resize(FRAME_WIDTH, FRAME_HEIGHT);
  frame.x = FRAME_X;
  frame.y = FRAME_Y0 + index * FRAME_STEP_Y;
  frame.fills = [token('paper')];
  frame.strokes = [token('grid')];
  frame.strokeWeight = 1;
  frame.strokeAlign = 'INSIDE';
  frame.clipsContent = true;
  frame.setPluginData(ROLE, 'frame');
  frame.setPluginData(FRAME_ID, frameDef.id);
  return frame;
}

async function clearOwnedPage(page) {
  page.children.slice().forEach(function (child) { child.remove(); });
}

async function ensurePages() {
  await figma.loadAllPagesAsync();
  const pages = figma.root.children.slice();
  let specPage = null, libPage = null;
  pages.forEach(function (p) {
    if (p.type !== 'PAGE' || p.getPluginData('2705.owner') !== OWNER) return;
    if (p.getPluginData('2705.pageRole') === 'spec') specPage = p;
    else if (p.getPluginData('2705.pageRole') === 'lib') libPage = p;
  });
  if (!specPage) {
    const emptyDefault = figma.root.children.slice().filter(function (p) { return p.type === 'PAGE' && p.children.length === 0 && !p.getPluginData('2705.owner'); });
    specPage = emptyDefault.length ? emptyDefault[0] : figma.createPage();
  }
  // 只复用本插件拥有的页，或全新文档里唯一的空白默认页；每次运行先清空规范页（含旧实例）再清空组件页。
  await clearOwnedPage(specPage);
  specPage.name = DATA.pages.spec.name;
  specPage.setPluginData('2705.owner', OWNER);
  specPage.setPluginData('2705.pageRole', 'spec');
  specPage.backgrounds = [solid(DATA.pages.spec.background)];
  if (!libPage) libPage = figma.createPage();
  await clearOwnedPage(libPage);
  libPage.name = DATA.pages.lib.name;
  libPage.setPluginData('2705.owner', OWNER);
  libPage.setPluginData('2705.pageRole', 'lib');
  libPage.backgrounds = [solid(DATA.pages.lib.background)];
  figma.root.setPluginData('2705.owner', OWNER);
  return { specPage: specPage, libPage: libPage };
}

// Keep only the SVG geometry/presentation attributes the Figma importer needs: no CSS custom
// property <style>, no <title>, no role/aria/data-token attributes. The path data and literal
// hex fills stay byte-for-byte identical to the vendored logo SVG.
function figmaSvg(raw) {
  return String(raw)
    .replace(/<style>[\s\S]*?<\/style>/g, '')
    .replace(/<title>[\s\S]*?<\/title>/g, '')
    .replace(/\s(?:role|aria-label|data-token|data-token-fill|data-token-stroke)="[^"]*"/g, '');
}

async function buildComponents(libPage) {
  const result = {};
  const reportList = [];
  await figma.setCurrentPageAsync(libPage);
  addText(libPage, { name: '标题 / 主组件库', x: 64, y: 72, text: DATA.pages.lib.heading, size: 30, color: 'brand-ink', weight: 'bold', role: 'title' });
  addText(libPage, { name: '说明 / 主组件库', x: 64, y: 108, text: DATA.pages.lib.subtitle, size: 15, color: 'muted', role: 'subtitle' });
  for (const item of DATA.components) {
    const wrapper = figma.createNodeFromSvg(figmaSvg(item.svg));
    let comp = null;
    try {
      comp = figma.createComponent();
      comp.name = item.name;
      libPage.appendChild(comp);
      comp.resize(item.width, item.height);
      comp.fills = [];
      comp.strokes = [];
      comp.clipsContent = false;
      const kids = wrapper.children.slice();
      if (!kids.length) throw new Error('SVG 解析后没有可用图层：' + item.key);
      kids.forEach(function (kid) { comp.appendChild(kid); });
      comp.x = item.x;
      comp.y = item.y;
      comp.setPluginData(ROLE, 'component');
      comp.setPluginData(COMP_KEY, item.key);
      comp.setPluginData('2705.source', item.source);
      addText(libPage, { name: '组件标签 / ' + item.key, x: item.x, y: item.y - 22, text: item.name + ' · ' + item.width + '×' + item.height, size: 15, color: 'brand-ink', role: 'component-label' });
      result[item.key] = comp;
      reportList.push({ key: item.key, name: item.name, type: comp.type, nodeId: comp.id, x: round3(comp.x), y: round3(comp.y), width: round3(comp.width), height: round3(comp.height), childCount: comp.children.length, childTypes: comp.children.map(function (c) { return c.type; }), source: item.source, role: item.description });
    } finally {
      if (wrapper.parent) wrapper.remove();
    }
  }
  return { map: result, list: reportList };
}

async function build() {
  const startedAt = new Date().toISOString();
  figma.root.setPluginData('2705.status', 'building');
  const fonts = await loadFonts();
  const pages = await ensurePages();
  const built = await buildComponents(pages.libPage);
  await figma.setCurrentPageAsync(pages.specPage);
  const framesReport = [];
  const allAnnotations = [];
  const allInstances = [];
  for (let i = 0; i < DATA.geometry.frames.length; i += 1) {
    const def = DATA.geometry.frames[i];
    const frame = createSpecFrame(pages.specPage, def, i);
    const ctx = { frame: frame, frameId: def.id, frameName: def.name, components: built.map, annotations: [], instances: [] };
    const titleText = def.id + ' ' + def.name;
    addText(frame, { name: '标题 / ' + titleText, x: 56, y: 74, text: titleText, size: 30, color: 'brand-ink', weight: 'bold', role: 'title', frameId: def.id });
    const subtitle = DATA.frameSubtitles[def.id];
    addText(frame, { name: '副标题 / ' + def.id, x: 56, y: 100, text: subtitle, size: 13, color: 'muted', role: 'subtitle', frameId: def.id });
    const fn = DIAGRAM_FUNCTIONS[def.id];
    if (!fn) throw new Error('geometry.json frames 出现未实现的帧：' + def.id);
    fn(ctx);
    const instances = [];
    for (const entry of ctx.instances) {
      const main = await entry.node.getMainComponentAsync();
      if (!main) throw new Error('实例没有主组件：' + entry.node.name);
      instances.push({ key: entry.key, nodeId: entry.node.id, nodeName: entry.node.name, type: entry.node.type, mainComponentName: main.name, mainComponentId: main.id, x: round3(entry.node.x), y: round3(entry.node.y), width: round3(entry.node.width), height: round3(entry.node.height), requestedWidth: round3(entry.targetWidth), requestedHeight: round3(entry.targetHeight), requestedScale: entry.requestedScale });
    }
    framesReport.push({ id: def.id, name: def.name, nodeName: frame.name, type: frame.type, nodeId: frame.id, x: round3(frame.x), y: round3(frame.y), width: round3(frame.width), height: round3(frame.height), annotations: ctx.annotations, instances: instances });
    ctx.annotations.forEach(function (a) { allAnnotations.push({ order: allAnnotations.length + 1, frameId: a.frameId, value: a.value, area: a.area }); });
    ctx.instances.forEach(function (entry) { allInstances.push({ frameId: def.id, key: entry.key }); });
  }
  const actualAnnotations = allAnnotations.map(function (a) { return { value: a.value, area: a.area }; });
  const expectedAnnotations = DATA.geometry.annotations.map(function (a) { return { value: a.value, area: a.area }; });
  const annotationsMatch = JSON.stringify(actualAnnotations) === JSON.stringify(expectedAnnotations);
  const expectedByFrame = DATA.geometry.instances.byFrame;
  const actualByFrame = {};
  allInstances.forEach(function (entry) { (actualByFrame[entry.frameId] = actualByFrame[entry.frameId] || []).push(entry.key); });
  const instancesMatch = JSON.stringify(actualByFrame) === JSON.stringify(expectedByFrame);
  if (!annotationsMatch) throw new Error('标注与 geometry.json 不一致：实际 ' + actualAnnotations.length + ' 条，期望 ' + expectedAnnotations.length + ' 条');
  if (!instancesMatch) throw new Error('实例引用与 geometry.json instances.byFrame 不一致：' + JSON.stringify(actualByFrame));
  const actualFrameNames = framesReport.map(function (f) { return f.name; });
  const expectedFrameNames = DATA.geometry.frames.map(function (f) { return f.name; });
  if (JSON.stringify(actualFrameNames) !== JSON.stringify(expectedFrameNames)) throw new Error('规范帧名称/顺序与 geometry.json 不一致');
  const pagesNow = figma.root.children.map(function (p) { return { name: p.name, id: p.id, role: p.getPluginData('2705.pageRole') || null }; });
  const report = {
    schema: 'clawhunt-2705-figma-build/1',
    ok: true,
    plugin: { name: DATA.plugin.name, version: DATA.plugin.version, dataSchema: DATA.schema },
    generatedAt: startedAt,
    finishedAt: new Date().toISOString(),
    fonts: fonts,
    pages: pagesNow,
    specPage: { name: pages.specPage.name, nodeId: pages.specPage.id, topLevelNodeCount: pages.specPage.children.length },
    libPage: { name: pages.libPage.name, nodeId: pages.libPage.id, topLevelNodeCount: pages.libPage.children.length, componentCount: built.list.length },
    frames: framesReport,
    components: built.list,
    summary: {
      specFrameCount: framesReport.length,
      componentCount: built.list.length,
      componentInstanceCount: allInstances.length,
      annotationCount: allAnnotations.length,
      annotationsMatchGeometry: annotationsMatch,
      instancesMatchGeometry: instancesMatch,
      frameNames: actualFrameNames,
      annotationsByArea: allAnnotations.reduce(function (acc, a) { acc[a.area] = (acc[a.area] || 0) + 1; return acc; }, {}),
      annotationsByFrame: framesReport.reduce(function (acc, f) { acc[f.id] = f.annotations.length; return acc; }, {}),
      instancesByFrame: actualByFrame
    }
  };
  figma.root.setPluginData('2705.report', JSON.stringify(report));
  figma.root.setPluginData('2705.status', 'ok');
  try { figma.viewport.scrollAndZoomIntoView([framesReport.length ? pages.specPage.children[0] : pages.specPage]); } catch (error) { /* 视口滚动非关键 */ }
  return report;
}

function escapeHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function uiHtml(report) {
  const json = JSON.stringify(report, null, 2);
  const s = report.summary;
  const title = '2705 完成：页面「' + report.specPage.name + '」 · ' + s.specFrameCount + ' 张规范图 · ' + s.componentCount + ' 个主组件 · ' + s.componentInstanceCount + ' 个组件实例 · ' + s.annotationCount + ' 条标注';
  let html = '';
  html += '<!doctype html><html><head><meta charset="utf-8"><style>';
  html += 'body{font:13px/1.55 -apple-system,Segoe UI,Microsoft YaHei,sans-serif;margin:0;padding:14px;color:#16232E;background:#F6F8FA}';
  html += 'h1{font-size:15px;margin:0 0 8px}pre{white-space:pre-wrap;background:#E9F2EF;border:1px solid #B9D6CF;padding:8px;border-radius:6px;margin:0 0 10px}';
  html += 'textarea{width:100%;height:320px;box-sizing:border-box;font:11px/1.45 Consolas,monospace;border:1px solid #C9D2D8;border-radius:6px;padding:8px;background:#fff;color:#16232E}';
  html += 'button{padding:6px 12px;margin-bottom:8px;border:1px solid #0E7A6A;background:#0E7A6A;color:#fff;border-radius:5px;cursor:pointer}.hint{color:#6B7780;font-size:11px;margin-top:6px}';
  html += '</style></head><body>';
  html += '<h1>' + escapeHtml(title) + '</h1>';
  html += '<pre>' + escapeHtml('字体：' + report.fonts.family + ' / ' + report.fonts.regular + (report.fonts.fallback ? '（回退字体，请检查中文显示）' : '（中文候选字体）') + '\n规范页：' + report.specPage.name + '（FRAME ' + report.frames.map(function (f) { return f.nodeName + ' ' + f.width + '×' + f.height; }).join('；') + '）\n主组件页：' + report.libPage.name + '（COMPONENT ' + report.components.map(function (c) { return c.key + ' ' + c.width + '×' + c.height; }).join('；') + '）\n下方是真实运行报告 JSON（来自本次插件执行）。') + '</pre>';
  html += '<button id="copy" type="button">复制完整 JSON</button>';
  html += '<textarea id="report" readonly spellcheck="false">' + escapeHtml(json) + '</textarea>';
  html += '<div class="hint">若按钮无效：点击文本框，Ctrl+A、Ctrl+C 复制。</div>';
  html += '<script>var b=document.getElementById("copy"),t=document.getElementById("report");b.addEventListener("click",function(){t.focus();t.select();var ok=false;try{ok=document.execCommand("copy");}catch(e){}if(!ok&&navigator.clipboard){navigator.clipboard.writeText(t.value).catch(function(){});}b.textContent=ok?"已复制，可粘贴保存为 JSON":"已选中，请按 Ctrl+C";setTimeout(function(){b.textContent="复制完整 JSON";},1800);});</script>';
  html += '</body></html>';
  return html;
}
function errorHtml(message) {
  return '<!doctype html><html><head><meta charset="utf-8"><style>body{font:12px/1.55 Consolas,Microsoft YaHei,monospace;padding:14px;color:#8A2B20;background:#FFF7F5}h1{font-size:15px}pre{white-space:pre-wrap}</style></head><body><h1>2705 插件失败（未完成，请把本页原文回传）</h1><pre>' + escapeHtml(message) + '</pre></body></html>';
}

async function main() {
  try {
    const report = await build();
    try { figma.notify('2705 完成：' + report.summary.specFrameCount + ' 张规范图 · ' + report.summary.componentCount + ' 个主组件 · ' + report.summary.componentInstanceCount + ' 个实例 · ' + report.summary.annotationCount + ' 条标注', { timeout: 6000 }); } catch (error) {}
    try { figma.showUI(uiHtml(report), { width: 820, height: 600, title: 'ClawHunt 2705 · 真实运行报告' }); } catch (error) {}
    return report;
  } catch (error) {
    const message = error && error.stack ? error.stack : String(error);
    try { figma.root.setPluginData('2705.status', 'error'); figma.root.setPluginData('2705.report', JSON.stringify({ schema: 'clawhunt-2705-figma-build/1', ok: false, error: message })); } catch (e2) {}
    try { figma.notify('2705 插件失败：' + (error && error.message ? error.message : String(error)), { timeout: 12000, error: true }); } catch (e3) {}
    try { figma.showUI(errorHtml(message), { width: 820, height: 520, title: 'ClawHunt 2705 · 失败' }); } catch (e4) {}
    return null;
  }
}

const __TEST__ = (typeof globalThis !== 'undefined' && globalThis.__clawhunt2705Test) ? globalThis.__clawhunt2705Test : null;
if (__TEST__) {
  __TEST__.build = build;
  __TEST__.main = main;
  __TEST__.DATA = DATA;
  __TEST__.figmaSvg = figmaSvg;
} else {
  main();
}
