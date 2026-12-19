"""Offline, stateless point estimation. Only in-memory pixel arrays enter this module."""
import base64
import sys
from pathlib import Path
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
import t01_vision_core

cv2.setNumThreads(4)
MAX_BYTES = 12 * 1024**2
MAX_EDGE = 1920


def decode(data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("图片为空或超过 12 MB")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP", "BMP"]) as im:
            if im.width * im.height > 16_000_000 or min(im.size) < 48 or max(im.size) > 12000:
                raise ValueError("请使用小于 1600 万像素且短边至少 48 像素的图片")
            if getattr(im, "n_frames", 1) != 1:
                raise ValueError("仅支持静态图片")
            im.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
            frame = ImageOps.exif_transpose(im).convert("RGB")
            return np.asarray(frame)
    except (OSError, SyntaxError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("无法读取图片，请选择 JPG、PNG、WebP 或 BMP 静态图") from exc


def _hog(patches):
    """Unsigned gradient histograms in 4×4 cells, vectorized across 24×32 patches."""
    n = len(patches)
    plane = patches.reshape(-1, 24)
    gx = cv2.Sobel(plane, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(plane, cv2.CV_32F, 0, 1)
    gy[::32] = gy[31::32] = 0
    magnitude, angle = cv2.cartToPolar(gx, gy)
    bins = (angle * (8 / np.pi) + .5).astype(np.int32) % 8
    cells = (np.arange(n*32)[:, None]//4*6 + np.arange(24)[None, :]//4)
    hist = np.bincount((cells*8+bins).ravel(), magnitude.ravel(), minlength=n*8*6*8)
    hist = hist.reshape(n, 8, 6, 8).astype(np.float32)
    hist /= np.sqrt((hist**2).sum(axis=-1, keepdims=True)+240**2)
    return hist.reshape(n, -1)


def _templates():
    refs = []
    for torso in (85, 165, 232):
        for offset in (-1, 1):
            img = np.full((32, 24), 200, dtype=np.uint8)
            cv2.ellipse(img, (12+offset, 21), (8, 9), 0, 0, 360, torso, -1)
            cv2.circle(img, (12, 8), 5, 43, -1)
            refs.append(cv2.GaussianBlur(img, (3, 3), .7))
    h = _hog(np.asarray(refs))
    return h / np.linalg.norm(h, axis=1, keepdims=True)


TEMPLATES = _templates()
Y_GRID, X_GRID = np.mgrid[-8:24, -12:12].astype(np.float32)


def _score(gray, candidates):
    x, y, radius = candidates.T[:, :, None, None]
    maps = [(v + radius * grid / 5.5).reshape(-1, 24)
            for v, grid in [(x, X_GRID), (y, Y_GRID)]]
    patches = cv2.remap(gray, *maps, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    patches = patches.reshape(-1, 32, 24)
    desc = _hog(patches)
    similarity = np.max(desc @ TEMPLATES.T, axis=1)/(np.linalg.norm(desc, axis=1)+1e-6)
    # A compact dark crown has brighter surroundings on three sides.
    center = patches[:, 5:12, 9:16].mean((1, 2))
    diff = np.stack([v.mean((1, 2))-center for v in
                     (patches[:, :3, 8:17], patches[:, 5:12, 1:6], patches[:, 5:12, 18:23])], 1)
    body = patches[:, 13:31, 4:20]
    # Reject isolated round marks without the lower gradients of shoulders/clothes.
    texture = body.std((1, 2))
    return (similarity + np.clip(diff.mean(1)/1000, 0, .11),
            (diff.min(1) > 15) & (diff.mean(1) > 42) & (texture > 16))


def detect(rgb):
    """Route by pavement palette or flat drawing background, independent of filename."""
    pixels = rgb[::5, ::5].reshape(-1, 3)
    pavement = cv2.inRange(pixels.reshape(-1, 1, 3), (192, 192, 176), (223, 207, 191))
    flat = np.mean(np.all(pixels == np.median(pixels, axis=0), axis=1))
    if np.mean(pavement > 0) > .18 or flat > .55:
        points = detect_drawing(rgb)
        if points or flat > .55:
            return dict(points=points, boxes=[], engine="HOG")

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    result = t01_vision_core.detect_crowd_tiled(bgr, model="yolov11_phd_s.onnx")
    detections = result["detections"]
    return dict(points=[[round(v) for v in d["center"]] for d in detections],
                boxes=[d["bbox"] for d in detections],
                engine=result.get("model", "YOLOv11s-CrowdHuman"),
                tiled=bool(result.get("tiled", False)),
                inference_ms=result["elapsed_ms"])


def detect_drawing(rgb):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    blur = cv2.GaussianBlur(gray, (3, 3), .65)
    proposals = []
    # Different local backgrounds let both nearby and distant shapes compete.
    for window in (19, 51, 121):
        mean = cv2.blur(blur, (window, window))
        mask = (blur < cv2.convertScaleAbs(mean, alpha=.65)).astype(np.uint8)
        n, _, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=8)
        widths, heights, areas = stats[1:, 2:].T
        minimum, maximum = max(4, window*.07), window*.67
        valid = ((widths >= minimum) & (widths <= maximum) & (heights >= minimum)
                 & (heights <= maximum) & (widths > .64*heights) & (widths < 1.48*heights)
                 & (areas > .52*heights*widths) & (areas < .94*heights*widths))
        proposals.append(np.column_stack([centers[1:][valid], np.sqrt(areas[valid]/np.pi)]))
        if window == 51:
            # Distance-transform maxima also recover touching components.
            dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
            peak = (dist >= cv2.dilate(dist, np.ones((7, 7), np.uint8))) & (dist >= 3.2)
            yy, xx = np.where(peak & (dist <= 23))
            proposals.append(np.column_stack([xx, yy, dist[yy, xx]]))
    candidates = np.vstack(proposals).astype(np.float32)
    if not len(candidates):
        return []
    candidates = candidates[(candidates[:, 1]+candidates[:, 2]*2.3 < h)]
    if len(candidates) > 6000:
        candidates = candidates[np.linspace(0, len(candidates)-1, 6000, dtype=int)]
    ranked = []
    for start in range(0, len(candidates), 512):
        batch = candidates[start:start+512]
        scores, plausible = _score(blur, batch)
        for j in np.where(plausible & (scores > .52))[0]:
            ranked.append((float(scores[j]), *map(float, batch[j])))
    keep = []
    occupied = np.zeros((h, w), np.uint8)
    for _, x, y, r in sorted(ranked, reverse=True):
        pos = (round(x), round(y))
        if not occupied[pos[1], pos[0]]:
            keep.append(list(pos))
            # A backpack or high-contrast collar just below a head is not a new peak.
            cv2.ellipse(occupied, (pos[0], pos[1]+round(r)), (max(4, round(1.65*r)),
                        round(2.6*r)), 0, 0, 360, 1, -1)
            if len(keep) >= 3000:
                break
    return sorted(keep, key=lambda p: p[1])


def encode_image(array, ext, options):
    ok, packed = cv2.imencode(ext, array, options)
    if not ok:
        raise ValueError("图片编码失败")
    return base64.b64encode(packed).decode("ascii")


def heatmap(points, w, h):
    """Unit-mass Gaussian KDE, rendered on a coarse grid with transparent tails."""
    width, height = (w+3)//4, (h+3)//4
    field = np.zeros((height, width), dtype=np.float32)
    for x, y in points:
        field[y//4, x//4] += 1
    sigma = max(1.5, min(w, h) * .015)
    density = cv2.GaussianBlur(field, (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)
    level = np.clip(density * (2*np.pi*sigma*sigma)/5.7, 0, 1)
    palette = [[29, 70, 244], [0, 132, 255], [0, 224, 222], [80, 236, 124],
               [255, 233, 53], [255, 122, 25], [248, 38, 27]]
    lut = np.column_stack([np.interp(np.arange(256), np.linspace(0, 255, len(palette)), c)
                           for c in np.asarray(palette).T]).astype(np.uint8)
    bgra = np.empty((*level.shape, 4), np.uint8)
    bgra[:, :, :3] = lut[(level*255).astype(np.uint8), ::-1]
    bgra[:, :, 3] = np.interp(level, [0, .06, .19, .56, 1], [0, 12, 125, 222, 253])
    return encode_image(bgra, ".png", [cv2.IMWRITE_PNG_COMPRESSION, 2])
