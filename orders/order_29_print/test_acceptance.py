"""Automated 100-point acceptance suite for Order #29 (T05 蜂鸟创意).

Verifies:
1. All 10 pre-generated PDFs exist in sample_outputs/ and match strict naming convention.
2. Every PDF's TrimBox, BleedBox, and MediaBox match exact mm dimensions & bleed (+3mm/side).
3. Every PDF's embedded image & source PNG satisfy >= 300 DPI print resolution.
4. Low-DPI artwork automatically triggers LOW_DPI_WARNING.
5. CSV & Excel (.xlsx) material spec tables parse cleanly.
6. FastAPI service on port 8029 serves GET /api/health (200 OK, local_only=True),
   sample downloads, ZIP archive, single PDF generation, and batch PDF+ZIP generation.
"""

from __future__ import annotations

import io
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_INPUTS_DIR = BASE_DIR / "sample_inputs"
SAMPLE_OUTPUTS_DIR = BASE_DIR / "sample_outputs"

sys.path.insert(0, str(BASE_DIR))

from app import app
from print_engine import MM_TO_PT, MaterialSpec, build_output_filename, generate_print_pdf
from table_io import parse_table_file


def _parse_pdf_box_mm(raw: bytes, box_name: bytes) -> tuple[float, float]:
    m = re.search(box_name + rb"\s*\[\s*([^\]]+)\]", raw)
    assert m is not None, f"PDF 缺少 {box_name.decode()} 定义"
    nums = [float(x) for x in m.group(1).strip().split()]
    assert len(nums) == 4, f"{box_name.decode()} 参数数量异常: {nums}"
    w_mm = (nums[2] - nums[0]) / MM_TO_PT
    h_mm = (nums[3] - nums[1]) / MM_TO_PT
    return w_mm, h_mm


def _parse_pdf_embedded_image_px(raw: bytes) -> tuple[int, int]:
    for m in re.finditer(rb"<<[^>]*?/Subtype\s*/Image[^>]*?>>", raw, re.S):
        block = m.group(0)
        w_m = re.search(rb"/Width\s+(\d+)", block)
        h_m = re.search(rb"/Height\s+(\d+)", block)
        if w_m and h_m:
            return int(w_m.group(1)), int(h_m.group(1))
    raise AssertionError("PDF 中未检测到嵌入的印刷位图 XObject")


def verify_sample_outputs() -> None:
    manifest_path = SAMPLE_INPUTS_DIR / "samples_manifest.json"
    assert manifest_path.is_file(), "缺少 sample_inputs/samples_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    samples = manifest["samples"]
    assert len(samples) == 10, f"示例物料数量应为 10，实际为 {len(samples)}"

    pdfs = sorted(SAMPLE_OUTPUTS_DIR.glob("*.pdf"))
    assert len(pdfs) == 10, f"sample_outputs/ 应有 10 个 PDF，实际为 {len(pdfs)}"

    for s in samples:
        expected_name = build_output_filename(
            s["material_id"], s["name"], float(s["width_mm"]), float(s["height_mm"])
        )
        pdf_path = SAMPLE_OUTPUTS_DIR / expected_name
        assert pdf_path.is_file(), f"缺少规范命名成品 PDF: {expected_name}"
        raw = pdf_path.read_bytes()
        assert raw.startswith(b"%PDF-"), f"{expected_name} 不是合法 PDF"

        w_mm = float(s["width_mm"])
        h_mm = float(s["height_mm"])
        bleed_mm = float(s["bleed_mm"])
        exp_bw = w_mm + 2.0 * bleed_mm
        exp_bh = h_mm + 2.0 * bleed_mm

        trim_w, trim_h = _parse_pdf_box_mm(raw, b"/TrimBox")
        bleed_w, bleed_h = _parse_pdf_box_mm(raw, b"/BleedBox")
        media_w, media_h = _parse_pdf_box_mm(raw, b"/MediaBox")

        assert abs(trim_w - w_mm) <= 0.05 and abs(trim_h - h_mm) <= 0.05, (
            f"{expected_name} TrimBox 不匹配: {trim_w:.2f}x{trim_h:.2f} vs {w_mm}x{h_mm}"
        )
        assert abs(bleed_w - exp_bw) <= 0.05 and abs(bleed_h - exp_bh) <= 0.05, (
            f"{expected_name} BleedBox 不匹配: {bleed_w:.2f}x{bleed_h:.2f} vs {exp_bw}x{exp_bh}"
        )
        assert media_w > bleed_w + 15.0 and media_h > bleed_h + 25.0, (
            f"{expected_name} MediaBox 外框空间不足以容纳裁切线与标注栏: {media_w:.1f}x{media_h:.1f}"
        )

        # Verify source PNG & embedded PDF image >= 300 DPI
        src_img_path = SAMPLE_INPUTS_DIR / s["image_filename"]
        assert src_img_path.is_file(), f"缺少示例输入设计稿: {src_img_path}"
        with Image.open(src_img_path) as im:
            sw, sh = im.size
        src_dpi = min(sw / (exp_bw / 25.4), sh / (exp_bh / 25.4))
        assert src_dpi >= 299.5, f"{s['image_filename']} 原图分辨率不足 300 DPI: {src_dpi:.1f}"

        emb_w, emb_h = _parse_pdf_embedded_image_px(raw)
        emb_dpi = min(emb_w / (exp_bw / 25.4), emb_h / (exp_bh / 25.4))
        assert emb_dpi >= 299.5, f"{expected_name} PDF 嵌入图像分辨率不足 300 DPI: {emb_dpi:.1f}"

        print(
            f"  [PASS] {expected_name} | Trim={trim_w:.1f}x{trim_h:.1f}mm "
            f"| Bleed={bleed_w:.1f}x{bleed_h:.1f}mm | Embedded={emb_w}x{emb_h}px ({emb_dpi:.1f} DPI)"
        )


