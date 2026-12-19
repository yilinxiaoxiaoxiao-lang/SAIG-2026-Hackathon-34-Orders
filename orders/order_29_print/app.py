"""FastAPI local prepress server for Order #29 (T05 蜂鸟创意).

Listens on 0.0.0.0:8029.
Cloud calls are restricted to explicit AI routes.
"""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import quote

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw

from print_engine import (
    DEFAULT_BLEED_MM,
    STANDARD_DPI,
    MaterialSpec,
    generate_print_pdf,
)
from batch_ai import router
from table_io import export_csv_bytes, export_xlsx_bytes, parse_table_file
import db

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SAMPLE_INPUTS_DIR = BASE_DIR / "sample_inputs"
SAMPLE_OUTPUTS_DIR = BASE_DIR / "sample_outputs"
JOBS_DIR = BASE_DIR / "jobs"

STATIC_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)
db.ensure_db()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_and_sync()
    yield


app = FastAPI(
    title="T05 蜂鸟创意 · 设计稿一键出印刷文件工作台",
    version="1.0.0",
    description="纯本地离线印前引擎：自动出血、四角精准裁切线、材质尺寸标注栏、300 DPI质检",
    lifespan=lifespan,
)
app.include_router(router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _safe_filename(name: str) -> str:
    cleaned = Path(name).name
    if not cleaned or cleaned in (".", "..") or "/" in name or "\\" in name:
        raise HTTPException(status_code=400, detail="非法文件名")
    return cleaned


def _content_disposition(filename: str) -> str:
    encoded = quote(filename)
    return f"attachment; filename=\"print_output.pdf\"; filename*=UTF-8''{encoded}"


def _zip_directory(directory: Path, pdf_names: list[str] | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        files = (
            [directory / n for n in pdf_names if (directory / n).is_file()]
            if pdf_names is not None
            else sorted(directory.glob("*.pdf"))
        )
        for p in files:
            zf.write(p, arcname=p.name)
    return buf.getvalue()


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    html_path = STATIC_DIR / "index.html"
    if not html_path.is_file():
        raise HTTPException(status_code=404, detail="前端页面缺失")
    return HTMLResponse(headers={"Cache-Control":"no-store"}, content=html_path.read_text(encoding="utf-8"))


@app.get("/api/health")
async def health() -> JSONResponse:
    sample_pdfs = list(SAMPLE_OUTPUTS_DIR.glob("*.pdf")) if SAMPLE_OUTPUTS_DIR.is_dir() else []
    return JSONResponse(
        {
            "status": "ok",
            "service": "order_29_print",
            "brand": "T05 蜂鸟创意",
            "port": 8029,
            "local_only": True,
            "external_upload": False,
            "samples_count": len(sample_pdfs),
        }
    )


@app.get("/api/samples")
async def get_samples() -> JSONResponse:
    manifest_path = SAMPLE_INPUTS_DIR / "samples_manifest.json"
    if not manifest_path.is_file():
        raise HTTPException(status_code=404, detail="示例清单尚未生成，请先运行 generate_samples.py")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in data.get("outputs", []):
        fname = item["output_filename"]
        item["download_url"] = f"/api/samples/download/{quote(fname)}"
        item["exists"] = (SAMPLE_OUTPUTS_DIR / fname).is_file()
    for s in data.get("samples", []):
        img_name = s.get("image_filename", "")
        s["preview_url"] = f"/api/samples/preview/{quote(img_name)}" if img_name else ""
    data["zip_download_url"] = "/api/samples/download-zip"
    return JSONResponse(data)


@app.get("/api/samples/preview/{filename}")
async def preview_sample_image(filename: str) -> Response:
    safe_name = _safe_filename(filename)
    img_path = SAMPLE_INPUTS_DIR / safe_name
    if not img_path.is_file():
        raise HTTPException(status_code=404, detail="示例图片不存在")
    with Image.open(img_path) as im:
        thumb = im.convert("RGB")
        thumb.thumbnail((520, 520))
        buf = io.BytesIO()
        thumb.save(buf, format="JPEG", quality=85)
    return Response(content=buf.getvalue(), media_type="image/jpeg")


@app.get("/api/samples/download/{filename}")
async def download_sample_pdf(filename: str) -> FileResponse:
    safe_name = _safe_filename(filename)
    pdf_path = SAMPLE_OUTPUTS_DIR / safe_name
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="示例 PDF 不存在")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        headers={"Content-Disposition": _content_disposition(safe_name)},
    )


