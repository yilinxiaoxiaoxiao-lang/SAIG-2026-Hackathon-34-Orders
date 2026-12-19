"""Shared T01 Offline Video Dynamic Recognition & Multi-Object Tracking Core (#01-#06).

100% local offline inference using shared/t01_vision_core.py ONNX models + OpenCV + IoU tracker.
Zero external network calls, zero facial recognition, strictly advisory alerts for human review.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import sqlite3
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from shared import t01_vision_core as vc

ROOT = Path(__file__).resolve().parent.parent
SHARED_DIR = Path(__file__).resolve().parent
DEMO_VIDEO_DIR = SHARED_DIR / "t01_demo_videos"
UPLOAD_VIDEO_DIR = SHARED_DIR / "t01_video_uploads"
WIDGET_JS_PATH = SHARED_DIR / "t01_video_widget.js"

MODE_META: dict[str, dict[str, Any]] = {
    "crowd": {
        "order": "#01",
        "title": "大客流动态监测与密度追踪",
        "model_label": "YOLOv11-CrowdHuman ONNX + IoU 追踪",
        "demo_file": "demo_crowd.mp4",
        "demo_title": "实景演示 · 商业街广场大客流巡航监控 (8s)",
        "demo_sources": ["crowd_pos_01.jpg", "crowd_pos_02.jpg"],
    },
    "traffic": {
        "order": "#02",
        "title": "车辆穿行步行区动态追踪与轨迹估速",
        "model_label": "YOLOv8s ONNX + 跨帧轨迹追踪",
        "demo_file": "demo_traffic.mp4",
        "demo_title": "实景演示 · 步行街电动车与人流交汇穿行 (8s)",
        "demo_sources": ["veh_pos_01.jpg", "veh_pos_02.jpg"],
    },
    "fall": {
        "order": "#03",
        "title": "人员倒地持续姿态动态识别",
        "model_label": "YOLOv8n-Pose 17点骨架 + 持续帧防抖",
        "demo_file": "demo_fall.mp4",
        "demo_title": "实景演示 · 街区通道疑似人员倒地监测 (8s)",
        "demo_sources": ["fall_pos_01.jpg", "fall_pos_02.jpg"],
    },
    "fight": {
        "order": "#04",
        "title": "人员肢体冲突与近距接触动态追踪",
        "model_label": "YOLOv8n-Pose 骨架交互 + 轨迹追踪",
        "demo_file": "demo_fight.mp4",
        "demo_title": "实景演示 · 街区人群近距肢体冲突监测 (8s)",
        "demo_sources": ["fight_pos_01.jpg", "fight_pos_02.jpg"],
    },
    "gathering": {
        "order": "#05",
        "title": "异常聚集簇动态演化追踪",
        "model_label": "YOLOv11-CrowdHuman + 空间聚簇追踪",
        "demo_file": "demo_gathering.mp4",
        "demo_title": "实景演示 · 重点路口人群快速聚集演进 (8s)",
        "demo_sources": ["gather_pos_01.jpg", "gather_pos_02.jpg"],
    },
    "knife": {
        "order": "#06",
        "title": "涉险工具与手持物品多帧确认追踪",
        "model_label": "YOLOv8s ONNX + 多帧防抖追踪",
        "demo_file": "demo_knife.mp4",
        "demo_title": "实景演示 · 安检通道手持疑似物品动态巡检 (8s)",
        "demo_sources": ["knife_pos_01.jpg", "knife_pos_02.jpg"],
    },
    "trace": {
        "order": "#07",
        "title": "人与物非生物外观动态轨迹溯源（无人脸）",
        "model_label": "YOLOv8s + LAB/HSV 衣着包具非生物追踪",
        "demo_file": "demo_trace.mp4",
        "demo_title": "实景演示 · 商业街区行人衣着特征轨迹溯源 (8s)",
        "demo_sources": ["veh_pos_01.jpg", "crowd_pos_02.jpg"],
    },
    "mask": {
        "order": "#08",
        "title": "特殊装束与遮面动态提示（默认关闭·需手动开启）",
        "model_label": "YOLOv8s + 遮面/背包非生物属性（合规开关）",
        "demo_file": "demo_mask.mp4",
        "demo_title": "实景演示 · 街区特殊装束与遮面人工复核演示 (8s)",
        "demo_sources": ["mask_pos_04.jpg", "mask_pos_05.jpg"],
    },
    "search": {
        "order": "#09",
        "title": "一句话动态检索视频帧（颜色/车型/包具语义）",
        "model_label": "YOLOv8s + 非生物颜色语义逐帧检索",
        "demo_file": "demo_search.mp4",
        "demo_title": "实景演示 · 汉口街景人车混合动态检索视频 (8s)",
        "demo_sources": ["veh_pos_01.jpg", "crowd_pos_01.jpg"],
    },
    "command": {
        "order": "#10",
        "title": "多引擎融合视频动态综合研判（大客流+车流+涉险）",
        "model_label": "CrowdHuman + YOLOv8s 多路融合追踪",
        "demo_file": "demo_command.mp4",
        "demo_title": "实景演示 · 江岸核心街区多路态势融合视频 (8s)",
        "demo_sources": ["veh_pos_01.jpg", "crowd_pos_01.jpg"],
    },
}

VEHICLE_MOTOR = {2, 5, 7}       # car, bus, truck
VEHICLE_NONMOTOR = {1, 3}       # bicycle, motorcycle
KNIFE_CLASSES = {43, 76, 34}    # knife, scissors, baseball bat


def _iou(a: list[float], b: list[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    iw = max(0.0, x2 - x1)
    ih = max(0.0, y2 - y1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    aa = max(1.0, (a[2] - a[0]) * (a[3] - a[1]))
    ba = max(1.0, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / (aa + ba - inter)


class SimpleIoUTracker:
    """Lightweight multi-object tracker with persistent IDs, trails, and speed estimation."""

    def __init__(self, iou_thresh: float = 0.22, max_age: int = 4, trail_len: int = 16):
        self.iou_thresh = iou_thresh
        self.max_age = max_age
        self.trail_len = trail_len
        self.next_id = 1
        self.tracks: dict[int, dict[str, Any]] = {}

    def update(self, detections: list[dict[str, Any]], ts: float) -> list[dict[str, Any]]:
        matched_tids: set[int] = set()
        results: list[dict[str, Any]] = []

        # Greedy IoU + center-distance assignment
        candidates: list[tuple[float, int, int]] = []
        for di, det in enumerate(detections):
            box = det["bbox"]
            cx = (box[0] + box[2]) * 0.5
            cy = (box[1] + box[3]) * 0.5
            bw = max(12.0, box[2] - box[0])
            for tid, tr in self.tracks.items():
                if tr["kind"] != det["kind"]:
                    continue
                ov = _iou(box, tr["bbox"])
                tcx, tcy = tr["center"]
                dist = math.hypot(cx - tcx, cy - tcy)
                score = ov + (0.25 if dist < bw * 1.1 else 0.0)
                if ov >= self.iou_thresh or dist < bw * 0.65:
                    candidates.append((score, di, tid))

        candidates.sort(key=lambda x: -x[0])
        assigned_det: dict[int, int] = {}
        for _, di, tid in candidates:
            if di in assigned_det or tid in matched_tids:
                continue
            assigned_det[di] = tid
            matched_tids.add(tid)

        for di, det in enumerate(detections):
            box = det["bbox"]
            cx = round((box[0] + box[2]) * 0.5, 1)
            cy = round((box[1] + box[3]) * 0.5, 1)
            tid = assigned_det.get(di)
            if tid is None:
                tid = self.next_id
                self.next_id += 1
                tr = {
                    "id": tid,
                    "kind": det["kind"],
                    "bbox": box,
                    "center": (cx, cy),
                    "trail": [[cx, cy]],
                    "last_ts": ts,
                    "age": 0,
                    "streak": 1 if det.get("risk") else 0,
                    "speed": 0.0,
                }
                self.tracks[tid] = tr
            else:
                tr = self.tracks[tid]
                dt = max(0.05, ts - tr["last_ts"])
                dist = math.hypot(cx - tr["center"][0], cy - tr["center"][1])
                tr["speed"] = round(0.6 * tr["speed"] + 0.4 * (dist / dt), 1)
                tr["bbox"] = box
                tr["center"] = (cx, cy)
                tr["last_ts"] = ts
                tr["age"] = 0
                tr["streak"] = (tr["streak"] + 1) if det.get("risk") else 0
                tr["trail"].append([cx, cy])
                if len(tr["trail"]) > self.trail_len:
                    tr["trail"] = tr["trail"][-self.trail_len:]

            out_det = dict(det)
            out_det["track_id"] = tid
            out_det["speed_px_s"] = tr["speed"]
            out_det["streak"] = tr["streak"]
            out_det["trail"] = tr["trail"][-10:]
            results.append(out_det)

        # Age & prune lost tracks
        for tid in list(self.tracks.keys()):
            if tid not in matched_tids:
                self.tracks[tid]["age"] += 1
                if self.tracks[tid]["age"] > self.max_age:
                    del self.tracks[tid]

        return results


def _in_center_zone(bbox: list[float], w: int, h: int) -> bool:
    cx = (bbox[0] + bbox[2]) * 0.5
    cy = (bbox[1] + bbox[3]) * 0.5
    return (0.14 * w <= cx <= 0.86 * w) and (0.28 * h <= cy <= 0.94 * h)


def _match_search_query(q_text: str, kind: str, item_type: str, colors: list[str]) -> bool:
    """Color- and category-aware non-biometric keyword matcher for video search mode."""
    if not q_text:
        return False
    color_chars = [c for c in ("红", "橙", "黄", "绿", "蓝", "紫", "白", "黑", "灰") if c in q_text]
    want_upper = any(w in q_text for w in ("上衣", "外套", "卫衣", "衬衫", "夹克", "羽绒", "短袖", "衣"))
    want_lower = any(w in q_text for w in ("下装", "裤"))
    want_person = want_upper or want_lower or ("行人" in q_text) or ("人" in q_text)
    bag_map = {"双肩包": ("双肩", "书包", "背包"), "手提包": ("手提", "手袋", "拎袋"), "行李箱": ("行李箱", "拉杆箱", "拖箱", "箱")}
    want_bag_types = {bt for bt, syns in bag_map.items() if any(s in q_text for s in syns)}
    want_any_bag = (not want_bag_types) and ("包" in q_text)
    veh_map = {"电动车": ("电动", "电瓶", "摩托", "电驴"), "自行车": ("自行", "单车"), "小汽车": ("小汽车", "汽车", "轿车"), "公交车": ("公交", "客车"), "货车": ("货车", "卡车")}
    want_veh_types = {vt for vt, syns in veh_map.items() if any(s in q_text for s in syns)}
    want_any_veh = (not want_veh_types) and ("车" in q_text)
    has_cat = want_person or bool(want_bag_types) or want_any_bag or bool(want_veh_types) or want_any_veh

    if has_cat:
        if kind == "person":
            if not want_person:
                return False
            if color_chars:
                if want_upper and not want_lower:
                    return any(c in colors[0] for c in color_chars)
                if want_lower and not want_upper:
                    return any(c in colors[1] for c in color_chars)
                return any(c in col for c in color_chars for col in colors)
            return True
        if kind == "bag":
            if not (want_any_bag or item_type in want_bag_types):
                return False
            return (not color_chars) or any(c in col for c in color_chars for col in colors)
        if kind == "vehicle":
            if not (want_any_veh or item_type in want_veh_types):
                return False
            return (not color_chars) or any(c in col for c in color_chars for col in colors)
        return False
    if color_chars:
        return any(c in col for c in color_chars for col in colors)
    return q_text in item_type


def _detect_frame(bgr: np.ndarray, mode: str, query: str = "") -> tuple[list[dict[str, Any]], dict[str, Any]]:
    h, w = bgr.shape[:2]
    dets: list[dict[str, Any]] = []
    stats: dict[str, Any] = {}

    if mode == "crowd":
        res = vc.detect_crowd_tiled(bgr, conf=0.22)
        people = res.get("detections", []) if isinstance(res, dict) else res
        for d in people:
            conf_val = float(d.get("confidence", d.get("conf", 0.0)))
            dets.append({
                "bbox": [round(v, 1) for v in d["bbox"]],
                "kind": "person",
                "label": "行人",
                "conf": round(conf_val, 3),
                "risk": False,
                "color": "#22d3ee",
            })
        cnt = len(dets)
        density = round(cnt / max(1.0, (w * h) / 10000.0), 3)
        level = "红色预警" if cnt >= 25 else ("黄色预警" if cnt >= 12 else "正常")
        stats = {"count": cnt, "density": density, "level": level, "alert": cnt >= 12}

    elif mode == "traffic":
        obj_res = vc.detect_objects(bgr, model="yolov8s.onnx", conf=0.26, classes={0, 1, 2, 3, 5, 7})
        objs = obj_res.get("detections", []) if isinstance(obj_res, dict) else obj_res
        motor = nonmotor = ped = intrude = 0
        for d in objs:
            cid = int(d["class_id"])
            box = [round(v, 1) for v in d["bbox"]]
            d_conf = float(d.get("confidence", d.get("conf", 0.0)))
            in_zone = _in_center_zone(box, w, h)
            if cid in VEHICLE_MOTOR:
                motor += 1
                risk = in_zone
                if risk:
                    intrude += 1
                dets.append({"bbox": box, "kind": "motor", "label": "机动车", "conf": round(d_conf, 3), "risk": risk, "color": "#ef4444" if risk else "#f59e0b"})
            elif cid in VEHICLE_NONMOTOR:
                nonmotor += 1
                risk = in_zone
                if risk:
                    intrude += 1
                dets.append({"bbox": box, "kind": "nonmotor", "label": "非机动车", "conf": round(d_conf, 3), "risk": risk, "color": "#f97316" if risk else "#fbbf24"})
            else:
                ped += 1
                dets.append({"bbox": box, "kind": "person", "label": "行人", "conf": round(d_conf, 3), "risk": False, "color": "#38bdf8"})
        stats = {"motor": motor, "nonmotor": nonmotor, "pedestrian": ped, "intrude": intrude, "alert": intrude > 0}

    elif mode == "fall":
        pose_res = vc.detect_poses(bgr, conf=0.25)
        poses = pose_res.get("poses", []) if isinstance(pose_res, dict) else pose_res
        low_cnt = 0
        for p in poses:
            box = [round(v, 1) for v in p["bbox"]]
            bw = max(1.0, box[2] - box[0])
            bh = max(1.0, box[3] - box[1])
            ratio = bw / bh
            risk = bool(p.get("low_posture", ratio >= 1.12))
            if risk:
                low_cnt += 1
            dets.append({
                "bbox": box,
                "kind": "person",
                "label": "疑似倒地" if risk else "正常姿态",
                "conf": round(float(p.get("confidence", p.get("conf", 0.0))), 3),
                "risk": risk,
                "color": "#ef4444" if risk else "#22c55e",
            })
        stats = {"people": len(dets), "low_posture": low_cnt, "alert": low_cnt > 0}

    elif mode == "fight":
        pose_res = vc.detect_poses(bgr, conf=0.22)
        poses = pose_res.get("poses", []) if isinstance(pose_res, dict) else pose_res
        boxes = [[round(v, 1) for v in p["bbox"]] for p in poses]
        kps_list = [p.get("keypoints") or [] for p in poses]
        close_flags = [False] * len(boxes)
        pairs = 0
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                hi = max(12.0, boxes[i][3] - boxes[i][1])
                hj = max(12.0, boxes[j][3] - boxes[j][1])
                max_h = max(hi, hj)
                # Gate 1: Same depth plane (reject front-row vs back-row perspective overlap!)
                if min(hi, hj) / max_h < 0.76:
                    continue
                if abs(boxes[i][3] - boxes[j][3]) > 0.24 * max_h:
                    continue
                # Gate 2: Real substantial overlap OR raised wrist keypoint intruding into other person's torso
                ov = _iou(boxes[i], boxes[j])
                wrist_hit = False
                for a_idx, b_box in ((i, boxes[j]), (j, boxes[i])):
                    kps = kps_list[a_idx]
                    if len(kps) >= 11:
                        for wk in (9, 10):
                            wx, wy = float(kps[wk][0]), float(kps[wk][1])
                            wconf = float(kps[wk][2]) if len(kps[wk]) > 2 else 1.0
                            if wconf >= 0.35 and (b_box[0] <= wx <= b_box[2]) and (b_box[1] <= wy <= b_box[3]):
                                wrist_hit = True
                                break
                if ov >= 0.22 or wrist_hit:
                    pairs += 1
                    close_flags[i] = True
                    close_flags[j] = True
        for idx, p in enumerate(poses):
            risk = close_flags[idx]
            dets.append({
                "bbox": boxes[idx],
                "kind": "person",
                "label": "近距肢体接触" if risk else "行人",
                "conf": round(float(p.get("confidence", p.get("conf", 0.0))), 3),
                "risk": risk,
                "color": "#ef4444" if risk else "#38bdf8",
            })
        stats = {"people": len(dets), "close_pairs": pairs, "alert": pairs > 0}

    elif mode == "gathering":
        res = vc.detect_crowd_tiled(bgr, conf=0.22)
        people = res.get("detections", []) if isinstance(res, dict) else res
        centers = [((d["bbox"][0] + d["bbox"][2]) * 0.5, (d["bbox"][1] + d["bbox"][3]) * 0.5) for d in people]
        n = len(people)
        radius = max(w, h) * 0.14
        visited = [False] * n
        cluster_id = [-1] * n
        cluster_sizes: dict[int, int] = {}
        cid = 0
        for i in range(n):
            if visited[i]:
                continue
            q = [i]
            visited[i] = True
            members = []
            while q:
                u = q.pop()
                members.append(u)
                for v in range(n):
                    if not visited[v] and math.hypot(centers[u][0] - centers[v][0], centers[u][1] - centers[v][1]) <= radius:
                        visited[v] = True
                        q.append(v)
            for m in members:
                cluster_id[m] = cid
            cluster_sizes[cid] = len(members)
            cid += 1
        max_cluster = max(cluster_sizes.values(), default=0)
        for i, d in enumerate(people):
            csize = cluster_sizes.get(cluster_id[i], 1)
            risk = csize >= 6
            conf_val = float(d.get("confidence", d.get("conf", 0.0)))
            dets.append({
                "bbox": [round(v, 1) for v in d["bbox"]],
                "kind": "person",
                "label": f"聚集簇({csize}人)" if risk else "行人",
                "conf": round(conf_val, 3),
                "risk": risk,
                "color": "#ef4444" if risk else "#22d3ee",
            })
        stats = {"people": n, "max_cluster": max_cluster, "alert": max_cluster >= 6}

    elif mode == "knife":
        obj_res = vc.detect_objects(bgr, model="yolov8s.onnx", conf=0.22, classes=KNIFE_CLASSES | {0})
        objs = obj_res.get("detections", []) if isinstance(obj_res, dict) else obj_res
        suspicious = 0
        for d in objs:
            cid = int(d["class_id"])
            box = [round(v, 1) for v in d["bbox"]]
            d_conf = float(d.get("confidence", d.get("conf", 0.0)))
            risk = cid in KNIFE_CLASSES
            if risk:
                suspicious += 1
            dets.append({
                "bbox": box,
                "kind": "item" if risk else "person",
                "label": "疑似涉险物品" if risk else "行人",
                "conf": round(d_conf, 3),
                "risk": risk,
                "color": "#ef4444" if risk else "#38bdf8",
            })
        stats = {"total": len(dets), "suspicious": suspicious, "alert": suspicious > 0}

    elif mode in ("trace", "mask", "search"):
        obj_res = vc.detect_objects(bgr, model="yolov8s.onnx", conf=0.26, classes={0, 1, 2, 3, 5, 7, 24, 26, 28})
        objs = obj_res.get("detections", []) if isinstance(obj_res, dict) else obj_res
        hit_cnt = 0
        q_text = (query or "").strip()
        bag_names = {24: "双肩包", 26: "手提包", 28: "行李箱"}
        veh_names = {1: "自行车", 2: "小汽车", 3: "电动车", 5: "公交车", 7: "货车"}
        for d in objs:
            cid = int(d["class_id"])
            box = [round(v, 1) for v in d["bbox"]]
            d_conf = float(d.get("confidence", d.get("conf", 0.0)))
            x1, y1, x2, y2 = [max(0, int(round(v))) for v in box]
            x2, y2 = min(w, max(x1 + 2, x2)), min(h, max(y1 + 2, y2))
            if cid == 0:
                app_info = vc.extract_nonbio_appearance(bgr, box)
                top_c = app_info.get("upper_color", "深色")
                bot_c = app_info.get("lower_color", "深色")
                kws = [f"{top_c}上衣", f"{bot_c}下装", top_c, bot_c, "行人", "上衣", "裤子"]
                if mode == "mask":
                    # Non-biometric head/upper region contrast heuristic for advisory review
                    risk = (top_c in ("黑色", "深灰", "红色")) and (d_conf >= 0.45)
                    lbl = f"特殊装束提示({top_c})" if risk else f"行人({top_c})"
                elif mode == "search":
                    lbl = f"{top_c}上衣/{bot_c}下装"
                    risk = _match_search_query(q_text, "person", "行人", [top_c, bot_c]) if q_text else (d_conf >= 0.45)
                else:
                    risk = d_conf >= 0.45
                    lbl = f"{top_c}上衣/{bot_c}下装"
                if risk:
                    hit_cnt += 1
                dets.append({
                    "bbox": box,
                    "kind": "person",
                    "label": lbl,
                    "conf": round(d_conf, 3),
                    "risk": risk,
                    "color": "#f59e0b" if risk else "#38bdf8",
                    "attrs": {
                        "upper_color": top_c,
                        "upper_hex": app_info.get("upper_hex", "#475569"),
                        "lower_color": bot_c,
                        "lower_hex": app_info.get("lower_hex", "#475569"),
                    },
                    "keywords": kws,
                })
            elif cid in bag_names:
                bag_type = bag_names[cid]
                patch = bgr[y1:y2, x1:x2]
                bag_c, bag_hex = vc.classify_hsv_color(patch)
                lbl = f"{bag_c}{bag_type}"
                kws = [lbl, bag_type, bag_c, "随身包具", "包"]
                risk = _match_search_query(q_text, "bag", bag_type, [bag_c]) if (mode == "search" and q_text) else True
                if risk:
                    hit_cnt += 1
                dets.append({
                    "bbox": box,
                    "kind": "bag",
                    "label": lbl,
                    "conf": round(d_conf, 3),
                    "risk": risk,
                    "color": "#a855f7",
                    "attrs": {"item_type": bag_type, "color": bag_c, "color_hex": bag_hex},
                    "keywords": kws,
                })
            else:
                veh_type = veh_names.get(cid, "非机动车" if cid in VEHICLE_NONMOTOR else "机动车")
                pw, ph = max(2, x2 - x1), max(2, y2 - y1)
                patch = bgr[y1 + int(ph * 0.2):y2 - int(ph * 0.15), x1 + int(pw * 0.15):x2 - int(pw * 0.15)]
                if patch.size == 0:
                    patch = bgr[y1:y2, x1:x2]
                veh_c, veh_hex = vc.classify_hsv_color(patch)
                cat = "非机动车" if cid in VEHICLE_NONMOTOR else "机动车"
                lbl = f"{veh_c}{veh_type}"
                kws = [lbl, veh_type, cat, veh_c, "车"]
                risk = _match_search_query(q_text, "vehicle", veh_type, [veh_c]) if (mode == "search" and q_text) else False
                if risk:
                    hit_cnt += 1
                dets.append({
                    "bbox": box,
                    "kind": "vehicle",
                    "label": lbl,
                    "conf": round(d_conf, 3),
                    "risk": risk,
                    "color": "#f59e0b" if risk else "#22d3ee",
                    "attrs": {"vehicle_type": veh_type, "category": cat, "color": veh_c, "color_hex": veh_hex},
                    "keywords": kws,
                })
        stats = {"total": len(dets), "matched": hit_cnt, "alert": hit_cnt > 0, "query": q_text}

    else:  # command (#10 multi-engine fusion)
        obj_res = vc.detect_objects(bgr, model="yolov8s.onnx", conf=0.26, classes={0, 1, 2, 3, 5, 7, 43, 76})
        objs = obj_res.get("detections", []) if isinstance(obj_res, dict) else obj_res
        risk_cnt = 0
        for d in objs:
            cid = int(d["class_id"])
            box = [round(v, 1) for v in d["bbox"]]
            d_conf = float(d.get("confidence", d.get("conf", 0.0)))
            if cid in KNIFE_CLASSES:
                risk = True
                lbl, col, k = "疑似涉险物品", "#ef4444", "item"
            elif cid in VEHICLE_MOTOR | VEHICLE_NONMOTOR:
                risk = _in_center_zone(box, w, h)
                lbl = "机动车" if cid in VEHICLE_MOTOR else "非机动车"
                col, k = ("#f97316" if risk else "#fbbf24"), "vehicle"
            else:
                risk = False
                lbl, col, k = "行人", "#38bdf8", "person"
            if risk:
                risk_cnt += 1
            dets.append({"bbox": box, "kind": k, "label": lbl, "conf": round(d_conf, 3), "risk": risk, "color": col})
        stats = {"total": len(dets), "risk_events": risk_cnt, "alert": risk_cnt > 0 or len(dets) >= 12}

    return dets, stats


def _find_ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in [
        r"C:\Users\16852\Doubao\tools\ffmpeg\bin\ffmpeg.exe",
        "/usr/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
    ]:
        if Path(cand).is_file():
            return cand
    return None


def ensure_demo_video(mode: str) -> Path | None:
    """Create a smooth 8-second H.264 pan/zoom showcase MP4 from real street photos if missing."""
    meta = MODE_META.get(mode)
    if not meta:
        return None
    DEMO_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = DEMO_VIDEO_DIR / meta["demo_file"]
    if out_mp4.is_file() and out_mp4.stat().st_size > 20000:
        return out_mp4

    pool = SHARED_DIR / "t01_verify_pool"
    imgs: list[np.ndarray] = []
    for fn in meta["demo_sources"]:
        p = pool / fn
        if p.is_file():
            im = cv2.imdecode(np.frombuffer(p.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            if im is not None:
                imgs.append(im)
    if not imgs:
        return None

    # Synthesize 8s @ 15fps = 120 smooth panning/zooming frames (960x540) using ASCII temp path for OpenCV on Windows
    import tempfile
    tw, th = 960, 540
    fps = 15
    total_frames = 120
    tmp_avi = Path(tempfile.gettempdir()) / f"t01_tmp_{mode}.mp4"
    writer = cv2.VideoWriter(str(tmp_avi), cv2.VideoWriter_fourcc(*"mp4v"), fps, (tw, th))
    if not writer.isOpened():
        return None

    try:
        for i in range(total_frames):
            src = imgs[0] if (i < 60 or len(imgs) < 2) else imgs[1]
            sh, sw = src.shape[:2]
            # Fit with 1.18x zoom margin for smooth horizontal surveillance pan
            scale = max((tw * 1.18) / max(1, sw), (th * 1.18) / max(1, sh))
            nw, nh = max(tw + 2, int(sw * scale)), max(th + 2, int(sh * scale))
            resized = cv2.resize(src, (nw, nh), interpolation=cv2.INTER_LINEAR)
            local_t = (i % 60) / 59.0
            dx = int((nw - tw) * (0.1 + 0.8 * local_t))
            dy = int((nh - th) * (0.5 + 0.15 * math.sin(local_t * math.pi)))
            dy = max(0, min(nh - th, dy))
            dx = max(0, min(nw - tw, dx))
            frame = resized[dy : dy + th, dx : dx + tw]
            writer.write(frame)
    finally:
        writer.release()

    ffmpeg = _find_ffmpeg()
    if ffmpeg:
        tmp_h264 = Path(tempfile.gettempdir()) / f"t01_h264_{mode}.mp4"
        cmd = [
            ffmpeg, "-y", "-i", str(tmp_avi),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "24",
            "-movflags", "+faststart", str(tmp_h264),
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
        tmp_avi.unlink(missing_ok=True)
        if res.returncode == 0 and tmp_h264.is_file():
            shutil.move(str(tmp_h264), str(out_mp4))
            return out_mp4
    # Fallback if ffmpeg absent
    if tmp_avi.is_file():
        shutil.move(str(tmp_avi), str(out_mp4))
        return out_mp4
    return None


def analyze_video_file(video_path: Path, mode: str, *, sample_fps: float = 2.5, max_frames: int = 24, query: str = "") -> dict[str, Any]:
    """Run offline ONNX + IoU tracking on an MP4/WebM/MOV video file."""
    import tempfile
    t0 = time.perf_counter()
    cap = cv2.VideoCapture(str(video_path))
    tmp_copy: Path | None = None
    if not cap.isOpened():
        # Windows OpenCV fallback for non-ASCII file paths
        tmp_copy = Path(tempfile.gettempdir()) / f"t01_cap_{uuid.uuid4().hex[:10]}{video_path.suffix or '.mp4'}"
        shutil.copyfile(video_path, tmp_copy)
        cap = cv2.VideoCapture(str(tmp_copy))
    if not cap.isOpened():
        if tmp_copy:
            tmp_copy.unlink(missing_ok=True)
        raise ValueError("无法打开视频文件，请确认是有效的 MP4 / WebM / MOV 视频")

    native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    if native_fps <= 1 or native_fps > 120:
        native_fps = 25.0
    total_native = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 960)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 540)
    duration_s = round(total_native / native_fps, 2) if total_native > 0 else 0.0

    step = max(1, int(round(native_fps / max(1.0, sample_fps))))
    if total_native > 0 and (total_native / step) > max_frames:
        step = max(1, int(math.ceil(total_native / max_frames)))

    tracker = SimpleIoUTracker()
    frames_out: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    last_alert_ts = -9.0
    unique_tracks: set[int] = set()
    peak_count = 0

    idx = 0
    sampled = 0
    try:
        while sampled < max_frames:
            ok, bgr = cap.read()
            if not ok:
                break
            if idx % step == 0:
                ts = round(idx / native_fps, 2)
                raw_dets, stats = _detect_frame(bgr, mode, query=query)
                tracked = tracker.update(raw_dets, ts)
                for d in tracked:
                    unique_tracks.add(d["track_id"])
                peak_count = max(peak_count, len(tracked))

                # Multi-frame anti-flicker alert check
                risk_tracks = [d for d in tracked if d.get("risk")]
                sustained = [d for d in risk_tracks if d.get("streak", 0) >= 2]
                is_alert = bool(sustained) or (mode in ("crowd", "gathering") and stats.get("alert"))
                if is_alert and (ts - last_alert_ts) >= 1.5:
                    last_alert_ts = ts
                    if mode == "traffic":
                        msg = f"检测到 {len(risk_tracks)} 辆车辆连续穿行步行禁行区（轨迹 ID #{risk_tracks[0]['track_id']}，估速 {risk_tracks[0]['speed_px_s']} px/s）"
                    elif mode == "crowd":
                        msg = f"客流动态达到 {stats.get('level')}（检出 {stats.get('count')} 人，密度 {stats.get('density')} 人/万像素）"
                    elif mode == "fall":
                        msg = f"检测到人员持续低姿态（轨迹 ID #{risk_tracks[0]['track_id']}，请人工复核是否倒地）"
                    elif mode == "fight":
                        msg = f"检测到 {stats.get('close_pairs')} 对近距肢体接触轨迹（请人工复核是否冲突）"
                    elif mode == "gathering":
                        msg = f"形成 {stats.get('max_cluster')} 人异常聚集簇（全画 {stats.get('people')} 人）"
                    elif mode == "trace":
                        msg = f"持续锁定非生物外观轨迹 ID #{risk_tracks[0]['track_id']}（{risk_tracks[0]['label']}）"
                    elif mode == "mask":
                        msg = f"检测到 {risk_tracks[0]['label']}（轨迹 ID #{risk_tracks[0]['track_id']}，请人工复核）"
                    elif mode == "search":
                        msg = f"视频帧语义命中目标 {len(risk_tracks)} 处（{risk_tracks[0]['label']}）"
                    elif mode == "command":
                        msg = f"多路融合预警：检出 {stats.get('total')} 个动态目标，{stats.get('risk_events')} 处风险轨迹待复核"
                    else:
                        msg = f"多帧确认检出疑似涉险物品（轨迹 ID #{risk_tracks[0]['track_id']}）"
                    alerts.append({
                        "time_s": ts,
                        "time_label": f"{int(ts // 60):02d}:{ts % 60:04.1f}",
                        "severity": "高风险" if (mode != "crowd" or stats.get("level") == "红色预警") else "中风险",
                        "message": msg,
                        "track_ids": [d["track_id"] for d in risk_tracks[:4]],
                    })

                frames_out.append({
                    "t": ts,
                    "detections": tracked,
                    "stats": stats,
                })
                sampled += 1
            idx += 1
    finally:
        cap.release()
        if tmp_copy:
            tmp_copy.unlink(missing_ok=True)

    if duration_s <= 0 and frames_out:
        duration_s = round(frames_out[-1]["t"] + 0.3, 2)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "mode": mode,
        "meta": MODE_META.get(mode, {}),
        "width": width,
        "height": height,
        "fps": round(native_fps, 2),
        "duration_s": duration_s,
        "sampled_frames": len(frames_out),
        "elapsed_ms": elapsed_ms,
        "summary": {
            "unique_tracks": len(unique_tracks),
            "peak_objects": peak_count,
            "alert_count": len(alerts),
            "status": "存在动态风险提示·待人工复核" if alerts else "视频巡检平稳·未见持续异常",
        },
        "alerts": alerts,
        "frames": frames_out,
    }


def _init_video_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path), timeout=10) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS video_jobs (
                video_id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                duration_s REAL DEFAULT 0,
                sampled_frames INTEGER DEFAULT 0,
                alert_count INTEGER DEFAULT 0,
                summary_json TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )


def mount_video_routes(app: FastAPI, mode: str, db_path: Path) -> None:
    """Mount universal offline video dynamic recognition routes onto a T01 FastAPI app."""
    _init_video_db(db_path)
    UPLOAD_VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    @app.get("/api/video/widget.js")
    def _serve_video_widget() -> Response:
        if not WIDGET_JS_PATH.is_file():
            return Response("// widget missing", media_type="application/javascript")
        meta_json = json.dumps({"mode": mode, **(MODE_META.get(mode) or {})}, ensure_ascii=False)
        body = f"window.__T01_VIDEO_META__ = {meta_json};\n" + WIDGET_JS_PATH.read_text("utf-8")
        return Response(body, media_type="application/javascript; charset=utf-8")

    @app.get("/api/video/demos")
    def _list_demos() -> dict[str, Any]:
        meta = MODE_META.get(mode, {})
        demo_path = ensure_demo_video(mode)
        demos = []
        if demo_path and demo_path.is_file():
            demos.append({
                "demo_id": f"demo_{mode}",
                "title": meta.get("demo_title", "内置实景演示视频"),
                "size_kb": round(demo_path.stat().st_size / 1024, 1),
            })
        return {"mode": mode, "meta": meta, "demos": demos}

    @app.get("/api/video/file/{video_id}")
    def _stream_video(video_id: str) -> FileResponse:
        if video_id == f"demo_{mode}":
            p = ensure_demo_video(mode)
            if p and p.is_file():
                return FileResponse(p, media_type="video/mp4")
        with sqlite3.connect(str(db_path), timeout=10) as con:
            row = con.execute("SELECT file_path FROM video_jobs WHERE video_id=?", (video_id,)).fetchone()
        if not row or not Path(row[0]).is_file():
            raise HTTPException(404, "视频文件不存在")
        fp = Path(row[0])
        mt = "video/webm" if fp.suffix.lower() == ".webm" else "video/mp4"
        return FileResponse(fp, media_type=mt)

    @app.get("/api/video/jobs")
    def _list_jobs() -> dict[str, Any]:
        with sqlite3.connect(str(db_path), timeout=10) as con:
            rows = con.execute(
                "SELECT video_id, filename, duration_s, sampled_frames, alert_count, summary_json, created_at "
                "FROM video_jobs WHERE mode=? ORDER BY created_at DESC LIMIT 12",
                (mode,),
            ).fetchall()
        return {
            "mode": mode,
            "jobs": [
                {
                    "video_id": r[0],
                    "filename": r[1],
                    "duration_s": r[2],
                    "sampled_frames": r[3],
                    "alert_count": r[4],
                    "summary": json.loads(r[5]),
                    "created_at": r[6],
                }
                for r in rows
            ],
        }

    @app.post("/api/video/analyze")
    async def _analyze_video(
        file: UploadFile | None = File(default=None),
        demo_id: str | None = Form(default=None),
        query: str | None = Form(default=None),
    ) -> dict[str, Any]:
        q_text = (query or "").strip()
        if demo_id:
            video_path = ensure_demo_video(mode)
            if not video_path or not video_path.is_file():
                raise HTTPException(404, "内置演示视频不可用")
            video_id = f"demo_{mode}"
            cache_key = video_id if not q_text else f"{video_id}_q_{hashlib.sha256(q_text.encode('utf-8')).hexdigest()[:8]}"
            filename = MODE_META[mode]["demo_title"]
            # Return cached demo result if already analyzed
            with sqlite3.connect(str(db_path), timeout=10) as con:
                row = con.execute("SELECT result_json FROM video_jobs WHERE video_id=?", (cache_key,)).fetchone()
            if row:
                cached = json.loads(row[0])
                cached["cached"] = True
                return cached
        elif file is not None:
            raw = await file.read()
            if len(raw) > 45 * 1024 * 1024:
                raise HTTPException(400, "视频大小请控制在 45 MB 以内")
            if len(raw) < 1024:
                raise HTTPException(400, "视频文件内容无效")
            ext = Path(file.filename or "clip.mp4").suffix.lower()
            if ext not in (".mp4", ".webm", ".mov", ".avi", ".mkv"):
                ext = ".mp4"
            digest = hashlib.sha256(raw).hexdigest()[:12]
            video_id = f"vid_{mode}_{digest}"
            cache_key = video_id if not q_text else f"{video_id}_q_{hashlib.sha256(q_text.encode('utf-8')).hexdigest()[:8]}"
            video_path = UPLOAD_VIDEO_DIR / f"{video_id}{ext}"
            video_path.write_bytes(raw)
            filename = file.filename or f"{video_id}{ext}"
        else:
            raise HTTPException(400, "请上传视频文件或选择内置演示视频")

        try:
            result = analyze_video_file(video_path, mode, query=q_text)
        except Exception as exc:
            raise HTTPException(400, f"视频解析失败：{exc}") from exc

        result["video_id"] = video_id
        result["filename"] = filename
        result["video_url"] = f"/api/video/file/{video_id}"
        result["cached"] = False

        with sqlite3.connect(str(db_path), timeout=10) as con:
            con.execute(
                """
                INSERT OR REPLACE INTO video_jobs
                (video_id, mode, filename, file_path, duration_s, sampled_frames, alert_count, summary_json, result_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cache_key,
                    mode,
                    filename,
                    str(video_path),
                    result["duration_s"],
                    result["sampled_frames"],
                    result["summary"]["alert_count"],
                    json.dumps(result["summary"], ensure_ascii=False),
                    json.dumps(result, ensure_ascii=False),
                    time.time(),
                ),
            )
        return result


