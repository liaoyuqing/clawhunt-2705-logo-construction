#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate the real Figma Desktop artifacts for ClawHunt #2705.

This script never launches Figma, never edits evidence binaries, and never creates
evidence on its own. It returns exit code 2 before exports exist, so an absent run
cannot be reported as a pass. Once the real files are placed in the repository it:

  * checks the raw plugin run report (copied from the success panel) against geometry.json;
  * verifies the .fig is a real Figma ZIP container with canvas.fig + meta.json + thumbnail;
  * verifies the Figma-exported page PDF has 3 pages, Figma metadata and searchable labels;
  * validates required PNG screenshots and all SHA-256 / byte records;
  * writes docs/checks/figma-evidence.json (hash-bound evidence summary).

Usage: python tools/check_figma_evidence.py [--out PATH] [--no-write]
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import struct
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD_REL = "docs/checks/figma-artifacts.json"
DEFAULT_OUT = "docs/checks/figma-evidence.json"
REQUIRED_SCREENSHOTS = [
    "docs/screenshots/figma-page-01-overview.png",
    "docs/screenshots/figma-master-component.png",
    "docs/screenshots/figma-instance-reference.png",
    "docs/screenshots/figma-min-size.png",
]
OPTIONAL_SCREENSHOTS = ["docs/screenshots/figma-run-report.png"]

checks: list[dict] = []
facts: dict = {}


def add(name: str, ok: bool, detail: object = "") -> None:
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)})


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(rel: str) -> bytes:
    return (ROOT / rel).read_bytes()


def read_json(rel: str) -> dict:
    return json.loads(read_bytes(rel).decode("utf-8"))


def is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def near(a: object, b: float, eps: float = 0.011) -> bool:
    return is_number(a) and abs(float(a) - b) <= eps


def iso(value: object) -> datetime | None:
    try:
        s = str(value).strip().replace("Z", "+00:00")
        d = datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc)
    except Exception:
        return None


def png_info(data: bytes) -> dict:
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG signature")
    if data[12:16] != b"IHDR":
        raise ValueError("PNG IHDR missing")
    width, height = struct.unpack(">II", data[16:24])
    return {"width": width, "height": height, "bitDepth": data[24], "colorType": data[25]}


def pdf_probe(path: Path) -> tuple[list[str], dict]:
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(str(path))
        try:
            pages = [page.get_text("text") for page in doc]
            metadata = dict(doc.metadata or {})
            pages_count = int(doc.page_count)
        finally:
            doc.close()
        return pages[:pages_count], metadata
    except ImportError:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages = [(page.extract_text() or "") for page in reader.pages]
        metadata = {str(k): str(v) for k, v in (reader.metadata or {}).items()}
        return pages, metadata


def norm_text(s: str) -> str:
    return re.sub(r"\s+", "", s)