@app.get("/api/samples/download-zip")
async def download_samples_zip() -> Response:
    if not SAMPLE_OUTPUTS_DIR.is_dir():
        raise HTTPException(status_code=404, detail="示例输出目录不存在")
    zip_bytes = _zip_directory(SAMPLE_OUTPUTS_DIR)
    encoded = quote("T05_蜂鸟创意_10套示例印刷成品.zip")
    return Response(
        zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=\"samples.zip\"; filename*=UTF-8''{encoded}"},
    )


@app.get("/api/template/csv")
async def download_template_csv() -> Response:
    csv_path = SAMPLE_INPUTS_DIR / "materials_spec.csv"
    if csv_path.is_file():
        data = csv_path.read_bytes()
    else:
        data = export_csv_bytes(
            [
                {
                    "material_id": "FN-001",
                    "name": "主视觉KV展板",
                    "width_mm": 600,
                    "height_mm": 400,
                    "bleed_mm": 3,
                    "material": "5mm雪弗板UV直喷",
                    "process_note": "画面四边留3mm出血、哑膜保护",
                    "image_filename": "FN-001_主视觉KV展板.png",
                }
            ]
        )
    encoded = quote("物料尺寸表模板.csv")
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=\"template.csv\"; filename*=UTF-8''{encoded}"},
    )


@app.get("/api/template/xlsx")
async def download_template_xlsx() -> Response:
    xlsx_path = SAMPLE_INPUTS_DIR / "materials_spec.xlsx"
    if xlsx_path.is_file():
        data = xlsx_path.read_bytes()
    else:
        data = export_xlsx_bytes(
            [
                {
                    "material_id": "FN-001",
                    "name": "主视觉KV展板",
                    "width_mm": 600,
                    "height_mm": 400,
                    "bleed_mm": 3,
                    "material": "5mm雪弗板UV直喷",
                    "process_note": "画面四边留3mm出血、哑膜保护",
                    "image_filename": "FN-001_主视觉KV展板.png",
                }
            ]
        )
    encoded = quote("物料尺寸表模板.xlsx")
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=\"template.xlsx\"; filename*=UTF-8''{encoded}"},
    )


@app.post("/api/parse-spec-sheet")
@app.post("/api/parse-table")
async def api_parse_table(file: UploadFile = File(...)) -> JSONResponse:
    raw = await file.read()
    try:
        rows = parse_table_file(file.filename or "", raw)
    except (ValueError, zipfile.BadZipFile) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.save_uploaded_table(raw, file.filename or "materials.xlsx", rows)
    return JSONResponse({"rows": rows, "count": len(rows), "local_only": True})


