// In-memory model of the subset of the Figma Plugin API used by the #2705 plugin.
// This is a TEST DOUBLE only. It is not Figma, makes no rendering claims, and cannot
// produce .fig or PDF files. It exists to execute code.js before an operator runs it in Figma Desktop.

export function createFigmaMock(options = {}) {
  let seq = 0;
  const nextId = (type) => type.toLowerCase() + '-' + (++seq);
  const state = {
    notifications: [], uis: [], scrollCalls: [], closed: null, fontLoads: [], pagesCreated: 0,
    availableFonts: new Set(options.availableFonts || ['Noto Sans SC|Regular', 'Noto Sans SC|Bold', 'Inter|Regular', 'Inter|Bold']),
    nodes: [], removed: [], maxPluginDataBytes: 0,
  };
  const current = { page: null };

  function reflowText(node) {
    if (node._textAutoResize !== 'WIDTH_AND_HEIGHT') return;
    const fs = node._fontSize;
    const lines = String(node._characters || '').split('\n');
    let maxW = 0;
    for (const line of lines) {
      let w = 0;
      for (const ch of Array.from(line)) {
        const code = ch.codePointAt(0);
        let ratio = 0.58;
        if (code >= 0x2e80) ratio = 1.0;
        else if (/[ilI1.,:;'|!]/.test(ch)) ratio = 0.32;
        else if (/[ MW@#%]/.test(ch)) ratio = 0.85;
        else if (ch === ' ') ratio = 0.3;
        w += ratio * fs;
      }
      maxW = Math.max(maxW, w);
    }
    const lh = node._lineHeight && typeof node._lineHeight === 'object' ? node._lineHeight.value : fs * 1.3;
    node.width = Math.max(0.01, Math.ceil(maxW * 100) / 100);
    node.height = Math.max(0.01, lines.length * lh);
  }

  class MockNode {
    constructor(type, opts = {}) {
      this.type = type;
      this.id = nextId(type);
      this.name = opts.name || '';
      this.parent = null;
      this.children = [];
      this.x = 0; this.y = 0; this.width = opts.width || 100; this.height = opts.height || 100;
      this.fills = []; this.strokes = []; this.strokeWeight = 1; this.strokeAlign = 'CENTER';
      this.dashPattern = []; this.clipsContent = true; this.opacity = 1;
      this._plugin = new Map();
      this._font = null; this._characters = ''; this._fontSize = 12; this._textAutoResize = 'WIDTH_AND_HEIGHT'; this._lineHeight = null; this._textAlignHorizontal = 'LEFT';
      if (type === 'TEXT') { this.width = 0; this.height = 0; }
      state.nodes.push(this);
    }
    setPluginData(key, value) {
      if (typeof value !== 'string') throw new Error('setPluginData value must be string: ' + key);
      if (value === '') this._plugin.delete(key); else this._plugin.set(key, value);
      const total = Array.from(this._plugin.entries()).reduce((n, [k, v]) => n + k.length + v.length, 0);
      if (total > 100000) throw new Error('pluginData exceeds 100 kB on ' + this.id + ': ' + total);
      state.maxPluginDataBytes = Math.max(state.maxPluginDataBytes, total);
    }
    getPluginData(key) { return this._plugin.get(key) || ''; }
    getPluginDataKeys() { return Array.from(this._plugin.keys()); }
    appendChild(child) {
      if (!(child instanceof MockNode)) throw new Error('appendChild expects a node');
      if (child === this) throw new Error('cannot append node to itself');
      let cursor = this; while (cursor) { if (cursor === child) throw new Error('cyclic parent'); cursor = cursor.parent; }
      if (child.parent) child.parent._detach(child);
      child.parent = this; this.children.push(child); return child;
    }
    _detach(child) { const i = this.children.indexOf(child); if (i >= 0) this.children.splice(i, 1); child.parent = null; }
    remove() {
      if (this.type === 'PAGE' && this.parent && this.parent.type === 'ROOT') throw new Error('mock protects pages from remove()');
      if (this.parent) this.parent._detach(this);
      this.removed = true; state.removed.push(this);
    }
    resize(w, h) {
      if (!(typeof w === 'number' && isFinite(w) && w >= 0.01)) throw new Error('resize width must be >=0.01, got ' + w);
      if (!(typeof h === 'number' && isFinite(h) && h >= 0.01)) throw new Error('resize height must be >=0.01, got ' + h);
      this.width = w; this.height = h;
    }
    get fontName() { return this._font; }
    set fontName(v) {
      if (!v || !state.availableFonts.has(v.family + '|' + v.style)) throw new Error('font not loaded: ' + JSON.stringify(v));
      this._font = { family: v.family, style: v.style };
    }
    get characters() { return this._characters; }
    set characters(v) { if (typeof v !== 'string') throw new Error('characters must be string'); this._characters = v; reflowText(this); }
    get fontSize() { return this._fontSize; }
    set fontSize(v) { if (!(typeof v === 'number' && v > 0)) throw new Error('fontSize must be number'); this._fontSize = v; reflowText(this); }
    get textAutoResize() { return this._textAutoResize; }
    set textAutoResize(v) { if (!['NONE', 'WIDTH_AND_HEIGHT', 'HEIGHT', 'TRUNCATE'].includes(v)) throw new Error('bad textAutoResize'); this._textAutoResize = v; reflowText(this); }
    get lineHeight() { return this._lineHeight; }
    set lineHeight(v) { this._lineHeight = v || null; reflowText(this); }
    get textAlignHorizontal() { return this._textAlignHorizontal; }
    set textAlignHorizontal(v) { this._textAlignHorizontal = v; }
  }

  class MockComponent extends MockNode {
    constructor() { super('COMPONENT'); this.scaleFactor = 1; }
    createInstance() {
      const inst = new MockNode('INSTANCE');
      inst._mainComponent = this;
      inst.width = this.width; inst.height = this.height; inst.clipsContent = this.clipsContent;
      inst.fills = this.fills.slice(); inst.strokes = this.strokes.slice();
      if (current.page) current.page.appendChild(inst);
      return inst;
    }
  }

  function decorateInstance(node) {
    if (node.type !== 'INSTANCE') return;
    node.scaleFactor = 1;
    node.rescale = function (scale) {
      if (typeof scale !== 'number' || !isFinite(scale) || scale < 0.01) throw new Error('rescale must be >=0.01, got ' + scale);
      this.width = this.width * scale; this.height = this.height * scale; this.scaleFactor = this.scaleFactor * scale;
      this._rescaled = true;
    };
    node.getMainComponentAsync = async function () { return this._mainComponent || null; };
    Object.defineProperty(node, 'mainComponent', { get() { throw new Error('dynamic-page: mainComponent is write-only; use getMainComponentAsync()'); }, configurable: true });
  }

  const root = new MockNode('ROOT');
  root.appendChild = function (page) { if (page.type !== 'PAGE') throw new Error('root only accepts pages'); this._attachChild(page); return page; };
  root._attachChild = function (page) { if (page.parent) page.parent._detach(page); page.parent = this; this.children.push(page); };
  root._removePage = function (page) { const i = this.children.indexOf(page); if (i >= 0) this.children.splice(i, 1); page.parent = null; page.removed = true; };

  const figma = {
    root,
    get currentPage() { return current.page; },
    set currentPage(_) { throw new Error('dynamic-page: currentPage is read-only; use setCurrentPageAsync()'); },
    async loadAllPagesAsync() { return undefined; },
    async setCurrentPageAsync(page) { if (!root.children.includes(page)) throw new Error('page not in document'); current.page = page; },
    createPage() { const p = new MockNode('PAGE'); root._attachChild(p); state.pagesCreated += 1; return p; },
    createComponent() { const n = new MockComponent(); if (current.page) current.page.appendChild(n); return n; },
    createFrame() { const n = new MockNode('FRAME'); if (current.page) current.page.appendChild(n); return n; },
    createRectangle() { const n = new MockNode('RECTANGLE'); if (current.page) current.page.appendChild(n); return n; },
    createText() { const n = new MockNode('TEXT'); if (current.page) current.page.appendChild(n); return n; },
    createVector() { return new MockNode('VECTOR'); },
    createNodeFromSvg(svg) {
      if (typeof svg !== 'string' || !/<svg\b/.test(svg)) throw new Error('createNodeFromSvg expects SVG text');
      const head = svg.match(/<svg\b[^>]*>/);
      const wm = head && head[0].match(/\bwidth="([0-9.]+)"/);
      const hm = head && head[0].match(/\bheight="([0-9.]+)"/);
      if (!wm || !hm) throw new Error('mock SVG root lacks numeric width/height');
      const frame = new MockNode('FRAME');
      frame.width = parseFloat(wm[1]); frame.height = parseFloat(hm[1]); frame.fills = []; frame.clipsContent = false; frame.name = 'SVG wrapper';
      if (current.page) current.page.appendChild(frame);
      const groups = svg.match(/<g\b[^>]*>[\s\S]*?<\/g>/g) || [];
      frame._svgPathCount = (svg.match(/<path\b/g) || []).length;
      for (const g of groups) {
        const child = new MockNode('GROUP');
        child.width = frame.width; child.height = frame.height; child.x = 0; child.y = 0;
        child.name = (g.match(/<g\b[^>]*\bid="([^"]+)"/) || [])[1] || 'group';
        child._svgPathCount = (g.match(/<path\b/g) || []).length;
        frame.appendChild(child);
      }
      if (!frame.children.length) {
        const child = new MockNode('VECTOR'); child.width = frame.width; child.height = frame.height; child._svgPathCount = frame._svgPathCount; frame.appendChild(child);
      }
      return frame;
    },
    async loadFontAsync(font) {
      if (!font || typeof font.family !== 'string' || typeof font.style !== 'string') throw new Error('loadFontAsync expects {family, style}');
      state.fontLoads.push(font.family + '|' + font.style);
      if (!state.availableFonts.has(font.family + '|' + font.style)) throw new Error('font unavailable: ' + font.family + ' ' + font.style);
    },
    listAvailableFontsAsync() { return Promise.resolve(Array.from(state.availableFonts).map((x) => { const [family, style] = x.split('|'); return { fontName: { family, style }, script: 'AUTO', coverage: [] }; })); },
    notify(message, opts) { state.notifications.push({ message: String(message), options: opts || null }); return { cancel() {} }; },
    showUI(html, opts) { state.uis.push({ html: String(html), options: opts || null }); },
    closePlugin(code) { state.closed = code === undefined ? null : code; },
    ui: { postMessage() {}, on() {}, once() {}, off() {} },
    viewport: { scrollAndZoomIntoView(nodes) { state.scrollCalls.push((nodes || []).map((n) => n && n.id)); }, center: { x: 0, y: 0 }, zoom: 1 },
    mixed: Symbol('mixed'),
  };

  function patchInstanceRecursively(node) { if (node.type === 'INSTANCE') decorateInstance(node); for (const c of node.children) patchInstanceRecursively(c); }
  // Components created in this model never contain nested instances, so only created instances need the mixin.
  const originalCreateInstance = MockComponent.prototype.createInstance;
  MockComponent.prototype.createInstance = function () { const inst = originalCreateInstance.call(this); decorateInstance(inst); return inst; };

  return { figma, state, MockNode };
}
