"""Local, deterministic visual checks for a front-facing photo of each mock-up."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from generate_samples import SAMPLE_DIR

COMPONENT = {
    "arch_gate": "门头喷绘与包柱", "main_stage": "LED 主屏及翼板",
    "checkin_wall": "签到背景墙", "art_install": "几何装置",
    "vip_lounge": "卡座与背景板", "market_booths": "展架与条纹顶棚",
    "interactive_zone": "互动屏与转盘", "media_backdrop": "采访背景板",
    "av_console": "音控台与围挡", "safety_exit": "安全导视与通道",
}


def _features(image):
    # Match the crop used to prepare references, including direct 4:3 camera uploads.
    frame = np.asarray(ImageOps.fit(image.convert("RGB"), (400, 270), Image.Resampling.LANCZOS))
    white = np.percentile(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), 90)
    rgb = cv2.convertScaleAbs(frame, alpha=float(np.clip(240 / max(white, 1), .84, 1.2)))
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 1.1), 40, 100)
    # Soft hue bins prevent orange/red boundary jitter. Ignore unsaturated walls.
    hist = cv2.calcHist([hsv], [0], (hsv[:, :, 1] >= 60).astype(np.uint8), [36], [0, 180])
    hist = 2 * hist + np.roll(hist, 1) + np.roll(hist, -1)
    return rgb, lab, hsv, edges, hist, gray


@lru_cache(maxsize=10)
def _reference(path: Path, modified: int):
    with Image.open(path) as im:
        return _features(im.convert("RGB"))


def _structure(a, b):
    # Local SSIM at low resolution discounts thin lettering and slight zoom.
    def smooth(x):
        return cv2.GaussianBlur(x, (9, 9), 1.5)
    x, y = [cv2.resize(v, (49, 30), interpolation=cv2.INTER_AREA).astype(np.float32)
            for v in (a, b)]
    u, v = smooth(x), smooth(y)
    luma = (2*u*v + 6.50) / (u*u + v*v + 6.50)
    contrast = (2*(smooth(x*y) - u*v) + 58.52) / (
        smooth(x*x) - u*u + smooth(y*y) - v*v + 58.52)
    return float(np.clip(np.mean(luma * contrast), -1, 1))


def _tilt(edges):
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, 45, minLineLength=50, maxLineGap=6)
    if lines is None or lines.size == 0:
        return 0
    x1, y1, x2, y2 = lines.reshape(-1, 4).T
    angles = (np.degrees(np.arctan2(y2-y1, x2-x1)) + 45) % 90 - 45
    return float(abs(np.median(angles)))


def _edge_match(a, b):
    near = cv2.dilate(b, np.ones((13, 13), np.uint8))
    return np.count_nonzero(a & near) / max(1, np.count_nonzero(a))


def compare(cp, photo):
    path = SAMPLE_DIR / cp["ref_file"]
    ref, lab0, hsv0, e0, h0, gray0 = _reference(path, path.stat().st_mtime_ns)
    _, lab, hsv, edges, hist, gray = _features(photo)
    target = (hsv0[:, :, 1] > 75) & (hsv0[:, :, 2] > 80)
    delta = np.linalg.norm(lab - lab0, axis=2)
    de = float(np.median(delta[target] if target.mean() > .025 else delta))
    area = float((delta > 32).mean())
    corr = cv2.compareHist(h0, hist, cv2.HISTCMP_CORREL) if hist.any() else 0
    ratio = float(np.count_nonzero(edges) / max(1, np.count_nonzero(e0)))
    overlap = float(min(_edge_match(edges, e0), _edge_match(e0, edges)))
    ssim = _structure(gray0, gray)
    tilt = _tilt(edges)
    chroma = (hsv[:, :, 1] > 60).sum() / max(1, (hsv0[:, :, 1] > 60).sum())
    metrics = dict(hist_corr=round(corr, 3), delta_e=round(de, 1), ssim=round(ssim, 3),
                   edge_ratio=round(ratio, 2), edge_match=round(overlap, 3),
                   changed_pct=round(area * 100, 1), tilt_deg=round(tilt, 1))
    item, color = COMPONENT[cp["layout"]], cp["primary_color_name"]
    # The venue shares orange branding across zones. Require spatial agreement
    # even when hue histograms match. Low-chroma furniture needs a Lab fallback.
    structure_ok = ssim >= .60 and overlap >= .65 and .45 <= ratio <= 1.85 and area < .30
    color_ok = de < 27 and (corr >= .50 or de < 12)
    if structure_ok and color_ok and tilt <= 7:
        return dict(status="completed", metrics=metrics, difference="主色与主体结构吻合", suggestion="")

    if tilt > 7:
        issue = f"画面偏斜约 {tilt:.0f}°"
    elif chroma < .50:
        issue = f"有色区域减少至参照图的 {chroma:.0%}"
    elif not color_ok:
        issue = f"主色差异明显，ΔE {de:.1f}"
    else:
        issue = f"构图差异明显，结构相似度 {ssim:.2f}"
    # A different viewpoint or wrong zone can also explain a failed comparison.
    check = {
        "arch_gate": "门头主色与包柱", "main_stage": "LED 画面缺失、黑屏或前景遮挡",
        "checkin_wall": "签到背景墙缺失或遮挡", "art_install": "几何装置偏斜",
        "vip_lounge": "卡座遮挡", "market_booths": "顶棚主色与展架排列",
        "interactive_zone": "屏幕或转盘偏斜", "media_backdrop": "背景板主色、材质及位置偏移",
        "av_console": "控台遮挡", "safety_exit": "通道遮挡及导视位置",
    }[cp["layout"]]
    return dict(status="mismatch", metrics=metrics, difference=f"{issue}；请复核{check}",
                suggestion=f"先确认点位与机位，再核对{item}（{color}），排查{check}，整改后正面复拍。")
