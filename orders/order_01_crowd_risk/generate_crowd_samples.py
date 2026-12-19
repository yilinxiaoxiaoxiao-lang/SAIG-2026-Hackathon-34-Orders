"""Draw six reproducible overhead street illustrations and independent test labels.

All coordinates and colours are generated locally. No photographic input or fonts
are needed. The extra gate frame is the previous observation, not a seventh case.
"""
import json
import math
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "sample_images"
W, H, S = 1280, 720, 2
PLAZA = [(117, 335), (531, 182), (948, 134), (1167, 274),
         (1070, 555), (723, 651), (231, 589)]
GATE = [(584, 198), (584, 603)]
ZONES = [[(122, 341), (550, 183), (603, 186), (603, 618), (230, 584)],
         [(651, 180), (949, 138), (1164, 275), (1068, 551), (721, 646), (651, 621)]]
# Previous readings in two-minute steps, simulated independently of the detector.
CASES = [
    ("sparse", "巴公房子", "稀疏客流", 18, [[21, 19, 20, 18, 17]]),
    ("medium", "黎黄陂路广场", "中等客流", 45, [[31, 36, 39, 37, 42]]),
    ("busy", "巴公房子", "较高客流", 82, [[53, 58, 66, 65, 74]]),
    ("packed", "黎黄陂路广场", "拥挤客流", 135, [[111, 118, 120, 129, 132]]),
    ("zones", "巴公房子", "双区域对比", 90, [[44, 48, 55, 53, 60], [31, 27, 29, 24, 22]]),
    ("gate", "黎黄陂路广场", "出入口变化", 86, [[44, 52, 56, 68]]),
]


def rgb(c):
    if isinstance(c, tuple):
        return c
    return tuple(bytes.fromhex(c.lstrip("#")))


def tint(c, delta):
    return tuple(min(255, max(0, int(v + delta))) for v in rgb(c))


class Painter:
    def __init__(self, image):
        self.im = image
        self.d = ImageDraw.Draw(image, "RGBA")

    def poly(self, points, c):
        self.d.polygon([(round(x*S), round(y*S)) for x, y in points], fill=rgb(c))

    def line(self, points, c, width=1):
        self.d.line([(round(x*S), round(y*S)) for x, y in points],
                    fill=rgb(c), width=max(1, round(S*width)), joint="curve")

    def oval(self, x, y, rx, ry, c):
        self.d.ellipse((round((x-rx)*S), round((y-ry)*S),
                        round((x+rx)*S), round((y+ry)*S)), fill=rgb(c))


