"""Explicit, opt-in cloud generation. Bound artwork stays on the print server."""
import io
import json
import math
import sys
import uuid
import zipfile
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps

from print_engine import MaterialSpec, build_output_filename, generate_print_pdf
import db

ROOT = Path(__file__).resolve().parent
MODEL = "wan2.7-image"
router = APIRouter()


@router.get("/api/demo-excels/{key}")
def demo_excel(key: str):
    if key not in ("A", "B"):
        raise HTTPException(404, "未找到演示表")
    path = next((ROOT / "demo_excels").glob(f"演示物料表_{key}_*.xlsx"), None)
    if not path:
        raise HTTPException(404, "演示表缺失")
    return FileResponse(path, filename=path.name)


def make_art(spec, path):
    root = str(ROOT.parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from shared.openai_media_client import generate_image_bailian

    ratio = spec.width_mm / spec.height_mm
    size = "1472*1140" if ratio > 1.15 else "1140*1472" if ratio < .87 else "1328*1328"
    prompt = (f"为「{spec.name}」设计商业印刷平面主视觉，材质{spec.material}，"
              f"净尺寸{spec.width_mm}×{spec.height_mm}毫米。精致现代的品牌视觉，层次分明，"
              "主体居中，边缘延伸满版背景，留足裁切安全区。只输出平面原稿，无样机、边框、水印或尺寸线。")
    result = generate_image_bailian(prompt, model=MODEL, size=size, out_path=path, timeout=150)
    if not result.get("ok") or not path.is_file():
        raise RuntimeError(result.get("error") or "百炼未返回图片")


def render(source, pixels, dpi, spec, folder, index):
    preview = folder / f"preview_{index}.jpg"
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original)
        if image.has_transparency_data:
            rgba = image.convert("RGBA")
            image = Image.new("RGB", rgba.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
        fitted = ImageOps.fit(image.convert("RGB"), pixels, Image.Resampling.LANCZOS)
        enlarged = any(a < b for a, b in zip(image.size, pixels))
    buffer = io.BytesIO()
    fitted.save(buffer, "JPEG", quality=97, subsampling=0)
    fitted.thumbnail((420, 420))
    fitted.save(preview, quality=90)
    return generate_print_pdf(buffer.getvalue(), spec, folder, target_dpi=dpi), preview.name, enlarged


@router.post("/api/batch-ai-generate")
def batch_ai_generate(specs_json: str = Form(...), images: list[UploadFile] = File(default=[])):
    uploads = {f.filename.lower(): f for f in images if f.filename}
    plans, names = [], set()
    try:
        rows = json.loads(specs_json)
        if not isinstance(rows, list) or not rows:
            raise ValueError("请至少选择一行物料")
        for i, row in enumerate(rows, 1):
            spec = MaterialSpec.from_dict(row)
            dpi = float(row.get("target_dpi", row.get("dpi", 300)))
            if not 1 <= dpi <= 2400:
                raise ValueError("DPI 须在 1–2400 范围内")
            pixels = tuple(math.ceil((n + 2 * spec.bleed_mm) * dpi / 25.4)
                           for n in (spec.width_mm, spec.height_mm))
            if math.prod(pixels) > 100_000_000:
                raise ValueError("单张超过一亿像素，请调整尺寸或 DPI")
            name = build_output_filename(spec.material_id, spec.name, spec.width_mm, spec.height_mm).lower()
            if name in names:
                raise ValueError("成品重名，请修改编号")
            names.add(name)
            upload = uploads.get(spec.image_filename.lower())
            if not upload:
                mid = spec.material_id.lower()
                upload = next((f for k, f in uploads.items() if Path(k).stem == mid
                               or Path(k).stem.startswith((mid + "_", mid + "-"))), None)
            if not upload and spec.image_filename:
                # Only exact, known sample artwork can be resolved from disk.
                sample = next((p for p in (ROOT / "sample_inputs").glob("FN-*.png")
                               if p.name == spec.image_filename), None)
                if sample:
                    upload = UploadFile(file=io.BytesIO(sample.read_bytes()), filename=sample.name)
            if spec.image_filename and not upload:
                raise ValueError("未找到绑定图片，请上传对应文件或清空设计稿文件名")
            if upload:
                upload.file.seek(0)
                with Image.open(upload.file) as im:
                    im.verify()
            plans.append((spec, dpi, pixels, upload))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError) as exc:
        raise HTTPException(400, f"物料表校验失败（第 {len(plans)+1} 行）：{exc}") from exc

    job = uuid.uuid4().hex
    folder = ROOT / "jobs" / job
    folder.mkdir(parents=True)
    base = f"/api/jobs/{job}"
    results, errors = [], []
    for index, (spec, dpi, pixels, upload) in enumerate(plans, 1):
        try:
            src_rel = ""
            if upload:
                upload.file.seek(0)
                raw_up = upload.file.read()
                if raw_up:
                    up_asset = db.save_uploaded_design(raw_up, upload.filename or f"{spec.material_id}.png", job_id=job, material_id=spec.material_id)
                    src_rel = up_asset.get("rel_path", "")
                upload.file.seek(0)
                source = upload.file
            else:
                source = folder / f"art_{index}.png"
                make_art(spec, source)
                art_asset = db.register_job_artifact(source, category="job_artwork_png", meta={"job_id": job, "material_id": spec.material_id})
                src_rel = (art_asset or {}).get("rel_path", "")
            pdf, preview, enlarged = render(source, pixels, dpi, spec, folder, index)
            db.register_job_artifact(folder / preview, category="job_preview_jpg", meta={"job_id": job, "material_id": spec.material_id})
            item = pdf.to_dict()
            item["local_only"] = bool(upload)
            db.record_print_job(
                item,
                job_id=job,
                batch_id=job,
                source_image_path=src_rel,
                color_mode="RGB",
                link_status="batch_bound_linked" if upload else "batch_ai_linked",
                local_only=bool(upload),
                ai_model="" if upload else MODEL,
                write_audit=False,
            )
            results.append(dict(item, ai_model=None if upload else MODEL,
                                resampled_up=enlarged, preview_url=f"{base}/preview/{preview}",
                                download_url=f"{base}/download/{quote(pdf.output_filename)}"))
        except Exception as exc:
            errors.append(dict(row_index=index, material_id=spec.material_id, error=str(exc)))
    if not results:
        raise HTTPException(502, errors[0]["error"])
    archive = folder / f"蜂鸟印刷_{job}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for item in results:
            filename = item["output_filename"]
            bundle.write(folder / filename, filename)
    db.record_batch_execution(job, rows, results, errors, archive, status="completed_ai", event_type="batch_ai_generate")
    passed = sum(r["dpi_ok"] for r in results)
    return dict(job_id=job, total_requested=len(rows), generated_count=len(results),
                error_count=len(errors), results=results, errors=errors, dpi_pass_count=passed,
                dpi_warn_count=len(results)-passed, zip_download_url=f"{base}/download-zip",
                zip_filename=archive.name, local_only=all(p[3] for p in plans))