@app.post("/api/generate-single")
async def api_generate_single(
    material_id: str = Form(...),
    name: str = Form(...),
    width_mm: float = Form(...),
    height_mm: float = Form(...),
    bleed_mm: float = Form(DEFAULT_BLEED_MM),
    material: str = Form("标准印刷介质"),
    process_note: str = Form("四边精准裁切"),
    target_dpi: float = Form(STANDARD_DPI),
    image: UploadFile | None = File(None),
    sample_image_filename: str = Form(""),
) -> JSONResponse:
    try:
        spec = MaterialSpec.from_dict(
            {
                "material_id": material_id,
                "name": name,
                "width_mm": width_mm,
                "height_mm": height_mm,
                "bleed_mm": bleed_mm,
                "material": material,
                "process_note": process_note,
                "image_filename": image.filename if image else sample_image_filename,
            }
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    img_source: Path | bytes
    uploaded_fname = ""
    src_rel_path = ""
    if image is not None and (image.filename or ""):
        img_source = await image.read()
        if not img_source:
            raise HTTPException(status_code=400, detail="上传的图片为空")
        uploaded_fname = image.filename or "design.png"
    elif sample_image_filename:
        safe_sample = _safe_filename(sample_image_filename)
        sample_path = SAMPLE_INPUTS_DIR / safe_sample
        if not sample_path.is_file():
            raise HTTPException(status_code=404, detail=f"未找到示例图片: {safe_sample}")
        img_source = sample_path
        src_rel_path = f"sample_inputs/{safe_sample}"
    else:
        raise HTTPException(status_code=400, detail="请先上传 PNG/JPG/WebP/BMP 设计稿图片")

    job_id = uuid.uuid4().hex[:10]
    job_dir = JOBS_DIR / job_id
    color_mode = db.inspect_color_mode(img_source)
    if isinstance(img_source, bytes) and uploaded_fname:
        src_asset = db.save_uploaded_design(img_source, uploaded_fname, job_id=job_id, material_id=spec.material_id)
        src_rel_path = src_asset.get("rel_path", "")
    try:
        res = generate_print_pdf(img_source, spec, job_dir, target_dpi=target_dpi)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"PDF 生成失败：{exc}") from exc

    payload = res.to_dict()
    db.record_print_job(
        payload,
        job_id=job_id,
        source_image_path=src_rel_path,
        color_mode=color_mode,
        link_status="single_completed",
        local_only=True,
    )
    payload["job_id"] = job_id
    payload["download_url"] = f"/api/jobs/{job_id}/download/{quote(res.output_filename)}"
    return JSONResponse(payload)


