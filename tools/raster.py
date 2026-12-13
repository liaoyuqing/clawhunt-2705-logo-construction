"""Deterministic 1:1 rasteriser for the small logo SVGs.

Stdlib only: no Pillow, no antialiasing.  Shapes are filled with the
even-odd rule at pixel centres, so integer coordinates produce hard edges
(alpha is either 0 or 255) exactly as required for the 16/24/32 px icons.

Public API
----------
render_svg(path)          -> Render(width, height, rgba bytes, tokens)
png_bytes(render)         -> deterministic PNG bytes (RGBA8)
write_png(path, render)   -> writes the canned PNG
load_png(path)            -> (width, height, rgba bytes)
"""
from __future__ import annotations

import re
import struct
import zlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

_NUM = r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
_TOKEN = re.compile(r"[MmLlHhVvZzCcQqSsTtAa]|" + _NUM)
_VAR = re.compile(r"var\(\s*--([\w-]+)\s*\)")
_STYLE_TOKEN = re.compile(r"--([\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})")


class RasterError(ValueError):
    pass


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


@dataclass
class Render:
    width: int
    height: int
    rgba: bytes
    tokens: dict


def parse_subpaths(d: str):
    """Parse an absolute/relative M/L/H/V/Z path into closed point lists."""
    toks = _TOKEN.findall(d)
    subs = []
    cur = []
    x = y = 0.0
    start = (0.0, 0.0)
    cmd = None
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in "Zz":
                if cur:
                    subs.append(cur)
                    cur = []
                x, y = start
            continue
        if cmd is None:
            raise RasterError("path data without a command")
        c = cmd.upper()
        rel = cmd.islower()
        if c == "M":
            nx, ny = float(toks[i]), float(toks[i + 1])
            i += 2
            if rel:
                nx += x
                ny += y
            if cur:
                subs.append(cur)
            cur = [(nx, ny)]
            x, y = nx, ny
            start = (x, y)
            cmd = "l" if rel else "L"
        elif c == "L":
            nx, ny = float(toks[i]), float(toks[i + 1])
            i += 2
            if rel:
                nx += x
                ny += y
            cur.append((nx, ny))
            x, y = nx, ny
        elif c == "H":
            nx = float(toks[i])
            i += 1
            if rel:
                nx += x
            cur.append((nx, y))
            x = nx
        elif c == "V":
            ny = float(toks[i])
            i += 1
            if rel:
                ny += y
            cur.append((x, ny))
            y = ny
        elif c in "CQSTA":
            raise RasterError("curve/arc commands are not supported by the 1:1 rasteriser")
        else:
            raise RasterError("unsupported path command: %r" % cmd)
    if cur:
        subs.append(cur)
    return subs


def _inside(subs, px: float, py: float) -> bool:
    inside = False
    for pts in subs:
        n = len(pts)
        for k in range(n):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % n]
            if (y1 > py) != (y2 > py):
                xin = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                if xin > px:
                    inside = not inside
    return inside


def _tokens(root) -> dict:
    out = {}
    for el in root.iter():
        if _local(el.tag) == "style" and el.text:
            for name, value in _STYLE_TOKEN.findall(el.text):
                out["--" + name] = value
    return out


def _fill(value: str, tokens: dict):
    if not value or value == "none":
        return None
    m = _VAR.search(value)
    if m:
        return tokens.get("--" + m.group(1))
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value
    if value in ("transparent",):
        return None
    raise RasterError("unsupported fill: %r" % value)


def _hex_rgb(value: str):
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def render_svg(path) -> Render:
    path = Path(path)
    root = ET.parse(path).getroot()
    width = int(round(float(root.get("width"))))
    height = int(round(float(root.get("height"))))
    view_box = root.get("viewBox")
    if view_box:
        parts = [float(v) for v in re.split(r"[\s,]+", view_box.strip())]
        if (parts[2], parts[3]) != (width, height) or parts[0] != 0 or parts[1] != 0:
            raise RasterError("1:1 rasteriser requires viewBox 0 0 width height")
    tokens = _tokens(root)
    shapes = []

    def walk(node):
        for child in node:
            tag = _local(child.tag)
            if tag in ("defs", "symbol", "clipPath", "mask"):
                continue
            if tag == "path":
                fill = _fill(child.get("fill"), tokens)
                if fill:
                    shapes.append((fill, parse_subpaths(child.get("d", ""))))
            walk(child)

    walk(root)
    rgba = bytearray(width * height * 4)
    for fill, subs in shapes:
        r, g, b = _hex_rgb(fill)
        for py in range(height):
            cy = py + 0.5
            for px in range(width):
                if _inside(subs, px + 0.5, cy):
                    off = (py * width + px) * 4
                    rgba[off : off + 4] = bytes((r, g, b, 255))
    return Render(width, height, bytes(rgba), tokens)


def flatten(render: Render, background: str = "#FFFFFF") -> Render:
    """Composite the RGBA render over an opaque paper colour (opaque PNG preview)."""
    r, g, b = _hex_rgb(background)
    out = bytearray(render.rgba)
    for i in range(0, len(out), 4):
        if out[i + 3] == 0:
            out[i:i + 4] = bytes((r, g, b, 255))
    return Render(render.width, render.height, bytes(out), render.tokens)


def png_bytes(render: Render) -> bytes:
    raw = bytearray()
    stride = render.width * 4
    for y in range(render.height):
        raw.append(0)  # filter type 0
        raw.extend(render.rgba[y * stride : (y + 1) * stride])

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", render.width, render.height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def write_png(path, render: Render) -> None:
    Path(path).write_bytes(png_bytes(render))


def load_png(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RasterError("not a PNG: %s" % path)
    pos = 8
    width = height = None
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        kind = data[pos + 4 : pos + 8]
        payload = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, color, comp, filt, inter = struct.unpack(">IIBBBBB", payload)
            if (depth, color, inter) != (8, 6, 0) or filt != 0 or comp != 0:
                raise RasterError("unsupported PNG format")
        elif kind == b"IDAT":
            idat.extend(payload)
        elif kind == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    stride = width * 4
    rgba = bytearray(width * height * 4)
    prev = bytearray(stride)
    for y in range(height):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        if f == 0:
            pass
        elif f == 1:
            for i in range(4, stride):
                line[i] = (line[i] + line[i - 4]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                left = line[i - 4] if i >= 4 else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - 4] if i >= 4 else 0
                b = prev[i]
                c = prev[i - 4] if i >= 4 else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        else:
            raise RasterError("unknown PNG filter")
        rgba[y * stride : (y + 1) * stride] = line
        prev = line
    return width, height, bytes(rgba)