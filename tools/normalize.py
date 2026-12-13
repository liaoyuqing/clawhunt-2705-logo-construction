#!/usr/bin/env python3
"""Vector normalisation report for the logo SVGs.

Counts what the delivery claims: merged paths, curve anchors, stroke paint,
live text, bitmap embeds and colour variables.  Writes evidence/normalize.log
and exits non-zero when an SVG still contains a non-vector shortcut.

    python tools/normalize.py
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = json.loads((ROOT / "spec" / "geometry.json").read_text(encoding="utf-8"))["colorTokens"]
NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def main() -> int:
    lines = []
    bad = 0
    for path in sorted(ROOT.rglob("*.svg")):
        rel = path.relative_to(ROOT).as_posix()
        root = ET.parse(path).getroot()
        tags = [local(el.tag) for el in root.iter()]
        paths = [el for el in root.iter() if local(el.tag) == "path"]
        fills = sorted({el.get("fill") or "none" for el in paths})
        nodes = 0
        curves = 0
        subpaths = 0
        for el in paths:
            d = el.get("d", "")
            nodes += len(NUM.findall(d))
            curves += len(re.findall(r"[CcSsQqTtAa]", d))
            subpaths += d.count("M")
        strokes = sum(1 for el in root.iter() if el.get("stroke") not in (None, "none"))
        text_like = [t for t in tags if t in ("text", "tspan", "textPath", "image", "foreignObject")]
        artwork = rel.startswith("logo/")
        token_bad = []
        for el in root.iter():
            for prop, attr in (("fill", "data-token"), ("stroke", "data-token-stroke"), ("fill", "data-token-fill")):
                value = el.get(prop)
                name = el.get(attr)
                if value in (None, "none") or name is None:
                    continue
                if TOKENS.get(name) != value:
                    token_bad.append((name, value))
        # Construction redlines in the spec page are annotations, not artwork;
        # the logo masters and icons must be stroke-free fills.
        ok = (
            not text_like
            and (strokes == 0 or not artwork)
            and not token_bad
        )
        if not ok:
            bad += 1
        lines.append(
            "%s | viewBox=%s | paths=%d | subpaths=%d | nodes=%d | curves=%d | strokes=%d | text/image=%s | fills=%s | bytes=%d | %s"
            % (
                rel,
                root.get("viewBox"),
                len(paths),
                subpaths,
                nodes,
                curves,
                strokes,
                ",".join(text_like) or "none",
                ",".join(fills) + ("" if not token_bad else " TOKEN-MISMATCH"),
                path.stat().st_size,
                "OK" if ok else "FAIL",
            )
        )
    lines.append("")
    lines.append("total svg: %d, failures: %d" % (len(list(ROOT.rglob('*.svg'))), bad))
    out = ROOT / "evidence"
    out.mkdir(exist_ok=True)
    (out / "normalize.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())