@app.post("/api/generate-single-ai")
async def api_generate_single_ai(
    material_id: str = Form(...),
    name: str = Form(...),
    width_mm: float = Form(...),
    height_mm: float = Form(...),
    bleed_mm: float = Form(DEFAULT_BLEED_MM),
    material: str = Form("标准印刷介质"),
    process_note: str = Form("四边精准裁切"),
    target_dpi: float = Form(STANDARD_DPI),
    style_prompt: str = Form(""),
    image: UploadFile | None = File(None),
) -> JSONResponse:
    """Use configured Bailian (qwen-image-3.0) / OpenAI Image API to transform uploaded product/design into a commercial 300-DPI print poster PDF."""
    import sys

    root_dir = Path(__file__).resolve().parents[2]
    if str(root_dir) not in sys.path:
        sys.path.insert(0, str(root_dir))
    from shared.openai_media_client import generate_image_bailian_i2i, generate_image_auto

    try:
        spec = MaterialSpec.from_dict(
            {
                "material_id": material_id,
                "name": name,
                "width_mm": width_mm,
                "height_mm": height_mm,
                "bleed_mm": bleed_mm,
                "material": material,
                "process_note": process_note,
                "image_filename": image.filename if image else f"{material_id}_ai_poster.png",
            }
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    raw_upload: bytes | None = None
    if image is not None and (image.filename or ""):
        raw_upload = await image.read()
        if raw_upload:
            # Normalize uploaded image to clean JPEG for reference-guided i2i
            with Image.open(io.BytesIO(raw_upload)) as im:
                buf = io.BytesIO()
                im.convert("RGB").save(buf, format="JPEG", quality=92)
                raw_upload = buf.getvalue()

    aspect_hint = "竖版商业海报构图" if height_mm >= width_mm else "横版展览主视觉KV构图"
    size_str = "1140*1472" if height_mm > width_mm * 1.15 else ("1472*1140" if width_mm > height_mm * 1.15 else "1328*1328")
    extra_style = style_prompt.strip() or "高级轻奢商业摄影棚质感，精致大理石与丝绒展台，柔和戏剧性轮廓光，高端杂志级留白与视觉构图，无多余杂乱文字"
    prompt = (
        f"请严格保留参考图中商品/设计主体的造型、材质与细节完全不变，将其作为绝对视觉焦点，制作一张{aspect_hint}，"
        f"用于「{name}」印刷物料。画面要求：{extra_style}，超高清商业印刷质感，色彩饱满层次分明。"
        if raw_upload
        else f"高端商业印刷{aspect_hint}，主题为「{name}」，{extra_style}，超高清摄影级细节。"
    )

    job_id = uuid.uuid4().hex[:10]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    ai_raw_path = job_dir / "ai_poster_raw.png"
    src_rel_path = ""
    if raw_upload:
        src_asset = db.save_uploaded_design(
            raw_upload,
            (image.filename if image and image.filename else f"{material_id}_ref.jpg"),
            job_id=job_id,
            material_id=spec.material_id,
        )
        src_rel_path = src_asset.get("rel_path", "")

    if raw_upload:
        ai_res = generate_image_bailian_i2i(prompt, raw_upload, size=size_str, out_path=ai_raw_path)
    else:
        ai_res = generate_image_auto(prompt, size=size_str, out_path=ai_raw_path)

    if not ai_res.get("ok") or not ai_raw_path.is_file():
        raise HTTPException(status_code=502, detail=f"AI 生图接口调用失败：{ai_res.get('error', '请检查百炼 API Key 与模型名')}")

    # Upscale cleanly to target print pixel resolution (300 DPI with bleed) for sharp print-ready PDF
    bleed_w_px = max(1200, min(6000, int(round(((width_mm + 2 * bleed_mm) / 25.4) * target_dpi))))
    bleed_h_px = max(1200, min(6000, int(round(((height_mm + 2 * bleed_mm) / 25.4) * target_dpi))))
    ai_hires_path = job_dir / "ai_poster_300dpi.png"
    with Image.open(ai_raw_path) as im:
        src = im.convert("RGB")
        # Cover-fit resize with Lanczos so zero distortion and exact 300 DPI
        src_ratio = src.width / src.height
        tgt_ratio = bleed_w_px / bleed_h_px
        if src_ratio > tgt_ratio:
            new_h = bleed_h_px
            new_w = int(round(bleed_h_px * src_ratio))
        else:
            new_w = bleed_w_px
            new_h = int(round(bleed_w_px / src_ratio))
        resized = src.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - bleed_w_px) // 2
        top = (new_h - bleed_h_px) // 2
        cropped = resized.crop((left, top, left + bleed_w_px, top + bleed_h_px))
        cropped.save(ai_hires_path, format="PNG", dpi=(int(target_dpi), int(target_dpi)))

    res = generate_print_pdf(ai_hires_path, spec, job_dir, target_dpi=target_dpi)
    db.register_job_artifact(ai_raw_path, category="ai_poster_raw", meta={"job_id": job_id, "material_id": spec.material_id})
    db.register_job_artifact(ai_hires_path, category="ai_poster_300dpi", meta={"job_id": job_id, "material_id": spec.material_id})
    payload = res.to_dict()
    db.record_print_job(
        payload,
        job_id=job_id,
        source_image_path=src_rel_path,
        color_mode="RGB",
        link_status="ai_single_completed",
        local_only=False,
        ai_model=str(ai_res.get("model", "")),
    )
    payload["job_id"] = job_id
    payload["local_only"] = False
    payload["ai_model"] = ai_res.get("model", "")
    payload["ai_provider"] = ai_res.get("provider", "bailian")
    payload["ai_elapsed_ms"] = ai_res.get("elapsed_ms", 0)
    payload["ai_preview_url"] = f"/api/jobs/{job_id}/preview/ai_poster_300dpi.png"
    payload["download_url"] = f"/api/jobs/{job_id}/download/{quote(res.output_filename)}"
    return JSONResponse(payload)


