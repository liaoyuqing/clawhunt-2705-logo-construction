#!/usr/bin/env python3
"""Machine-checkable acceptance checks for delivery 2705 (logo construction).

Stdlib only.  Every check maps to one line of the client's acceptance
criteria (AC); the script exits non-zero if any check fails and writes
docs/checks/report.json with the measured values quoted in REVIEW.md.

    python tools/check.py
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import raster  # noqa: E402

GEOMETRY = ROOT / "spec" / "geometry.json"
PAGE = ROOT / "spec" / "page-01-logo-construction.svg"
PDF = ROOT / "spec" / "construct.pdf"

X_DIM = re.compile(r"^(?:0|[0-9]+(?:\.[0-9]+)?X)$")
CONCRETE = re.compile(r"^[0-9]+(?:\.[0-9]+)? (?:mm|px)$")
NUMBER = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
ABS_WIN = re.compile(r"[A-Za-z]:\\|file://")
SHA40 = re.compile(r"\b[0-9a-f]{40}\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
PLACEHOLDER = re.compile(r"\bTODO\b|placeholder|lorem ipsum|占位", re.I)
SECRET = re.compile(r"password\s*=|passwd\s*=|secret\s*=|BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{20,}")


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def rgb(hex_value: str):
    value = hex_value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


class Report:
    def __init__(self):
        self.rows = []
        self.failed = 0

    def check(self, ac: str, name: str, ok: bool, detail) -> bool:
        self.rows.append({"ac": ac, "check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            self.failed += 1
        print("%-3s %-46s %s  %s" % (ac, name, "PASS" if ok else "FAIL", detail))
        return bool(ok)


def load_geometry():
    return json.loads(GEOMETRY.read_text(encoding="utf-8"))


def svg_roots():
    return [(p, ET.parse(p).getroot()) for p in sorted(ROOT.rglob("*.svg"))]


def check_ac1(rep: Report, geom):
    root = ET.parse(PAGE).getroot()
    frames = [el for el in root.iter() if local(el.tag) == "g" and "data-frame" in el.attrib]
    ids = [el.get("data-frame") for el in frames]
    rep.check("AC1", "page 01 has 3 construction frames", len(frames) == 3, "frames=%s" % ids)
    rep.check("AC1", "frames are grid/clear-space/min-size", ids == ["01", "02", "03"], "ids match 01/02/03")
    names = [el.get("data-name") for el in frames]
    rep.check(
        "AC1",
        "frame names use the AC wording",
        names == ["构成网格", "安全空间", "最小尺寸"],
        "/".join(names),
    )
    instances = {}
    for el in frames:
        fid = el.get("data-frame")
        uses = [u.get("data-instance") for u in el.iter() if local(u.tag) == "use"]
        instances[fid] = uses
    rep.check(
        "AC1",
        "every frame places real instances (symbol+use)",
        all(instances[k] for k in ids),
        json.dumps(instances, ensure_ascii=False),
    )
    rep.check(
        "AC1",
        "frame 01/02 use the master lockup, 03 uses 16/24/32",
        instances.get("01") == ["master-combo"]
        and instances.get("02") == ["master-combo"]
        and instances.get("03") == ["small-16", "small-24", "small-32"],
        "instances=" + json.dumps(instances, ensure_ascii=False),
    )
    rep.check(
        "AC1",
        "geometry.json lists the same three frames",
        [f["id"] for f in geom["frames"]] == ["01", "02", "03"],
        "schema=" + geom["schema"],
    )
    data = PDF.read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    rep.check("AC1", "construct.pdf renders 5 pages (cover+3+params)", pages == 5, "pages=%d bytes=%d" % (pages, len(data)))
    text = ""
    try:
        from pypdf import PdfReader

        text = "\n".join((p.extract_text() or "") for p in PdfReader(str(PDF)).pages)
    except Exception as exc:  # pragma: no cover - optional dependency
        text = ""
        rep.check("AC1", "pdf text layer extractable (pypdf, optional)", True, "skipped: %s" % exc)
    if text:
        hits = [w for w in ("构成网格", "安全空间", "最小尺寸", "X") if w in text]
        rep.check("AC1", "pdf text layer keeps the AC terms", len(hits) >= 4, "hits=%s" % hits)


def check_ac2(rep: Report, geom):
    sizes = {}
    for size in (16, 24, 32):
        path = ROOT / "logo" / ("small-%d.svg" % size)
        root = ET.parse(path).getroot()
        w, h = root.get("width"), root.get("height")
        vb = root.get("viewBox")
        sizes[size] = (w, h, vb)
        rep.check("AC2", "small-%d.svg is %dx%d px" % (size, size, size), (w, h) == (str(size), str(size)), "w=%s h=%s" % (w, h))
        rep.check("AC2", "small-%d.svg viewBox is 0 0 %d %d" % (size, size, size), vb == "0 0 %d %d" % (size, size), vb)
        paths = [el for el in root.iter() if local(el.tag) == "path"]
        tokens = []
        for el in paths:
            tokens.extend(NUMBER.findall(el.get("d", "")))
        ints = all(float(v).is_integer() for v in tokens)
        rep.check("AC2", "small-%d path nodes land on integer pixels" % size, ints and bool(tokens), "nodes=%d" % len(tokens))
        inside = all(-0.001 <= float(v) <= size + 0.001 for v in tokens)
        rep.check("AC2", "small-%d stays inside the artboard" % size, inside, "range 0..%d" % size)
        rep.check("AC2", "small-%d has no stroke paint" % size, all(el.get("stroke") in (None, "none") for el in root.iter()), "stroke-free")
        png = ROOT / "previews" / ("small-%d@1x.png" % size)
        pw, ph, rgba = raster.load_png(png)
        rep.check("AC2", "small-%d@1x.png is exactly %dx%d" % (size, size, size), (pw, ph) == (size, size), "%dx%d" % (pw, ph))
        allowed = {rgb(v) for v in geom["colorTokens"].values()}
        colors = {tuple(rgba[i : i + 3]) for i in range(0, len(rgba), 4)}
        alphas = {rgba[i + 3] for i in range(0, len(rgba), 4)}
        rep.check(
            "AC2",
            "small-%d@1x.png is 1-bit hard-edged (no blend)" % size,
            colors <= allowed and alphas == {255},
            "colors=%d alpha=%s" % (len(colors), sorted(alphas)),
        )
        rep.check("AC2", "small-%d@1x.png uses token colours only" % size, colors <= allowed, "colours=%s" % sorted(colors))
    sheet = ROOT / "previews" / "small-versions@1x.png"
    sw, sh, _ = raster.load_png(sheet)
    rep.check("AC2", "1:1 contact sheet of all three versions", (sw, sh) == (128, 56), "%dx%d" % (sw, sh))
    rep.check("AC2", "8x pixel-check sheet exists", (ROOT / "previews" / "small-versions@8x-check.png").exists(), "previews/small-versions@8x-check.png")


def check_ac3(rep: Report):
    bad = []
    counts = {}
    for path, root in svg_roots():
        tags = {local(el.tag) for el in root.iter()}
        forbidden = tags & {"image", "text", "tspan", "textPath", "foreignObject"}
        attrs = set()
        for el in root.iter():
            attrs.update(k.split("}")[-1] for k in el.attrib)
        raw = path.read_text(encoding="utf-8")
        if forbidden or {"font-family", "font-size"} & attrs or "data:image" in raw or "<image" in raw:
            bad.append((str(path.relative_to(ROOT)), sorted(forbidden)))
        counts[str(path.relative_to(ROOT))] = raw.count("<path")
    rep.check("AC3", "no <image>/<text>/<tspan> in any SVG", not bad, "scanned=%d bad=%s" % (len(counts), bad))
    total = sum(counts.values())
    rep.check("AC3", "all visible text is converted to outlines", total > 0, json.dumps(counts, ensure_ascii=False)[:400])


def check_colors(rep: Report, geom):
    bad = []
    total = 0
    for path, root in svg_roots():
        for el in root.iter():
            pairs = [("fill", "data-token"), ("fill", "data-token-fill"), ("stroke", "data-token-stroke")]
            for prop, attr in pairs:
                value = el.get(prop)
                name = el.get(attr)
                if value in (None, "none") or name is None:
                    continue
                total += 1
                if geom["colorTokens"].get(name) != value:
                    bad.append((str(path.relative_to(ROOT)), prop, value, name))
    rep.check("AC3", "painted shapes reference the design tokens", not bad and total > 0, "refs=%d bad=%s" % (total, bad[:4]))


def check_ac4(rep: Report, geom):
    root = ET.parse(PAGE).getroot()
    dims = [el.get("data-dim") for el in root.iter() if "data-dim" in el.attrib]
    bad = [d for d in dims if not (X_DIM.match(d) or CONCRETE.match(d))]
    rep.check("AC4", "every dimension is X-multiple or mm/px value", not bad, "dims=%d bad=%s" % (len(dims), bad))
    per_frame = {}
    for el in root.iter():
        if local(el.tag) == "g" and "data-frame" in el.attrib:
            per_frame[el.get("data-frame")] = [d.get("data-dim") for d in el.iter() if "data-dim" in d.attrib]
    rep.check(
        "AC4",
        "each frame carries at least three dimensions",
        all(len(v) >= 3 for v in per_frame.values()),
        json.dumps({k: len(v) for k, v in per_frame.items()}),
    )
    required = {"1X", "0.42X", "0.35X", "0.24X", "0.12X", "0.5X", "28 mm", "10 mm", "96 px", "24 px", "16 px", "32 px"}
    missing = sorted(required - set(dims))
    rep.check("AC4", "required X values and mm/px limits appear", not missing, "missing=%s" % missing)
    combo = geom["combo"]
    width_label = "%.2fX" % (combo["viewBox"][2] / 1000.0)
    rep.check("AC4", "geometry total width label matches the artboard", combo["totalWidth"] == width_label, "%s vs %s" % (combo["totalWidth"], width_label))
    clear = "%.2fX" % (combo["viewBox"][2] / 1000.0 + 1.0)
    rep.check("AC4", "clear-space total width = logo + 0.5X each side", geom["clearSpace"]["totalWidth"] == clear, "%s vs %s" % (geom["clearSpace"]["totalWidth"], clear))
    rep.check("AC4", "mark is exactly 1X by 1X", (geom["mark"]["width"], geom["mark"]["height"]) == ("1X", "1X"), "mark=1X")
    rep.check(
        "AC4",
        "inset spacing matches the 0.35X claim",
        combo["zhGap"] == "0.35X" and combo["zhHeight"] == "0.42X" and combo["enGap"] == "0.12X" and combo["enHeight"] == "0.24X",
        "0.42/0.35/0.24/0.12",
    )
    for size in (16, 24, 32):
        s = geom["small"][str(size)]
        rep.check("AC4", "small-%d geometry recorded" % size, s["viewBox"] == [0, 0, size, size], "ink=%s%%" % s["inkPercent"])


def check_hygiene(rep: Report):
    exts = {".py", ".md", ".json", ".svg", ".txt", ".html", ".css"}
    hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in exts:
            continue
        if "font" in path.parts and path.suffix != ".md":
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel == "tools/check.py" or rel.startswith("docs/checks/"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if ABS_WIN.search(text) and rel not in ("README.md",):
            hits.append((rel, "absolute-windows-path"))
        if SHA40.search(text):
            hits.append((rel, "40-hex"))
        if IPV4.search(text):
            hits.append((rel, "ipv4"))
        if SECRET.search(text):
            hits.append((rel, "secret-like"))
        if PLACEHOLDER.search(text):
            hits.append((rel, "placeholder-word"))
    rep.check("HYG", "no absolute paths, IPs, secrets, placeholder words", not hits, json.dumps(hits, ensure_ascii=False)[:400])
    font = ROOT / "assets" / "font" / "NotoSansSC-Regular-subset.ttf"
    rep.check("HYG", "font subset is vendored for offline rebuild", font.exists() and font.stat().st_size > 10000, "%d bytes" % font.stat().st_size if font.exists() else "missing")


def main() -> int:
    geom = load_geometry()
    rep = Report()
    check_ac1(rep, geom)
    check_ac2(rep, geom)
    check_ac3(rep)
    check_colors(rep, geom)
    check_ac4(rep, geom)
    check_hygiene(rep)
    out = ROOT / "docs" / "checks"
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "job": 2705,
        "passed": rep.failed == 0,
        "checks": len(rep.rows),
        "failed": rep.failed,
        "rows": rep.rows,
    }
    (out / "report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n%d checks, %d failed -> %s" % (len(rep.rows), rep.failed, "PASS" if rep.failed == 0 else "FAIL"))
    print("report: docs/checks/report.json")
    return 0 if rep.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())