# Expected annotation layout mirrors figma/plugin/src/runtime.js and the SVG construction page.
# Each row: frame id, exact geometry.json value, area, font size, anchor, baseline x, baseline y.
EXPECTED_ANNOTATIONS = [
    ("01", "1X", "neutral", 13, "start", 122, 359),
    ("01", "0.35X", "neutral", 13, "middle", 396.75, 215),
    ("01", "0.42X", "neutral", 13, "start", 1010.1, 359),
    ("01", "0.24X", "neutral", 13, "start", 1010.1, 453.5),
    ("01", "0.12X", "neutral", 13, "start", 974.1, 415.7),
    ("01", "4.01X", "neutral", 13, "middle", 571.05, 522.7),
    ("01", "1.07X", "neutral", 13, "start", 1068.1, 366.35),
    ("01", "0X", "neutral", 13, "start", 438.5, 216),
    ("02", "0.5X", "neutral", 14, "middle", 601, 170),
    ("02", "0.5X", "neutral", 14, "middle", 601, 616),
    ("02", "0.5X", "neutral", 14, "end", 90, 392),
    ("02", "0.5X", "neutral", 14, "start", 1112, 392),
    ("02", "1X", "neutral", 13, "start", 154, 384),
    ("02", "5.01X", "neutral", 13, "middle", 601, 639),
    ("03", "28 mm", "print", 15, "start", 520, 228),
    ("03", "10 mm", "print", 15, "start", 520, 292),
    ("03", "96 px", "screen", 15, "start", 520, 356),
    ("03", "24 px", "screen", 15, "start", 520, 420),
    ("03", "16 px", "screen", 13, "middle", 790, 500),
    ("03", "24 px", "screen", 13, "middle", 920, 500),
    ("03", "32 px", "screen", 13, "middle", 1080, 500),
]
EXPECTED_FRAMES = [
    {"id": "01", "name": "构成网格", "nodeName": "01 构成网格", "ann": 8, "inst": ["master-combo"]},
    {"id": "02", "name": "安全空间", "nodeName": "02 安全空间", "ann": 6, "inst": ["master-combo"]},
    {"id": "03", "name": "最小尺寸", "nodeName": "03 最小尺寸", "ann": 7, "inst": ["small-16", "small-24", "small-32"]},
]
EXPECTED_COMPONENTS = [
    ("master-combo", "master-combo · 主标志组合", 4010, 1070, 80, 180),
    ("master-mark", "master-mark · 纯图形主稿", 1000, 1000, 80, 1420),
    ("small-16", "small-16 · 小尺寸 16 px", 16, 16, 1200, 1420),
    ("small-24", "small-24 · 小尺寸 24 px", 24, 24, 1500, 1420),
    ("small-32", "small-32 · 小尺寸 32 px", 32, 32, 1800, 1420),
]
EXPECTED_INSTANCES = [
    ("01", "master-combo", "master-combo · 主标志组合", 150, 250, 842.1, 224.7, 0.21),
    ("02", "master-combo", "master-combo · 主标志组合", 200, 280, 802, 214, 0.20),
    ("03", "small-16", "small-16 · 小尺寸 16 px", 750, 390, 80, 80, 5),
    ("03", "small-24", "small-24 · 小尺寸 24 px", 860, 350, 120, 120, 5),
    ("03", "small-32", "small-32 · 小尺寸 32 px", 1000, 310, 160, 160, 5),
]