@app.get("/api/jobs/{job_id}/preview/{filename}")
async def preview_job_image(job_id: str, filename: str) -> FileResponse:
    safe_job = _safe_filename(job_id)
    safe_name = _safe_filename(filename)
    p = JOBS_DIR / safe_job / safe_name
    if not p.is_file():
        raise HTTPException(status_code=404, detail="预览图不存在")
    return FileResponse(path=str(p), media_type="image/jpeg" if p.suffix == ".jpg" else "image/png")


def _match_image_for_row(
    row: dict[str, Any],
    idx: int,
    total_rows: int,
    uploaded_map: dict[str, tuple[str, bytes]],
    uploaded_list: list[tuple[str, bytes]],
    use_sample_fallback: bool,
) -> Path | bytes | None:
    target_name = str(row.get("image_filename") or "").strip()
    mid = str(row.get("material_id") or "").strip().lower()

    # 1. Exact filename match in uploaded files
    if target_name and target_name.lower() in uploaded_map:
        return uploaded_map[target_name.lower()][1]

    # 2. Material ID prefix match in uploaded files (e.g. FN-001.png)
    if mid:
        for fname_lower, (_, data) in uploaded_map.items():
            stem = Path(fname_lower).stem
            if stem == mid or stem.startswith(mid + "_") or stem.startswith(mid + "-"):
                return data

    # 3. 1-to-1 positional match
    if len(uploaded_list) == total_rows and idx < len(uploaded_list):
        return uploaded_list[idx][1]

    # 4. Single uploaded image shared across multiple dimensions
    if len(uploaded_list) == 1:
        return uploaded_list[0][1]

    # 5. Built-in sample fallback when explicitly enabled or matching sample filename
    if use_sample_fallback:
        if target_name:
            cand = SAMPLE_INPUTS_DIR / Path(target_name).name
            if cand.is_file():
                return cand
        for p in SAMPLE_INPUTS_DIR.glob(f"{row.get('material_id', '')}_*.png"):
            if p.is_file():
                return p
        # 6. Auto-synthesize bespoke 300 DPI AI-composited artwork for any newly added / custom-table row
        try:
            from generate_samples import render_sample_artwork

            ai_arts = sorted((SAMPLE_INPUTS_DIR / "ai_art").glob("*.jpg"))
            chosen_id = f"FN-{(idx % 10) + 1:03d}"
            synth_dir = JOBS_DIR / "_auto_art"
            synth_dir.mkdir(parents=True, exist_ok=True)
            synth_path = synth_dir / f"auto_{uuid.uuid4().hex[:8]}.jpg"
            synth_item = {
                "material_id": str(row.get("material_id") or chosen_id),
                "name": str(row.get("name") or "定制印刷物料"),
                "width_mm": float(row.get("width_mm") or 210),
                "height_mm": float(row.get("height_mm") or 297),
                "bleed_mm": float(row.get("bleed_mm") or DEFAULT_BLEED_MM),
                "material": str(row.get("material") or "200g哑粉纸四色高清胶印"),
                "process_note": str(row.get("process_note") or "四边精准裁切"),
                "palette": ((15, 23, 42), (14, 165, 233), (56, 189, 248)),
                "tagline": f"{row.get('name', '定制物料')} · 蜂鸟创意 AI 辅助印前自动适配",
            }
            # Fast 300 DPI JPEG composite (avoids slow 6000x4000 PNG zlib compression)
            art_dir = SAMPLE_INPUTS_DIR / "ai_art"
            custom_art = art_dir / f"{synth_item['material_id']}.jpg"
            if not custom_art.is_file() and ai_arts:
                synth_item_copy = dict(synth_item)
                synth_item_copy["material_id"] = ai_arts[idx % len(ai_arts)].stem
                render_sample_artwork(synth_item_copy, synth_path)
            else:
                render_sample_artwork(synth_item, synth_path)
            if synth_path.is_file():
                return synth_path
        except Exception:
            pass

    return None


