#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the self-contained ClawHunt #2705 Figma local-development plugin.

    python tools/build_figma_plugin.py           # regenerate figma/plugin/code.js
    python tools/build_figma_plugin.py --check   # verify code.js is in sync, write nothing

Inputs  : spec/geometry.json, logo/master-combo.svg, logo/master-mark.svg,
          logo/small-16.svg, logo/small-24.svg, logo/small-32.svg,
          figma/plugin/manifest.json, figma/plugin/src/runtime.js
Output  : figma/plugin/code.js (UTF-8, LF, no bundler, no network, no external JS imports).
The generated plugin only reads numbers from geometry.json and embeds the five existing
logo SVG assets verbatim. It never modifies any SVG/PNG/PDF source artifact."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "figma" / "plugin"
TEMPLATE = PLUGIN / "src" / "runtime.js"
MANIFEST = PLUGIN / "manifest.json"
OUTPUT = PLUGIN / "code.js"
GEOMETRY = ROOT / "spec" / "geometry.json"
SLOT = "__DATA__"

COMPONENTS = [
    {
        "key": "master-combo",
        "name": "master-combo · 主标志组合",
        "source": "logo/master-combo.svg",
        "description": "主稿：图形 + 中文字标 + 英文字标；规范图 01、02 以实例引用，修改此组件即同步",
        "x": 80, "y": 180,
    },
    {
        "key": "master-mark",
        "name": "master-mark · 纯图形主稿",
        "source": "logo/master-mark.svg",
        "description": "纯图形主稿组件；作为标准组合的图形母稿与后续纯图形应用备用，规范图 03 的小尺寸版为独立优化组件",
        "x": 80, "y": 1420,
    },
    {
        "key": "small-16",
        "name": "small-16 · 小尺寸 16 px",
        "source": "logo/small-16.svg",
        "description": "16 px 简化版主组件；规范图 03 以 5 倍缩放实例展示",
        "x": 1200, "y": 1420,
    },
    {
        "key": "small-24",
        "name": "small-24 · 小尺寸 24 px",
        "source": "logo/small-24.svg",
        "description": "24 px 简化版主组件；规范图 03 以 5 倍缩放实例展示",
        "x": 1500, "y": 1420,
    },
    {
        "key": "small-32",
        "name": "small-32 · 小尺寸 32 px",
        "source": "logo/small-32.svg",
        "description": "32 px 简化版主组件；规范图 03 以 5 倍缩放实例展示",
        "x": 1800, "y": 1420,
    },
]
FRAME_SUBTITLES = {
    "01": "Construction grid · X = 标志图形高度",
    "02": "Clear space · 四周最小留白 0.5X",
    "03": "Minimum size · 印刷 mm / 屏幕 px",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lf_bytes(text: str) -> bytes:
    return text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")


def parse_svg_size(svg: str, source: str) -> tuple[int, int]:
    head = re.search(r"<svg\b[^>]*>", svg)
    if not head:
        raise SystemExit(f"{source}: <svg> root not found")
    tag = head.group(0)
    mw = re.search(r"\bwidth=\"([0-9.]+)\"", tag)
    mh = re.search(r"\bheight=\"([0-9.]+)\"", tag)
    vb = re.search(r"\bviewBox=\"([^\"]+)\"", tag)
    if not (mw and mh and vb):
        raise SystemExit(f"{source}: width/height/viewBox missing on <svg>")
    w, h = int(float(mw.group(1))), int(float(mh.group(1)))
    parts = vb.group(1).split()
    if len(parts) != 4 or [float(x) for x in parts] != [0.0, 0.0, float(w), float(h)]:
        raise SystemExit(f"{source}: viewBox {vb.group(1)!r} does not match width/height {w}x{h}")
    return w, h


def load_inputs() -> tuple[dict, dict[str, bytes], dict]:
    geom_path = GEOMETRY
    geom_raw = geom_path.read_bytes()
    geom = json.loads(geom_raw.decode("utf-8"))
    if geom.get("schema") != "logo-construction/1.0":
        raise SystemExit("spec/geometry.json: unexpected schema")
    if len(geom.get("frames", [])) != 3:
        raise SystemExit("spec/geometry.json: expected exactly 3 frames")
    if len(geom.get("annotations", [])) != 21:
        raise SystemExit("spec/geometry.json: expected exactly 21 annotations")
    by_frame = geom.get("instances", {}).get("byFrame", {})
    if by_frame != {"01": ["master-combo"], "02": ["master-combo"], "03": ["small-16", "small-24", "small-32"]}:
        raise SystemExit("spec/geometry.json: instances.byFrame changed; update runtime/layout before building")
    combo_w, combo_h = geom["combo"]["viewBox"][2], geom["combo"]["viewBox"][3]
    mark_w, mark_h = geom["mark"]["viewBox"][2], geom["mark"]["viewBox"][3]
    expected = {
        "master-combo": (combo_w, combo_h),
        "master-mark": (mark_w, mark_h),
    }
    for size, spec in geom["small"].items():
        expected[f"small-{size}"] = (spec["viewBox"][2], spec["viewBox"][3])
    sources = {"spec/geometry.json": sha256_bytes(geom_raw)}
    components = []
    for item in COMPONENTS:
        src = item["source"]
        raw = (ROOT / src).read_bytes()
        svg = raw.decode("utf-8")
        w, h = parse_svg_size(svg, src)
        if (w, h) != expected.get(item["key"]):
            raise SystemExit(f"{src}: parsed {w}x{h}, geometry.json expects {expected.get(item['key'])}")
        sources[src] = sha256_bytes(raw)
        entry = dict(item)
        entry["width"], entry["height"] = w, h
        entry["svg"] = svg
        components.append(entry)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("main") != "code.js" or manifest.get("editorType") != ["figma"] or manifest.get("documentAccess") != "dynamic-page":
        raise SystemExit("figma/plugin/manifest.json: unexpected main/editorType/documentAccess")
    if manifest.get("networkAccess") != {"allowedDomains": ["none"]}:
        raise SystemExit("figma/plugin/manifest.json: plugin must remain offline (allowedDomains none)")
    data = {
        "schema": "clawhunt-2705-figma-data/1",
        "owner": "clawhunt-2705/1",
        "plugin": {"name": manifest["name"], "version": "1.0.0"},
        "pages": {
            "spec": {"name": "01 标志制图", "background": "#EEF1F4"},
            "lib": {
                "name": "02 主组件",
                "background": "#F6F8FA",
                "heading": "02 主组件 · 标志组件库",
                "subtitle": "规范页中的标志全部是组件实例。编辑 master-combo 主组件可同步规范图 01、02；小尺寸版由各自的优化主组件生成。此页不导出规范 PDF。",
            },
        },
        "geometry": geom,
        "components": components,
        "frameSubtitles": FRAME_SUBTITLES,
        "sources": sources,
    }
    return geom, sources, data


def render() -> tuple[str, dict]:
    geom, sources, data = load_inputs()
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(SLOT) != 1:
        raise SystemExit(f"{TEMPLATE}: expected exactly one {SLOT} slot")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    # A literal </script> can never appear in these inputs, but keep the inlined payload inert.
    payload = payload.replace("</", "<\\/")
    code = template.replace(SLOT, payload)
    banner = (
        "/* Generated by tools/build_figma_plugin.py from figma/plugin/src/runtime.js + spec/geometry.json + logo/*.svg.\n"
        " * Do not edit code.js by hand; edit src/runtime.js or the data and rebuild.\n"
        " * Inputs SHA-256: " + json.dumps(sources, ensure_ascii=False, sort_keys=True) + "\n"
        " */\n"
    )
    return banner + code, data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify code.js matches generated output; do not write")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    code, data = render()
    out = lf_bytes(code)
    if args.check:
        existing = OUTPUT.read_bytes() if OUTPUT.exists() else b""
        if existing != out:
            print(f"OUT OF SYNC: {OUTPUT} is {len(existing)} bytes; generated would be {len(out)} bytes. Run: python tools/build_figma_plugin.py")
            return 1
        print(f"plugin code.js in sync: {len(out)} bytes, sha256={sha256_bytes(out)}")
        print(f"sources embedded: geometry.json + {len(data['components'])} logo SVGs")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(out)
    print(f"built {OUTPUT.relative_to(ROOT)}: {len(out)} bytes, sha256={sha256_bytes(out)}")
    print(f"embedded {len(data['geometry']['annotations'])} annotations, {len(data['components'])} components, {len(data['sources'])} source files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