def validate_runtime(report: dict, geometry: dict, manifest: dict) -> None:
    add("runtime_report_schema", report.get("schema") == "clawhunt-2705-figma-build/1", report.get("schema"))
    add("runtime_report_ok", report.get("ok") is True, report.get("ok"))
    plugin = report.get("plugin") or {}
    add("runtime_plugin_name_matches_manifest", plugin.get("name") == manifest.get("name") and plugin.get("version") == "1.0.0", plugin)
    gen, fin = iso(report.get("generatedAt")), iso(report.get("finishedAt"))
    add("runtime_timestamps_iso_ordered", gen is not None and fin is not None and gen <= fin, "%s -> %s" % (report.get("generatedAt"), report.get("finishedAt")))
    fonts = report.get("fonts") or {}
    add("runtime_loaded_nonfallback_cjk_font", bool(fonts.get("family")) and fonts.get("family") != "Inter" and fonts.get("fallback") is False, fonts)
    add("runtime_font_weight_styles_present", bool(fonts.get("regular")) and bool(fonts.get("bold")), fonts)
    pages = report.get("pages") or []
    add("runtime_document_has_two_pages", len(pages) == 2 and [p.get("name") for p in pages] == ["01 标志制图", "02 主组件"], pages)
    add("runtime_page_roles_spec_then_lib", [p.get("role") for p in pages] == ["spec", "lib"], [p.get("role") for p in pages])
    spec, lib = report.get("specPage") or {}, report.get("libPage") or {}
    add("runtime_spec_page_name_count", spec.get("name") == "01 标志制图" and spec.get("topLevelNodeCount") == 3, spec)
    add("runtime_lib_page_name_count", lib.get("name") == "02 主组件" and lib.get("componentCount") == 5 and lib.get("topLevelNodeCount") == 12, lib)
    if pages:
        add("runtime_spec_lib_ids_match_pages", spec.get("nodeId") == pages[0].get("id") and lib.get("nodeId") == pages[1].get("id"), [spec.get("nodeId"), lib.get("nodeId")])
    summary = report.get("summary") or {}
    add("runtime_summary_counts", summary.get("specFrameCount") == 3 and summary.get("componentCount") == 5 and summary.get("componentInstanceCount") == 5 and summary.get("annotationCount") == 21, summary)
    add("runtime_summary_geometry_flags", summary.get("annotationsMatchGeometry") is True and summary.get("instancesMatchGeometry") is True, summary)
    add("runtime_summary_frame_names", summary.get("frameNames") == ["构成网格", "安全空间", "最小尺寸"], summary.get("frameNames"))
    add("runtime_summary_annotations_by_area", summary.get("annotationsByArea") == {"neutral": 14, "print": 2, "screen": 5}, summary.get("annotationsByArea"))
    add("runtime_summary_annotations_by_frame", summary.get("annotationsByFrame") == {"01": 8, "02": 6, "03": 7}, summary.get("annotationsByFrame"))
    add("runtime_summary_instances_by_frame", summary.get("instancesByFrame") == geometry["instances"]["byFrame"], summary.get("instancesByFrame"))
    frames = report.get("frames") or []
    add("runtime_three_frame_reports", len(frames) == 3, len(frames))
    for i, exp in enumerate(EXPECTED_FRAMES):
        f = frames[i] if i < len(frames) else {}
        ok = (f.get("id") == exp["id"] and f.get("name") == exp["name"] and f.get("nodeName") == exp["nodeName"] and f.get("type") == "FRAME"
              and near(f.get("width"), 1200) and near(f.get("height"), 700) and near(f.get("x"), 40) and near(f.get("y"), 40 + i * 740))
        add("runtime_frame_" + exp["id"] + "_identity_size_position", ok, "%s %sx%s @(%s,%s)" % (f.get("nodeName"), f.get("width"), f.get("height"), f.get("x"), f.get("y")))
    comps = report.get("components") or []
    add("runtime_five_component_reports", len(comps) == 5 and [c.get("key") for c in comps] == [e[0] for e in EXPECTED_COMPONENTS], [c.get("key") for c in comps])
    comp_ids = {}
    for i, (key, name, w, h, x, y) in enumerate(EXPECTED_COMPONENTS):
        c = comps[i] if i < len(comps) else {}
        comp_ids[key] = c.get("nodeId")
        ok = (c.get("key") == key and c.get("name") == name and c.get("type") == "COMPONENT" and near(c.get("width"), w, 0.002) and near(c.get("height"), h, 0.002)
              and near(c.get("x"), x) and near(c.get("y"), y) and isinstance(c.get("childCount"), int) and c.get("childCount") >= 1
              and isinstance(c.get("childTypes"), list) and len(c.get("childTypes") or []) == c.get("childCount"))
        add("runtime_component_" + key, ok, "%s %s type=%s %sx%s children=%s types=%s" % (key, name, c.get("type"), c.get("width"), c.get("height"), c.get("childCount"), c.get("childTypes")))
        add("runtime_component_" + key + "_vector_only_children", isinstance(c.get("childTypes"), list) and len(c.get("childTypes") or []) > 0 and all(t in ("GROUP", "FRAME", "VECTOR", "BOOLEAN_OPERATION", "RECTANGLE") for t in c.get("childTypes")), c.get("childTypes"))
    flat = []
    for f in frames:
        for a in (f.get("annotations") or []):
            flat.append(dict(a, frameId=f.get("id")))
    add("runtime_annotation_count_21", len(flat) == 21, len(flat))
    add("runtime_annotation_values_equal_geometry", [{"value": a.get("value"), "area": a.get("area")} for a in flat] == geometry["annotations"], "21 values compared in order")
    if len(flat) == len(EXPECTED_ANNOTATIONS):
        bad = []
        for i, (fid, value, area, size, anchor, bx, by) in enumerate(EXPECTED_ANNOTATIONS):
            a = flat[i]
            ok = (a.get("frameId") == fid and a.get("value") == value and a.get("area") == area and a.get("characters") == value
                  and a.get("fontSize") == size and a.get("anchor") == anchor and near(a.get("baselineX"), bx, 0.02) and near(a.get("baselineY"), by, 0.02)
                  and a.get("order") == i - [0, 8, 14, 21][["01", "02", "03"].index(fid)] + 1
                  and a.get("nodeName") == "标注 %02d / %s" % (a.get("order"), value)
                  and is_number(a.get("x")) and is_number(a.get("y")) and is_number(a.get("width")) and is_number(a.get("height"))
                  and a.get("x") >= 0 and a.get("y") >= 0 and a.get("width", 0) > 0 and a.get("height", 0) > 0
                  and a.get("x", 0) + a.get("width", 0) <= 1200 and a.get("y", 0) + a.get("height", 0) <= 700)
            if not ok:
                bad.append("#%d %s" % (i + 1, value))
        add("runtime_annotation_layout_matches_spec", not bad, bad[:8] if bad else "21 native annotations checked for value/font/anchor/baseline/bounds")
    inst = []
    for f in frames:
        for n in (f.get("instances") or []):
            inst.append(dict(n, frameId=f.get("id")))
    add("runtime_instance_count_5", len(inst) == 5, len(inst))
    bad_inst = []
    for fid, key, name, x, y, w, h, scale in EXPECTED_INSTANCES:
        a = next((n for n in inst if n.get("frameId") == fid and n.get("key") == key), None)
        ok = bool(a) and (a.get("type") == "INSTANCE" and a.get("mainComponentName") == name and a.get("mainComponentId") == comp_ids.get(key)
                          and near(a.get("x"), x, 0.002) and near(a.get("y"), y, 0.002) and near(a.get("width"), w, 0.002) and near(a.get("height"), h, 0.002)
                          and near(a.get("requestedWidth"), w, 0.002) and near(a.get("requestedHeight"), h, 0.002) and near(a.get("requestedScale"), scale, 1e-9))
        add("runtime_instance_" + fid + "_" + key, ok, "%s %s ref=%s %sx%s @(%s,%s) scale=%s" % (a.get("type"), a.get("nodeName"), a.get("mainComponentName"), a.get("width"), a.get("height"), a.get("x"), a.get("y"), a.get("requestedScale")) if a else "missing from runtime report")
        if not ok:
            bad_inst.append(fid + "/" + key)
    add("runtime_instances_all_match_spec", not bad_inst, bad_inst or "5 INSTANCE rows match COMPONENT ids and geometry")
    combos = [a for a in inst if a.get("key") == "master-combo"]
    add("runtime_two_master_combo_instances_share_master", len(combos) == 2 and combos[0].get("mainComponentId") == combos[1].get("mainComponentId") == comp_ids.get("master-combo"), comp_ids.get("master-combo"))
    add("runtime_master_mark_not_placed_in_spec", all(a.get("key") != "master-mark" for a in inst), "library-only auxiliary component")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate real Figma Desktop artifacts for #2705")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    record_path = ROOT / RECORD_REL
    if not record_path.exists():
        print("EVIDENCE NOT RECORDED: " + RECORD_REL + " is missing; no real Figma run has been claimed or checked.")
        return 2
    record = json.loads(record_path.read_text(encoding="utf-8"))
    runtime_rel = record.get("runtime_report") or "docs/checks/figma-real-run.json"
    runtime_path = ROOT / runtime_rel
    if not runtime_path.exists():
        print("EVIDENCE NOT RECORDED: " + runtime_rel + " is missing; copy the plugin success panel report first.")
        return 2
    manifest = read_json("figma/plugin/manifest.json")
    geometry = read_json("spec/geometry.json")
    code_raw = read_bytes("figma/plugin/code.js")
    code_lf = code_raw.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
    manifest_raw = read_bytes("figma/plugin/manifest.json")
    runtime_raw = runtime_path.read_bytes()
    report = json.loads(runtime_raw.decode("utf-8"))
    facts["runtime_report"] = {"path": runtime_rel, "sha256": sha256(runtime_raw), "bytes": len(runtime_raw), "generatedAt": report.get("generatedAt"), "finishedAt": report.get("finishedAt"), "fonts": report.get("fonts"), "summary": report.get("summary")}
    facts["plugin"] = {"manifest": "figma/plugin/manifest.json", "manifest_sha256": sha256(manifest_raw), "code": "figma/plugin/code.js", "code_sha256": sha256(code_lf), "code_bytes": len(code_raw)}

    add("record_schema", record.get("schema") == "clawhunt-2705-figma-artifacts/1", record.get("schema"))
    add("record_order_rework", record.get("order") == 2705 and record.get("rework") == 1, [record.get("order"), record.get("rework")])
    add("record_scope_is_real_figma_runtime", record.get("scope") == "figma_desktop_runtime_evidence", record.get("scope"))
    run = record.get("run") or {}
    add("run_is_figma_desktop", run.get("application") == "Figma Desktop" and bool(str(run.get("version") or "").strip()), "%s %s" % (run.get("application"), run.get("version")))
    add("run_platform_recorded", bool(str(run.get("platform") or "").strip()), run.get("platform"))
    add("run_executed_at_iso", iso(run.get("executed_at")) is not None, run.get("executed_at"))
    method = run.get("method") if isinstance(run.get("method"), list) else []
    method_text = " | ".join(str(x) for x in method).lower()
    add("run_method_import_manifest_run_plugin", "manifest" in method_text and ("run" in method_text or "运行" in method_text) and "2705" in method_text, method)
    add("run_method_save_local_copy", "save local copy" in method_text or "本地副本" in method_text, method)
    add("run_method_export_frames_pdf", "pdf" in method_text and ("export" in method_text or "导出" in method_text), method)
    not_used = run.get("not_used") if isinstance(run.get("not_used"), list) else []
    add("run_not_mcp_or_mock_execution", any("MCP" in str(x) for x in not_used) and any("mock" in str(x).lower() for x in not_used), not_used)
    add("run_manifest_id_matches", run.get("manifest_id") == manifest.get("id"), run.get("manifest_id"))
    plugin_record = record.get("plugin") or {}
    add("plugin_code_live_hash_matches_record", plugin_record.get("code_sha256") == sha256(code_lf) and plugin_record.get("code_bytes") == len(code_raw), facts["plugin"]["code_sha256"])
    add("plugin_manifest_live_hash_matches_record", plugin_record.get("manifest_sha256") == sha256(manifest_raw), facts["plugin"]["manifest_sha256"])
    mock = read_json("docs/checks/figma-plugin-mock.json")
    add("mock_report_green_and_bound_to_live_code", mock.get("ok") is True and mock.get("passed") == mock.get("total") and (mock.get("plugin") or {}).get("sha256") == sha256(code_lf), "%s/%s" % (mock.get("passed"), mock.get("total")))
    add("record_runtime_report_live_hash", (record.get("artifacts") or {}).get(runtime_rel, {}).get("sha256") == sha256(runtime_raw), sha256(runtime_raw))
    validate_runtime(report, geometry, manifest)

    artifacts = record.get("artifacts") or {}
    expected_artifacts = [runtime_rel, "figma/2705-logo-construction.fig", "spec/figma-page-01-logo-construction.pdf"] + REQUIRED_SCREENSHOTS
    for rel in expected_artifacts:
        add("artifact_recorded_" + rel, rel in artifacts and bool(artifacts[rel].get("sha256")), "recorded" if rel in artifacts else "missing from record")
    def verify_file(rel: str) -> bytes | None:
        path = ROOT / rel
        if not path.is_file():
            add("artifact_exists_" + rel, False, "missing")
            return None
        data = path.read_bytes()
        rec = artifacts.get(rel) or {}
        ok = rec.get("sha256") == sha256(data) and rec.get("bytes") == len(data)
        add("artifact_exists_bytes_sha256_" + rel, ok, "%s bytes sha256=%s" % (len(data), sha256(data)))
        return data

    # ---------------------------------------------------------------- .fig container
    fig_rel = "figma/2705-logo-construction.fig"
    fig_data = verify_file(fig_rel)
    if fig_data is not None:
        try:
            import io
            zf = zipfile.ZipFile(io.BytesIO(fig_data))
            bad = zf.testzip()
            names = zf.namelist()
            canvas = zf.read("canvas.fig")
            meta = json.loads(zf.read("meta.json").decode("utf-8"))
            thumb = zf.read("thumbnail.png")
            thumb_info = png_info(thumb)
            fig_meta = {"entries": names, "crc_ok": bad is None, "canvas_bytes": len(canvas), "canvas_magic": canvas[:8].decode("ascii", "replace"), "meta": meta, "thumbnail": thumb_info}
            facts["fig"] = fig_meta
            add("fig_is_valid_zip_with_required_entries", bad is None and all(n in names for n in ("canvas.fig", "meta.json", "thumbnail.png")), names)
            add("fig_canvas_is_fig_kiwi_binary", canvas[:8] == b"fig-kiwi" and len(canvas) > 1000, "%s %s bytes" % (canvas[:8].decode("ascii", "replace"), len(canvas)))
            add("fig_thumbnail_png_dimensions_positive", thumb_info["width"] > 0 and thumb_info["height"] > 0, thumb_info)
            exported = iso(meta.get("exported_at"))
            finished = iso(report.get("finishedAt"))
            add("fig_meta_exported_after_plugin_finished", exported is not None and finished is not None and (exported - finished).total_seconds() >= -5, "%s >= %s" % (meta.get("exported_at"), report.get("finishedAt")))
            add("fig_meta_document_name_recorded", bool(str(meta.get("file_name") or "").strip()) and (not run.get("document_name") or meta.get("file_name") == run.get("document_name")), meta.get("file_name"))
            add("fig_is_nontrivial_local_copy", len(fig_data) > 50000, len(fig_data))
        except Exception as err:
            add("fig_container_probe", False, "%s: %s" % (type(err).__name__, err))
            facts["fig"] = {"error": "%s: %s" % (type(err).__name__, err)}

    # ---------------------------------------------------------------- exported PDF
    pdf_rel = "spec/figma-page-01-logo-construction.pdf"
    pdf_data = verify_file(pdf_rel)
    if pdf_data is not None:
        try:
            pdf_pages, pdf_meta = pdf_probe(ROOT / pdf_rel)
            norm_pages = [norm_text(p) for p in pdf_pages]
            cjk_counts = [len(re.findall(r"[\u4e00-\u9fff]", p)) for p in pdf_pages]
            facts["pdf"] = {"metadata": pdf_meta, "pages": len(pdf_pages), "cjk_per_page": cjk_counts, "chars_per_page": [len(p) for p in pdf_pages], "page_text": pdf_pages}
            add("pdf_is_pdf_header", pdf_data[:5] == b"%PDF-", pdf_data[:8])
            add("pdf_exported_three_pages", len(pdf_pages) == 3, len(pdf_pages))
            meta_text = " ".join(str(v) for v in pdf_meta.values()).lower()
            add("pdf_metadata_identifies_figma", "figma" in meta_text, {k: v for k, v in pdf_meta.items() if k.lower() in ("creator", "producer", "/creator", "/producer", "title", "creationdate", "/creationdate")})
            req = [
                ["01构成网格", "Constructiongrid", "0.35X", "0.42X", "0.24X", "0.12X", "4.01X", "1.07X", "1X", "0X", "对齐", "网格单元"],
                ["02安全空间", "Clearspace", "四周最小留白0.5X", "0.5X", "1X", "5.01X", "留白以标志外接框为基准"],
                ["03最小尺寸", "Minimumsize", "印刷mm/屏幕px", "版式", "媒介", "最小宽度", "组合版", "纯图形版", "28mm", "10mm", "96px", "24px", "16px", "32px", "低于最小尺寸仅允许使用纯图形版", "小尺寸版5倍放大"],
            ]
            if len(norm_pages) == 3:
                for i, tokens in enumerate(req):
                    missing = [t for t in tokens if t not in norm_pages[i]]
                    cjk_ok = cjk_counts[i] >= (20 if i < 2 else 40)
                    add("pdf_page_%02d_has_labels_and_cjk_text" % (i + 1), not missing and cjk_ok, "missing=%s cjk=%d" % (missing, cjk_counts[i]))
                all_norm = norm_text("".join(pdf_pages))
                add("pdf_text_has_no_render_errors", not any(x in all_norm for x in ("undefined", "NaN", "[objectObject]", "[objectObject]")), "no undefined/NaN/object text")
            else:
                add("pdf_page_labels_probe", False, "PDF did not have exactly three pages")
        except Exception as err:
            add("pdf_probe", False, "%s: %s" % (type(err).__name__, err))
            facts["pdf"] = {"error": "%s: %s" % (type(err).__name__, err)}

    # ---------------------------------------------------------------- screenshots
    ss_record = record.get("screenshots") if isinstance(record.get("screenshots"), list) else []
    ss_paths = [s.get("path") for s in ss_record if isinstance(s, dict)]
    add("record_lists_four_required_screenshots", all(x in ss_paths for x in REQUIRED_SCREENSHOTS) and all(str(s.get("shows") or "").strip() for s in ss_record if isinstance(s, dict)), ss_paths)
    facts["screenshots"] = {}
    for rel in REQUIRED_SCREENSHOTS:
        data = verify_file(rel)
        if data is None:
            continue
        try:
            info = png_info(data)
            facts["screenshots"][rel] = {"sha256": sha256(data), "bytes": len(data), **info}
            add("screenshot_is_full_png_" + rel, info["width"] >= 1200 and info["height"] >= 700, "%sx%s bitDepth=%s colorType=%s" % (info["width"], info["height"], info["bitDepth"], info["colorType"]))
        except Exception as err:
            add("screenshot_png_probe_" + rel, False, "%s: %s" % (type(err).__name__, err))
    for rel in OPTIONAL_SCREENSHOTS:
        if rel in artifacts or (ROOT / rel).is_file():
            data = verify_file(rel)
            if data is not None:
                try:
                    info = png_info(data)
                    facts["screenshots"][rel] = {"sha256": sha256(data), "bytes": len(data), **info}
                    add("optional_screenshot_is_full_png_" + rel, info["width"] >= 1200 and info["height"] >= 700, "%sx%s" % (info["width"], info["height"]))
                except Exception as err:
                    add("optional_screenshot_png_probe_" + rel, False, "%s: %s" % (type(err).__name__, err))
    for rel, rec in artifacts.items():
        if rel not in expected_artifacts + OPTIONAL_SCREENSHOTS:
            add("unexpected_artifact_record_" + rel, False, "not part of this evidence set")

    failed = [c for c in checks if not c["pass"]]
    result = {
        "schema": "clawhunt-2705-figma-evidence/1",
        "scope": "figma_desktop_runtime_evidence",
        "ok": not failed, "total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed),
        "checks": checks, "facts": facts,
        "limitations": [
            "This script does not start or automate Figma; artifacts were produced by the operator in Figma Desktop.",
            "The .fig canvas.fig is validated as a fig-kiwi binary inside a valid Figma ZIP; its private binary schema is not decoded here. Structure is asserted by the raw run report copied from inside Figma and cross-checked against geometry.json.",
            "Screenshots are hash/size/PNG-header verified; their visible content is attributed in the operator record and can be reviewed by opening the files.",
            "The pre-existing spec/construct.pdf is the build.py vector reference and is not this Figma page export.",
        ],
    }
    out_path = ROOT / args.out
    if not args.no_write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("PASS  " if c["pass"] else "FAIL  ") + c["name"] + (("  (" + c["detail"] + ")") if c["detail"] else ""))
    print("")
    print("evidence checks: %d/%d passed, %d failed -> %s" % (len(checks) - len(failed), len(checks), len(failed), "PASS" if not failed else "FAIL"))
    if not args.no_write:
        print("report: " + args.out)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