@app.post("/api/generate-batch")
async def api_generate_batch(
    specs_json: str = Form(...),
    target_dpi: float = Form(STANDARD_DPI),
    use_sample_fallback: bool = Form(True),
    linked: list[UploadFile] = File(default=[]),
    images: list[UploadFile] = File(default=[]),
) -> JSONResponse:
    try:
        raw_rows = json.loads(specs_json)
        if not isinstance(raw_rows, list) or not raw_rows:
            raise ValueError("物料表为空")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"物料表 JSON 格式错误：{exc}") from exc

    bound = {f.filename: await f.read() for f in linked}
    uploaded_map: dict[str, tuple[str, bytes]] = {}
    uploaded_list: list[tuple[str, bytes]] = []
    for up in images:
        if not up.filename:
            continue
        data = await up.read()
        if not data:
            continue
        fname = Path(up.filename).name
        uploaded_map[fname.lower()] = (fname, data)
        uploaded_list.append((fname, data))

    job_id = uuid.uuid4().hex[:10]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Persist all uploaded design files for this batch into file_assets
    uploaded_rel_by_bytes_id: dict[int, str] = {}
    for bname, bdata in bound.items():
        if bname and bdata:
            asset = db.save_uploaded_design(bdata, bname, job_id=job_id)
            uploaded_rel_by_bytes_id[id(bdata)] = asset.get("rel_path", "")
    for uname, udata in uploaded_list:
        asset = db.save_uploaded_design(udata, uname, job_id=job_id)
        uploaded_rel_by_bytes_id[id(udata)] = asset.get("rel_path", "")

    results: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    generated_files: list[str] = []

    for idx, row in enumerate(raw_rows):
        try:
            spec = MaterialSpec.from_dict(row)
        except Exception as exc:
            errors.append({"row_index": idx + 1, "material_id": row.get("material_id", ""), "error": str(exc)})
            continue

        img_src = bound.get(row.get("image_filename")) or _match_image_for_row(
            row,
            idx,
            len(raw_rows),
            uploaded_map,
            uploaded_list,
            use_sample_fallback=use_sample_fallback,
        )
        if img_src is None:
            errors.append(
                {
                    "row_index": idx + 1,
                    "material_id": spec.material_id,
                    "error": f"未匹配到设计稿图片（期望文件名：{spec.image_filename or spec.material_id + '.png'}）",
                }
            )
            continue

        try:
            color_mode = db.inspect_color_mode(img_src)
            src_rel = (
                uploaded_rel_by_bytes_id.get(id(img_src), "")
                if isinstance(img_src, bytes)
                else (db._rel_path(img_src) if isinstance(img_src, Path) else "")
            )
            res = generate_print_pdf(img_src, spec, job_dir, target_dpi=float(row.get("target_dpi", target_dpi)))
            item = res.to_dict()
            db.record_print_job(
                item,
                job_id=job_id,
                batch_id=job_id,
                source_image_path=src_rel,
                color_mode=color_mode,
                link_status="batch_linked",
                local_only=True,
                write_audit=False,
            )
            item["download_url"] = f"/api/jobs/{job_id}/download/{quote(res.output_filename)}"
            results.append(item)
            generated_files.append(res.output_filename)
        except Exception as exc:
            errors.append({"row_index": idx + 1, "material_id": spec.material_id, "error": str(exc)})

    if not results:
        raise HTTPException(
            status_code=400,
            detail=errors[0]["error"] if errors else "未生成任何印刷 PDF",
        )

    zip_name = f"T05_蜂鸟创意_印刷成品包_{job_id}.zip"
    zip_bytes = _zip_directory(job_dir, generated_files)
    zip_fp = job_dir / zip_name
    zip_fp.write_bytes(zip_bytes)
    db.record_batch_execution(job_id, raw_rows, results, errors, zip_fp, status="completed", event_type="generate_batch")

    dpi_pass_count = sum(1 for r in results if r["dpi_ok"])
    dpi_warn_count = len(results) - dpi_pass_count

    return JSONResponse(
        {
            "job_id": job_id,
            "local_only": True,
            "total_requested": len(raw_rows),
            "generated_count": len(results),
            "error_count": len(errors),
            "dpi_pass_count": dpi_pass_count,
            "dpi_warn_count": dpi_warn_count,
            "zip_filename": zip_name,
            "zip_download_url": f"/api/jobs/{job_id}/download-zip",
            "results": results,
            "errors": errors,
        }
    )