def facade(p, rng, x, y, dx, dy, bays, brick):
    """Draw a row of bays on an oblique wall, with arched windows and awnings."""
    def xy(u, h):
        return (x + u*dx, y + u*dy - h)

    def rect(a, b, low, high, c):
        p.poly([xy(a, low), xy(b, low), xy(b, high), xy(a, high)], c)

    def line(a, b, low, c, w=1):
        p.line([xy(a, low), xy(b, low)], c, w)

    rect(0, bays, 0, 405, brick)
    for h in range(2, 375, 6):
        line(0, bays, h, tint(brick, 22), .6)
        for j in range(0, bays*4):
            a = (j+(h//6 % 2)*.5)/4
            rect(a, min(a+.233, bays), h+.5, h+5.8, tint(brick, rng.randint(-13, 13)))
    for h, size in [(0, 14), (92, 8), (101, 3), (184, 9), (274, 10), (282, 4)]:
        rect(0, bays, h, h+size, "c5a58a")
        line(0, bays, h, "75574c", 2.5)
        line(0, bays, h+size, "f2d9b5", 2)
    for i in range(bays):
        for h in (12, 111, 201):
            a = .32 if h > 20 else .37
            u = i + .5
            for extra, col in [(.065, "e7c5a6"), (.018, "704d44"), (0, "39505a")]:
                arc = [xy(u + (a+extra)*math.cos(t), h+43+(17+extra*75)*math.sin(t))
                       for t in np.linspace(0, math.pi, 17)]
                p.poly([xy(u+a+extra, h), *arc, xy(u-a-extra, h)], col)
            rect(u-a+.05, u-.035, h+6, h+39, "638086")
            rect(u+.03, u+a-.048, h+6, h+39, "4d6872")
            p.poly([xy(u-a+.05, h+39), xy(u+.17, h+39), xy(u-a+.05, h+14)], "89a1a0")
            rect(u-.018, u+.018, h, h+60, "dbbf9c")
            line(u-a, u+a, h+42, "d9c2a7", 2)
            line(u-a, u+a, h+5, "8e7967", 2)
            if h > 20:
                rect(u-a-.07, u+a+.07, h-4, h, "f3d8b5")
                for k in range(9):
                    v = u-.33+k*.083
                    p.line([xy(v, h), xy(v, h+13)], "455356", 1.5)
                line(u-.37, u+.37, h+13, "354e53", 2.5)
        rect(i, i+.065, 0, 98, "e1c2a0")
        rect(i+.065, i+.10, 0, 98, "936b56")
        rect(i+.12, i+.9, 69, 81, "35575a")
        for k in range(6):
            rect(i+.29+k*.077, i+.33+k*.077, 73, 77, "e6d3a4")
        cloth = ("19736d", "b04633", "346963")[(i+1) % 3]
        for k in range(10):
            v, b = i+.08+.09*k, i+.08+.09*(k+1)
            x1, y1 = xy(v, 66)
            x2, y2 = xy(b, 66)
            color = cloth if k % 2 == 0 else "f5e2bc"
            p.poly([(x1, y1), (x2, y2), (x2+10, y2+20), (x1+10, y1+20)], color)
            p.line([(x1+10, y1+21), (x2+10, y2+21)], tint(color, -23), 5)
        line(i+.08, i+.98, 65, "e5c79f", 2)
        line(i+.09, i+.98, 6, "f7e5ce", 3)
    rect(0, bays, 288, 402, "4f7375")
    for i in range(0, bays*6):
        p.line([xy(i/6, 288), xy(i/6, 400)], "819490", 1.5)


def tree(p, rng, x, y, r):
    p.oval(x+18, y+15, 23, 12, (68, 56, 43, 75))
    p.line([(x, y), (x-2, y-r), (x+r*.36, y-r*1.4)], "6d5941", 10)
    p.line([(x-3, y), (x-5, y-r)], "a58a60", 3)
    y -= r*1.1
    for _ in range(48):
        a, d = rng.uniform(0, math.tau), rng.random()**.5*r*.94
        p.oval(x+math.sin(a)*d+39, y+math.cos(a)*d*.83+50, .26*r, .2*r, (26, 48, 49, 28))
    clumps = []
    for _ in range(115):
        a, d = rng.uniform(0, math.tau), rng.random()**.5*r*.91
        cx, cy = x+math.sin(a)*d, y+math.cos(a)*d*.77
        clumps.append((cy, cx, rng.uniform(.09, .26)*r))
    for cy, cx, size in sorted(clumps, reverse=True):
        light = (x-cx+y-cy)/r
        color = rng.choice(["53784d", "739052", "51795c", "688654", "698a49"])
        p.oval(cx, cy, size, .81*size, tint(color, light*12-20))
        for _ in range(14):
            a, d = rng.uniform(0, math.tau), rng.random()**.5*size
            ox, oy = math.cos(a)*d, math.sin(a)*d*.8
            c = tint(color, light*17-(ox+oy)/size*17+rng.randint(-8, 21))
            p.oval(cx+ox, cy+oy, size*.33, size*.23, c)
            p.line([(cx+ox-2, cy+oy-1), (cx+ox+1, cy+oy-2)], tint(c, 20), 1.5)


def parasol(p, x, y, r, c):
    p.oval(x+24, y+38, r, r*.69, (45, 51, 51, 72))
    p.oval(x+7, y+26, r*.52, r*.39, "725b46")
    for i in range(10):
        a, b = i*math.tau/10, (i+1)*math.tau/10
        v = (x+r*math.cos(a), y+.72*r*math.sin(a))
        w = (x+r*math.cos(b), y+.72*r*math.sin(b))
        p.line([v, w], tint(c, -45), 6)
        p.poly([(x, y-r*.28), v, w], tint(c, -14*(math.cos(a)+math.sin(a))))
        p.line([(x, y-r*.28), v], tint(c, 18))
    p.oval(x, y-r*.28, 3, 2, "eaddbf")


def street(variant):
    rng = random.Random(132+variant)
    im = Image.new("RGB", (W*S, H*S), "#c4bdae")
    p = Painter(im)
    # Staggered paving stones, two drainage strips and a curved stone kerb.
    def tile(i, j):
        return (i*53+j*19, 320-i*15+j*18)
    for j in range(-28, 39):
        for k in range(-14, 37):
            i = k+(j % 2)*.5
            a, b, c, d = tile(i, j), tile(i+1, j), tile(i+1, j+1), tile(i, j+1)
            p.poly([a, b, c, d], tint(["d7cebc", "cec6ba"][variant], rng.randint(-10, 10)))
            p.line([a, b, c], (93, 86, 79, 75), .55)
            p.line([(a[0], a[1]+1), (b[0], b[1]+1)], (255, 252, 235, 125), .55)
    for j in [2, 5, 26, 29]:
        for offset, width, color in [(0, 9, "a49d90"), (-3, 1, "f6e8cf"), (3, 1, "928878")]:
            p.line([tile(-14, j+offset/22), tile(40, j+offset/22)], color, width)
    for x, y in [(279, 450), (907, 219), (599, 688)]:
        p.oval(x, y, 16, 11, "9a9287")
        p.oval(x, y, 13, 9, "b2ab9e")
        for k in range(-3, 4):
            p.line([(x-8, y+k*2), (x+8, y+k*2-2)], "918d84", 1)
    p.poly([(0, 0), (990, 0), (708, 149), (0, 414)], (33, 62, 86, 52))
    p.poly([(870, 0), (1280, 0), (1280, 186)], (39, 60, 67, 60))
    p.line([(-10, 310), (543, 153), (641, 115), (845, -10)], "f5e7d0", 9)
    p.line([(-10, 316), (543, 159), (644, 120), (850, -8)], "988a78", 3)
    facade(p, rng, -40, 302, 81, -23, 7, ["a5553d", "b8694f"][variant])
    facade(p, rng, 527, 141, 59, -27, 2, "a34e35")
    facade(p, rng, 645, 87, 46, -36, 4, "8b4737")
    facade(p, rng, 924, -22, 73, 30, 6, ["a16a4a", "b58564"][variant])
    for x, y in [(137, 297), (403, 211), (696, 91), (1101, 105), (1202, 162)]:
        p.oval(x, y, 9, 5, "546461")
        p.line([(x, y), (x, y-86)], "42585b", 4)
        p.line([(x-9, y-70), (x, y-76), (x+9, y-70)], "42585b", 3)
        for ox in [-10, 0, 10]:
            h = y-74-(ox == 0)*13
            p.oval(x+ox, h, 6, 8, "485a54")
            p.oval(x+ox, h-1, 4, 6, "fff2bc")
    for i in range(19):
        x, y = 61+i*66, 339-i*19
        if y > 60 and not 438 < x < 620:
            p.line([(x, y), (x+14, y+12)], (74, 57, 53, 66), 5)
            p.line([(x, y), (x, y-14)], "52605b", 6)
            p.oval(x, y-14, 3, 2, "c9bc9b")
    for x, y, size in [(8, 397, 102), (318, 241, 86), (776, 60, 92),
                        (1124, 151, 77), (1292, 365, 107), (96, 700, 118),
                        (333, 795, 85), (1011, 798, 98), (1232, 639, 105)]:
        tree(p, rng, x, y, size)
    for x, y, r, c in [(70, 478, 52, "e7c29c"), (179, 698, 62, "c45f42"),
                       (1160, 676, 58, "e9d2a5"), (1285, 711, 72, "38857d")]:
        parasol(p, x, y, r, c)
    return im


def pedestrian(p, x, y, seed):
    """Small foreshortened figures with varied stride, orientation and height."""
    r = random.Random(seed)
    s = (.81 + y/2050)*r.uniform(.91, 1.12)
    facing = r.choice([-1, 1])
    step = r.uniform(0, 4)*facing
    shirt = r.choice(["237da3", "e76242", "f0a535", "258b83", "eee6cf", "b04c46",
                      "55729c", "6d7386", "4985a3", "da9277", "eeeae3", "47716e"])
    pants = r.choice(["425267", "5e6674", "837260", "415868", "626576"])
    skin = r.choice(["cc8f63", "eeb587", "d99b74"])
    hair = r.choice(["262125", "30272b", "2c2b30", "372827", "252c36", "3a302a"])

    def q(u, v):
        return x+u*s, y+v*s

    def stroke(points, color, width):
        p.line([q(*v) for v in points], color, width*s)

    def oval(u, v, rx, ry, color):
        p.oval(*q(u, v), rx*s, ry*s, color)

    oval(1, 27, 9, 3, (58, 44, 34, 58))
    shadow = (42, 51, 65, 83)
    stroke([(-2, 26), (10, 32), (22, 41)], shadow, 7)
    stroke([(4, 24), (16, 32), (24, 37)], shadow, 5)
    stroke([(14, 33), (27, 42)], shadow, 13)
    oval(31, 45, 5, 4, shadow)
    for side in [-1, 1]:
        v = 26+step*side
        u = side*3.5+step
        stroke([(side*3, 15), (side*3.5, 21), (u, v)], pants, 4.8)
        stroke([(u, v), (u+2.5*facing, v+1)], "343d47", 3.5)
        stroke([(u, v+1.8), (u+2.5*facing, v+2.8)], "eee2d3", 1)
        stroke([(side*6, 7), (side*9, 12), (side*9-step/2, 16-step*side)], skin, 3)
        stroke([(side*5.5, 7), (side*8.5, 12)], tint(shirt, -18), 4.7)
    oval(0, 11, 7.3, 8.9, tint(shirt, -32))
    oval(-1, 10, 7, 8.2, shirt)
    oval(-1, 7, 7.8, 4.5, tint(shirt, 16))
    if r.random() < .32:
        stroke([(-4, 7), (-4, 15)], "dac4a5", 1.5)
        stroke([(4, 7), (4, 15)], "dac4a5", 1.5)
        oval(0, 14, 5, 4.8, pants)
        stroke([(-3, 14), (3, 14)], "bfb6a2", 1)
    oval(0, 4, 5.3, 3, skin)
    oval(facing*3, 2, 3.7, 3.5, skin)
    radius = r.uniform(4.9, 5.8)
    oval(0, 0, radius, radius*.99, hair)
    oval(-1.3, -1.9, radius*.65, radius*.49, tint(hair, 13))
    if seed % 7 == 0:
        stroke([(-3, -3), (2, -4)], tint(hair, 29), 1)


def positions(kind, count, rng):
    pts = []
    old = []
    if kind == "gate":
        for j, y in enumerate(range(255, 576, 40)):
            direction = -1 if j in (1, 4, 7) else 1
            pts.append((584+14*direction, y))
            old.append((584-14*direction, y))
    clusters = [(361, 425, 94, 66), (770, 336, 86, 58), (897, 472, 89, 57),
                (501, 501, 70, 48), (743, 490, 96, 68)]
    for _ in range(30000):
        if len(pts) == count:
            return pts, old+pts[len(old):76]
        zone = ZONES[int(len(pts) >= 67)] if kind == "zones" else PLAZA
        if rng.random() < (.22 if kind == "sparse" else .76):
            a, b, sx, sy = rng.choice(clusters[:3] if kind == "gate" else clusters)
            x, y = round(rng.gauss(a, sx)), round(rng.gauss(b, sy))
        else:
            x, y = rng.randint(100, 1160), rng.randint(146, 630)
        if cv2.pointPolygonTest(np.float32(zone), (x, y), True) < 25:
            continue
        if kind == "gate" and abs(x-584) < 54:
            continue
        if all(((x-a)/25)**2+((y-b)/38)**2 > 1 for a, b in pts):
            pts.append((x, y))
    raise ValueError("Insufficient drawing space")


def render(base, pts, seed, path):
    p = Painter(base.copy())
    for i, (x, y) in sorted(enumerate(pts), key=lambda t: t[1][1]):
        pedestrian(p, x, y, seed*1000+i)
    pixels = np.asarray(p.im.resize((W, H), Image.Resampling.LANCZOS))
    grain = np.random.default_rng(seed).normal(0, 2.3, (H, W, 1)).astype(np.int16)
    result = Image.fromarray(np.clip(pixels.astype(np.int16)+grain, 0, 255).astype(np.uint8))
    result.save(path, quality=95, subsampling=0)


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "sequence").mkdir(exist_ok=True)
    bases = [street(i) for i in range(2)]
    labels, scenes = {}, []
    for i, (kind, site, name, count, history) in enumerate(CASES):
        seed = 104+i
        pts, old = positions(kind, count, random.Random(seed))
        filename = kind+".jpg"
        base = bases[i % 2]
        render(base, pts, seed, OUT / filename)
        regions = ZONES if kind == "zones" else [PLAZA]
        truth = {"count": count, "points": pts, "regions": [67, 23] if kind == "zones" else [count]}
        area = sum(abs(cv2.contourArea(np.float32(z))) for z in regions)
        spec = dict(id=kind, file=filename, site=site, title=name, regions=regions,
                    image_area=100*(W-1)*(H-1)/area, history=history)
        if kind == "gate":
            spec.update(line=GATE, previous="sequence/gate_before.jpg")
            render(base, old, seed, OUT / spec["previous"])
            truth.update(previous_count=len(old), entered=6, exited=3)
        scenes.append(spec)
        labels[filename] = truth
        print(f"{filename:12s} {len(pts):3d}   {site} / {name}")
    for filename, data in [("ground_truth.json", labels), ("scenes.json", scenes)]:
        (OUT / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