def handle_video_http(handler: Any, mode: str, db_path: Path) -> bool:
    """Handle /api/video/* requests for stdlib BaseHTTPRequestHandler apps (#03, #08)."""
    from email.parser import BytesParser
    from email.policy import default as email_default

    raw_path = getattr(handler, "path", "").split("?", 1)[0]
    if not raw_path.startswith("/api/video/"):
        return False

    _init_video_db(db_path)
    UPLOAD_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    method = getattr(handler, "command", "GET").upper()

    def _reply(body: bytes | dict[str, Any], code: int = 200, ctype: str = "application/json; charset=utf-8") -> bool:
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        handler.send_response(code)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(data)
        return True

    if method == "GET":
        if raw_path == "/api/video/widget.js":
            if not WIDGET_JS_PATH.is_file():
                return _reply(b"// widget missing", 200, "application/javascript")
            meta_json = json.dumps({"mode": mode, **(MODE_META.get(mode) or {})}, ensure_ascii=False)
            body = (f"window.__T01_VIDEO_META__ = {meta_json};\n" + WIDGET_JS_PATH.read_text("utf-8")).encode("utf-8")
            return _reply(body, 200, "application/javascript; charset=utf-8")
        if raw_path == "/api/video/demos":
            meta = MODE_META.get(mode, {})
            dp = ensure_demo_video(mode)
            demos = [{"demo_id": f"demo_{mode}", "title": meta.get("demo_title", "内置实景演示视频"), "size_kb": round(dp.stat().st_size / 1024, 1)}] if (dp and dp.is_file()) else []
            return _reply({"mode": mode, "meta": meta, "demos": demos})
        if raw_path.startswith("/api/video/file/"):
            vid = raw_path.removeprefix("/api/video/file/")
            if vid == f"demo_{mode}":
                dp = ensure_demo_video(mode)
                if dp and dp.is_file():
                    return _reply(dp.read_bytes(), 200, "video/mp4")
            with sqlite3.connect(str(db_path), timeout=10) as con:
                row = con.execute("SELECT file_path FROM video_jobs WHERE video_id=?", (vid,)).fetchone()
            if row and Path(row[0]).is_file():
                fp = Path(row[0])
                mt = "video/webm" if fp.suffix.lower() == ".webm" else "video/mp4"
                return _reply(fp.read_bytes(), 200, mt)
            return _reply({"detail": "视频文件不存在"}, 404)
        return _reply({"detail": "未知视频接口"}, 404)

    if method == "POST" and raw_path == "/api/video/analyze":
        size = int(handler.headers.get("Content-Length", "0"))
        if size <= 0 or size > 45 * 1024 * 1024:
            return _reply({"detail": "视频大小须在 45 MB 以内"}, 400)
        ctype = handler.headers.get("Content-Type", "")
        raw_body = handler.rfile.read(size)
        msg = BytesParser(policy=email_default).parsebytes(
            f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw_body
        )
        demo_id = None
        up_bytes = None
        up_name = "clip.mp4"
        if msg.is_multipart():
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                if name == "demo_id":
                    demo_id = part.get_content().strip()
                elif name == "file":
                    up_bytes = part.get_payload(decode=True)
                    up_name = part.get_filename() or "clip.mp4"
        elif "application/x-www-form-urlencoded" in ctype.lower():
            from urllib.parse import parse_qs
            parsed = parse_qs(raw_body.decode("utf-8", errors="ignore"))
            if parsed.get("demo_id"):
                demo_id = parsed["demo_id"][0].strip()
        elif "application/json" in ctype.lower():
            try:
                jdata = json.loads(raw_body.decode("utf-8"))
                if isinstance(jdata, dict) and jdata.get("demo_id"):
                    demo_id = str(jdata["demo_id"]).strip()
            except Exception:
                pass
        if demo_id:
            video_path = ensure_demo_video(mode)
            if not video_path or not video_path.is_file():
                return _reply({"detail": "内置演示视频不可用"}, 404)
            video_id = f"demo_{mode}"
            filename = MODE_META[mode]["demo_title"]
            with sqlite3.connect(str(db_path), timeout=10) as con:
                row = con.execute("SELECT result_json FROM video_jobs WHERE video_id=?", (video_id,)).fetchone()
            if row:
                cached = json.loads(row[0])
                cached["cached"] = True
                return _reply(cached)
        elif up_bytes and len(up_bytes) >= 1024:
            ext = Path(up_name).suffix.lower()
            if ext not in (".mp4", ".webm", ".mov", ".avi", ".mkv"):
                ext = ".mp4"
            digest = hashlib.sha256(up_bytes).hexdigest()[:12]
            video_id = f"vid_{mode}_{digest}"
            video_path = UPLOAD_VIDEO_DIR / f"{video_id}{ext}"
            video_path.write_bytes(up_bytes)
            filename = up_name
        else:
            return _reply({"detail": "请上传视频文件或选择内置演示视频"}, 400)
        try:
            result = analyze_video_file(video_path, mode)
        except Exception as exc:
            return _reply({"detail": f"视频解析失败：{exc}"}, 400)
        result["video_id"] = video_id
        result["filename"] = filename
        result["video_url"] = f"/api/video/file/{video_id}"
        result["cached"] = False
        with sqlite3.connect(str(db_path), timeout=10) as con:
            con.execute(
                """
                INSERT OR REPLACE INTO video_jobs
                (video_id, mode, filename, file_path, duration_s, sampled_frames, alert_count, summary_json, result_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    video_id, mode, filename, str(video_path), result["duration_s"],
                    result["sampled_frames"], result["summary"]["alert_count"],
                    json.dumps(result["summary"], ensure_ascii=False),
                    json.dumps(result, ensure_ascii=False), time.time(),
                ),
            )
        return _reply(result)
    return _reply({"detail": "不支持的请求"}, 405)