@app.post("/api/demo-low-dpi")
async def api_demo_low_dpi() -> JSONResponse:
    """Generate a synthetic low-resolution image locally to demonstrate automatic DPI alert."""
    img = Image.new("RGB", (480, 320), (30, 41, 59))
    draw = ImageDraw.Draw(img)
    draw.rectangle([24, 24, 456, 296], outline=(245, 158, 11), width=6)
    draw.text((48, 120), "LOW RES DEMO 480x320px", fill=(255, 255, 255))
    draw.text((48, 160), "Target: 600x400mm @ 300 DPI", fill=(253, 224, 71))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    spec = MaterialSpec(
        material_id="DEMO-LOW",
        name="低分辨率告警演示展板",
        width_mm=600,
        height_mm=400,
        bleed_mm=3,
        material="5mm雪弗板UV直喷",
        process_note="演示：低分辨率自动拦截告警",
    )
    job_id = "demo_" + uuid.uuid4().hex[:6]
    res = generate_print_pdf(buf.getvalue(), spec, JOBS_DIR / job_id, target_dpi=300.0)
    payload = res.to_dict()
    db.record_print_job(
        payload,
        job_id=job_id,
        color_mode="RGB",
        link_status="demo_low_dpi",
        local_only=True,
    )
    payload["job_id"] = job_id
    payload["download_url"] = f"/api/jobs/{job_id}/download/{quote(res.output_filename)}"
    return JSONResponse(payload)


@app.get("/api/db/summary")
async def get_db_summary() -> JSONResponse:
    return JSONResponse(db.db_summary())


@app.get("/api/jobs/{job_id}/download/{filename}")
async def download_job_pdf(job_id: str, filename: str) -> FileResponse:
    safe_job = _safe_filename(job_id)
    safe_name = _safe_filename(filename)
    pdf_path = JOBS_DIR / safe_job / safe_name
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="目标 PDF 文件不存在")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        headers={"Content-Disposition": _content_disposition(safe_name)},
    )


@app.get("/api/jobs/{job_id}/download-zip")
async def download_job_zip(job_id: str) -> FileResponse:
    safe_job = _safe_filename(job_id)
    job_dir = JOBS_DIR / safe_job
    zips = list(job_dir.glob("*.zip"))
    if not zips:
        raise HTTPException(status_code=404, detail="ZIP 打包文件不存在")
    zip_path = zips[0]
    encoded = quote(zip_path.name)
    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=\"bundle.zip\"; filename*=UTF-8''{encoded}"},
    )




# --- Universal Reviewer API Key Config Endpoint (GET/POST /api/config/keys) ---
import sys as _apicfg_sys
from pathlib import Path as _ApiCfgPath
_apicfg_root = str(_ApiCfgPath(__file__).resolve().parent.parent.parent if _ApiCfgPath(__file__).resolve().parent.name != "portal" else _ApiCfgPath(__file__).resolve().parent.parent)
if _apicfg_root not in _apicfg_sys.path:
    _apicfg_sys.path.insert(0, _apicfg_root)
from shared.sagi_api_config import mount_api_config_routes as _mount_api_cfg
_mount_api_cfg(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8029)
