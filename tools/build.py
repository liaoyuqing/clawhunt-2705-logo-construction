#!/usr/bin/env python3
"""Deterministic builder for the logo construction kit.

Outputs (all regenerated from this file):
  logo/master-mark.svg, logo/master-combo.svg
  logo/small-16.svg, logo/small-24.svg, logo/small-32.svg
  spec/page-01-logo-construction.svg   (the "01 标志制图" page: 3 frames)
  spec/geometry.json                  (single source of truth for X ratios)
  spec/construct.pdf                  (cover, 3 diagrams, parameter table)
  previews/small-{16,24,32}@1x.png    (1:1, hard-edged previews)

Build dependencies: fonttools, reportlab.  Checkers need no third-party code.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import raster  # noqa: E402

UNIT = 1000

TOKENS = {
    "--brand-ink": "#16232E",
    "--brand-accent": "#0E7A6A",
    "--paper": "#FFFFFF",
    "--grid": "#C9D2D8",
    "--redline": "#B0453A",
    "--muted": "#6B7780",
}

CJK = (
"一上与中为于仅介从以件份会位低体何使例倍值偏允元全具内准几分到制刷包单占印参变台右各合同含员周品四图在均垂基墨外大媒字安容宽寸对小尺屏左差幕平应度异式张录形径志总意成或据接放数文明曲最本构标格框比水注源版牌生用由留白的目直矢示空纯线组缘网考色英范落虚表规记许说距路转边迹部量间面页项颜高齐"
)
PUNCT = "（），。：；、！？“”‘’—…《》〈〉％·"
CHARSET = "".join(chr(c) for c in range(32, 127)) + PUNCT + CJK

SUBSET = ROOT / "assets" / "font" / "NotoSansSC-Regular-subset.ttf"

# ---------------------------------------------------------------- geometry
MARK_TL = [(0, 0), (560, 0), (560, 120), (120, 120), (120, 560), (0, 560)]
MARK_BR = [(880, 440), (1000, 440), (1000, 1000), (440, 1000), (440, 880), (880, 880)]
MARK_DIAMOND = [(500, 350), (650, 500), (500, 650), (350, 500)]

SMALL = {
    16: {
        "brackets": [
            [(0, 0), (8, 0), (8, 2), (2, 2), (2, 8), (0, 8)],
            [(16, 16), (8, 16), (8, 14), (14, 14), (14, 8), (16, 8)],
        ],
        "accents": [],
    },
    24: {
        "brackets": [
            [(0, 0), (12, 0), (12, 2), (2, 2), (2, 12), (0, 12)],
            [(24, 24), (12, 24), (12, 22), (22, 22), (22, 12), (24, 12)],
        ],
        "accents": [[(12, 8), (16, 12), (12, 16), (8, 12)]],
    },
    32: {
        "brackets": [
            [(0, 0), (16, 0), (16, 3), (3, 3), (3, 16), (0, 16)],
            [(32, 32), (16, 32), (16, 29), (29, 29), (29, 16), (32, 16)],
        ],
        "accents": [
            [(16, 10), (22, 16), (16, 22), (10, 16)],
            [(16, 4), (18, 4), (18, 6), (16, 6)],
            [(16, 26), (18, 26), (18, 28), (16, 28)],
        ],
    },
}


def poly_d(points):
    return "M" + " ".join(f"{x} {y}" for x, y in points) + "Z"


def merged_d(groups):
    return "".join(poly_d(g) for g in groups)


def shoelace(points):
    area = 0.0
    for i in range(len(points)):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % len(points)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


# ---------------------------------------------------------------- font
def ensure_font(explicit):
    if SUBSET.exists():
        from fontTools.ttLib import TTFont

        cmap = TTFont(str(SUBSET)).getBestCmap()
        if all(ord(ch) in cmap for ch in CHARSET):
            return
    src = explicit
    if not src:
        raise SystemExit(
            "vendored font subset is missing or incomplete; pass --font <path to NotoSansSC-VF.ttf> "
            "once to regenerate assets/font/NotoSansSC-Regular-subset.ttf"
        )
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    font = TTFont(str(src))
    if "fvar" in font:
        font = instantiateVariableFont(font, {"wght": 400}, inplace=True, updateFontNames=True)
    options = Options()
    options.name_IDs = [1, 2, 4, 6, 13, 14]
    options.name_legacy = True
    options.notdef_outline = True
    options.recommended_glyphs = True
    options.glyph_names = False
    subsetter = Subsetter(options=options)
    subsetter.populate(text=CHARSET)
    subsetter.subset(font)
    SUBSET.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(SUBSET))


class Shaper:
    def __init__(self, path):
        from fontTools.ttLib import TTFont

        self.font = TTFont(str(path))
        self.upem = self.font["head"].unitsPerEm
        self.cmap = self.font.getBestCmap()
        self.gs = self.font.getGlyphSet()
        self.hmtx = self.font["hmtx"]
        self.missing = set()

    def glyph(self, ch):
        name = self.cmap.get(ord(ch))
        if name is None:
            self.missing.add(ch)
        return name

    def advance(self, ch):
        name = self.glyph(ch)
        if name is None:
            return int(self.upem * 0.5)
        return self.hmtx[name][0]

    def advance_width(self, text, tracking=0):
        return sum(self.advance(ch) for ch in text) + tracking * max(0, len(text) - 1)

    def bounds(self, text, tracking=0):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.transformPen import TransformPen

        pen = BoundsPen(self.gs)
        x = 0.0
        for ch in text:
            name = self.glyph(ch)
            if name:
                self.gs[name].draw(TransformPen(pen, (1, 0, 0, 1, x, 0)))
            x += self.advance(ch) + tracking
        return pen.bounds or (0, 0, 0, 0)

    def text_paths(self, text, size, x, baseline, anchor="start", tracking=0):
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen

        scale = size / self.upem
        width = self.advance_width(text, tracking) * scale
        if anchor == "middle":
            x -= width / 2.0
        elif anchor == "end":
            x -= width
        out = []
        penx = 0.0
        for ch in text:
            name = self.glyph(ch)
            if name:
                pen = SVGPathPen(self.gs)
                self.gs[name].draw(
                    TransformPen(pen, (scale, 0, 0, -scale, x + penx * scale, baseline))
                )
                d = pen.getCommands()
                if d:
                    out.append(d)
            penx += self.advance(ch) + tracking
        return out, width

    def wordmark(self, text, height, left, top, tracking=0):
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen

        xmin, ymin, xmax, ymax = self.bounds(text, tracking)
        scale = height / (ymax - ymin)
        baseline = top + ymax * scale
        x0 = left - xmin * scale
        paths = []
        penx = 0.0
        for ch in text:
            name = self.glyph(ch)
            if name:
                pen = SVGPathPen(self.gs)
                self.gs[name].draw(
                    TransformPen(pen, (scale, 0, 0, -scale, x0 + penx * scale, baseline))
                )
                d = pen.getCommands()
                if d:
                    paths.append(d)
            penx += self.advance(ch) + tracking
        return paths, (xmax - xmin) * scale


# ---------------------------------------------------------------- svg helpers
def svg_head(width, height, viewbox, title):
    style = "".join(f"{k}:{v};" for k, v in TOKENS.items())
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="{viewbox}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
        f"<style>svg{{{style}}}</style>"
    )


def path_el(d, token):
    return f'<path fill="{TOKENS["--" + token]}" data-token="--{token}" d="{d}"/>'


def num(v):
    if isinstance(v, int):
        return str(v)
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


class SvgPen:
    def __init__(self, shaper):
        self.shaper = shaper
        self.el = []
        self.dims = []

    def line(self, x1, y1, x2, y2, color="grid", width=0.8, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.el.append(
            f'<line x1="{num(x1)}" y1="{num(y1)}" x2="{num(x2)}" y2="{num(y2)}" '
            f'stroke="{TOKENS["--" + color]}" data-token="--{color}" stroke-width="{width}"{extra}/>'
        )

    def rect(self, x, y, w, h, fill=None, stroke=None, sw=0.8, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        fill_attr = f'fill="{TOKENS["--" + fill]}" data-token-fill="--{fill}"' if fill else 'fill="none"'
        stroke_attr = f'stroke="{TOKENS["--" + stroke]}" data-token-stroke="--{stroke}" stroke-width="{sw}"' if stroke else ""
        self.el.append(
            f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" '
            f'{fill_attr} {stroke_attr}{extra}/>'
        )

    def use(self, symbol, x, y, w, h):
        self.el.append(
            f'<use href="#{symbol}" x="{num(x)}" y="{num(y)}" width="{num(w)}" '
            f'height="{num(h)}" data-instance="{symbol}"/>'
        )

    def text(self, x, y, text, size, token="brand-ink", anchor="start", dim=None, area=None):
        paths, _ = self.shaper.text_paths(text, size, x, y, anchor=anchor)
        d = " ".join(paths)
        if dim is not None:
            attrs = f' data-dim="{escape(dim)}"'
            if area:
                attrs += f' data-area="{escape(area)}"'
            self.dims.append((dim, area or "neutral"))
        else:
            attrs = f' data-text="{escape(text)}"'
        self.el.append(
            f'<g{attrs} fill="{TOKENS["--" + token]}" data-token="--{token}"><path d="{d}"/></g>'
        )


def dim_h(pen, x1, x2, y, label, area="neutral", size=13):
    pen.line(x1, y, x2, y, "redline", 0.8)
    pen.line(x1, y - 4, x1, y + 4, "redline", 0.8)
    pen.line(x2, y - 4, x2, y + 4, "redline", 0.8)
    pen.text((x1 + x2) / 2.0, y - 7, label, size, "redline", anchor="middle", dim=label, area=area)


def dim_v(pen, x, y1, y2, label, area="neutral", size=13):
    pen.line(x, y1, x, y2, "redline", 0.8)
    pen.line(x - 4, y1, x + 4, y1, "redline", 0.8)
    pen.line(x - 4, y2, x + 4, y2, "redline", 0.8)
    pen.text(x + 6, (y1 + y2) / 2.0 + 4, label, size, "redline", anchor="start", dim=label, area=area)


# ---------------------------------------------------------------- diagrams
DIAG_W, DIAG_H = 1200, 700


def diagram_grid(pen, g):
    pen.text(56, 74, "01 构成网格", 30, "brand-ink")
    pen.text(56, 100, "Construction grid · X = 标志图形高度", 13, "muted")
    lx, ly, s = 150.0, 250.0, 0.21
    w, h = g["combo_w"] * s, g["combo_h"] * s
    x_unit = UNIT * s
    cell = x_unit * 0.5
    xg = lx
    while xg <= lx + w + 0.01:
        pen.line(xg, ly - 10, xg, ly + h + 10, "grid", 0.9)
        xg += cell
    yg = ly
    while yg <= ly + h + 0.01:
        pen.line(lx - 10, yg, lx + w + 10, yg, "grid", 0.9)
        yg += cell
    pen.use("master-combo", lx, ly, w, h)
    zh_top = ly + 0.29 * x_unit
    zh_bot = ly + 0.71 * x_unit
    en_top = ly + 0.83 * x_unit
    en_bot = ly + 1.07 * x_unit
    dim_v(pen, lx - 34, ly, ly + x_unit, "1X")
    dim_h(pen, lx + x_unit, lx + x_unit + 0.35 * x_unit, ly - 28, "0.35X")
    dim_v(pen, lx + w + 12, zh_top, zh_bot, "0.42X")
    dim_v(pen, lx + w + 12, en_top, en_bot, "0.24X")
    dim_v(pen, lx + w - 24, zh_bot, en_top, "0.12X")
    dim_h(pen, lx, lx + w, ly + h + 55, g["total_width_label"])
    dim_v(pen, lx + w + 70, ly, ly + h, g["total_height_label"])
    pen.line(lx - 10, ly + x_unit / 2.0, lx + w + 10, ly + x_unit / 2.0, "redline", 0.6, dash="4 3")
    pen.line(lx + x_unit + 0.35 * x_unit, ly - 44, lx + x_unit + 0.35 * x_unit, ly + h + 40, "redline", 0.6, dash="4 3")
    pen.text(lx + x_unit + 0.35 * x_unit + 5, ly - 34, "0X", 13, "redline", anchor="start", dim="0X")
    pen.text(56, 640, "对齐：字标左缘 = 图形右缘 + 0.35X（偏差 0X）；水平中线 = 0.5X 高度", 12, "muted")
    pen.text(56, 660, "网格单元 0.5X，全部参考线落在 X 的 0.5 倍数上", 12, "muted")


def diagram_clear(pen, g):
    pen.text(56, 74, "02 安全空间", 30, "brand-ink")
    pen.text(56, 100, "Clear space · 四周最小留白 0.5X", 13, "muted")
    lx, ly, s = 200.0, 280.0, 0.20
    w, h = g["combo_w"] * s, g["combo_h"] * s
    x_unit = UNIT * s
    margin = 0.5 * x_unit
    left, top = lx - margin, ly - margin
    right, bottom = lx + w + margin, ly + h + margin
    pen.rect(left, top, right - left, bottom - top, fill=None, stroke="redline", sw=0.9, dash="7 4")
    pen.rect(lx, ly, w, h, fill=None, stroke="muted", sw=0.5, dash="2 3")
    pen.use("master-combo", lx, ly, w, h)
    mid_x = (left + right) / 2.0
    pen.text(mid_x, top - 10, "0.5X", 14, "redline", anchor="middle", dim="0.5X")
    pen.text(mid_x, bottom + 22, "0.5X", 14, "redline", anchor="middle", dim="0.5X")
    pen.text(left - 10, (top + bottom) / 2.0 + 5, "0.5X", 14, "redline", anchor="end", dim="0.5X")
    pen.text(right + 10, (top + bottom) / 2.0 + 5, "0.5X", 14, "redline", anchor="start", dim="0.5X")
    dim_v(pen, lx - 52, ly, ly + x_unit, "1X")
    dim_h(pen, left, right, bottom + 52, g["clear_total_width_label"])
    pen.text(56, 140, "留白以标志外接框为基准，四边各 0.5X", 12, "muted")


def diagram_min(pen, g):
    pen.text(56, 74, "03 最小尺寸", 30, "brand-ink")
    pen.text(56, 100, "Minimum size · 印刷 mm / 屏幕 px", 13, "muted")
    header_y, row_h = 180, 64
    pen.text(60, header_y, "版式", 14, "muted")
    pen.text(330, header_y, "媒介", 14, "muted")
    pen.text(520, header_y, "最小宽度", 14, "muted")
    pen.line(60, header_y + 12, 760, header_y + 12, "grid", 0.8)
    rows = [
        ("组合版", "印刷", "28 mm", "print"),
        ("纯图形版", "印刷", "10 mm", "print"),
        ("组合版", "屏幕", "96 px", "screen"),
        ("纯图形版", "屏幕", "24 px", "screen"),
    ]
    for i, (name, media, value, area) in enumerate(rows):
        base = header_y + 48 + i * row_h
        pen.text(70, base, name, 15, "brand-ink")
        pen.text(330, base, media, 15, "brand-ink")
        pen.text(520, base, value, 15, "redline", dim=value, area=area)
        pen.line(60, base + 20, 760, base + 20, "grid", 0.6)
    pen.text(60, 470, "低于最小尺寸仅允许使用纯图形版", 12, "muted")
    pen.text(760, header_y, "小尺寸版 5 倍放大", 13, "muted")
    pen.use("small-16", 750, 390, 80, 80)
    pen.use("small-24", 860, 350, 120, 120)
    pen.use("small-32", 1000, 310, 160, 160)
    pen.text(790, 500, "16 px", 13, "redline", anchor="middle", dim="16 px", area="screen")
    pen.text(920, 500, "24 px", 13, "redline", anchor="middle", dim="24 px", area="screen")
    pen.text(1080, 500, "32 px", 13, "redline", anchor="middle", dim="32 px", area="screen")


DIAGRAMS = [
    ("01", "构成网格", diagram_grid),
    ("02", "安全空间", diagram_clear),
    ("03", "最小尺寸", diagram_min),
]


# ---------------------------------------------------------------- pdf pen
def path_segments(d):
    toks = raster._TOKEN.findall(d)
    segs = []
    x = y = 0.0
    sx = sy = 0.0
    cmd = None
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in "Zz":
                segs.append(("Z", ()))
                x, y = sx, sy
            continue
        c = cmd.upper()
        rel = cmd.islower()
        nums = []
        if c in ("M", "L"):
            nx, ny = float(toks[i]), float(toks[i + 1])
            i += 2
            if rel:
                nx += x
                ny += y
            if c == "M":
                sx, sy = nx, ny
                segs.append(("M", (nx, ny)))
                cmd = "l" if rel else "L"
            else:
                segs.append(("L", (nx, ny)))
            x, y = nx, ny
        elif c == "H":
            nx = float(toks[i])
            i += 1
            if rel:
                nx += x
            segs.append(("L", (nx, y)))
            x = nx
        elif c == "V":
            ny = float(toks[i])
            i += 1
            if rel:
                ny += y
            segs.append(("L", (x, ny)))
            y = ny
        elif c == "C":
            pts = [float(v) for v in toks[i : i + 6]]
            i += 6
            if rel:
                pts = [pts[0] + x, pts[1] + y, pts[2] + x, pts[3] + y, pts[4] + x, pts[5] + y]
            segs.append(("C", tuple(pts)))
            x, y = pts[4], pts[5]
        elif c == "Q":
            pts = [float(v) for v in toks[i : i + 4]]
            i += 4
            if rel:
                pts = [pts[0] + x, pts[1] + y, pts[2] + x, pts[3] + y]
            segs.append(("Q", tuple(pts)))
            x, y = pts[2], pts[3]
        else:
            raise ValueError("unsupported path command " + c)
    return segs
# ---------------------------------------------------------------- pdf
def rgb(token):
    from reportlab.lib.colors import HexColor

    return HexColor(TOKENS[token])


class PdfPen:
    def __init__(self, canvas, shaper, symbols, ox, oy, scale, page_h):
        self.c = canvas
        self.shaper = shaper
        self.symbols = symbols
        self.ox = ox
        self.oy = oy
        self.scale = scale
        self.page_h = page_h

    def _pt(self, x, y):
        return (self.ox + x * self.scale, self.page_h - self.oy - y * self.scale)

    def line(self, x1, y1, x2, y2, color="grid", width=0.8, dash=None):
        c = self.c
        c.setStrokeColor(rgb("--" + color))
        c.setLineWidth(width * self.scale)
        c.setDash([float(v) * self.scale for v in dash.split()] if dash else [])
        X1, Y1 = self._pt(x1, y1)
        X2, Y2 = self._pt(x2, y2)
        c.line(X1, Y1, X2, Y2)

    def rect(self, x, y, w, h, fill=None, stroke=None, sw=0.8, dash=None):
        c = self.c
        if fill:
            c.setFillColor(rgb("--" + fill))
        if stroke:
            c.setStrokeColor(rgb("--" + stroke))
            c.setLineWidth(sw * self.scale)
            c.setDash([float(v) * self.scale for v in dash.split()] if dash else [])
        X1, Y1 = self._pt(x, y)
        X2, Y2 = self._pt(x + w, y + h)
        c.rect(X1, Y2, X2 - X1, Y1 - Y2, fill=1 if fill else 0, stroke=1 if stroke else 0)

    def _map(self, x, y, k, dx, dy):
        return self._pt(dx + x * k, dy + y * k)

    def path(self, d, token, k=1.0, dx=0.0, dy=0.0):
        c = self.c
        p = c.beginPath()
        cur = (0.0, 0.0)
        start = (0.0, 0.0)
        for op, pts in path_segments(d):
            if op == "M":
                cur = (pts[0], pts[1])
                start = cur
                X, Y = self._map(cur[0], cur[1], k, dx, dy)
                p.moveTo(X, Y)
            elif op == "L":
                cur = (pts[0], pts[1])
                X, Y = self._map(cur[0], cur[1], k, dx, dy)
                p.lineTo(X, Y)
            elif op == "C":
                a = self._map(pts[0], pts[1], k, dx, dy)
                b = self._map(pts[2], pts[3], k, dx, dy)
                e = self._map(pts[4], pts[5], k, dx, dy)
                p.curveTo(a[0], a[1], b[0], b[1], e[0], e[1])
                cur = (pts[4], pts[5])
            elif op == "Q":
                qx, qy = pts[0], pts[1]
                ex, ey = pts[2], pts[3]
                c1 = (cur[0] + 2.0 / 3.0 * (qx - cur[0]), cur[1] + 2.0 / 3.0 * (qy - cur[1]))
                c2 = (ex + 2.0 / 3.0 * (qx - ex), ey + 2.0 / 3.0 * (qy - ey))
                a = self._map(c1[0], c1[1], k, dx, dy)
                b = self._map(c2[0], c2[1], k, dx, dy)
                e = self._map(ex, ey, k, dx, dy)
                p.curveTo(a[0], a[1], b[0], b[1], e[0], e[1])
                cur = (ex, ey)
            elif op == "Z":
                p.close()
                cur = start
        c.setFillColor(rgb("--" + token))
        c.drawPath(p, fill=1, stroke=0)

    def use(self, symbol, x, y, w, h):
        sym = self.symbols[symbol]
        vbw, vbh = sym["viewBox"]
        k = min(w / vbw, h / vbh)
        for d, token in sym["paths"]:
            self.path(d, token, k=k, dx=x, dy=y)

    def text(self, x, y, text, size, token="brand-ink", anchor="start", dim=None, area=None):
        from reportlab.pdfbase.pdfmetrics import stringWidth

        c = self.c
        c.setFont("BrandSans", size * self.scale)
        c.setFillColor(rgb("--" + token))
        X, Y = self._pt(x, y)
        width = stringWidth(text, "BrandSans", size * self.scale)
        if anchor == "middle":
            X -= width / 2.0
        elif anchor == "end":
            X -= width
        c.drawString(X, Y, text)


def pdf_footer(c, page_no, total=5):
    from reportlab.lib.pagesizes import A4, landscape

    w, h = landscape(A4)
    c.setFont("BrandSans", 8)
    c.setFillColor(rgb("--muted"))
    c.drawString(50, 30, "会员空间平台 · 标志标准制图 · 示例品牌（虚构数据）")
    c.drawRightString(w - 50, 30, "%02d / %02d" % (page_no, total))


def pdf_cover(c, g):
    from reportlab.lib.pagesizes import A4, landscape

    w, h = landscape(A4)
    c.setFillColor(rgb("--paper"))
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFillColor(rgb("--brand-ink"))
    c.rect(0, h - 48, w, 48, fill=1, stroke=0)
    c.setFillColor(rgb("--paper"))
    c.setFont("BrandSans", 12)
    c.drawString(50, h - 30, "LOGO CONSTRUCTION STANDARD  /  01 标志制图")
    c.setFillColor(rgb("--brand-ink"))
    c.setFont("BrandSans", 34)
    c.drawString(50, 455, "会员空间平台")
    c.setFont("BrandSans", 24)
    c.setFillColor(rgb("--brand-accent"))
    c.drawString(50, 412, "标志标准制图")
    c.setFillColor(rgb("--muted"))
    c.setFont("BrandSans", 10)
    c.drawString(50, 386, "Construction grid / clear space / minimum size · version 1.0")
    c.setFont("BrandSans", 11)
    c.setFillColor(rgb("--brand-ink"))
    lines = [
        "基准单位 X = 标志图形高度（1X）。图上全部尺寸标注为 X 的倍数/分数或具体 mm、px 数值。",
        "页面 01 标志制图包含 3 张规范图：01 构成网格、02 安全空间、03 最小尺寸。",
        "矢量源文件：logo/master-combo.svg、logo/master-mark.svg、logo/small-16/24/32.svg。",
        "本 PDF 与 spec/page-01-logo-construction.svg 由 tools/build.py 从同一份几何参数生成。",
    ]
    y = 340
    for line in lines:
        c.drawString(50, y, line)
        y -= 22
    c.setFont("BrandSans", 9)
    c.setFillColor(rgb("--muted"))
    c.drawString(50, 240, "颜色变量")
    x = 50
    for token, hexv in TOKENS.items():
        c.setFillColor(rgb(token))
        c.rect(x, 175, 74, 36, fill=1, stroke=0)
        c.setStrokeColor(rgb("--grid"))
        c.setLineWidth(0.6)
        c.rect(x, 175, 74, 36, fill=0, stroke=1)
        c.setFillColor(rgb("--brand-ink"))
        c.setFont("BrandSans", 7)
        c.drawString(x, 163, token.replace("--", ""))
        c.drawString(x, 153, hexv)
        x += 96
    pdf_footer(c, 1)
    c.showPage()


def pdf_params(c, g):
    from reportlab.lib.pagesizes import A4, landscape

    w, h = landscape(A4)
    c.setFillColor(rgb("--paper"))
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFillColor(rgb("--brand-ink"))
    c.setFont("BrandSans", 24)
    c.drawString(50, h - 70, "参数表")
    c.setFont("BrandSans", 10)
    c.setFillColor(rgb("--muted"))
    c.drawString(50, h - 90, "以 X 为基准的几何参数与最小使用尺寸；与 spec/geometry.json 一一对应。")
    rows = [
        ("图形宽 / 高", "1X / 1X"),
        ("中文字标高", "0.42X"),
        ("图形到中文字标间距", "0.35X"),
        ("英文字标高", "0.24X"),
        ("中英字标间距", "0.12X"),
        ("组合版总宽", g["total_width_label"]),
        ("组合版总高", g["total_height_label"]),
        ("安全空间（四边）", "0.5X"),
        ("印刷最小宽度：组合版 / 纯图形版", "28 mm / 10 mm"),
        ("屏幕最小宽度：组合版 / 纯图形版", "96 px / 24 px"),
        ("小尺寸版宽度", "16 px / 24 px / 32 px"),
        ("小尺寸版墨迹占比", g["ink_label"]),
    ]
    y = h - 130
    c.setFont("BrandSans", 11)
    for label, value in rows:
        c.setFillColor(rgb("--brand-ink"))
        c.drawString(50, y, label)
        c.setFillColor(rgb("--redline"))
        c.drawString(430, y, value)
        c.setStrokeColor(rgb("--grid"))
        c.setLineWidth(0.5)
        c.line(50, y - 8, w - 50, y - 8)
        y -= 30
    pdf_footer(c, 5)
    c.showPage()


# ---------------------------------------------------------------- assembly
def write_sheet(renders):
    gap, pad = 16, 12
    width = pad * 2 + sum(r.width for r in renders) + gap * (len(renders) - 1)
    height = pad * 2 + max(r.height for r in renders)
    rgba = bytearray(b"\xff" * (width * height * 4))
    x = pad
    for render in renders:
        for y in range(render.height):
            src = render.rgba[y * render.width * 4 : (y + 1) * render.width * 4]
            off = ((pad + y) * width + x) * 4
            rgba[off : off + len(src)] = src
        x += render.width + gap
    paper = raster.flatten(raster.Render(width, height, bytes(rgba), {}))
    raster.write_png(ROOT / "previews" / "small-versions@1x.png", paper)
    scale = 8
    big = bytearray(width * scale * height * scale * 4)
    stride = width * scale * 4
    for y in range(height * scale):
        row = (y // scale) * width * 4
        for x in range(width * scale):
            src = row + (x // scale) * 4
            off = y * stride + x * 4
            big[off : off + 4] = paper.rgba[src : src + 4]
    raster.write_png(
        ROOT / "previews" / "small-versions@8x-check.png",
        raster.Render(width * scale, height * scale, bytes(big), {}),
    )


def build_logos(shaper):
    mark_paths = [
        (merged_d([MARK_TL, MARK_BR]), "brand-ink"),
        (poly_d(MARK_DIAMOND), "brand-accent"),
    ]
    zh_paths, zh_w = shaper.wordmark("会员空间平台", 420, 1350, 290)
    en_paths, en_w = shaper.wordmark("MEMBER SPACE", 240, 1350, 830)
    combo_w = 1350 + int((max(zh_w, en_w) + 9) // 10 * 10)
    combo_h = 1070
    combo_paths = mark_paths + [(d, "brand-ink") for d in zh_paths] + [(d, "brand-ink") for d in en_paths]
    small_paths = {}
    for size, spec in SMALL.items():
        paths = [(merged_d(spec["brackets"]), "brand-ink")]
        paths += [(poly_d(a), "brand-accent") for a in spec["accents"]]
        small_paths[size] = paths
    logo_dir = ROOT / "logo"
    mark_svg = (
        svg_head(1000, 1000, "0 0 1000 1000", "会员空间平台 · 纯图形标志 / mark")
        + '<g id="mark">'
        + "".join(path_el(d, t) for d, t in mark_paths)
        + "</g></svg>"
    )
    (logo_dir / "master-mark.svg").write_text(mark_svg, encoding="utf-8")
    combo_svg = (
        svg_head(combo_w, combo_h, "0 0 %d %d" % (combo_w, combo_h), "会员空间平台 · 标准组合 / primary lockup")
        + '<g id="mark">'
        + "".join(path_el(d, t) for d, t in mark_paths)
        + '</g><g id="wordmark">'
        + "".join(path_el(d, t) for d, t in combo_paths[2:])
        + "</g></svg>"
    )
    (logo_dir / "master-combo.svg").write_text(combo_svg, encoding="utf-8")
    previews = ROOT / "previews"
    sheet = []
    for size in (16, 24, 32):
        paths = small_paths[size]
        svg = (
            svg_head(size, size, "0 0 %d %d" % (size, size), "会员空间平台 · %d px 小尺寸版" % size)
            + '<g id="mark">'
            + "".join(path_el(d, t) for d, t in paths)
            + "</g></svg>"
        )
        path = logo_dir / ("small-%d.svg" % size)
        path.write_text(svg, encoding="utf-8")
        render = raster.flatten(raster.render_svg(path))
        raster.write_png(previews / ("small-%d@1x.png" % size), render)
        sheet.append(render)
    write_sheet(sheet)
    return {
        "mark_paths": mark_paths,
        "combo_paths": combo_paths,
        "combo_w": combo_w,
        "combo_h": combo_h,
        "small_paths": small_paths,
    }


def build_page(shaper, g):
    symbols = {
        "master-mark": {"viewBox": (1000, 1000), "paths": g["mark_paths"]},
        "master-combo": {"viewBox": (g["combo_w"], g["combo_h"]), "paths": g["combo_paths"]},
    }
    for size, paths in g["small_paths"].items():
        symbols["small-%d" % size] = {"viewBox": (size, size), "paths": paths}
    defs = []
    for symbol_id, spec in symbols.items():
        vb = spec["viewBox"]
        defs.append(
            '<symbol id="%s" viewBox="0 0 %s %s">' % (symbol_id, vb[0], vb[1])
            + "".join(path_el(d, t) for d, t in spec["paths"])
            + "</symbol>"
        )
    frames = []
    annotations = []
    for index, (frame_id, name, fn) in enumerate(DIAGRAMS):
        pen = SvgPen(shaper)
        fn(pen, g)
        for dim, area in pen.dims:
            annotations.append({"value": dim, "area": area})
        y = 40 + index * 740
        frames.append(
            '<g class="frame" data-frame="%s" data-name="%s" transform="translate(40 %d)">' % (frame_id, name, y)
            + "<title>%s %s</title>" % (frame_id, name)
            + '<rect x="0" y="0" width="%d" height="%d" fill="%s" data-token-fill="--paper" stroke="%s" data-token-stroke="--grid" stroke-width="1"/>' % (DIAG_W, DIAG_H, TOKENS["--paper"], TOKENS["--grid"])
            + "".join(pen.el)
            + "</g>"
        )
    page = (
        svg_head(1280, 2260, "0 0 1280 2260", "01 标志制图 · 构成网格 / 安全空间 / 最小尺寸")
        + "<defs>"
        + "".join(defs)
        + "</defs>"
        + "".join(frames)
        + "</svg>"
    )
    (ROOT / "spec" / "page-01-logo-construction.svg").write_text(page, encoding="utf-8")
    return symbols, annotations


def assemble_geometry(g, annotations):
    small = {}
    for size in (16, 24, 32):
        spec = SMALL[size]
        area = sum(shoelace(p) for p in spec["brackets"] + spec["accents"])
        small[str(size)] = {
            "viewBox": [0, 0, size, size],
            "paths": 1 + len(spec["accents"]),
            "inkPercent": round(area / (size * size) * 100.0, 1),
        }
    return {
        "schema": "logo-construction/1.0",
        "brand": "会员空间平台",
        "note": "synthetic demo brand; all names and data are fictional",
        "generator": "tools/build.py",
        "unit": {"symbol": "X", "masterUnits": 1000, "definition": "height of the logo mark"},
        "colorTokens": TOKENS,
        "mark": {"width": "1X", "height": "1X", "viewBox": [0, 0, 1000, 1000], "paths": 2},
        "combo": {
            "viewBox": [0, 0, g["combo_w"], g["combo_h"]],
            "markWidth": "1X",
            "markHeight": "1X",
            "zhHeight": "0.42X",
            "zhGap": "0.35X",
            "enHeight": "0.24X",
            "enGap": "0.12X",
            "totalWidth": g["total_width_label"],
            "totalHeight": g["total_height_label"],
            "align": {"zhCenter": "0X", "enLeft": "0X"},
        },
        "clearSpace": {"value": "0.5X", "basis": "logo bounding box", "totalWidth": g["clear_total_width_label"]},
        "minSize": {
            "print": {"combo": "28 mm", "mark": "10 mm"},
            "screen": {"combo": "96 px", "mark": "24 px"},
        },
        "small": small,
        "frames": [{"id": fid, "name": name} for fid, name, _ in DIAGRAMS],
        "instances": {
            "page": "spec/page-01-logo-construction.svg",
            "byFrame": {
                "01": ["master-combo"],
                "02": ["master-combo"],
                "03": ["small-16", "small-24", "small-32"],
            },
        },
        "annotations": annotations,
    }


def build_pdf(shaper, g, symbols):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont as RLTTFont
    from reportlab.pdfgen import canvas

    pdfmetrics.registerFont(RLTTFont("BrandSans", str(SUBSET)))
    c = canvas.Canvas(str(ROOT / "spec" / "construct.pdf"), pagesize=landscape(A4))
    c.setTitle("会员空间平台 - 标志标准制图")
    c.setAuthor("示例品牌项目组")
    c.setSubject("Logo construction standard: grid, clear space, minimum size")
    pdf_cover(c, g)
    page_w, page_h = landscape(A4)
    scale = 0.62
    ox = (page_w - DIAG_W * scale) / 2.0
    oy = 52.0
    for index, (frame_id, name, fn) in enumerate(DIAGRAMS):
        pen = PdfPen(c, shaper, symbols, ox, oy, scale, page_h)
        fn(pen, g)
        pdf_footer(c, index + 2)
        c.showPage()
    pdf_params(c, g)
    c.save()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="rebuild the logo construction kit")
    parser.add_argument("--font", help="path to NotoSansSC-VF.ttf (only needed to regenerate the vendored subset)")
    args = parser.parse_args()
    ensure_font(args.font)
    shaper = Shaper(SUBSET)
    if shaper.missing:
        raise SystemExit("font subset lacks characters: " + "".join(sorted(shaper.missing)))
    g = build_logos(shaper)
    g["total_width_label"] = "%.2fX" % (g["combo_w"] / 1000.0)
    g["total_height_label"] = "%.2fX" % (g["combo_h"] / 1000.0)
    g["clear_total_width_label"] = "%.2fX" % (g["combo_w"] / 1000.0 + 1.0)
    ink = [assemble_geometry(g, [])["small"][str(s)]["inkPercent"] for s in (16, 24, 32)]
    g["ink_label"] = " / ".join("%.1f%%" % v for v in ink)
    symbols, annotations = build_page(shaper, g)
    geometry = assemble_geometry(g, annotations)
    (ROOT / "spec" / "geometry.json").write_text(
        json.dumps(geometry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    build_pdf(shaper, g, symbols)
    print("paths: mark=%d combo=%d small=%s" % (
        len(g["mark_paths"]), len(g["combo_paths"]),
        ",".join("%d:%d" % (s, len(g["small_paths"][s])) for s in (16, 24, 32)),
    ))
    print("annotations: %d" % len(annotations))
    print("small ink: %s" % g["ink_label"])
    print("built: logo/ (5 svg), spec/ (page svg, pdf, geometry.json), previews/ (3 png)")


if __name__ == "__main__":
    main()