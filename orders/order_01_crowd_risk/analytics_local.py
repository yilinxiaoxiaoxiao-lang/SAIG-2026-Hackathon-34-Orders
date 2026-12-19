"""Geometry, anonymous two-frame associations and short-horizon extrapolation."""
from typing import Annotated
import math

import cv2
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator


LEVELS = ("蓝色", "黄色", "橙色", "红色")
DEFAULT_LIMITS = (0.35, 0.75, 1.10)
Coord = Annotated[int, Field(ge=0, le=1919)]
Point = tuple[Coord, Coord]
Polygon = Annotated[list[Point], Field(min_length=3, max_length=40)]
Frame = Annotated[list[Point], Field(max_length=3000)]
Reading = Annotated[int, Field(ge=0, le=3000)]
History = Annotated[list[Reading], Field(max_length=30)]
Positive = Annotated[float, Field(gt=0, le=1_000_000, allow_inf_nan=False)]


def side(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def intersects(a, b, c, d):
    if any(max(a[i], b[i]) < min(c[i], d[i]) or max(c[i], d[i]) < min(a[i], b[i])
           for i in (0, 1)):
        return False
    return side(a, b, c)*side(a, b, d) <= 0 and side(c, d, a)*side(c, d, b) <= 0


def validate_region(points):
    if len(set(points)) != len(points) or cv2.contourArea(np.float32(points)) < 16:
        raise ValueError("选区过小或顶点重复")
    edges = list(zip(points, points[1:]+points[:1]))
    for i, (a, b) in enumerate(edges):
        for j in range(i+2, len(edges)):
            if not (i == 0 and j == len(edges)-1) and intersects(a, b, *edges[j]):
                raise ValueError("区域边界不能交叉")


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    regions: list[Polygon] = Field(min_length=1, max_length=4)
    line: tuple[Point, Point] | None = None
    thresholds: tuple[Positive, Positive, Positive] = DEFAULT_LIMITS
    image_area: Positive | None = None
    history: list[History] = Field(default_factory=list, max_length=4)
    interval: float = Field(default=2, ge=.01, le=120, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_limits(self):
        low, medium, high = self.thresholds
        if not low < medium < high:
            raise ValueError("三个阈值须为递增正数")
        if self.history and len(self.history) != len(self.regions):
            raise ValueError("历史序列必须与各区域对应")
        if self.line and math.dist(*self.line) < 5:
            raise ValueError("计数线太短")
        for region in self.regions:
            validate_region(region)
        return self


class Observation(Selection):
    width: int = Field(ge=1, le=1920)
    height: int = Field(ge=1, le=1920)
    frames: list[Frame] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def within_image(self):
        for points in [*self.regions, self.line or [], *self.frames]:
            if any(x >= self.width or y >= self.height for x, y in points):
                raise ValueError("坐标超出图片范围")
        return self


def flow(frames, line, width, height):
    if line is None or len(frames) < 2:
        return {"available": False, "entered": None, "exited": None, "matched": 0}
    a, b = line
    radius = max(6, min(width, height)*.075)
    entered = exited = matched = 0
    crossings = []
    # Spatial hash bounds the matching workload. No appearance or persistent ID.
    for previous, current in zip(frames, frames[1:]):
        crossings = []  # Only the last pair aligns with the currently visible image.
        cells = {}
        for i, (x, y) in enumerate(previous):
            cells.setdefault((int(x/radius), int(y/radius)), []).append(i)
        pairs = []
        for j, (x, y) in enumerate(current):
            col, row = int(x/radius), int(y/radius)
            neighbors = []
            for k in range(col-1, col+2):
                for l in range(row-1, row+2):
                    for i in cells.get((k, l), []):
                        distance = math.dist(previous[i], (x, y))
                        if distance <= radius:
                            neighbors.append((distance, i, j))
            pairs.extend(sorted(neighbors)[:4])
        used_prev, used_now = set(), set()
        for _, i, j in sorted(pairs):
            if i in used_prev or j in used_now:
                continue
            used_prev.add(i)
            used_now.add(j)
            matched += 1
            p, q = previous[i], current[j]
            if not intersects(a, b, p, q):
                continue
            # In image coordinates, the arrow (dy, -dx) points inward.
            if side(a, b, p) >= 0 > side(a, b, q):
                entered += 1
                crossings.append((p, q, "in"))
            if side(a, b, p) < 0 <= side(a, b, q):
                exited += 1
                crossings.append((p, q, "out"))
    return dict(available=True, entered=entered, exited=exited, matched=matched,
                last_crossings=crossings)


def forecast(values, interval, target):
    observations = values[-6:]
    minutes = [(i+1-len(observations))*interval for i in range(len(observations))]
    # Local linear least squares with exponentially decaying weights. Anchor at now.
    slope = 0.0
    if len(observations) > 1:
        t = np.array(minutes)
        weights = .75**(-t/interval)
        centered = t-np.average(t, weights=weights)
        slope = float(np.dot(weights*centered, observations) / np.dot(weights, centered**2))
    current = observations[-1]
    future = [{"minute": m, "count": max(0, round(current+m*slope))} for m in range(2, 11, 2)]
    eta = (target-current)/slope if slope > 1e-8 and target is not None else None
    return dict(observed=[dict(minute=m, count=v) for m, v in zip(minutes, observations)],
                future=future, slope=round(slope, 3), baseline=len(values) == 1,
                next_count=target, eta=round(max(.1, eta), 1) if eta and 0 < eta <= 10 else None)


def evaluate(obs):
    w, h = obs.width, obs.height
    rows = []
    for i, points in enumerate(obs.regions):
        contour = np.float32(points)
        fraction = min(1, cv2.contourArea(contour)/((w-1)*(h-1)))
        area = fraction * (obs.image_area or (w*h/10_000))
        values = list(obs.history[i]) if obs.history else []
        for frame in obs.frames:
            values.append(sum(cv2.pointPolygonTest(contour, p, False) >= 0 for p in frame))
        count = values[-1]
        density = count/area
        level = sum(density >= v for v in obs.thresholds)
        target = math.ceil(round(obs.thresholds[level]*area, 10)) if level < 3 else None
        rows.append(dict(count=count, area=area, density=round(density, 6),
                         level=level, label=LEVELS[level], trend=forecast(values, obs.interval, target)))
    return dict(zones=rows, flow=flow(obs.frames, obs.line, w, h),
                unit="人/㎡" if obs.image_area else "人/万像素", manual_review=True)