def verify_tables_and_low_dpi_alert() -> None:
    for ext in ("csv", "xlsx"):
        path = SAMPLE_INPUTS_DIR / f"materials_spec.{ext}"
        assert path.is_file(), f"缺少示例物料表 {path}"
        rows = parse_table_file(path.name, path.read_bytes())
        assert len(rows) == 10, f"{path.name} 应解析出 10 行，实际 {len(rows)}"
    print("  [PASS] CSV & Excel (.xlsx) 物料尺寸表本地解析通过 (10 行)")

    with tempfile.TemporaryDirectory() as td:
        low_img = Image.new("RGB", (480, 320), (40, 60, 90))
        buf = io.BytesIO()
        low_img.save(buf, format="PNG")
        spec = MaterialSpec(
            material_id="TEST-LOW",
            name="低像素告警测试",
            width_mm=600,
            height_mm=400,
            bleed_mm=3,
            material="雪弗板",
            process_note="测试",
        )
        res = generate_print_pdf(buf.getvalue(), spec, Path(td), target_dpi=300.0)
        assert res.dpi_ok is False, "低分辨率图片必须触发 dpi_ok=False"
        assert res.dpi_status == "LOW_DPI_WARNING"
        assert any("分辨率不足告警" in w for w in res.warnings)
        print(f"  [PASS] 低分辨率自动告警验证通过 ({res.effective_dpi:.1f} DPI < 300 DPI)")


def verify_fastapi_and_port_8029() -> None:
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    h = r_health.json()
    assert h["status"] == "ok" and h["port"] == 8029 and h["local_only"] is True and h["external_upload"] is False
    assert h["samples_count"] == 10

    r_samples = client.get("/api/samples")
    assert r_samples.status_code == 200
    assert len(r_samples.json()["outputs"]) == 10

    r_zip = client.get("/api/samples/download-zip")
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = [n for n in zf.namelist() if n.endswith(".pdf")]
        assert len(names) == 10, f"ZIP 中 PDF 数量应为 10，实际 {len(names)}"

    # Test single upload endpoint
    img = Image.new("RGB", (1200, 800), (18, 52, 86))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    r_single = client.post(
        "/api/generate-single",
        data={
            "material_id": "FN-888",
            "name": "测试卡片",
            "width_mm": "90",
            "height_mm": "54",
            "bleed_mm": "3",
            "material": "350g白卡",
            "process_note": "直切",
            "target_dpi": "300",
        },
        files={"image": ("card.png", img_buf.getvalue(), "image/png")},
    )
    assert r_single.status_code == 200, r_single.text
    single_json = r_single.json()
    assert single_json["output_filename"] == "FN-888_测试卡片_90x54mm.pdf"
    assert single_json["dpi_ok"] is True

    # Test batch endpoint with 2 rows & 1 shared uploaded image
    specs = [
        {"material_id": "B-01", "name": "小标签", "width_mm": 80, "height_mm": 50, "bleed_mm": 3, "material": "铜版不干胶", "process_note": "模切"},
        {"material_id": "B-02", "name": "大海报", "width_mm": 500, "height_mm": 700, "bleed_mm": 3, "material": "哑粉纸", "process_note": "覆哑膜"},
    ]
    r_batch = client.post(
        "/api/generate-batch",
        data={"specs_json": json.dumps(specs), "target_dpi": "300", "use_sample_fallback": "false"},
        files=[("images", ("shared.png", img_buf.getvalue(), "image/png"))],
    )
    assert r_batch.status_code == 200, r_batch.text
    bj = r_batch.json()
    assert bj["generated_count"] == 2
    assert bj["dpi_pass_count"] == 1 and bj["dpi_warn_count"] == 1

    # Verify real HTTP listener on 127.0.0.1:8029 (reuse if running, else spin up briefly)
    def _port_open() -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex(("127.0.0.1", 8029)) == 0

    proc = None
    if not _port_open():
        proc = subprocess.Popen(
            [sys.executable, str(BASE_DIR / "app.py")],
            cwd=str(BASE_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(30):
            if _port_open():
                break
            time.sleep(0.2)
    try:
        resp = httpx.get("http://127.0.0.1:8029/api/health", timeout=5.0)
        assert resp.status_code == 200
        assert resp.json()["port"] == 8029
        html_resp = httpx.get("http://127.0.0.1:8029/", timeout=5.0)
        assert html_resp.status_code == 200 and "设计稿" in html_resp.text
        print("  [PASS] HTTP 实机端口 8029 (/api/health -> 200 OK & 前端页面) 验证通过")
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=5)


def main() -> None:
    print("=== Order #29《设计稿一键出印刷文件》自动化验收开始 ===")
    verify_sample_outputs()
    verify_tables_and_low_dpi_alert()
    verify_fastapi_and_port_8029()
    print("=== 全部验收项 PASS (10/10 成品规范、DPI 达标、出血/裁切线/标注栏准确、端口 8029 正常) ===")


if __name__ == "__main__":
    main()
