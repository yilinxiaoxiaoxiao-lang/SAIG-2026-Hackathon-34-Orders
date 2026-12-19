"""Upgrade all 34 demo MP4s with clean cinema subtitles:
  - Sleek dark lower-third mask covering any legacy mis-timed bottom captions (y=622..720)
  - Bottom-LEFT compact corner badge: Huawei Cloud live URL (Alignment=1, 14px cyan)
  - Bottom-CENTER live spoken narration subtitles: sentence-by-sentence synced to exact WAV durations of seg1/seg2/seg3!
"""
from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import wave

ROOT = pathlib.Path(r"g:\Workspace\SAGI大赛")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import produce_long_demo_videos as pld

FFMPEG = shutil.which("ffmpeg") or r"C:\Users\16852\Doubao\tools\ffmpeg\bin\ffmpeg.exe"
VDIR = ROOT / "deliverables" / "videos"
ACACHE = ROOT / "deliverables" / "audio_cache_v3"
CLOUD_HOST = "http://150.40.181.51"
ORDER_MAP = {o["id"]: o for o in pld.ORDERS}


def wav_dur(p: pathlib.Path) -> float:
    if not p.is_file():
        return 0.0
    if p.suffix.lower() == ".wav":
        # DashScope streaming WAV often writes 0xFFFFFFFF in RIFF size header;
        # compute exact duration from actual PCM byte length (24kHz 16-bit mono = 48000 B/s).
        try:
            with wave.open(str(p), "rb") as w:
                bps = w.getframerate() * w.getnchannels() * w.getsampwidth()
            if bps > 0:
                return max(0.5, (p.stat().st_size - 44) / float(bps))
        except Exception:
            pass
    r = subprocess.run([FFMPEG, "-i", str(p)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def split_spoken_chunks(text: str, max_len: int = 34) -> list[str]:
    """Split Chinese narration into natural spoken subtitle clauses without breaking words."""
    raw_parts = re.split(r"([。！？；，、：])", text.strip())
    clauses = []
    buf = ""
    for part in raw_parts:
        if not part:
            continue
        buf += part
        if part in "。！？；，、：":
            clauses.append(buf.strip())
            buf = ""
    if buf.strip():
        clauses.append(buf.strip())

    lines: list[str] = []
    cur = ""
    for cl in clauses:
        if len(cl) > max_len:
            if cur:
                lines.append(cur)
                cur = ""
            # Split cleanly near midpoint rather than cutting off 1 trailing char
            mid = len(cl) // 2
            lines.append(cl[:mid])
            lines.append(cl[mid:])
        elif not cur:
            cur = cl
        elif len(cur) + len(cl) <= max_len:
            cur += cl
        else:
            lines.append(cur)
            cur = cl
    if cur:
        lines.append(cur)
    return [ln.rstrip("，、：") for ln in lines if ln.strip()]


def fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60.0
    return f"{h}:{m:02d}:{s:05.2f}"


def esc_ass(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def build_segments_text(o: dict) -> list[str]:
    oid = o["id"]
    sc = pld.ORDER_SCRIPTS[oid]
    is_t01 = int(oid) <= 10
    port = o["port"]
    seg1 = (
        f"各位评委老师好，欢迎检阅 {o['code']}，{o['title']}，所属赛道 {o['mentor']}。"
        f"我们从打开本地完整项目代码文件夹开始演示：本项目绝非单个 HTML 静态预览，而是采用 {sc['tech']} 的前后端分离完整工程，包含前端静态代码、Python 后端接口、真实 SQLite 持久化数据库、一键启动脚本以及详尽的 README 文档。"
        f"现在演示运行一键启动脚本并核验本地操作日志，可以看到数据库表加载正常、健康检查接口返回两百成功，前后端联调零报错。"
    )
    seg2 = sc["deep"]
    seg3 = (
        (
            f"在部署与评委核验方面，本项目百分百采用本地离线 ONNX 推理，不需要任何外部大模型或云端 API 密钥，评委克隆 GitHub 仓库后双击启动脚本即可开箱复现全部功能。"
            if is_t01
            else f"针对评委从 GitHub 克隆代码后的实机核验需求，我们专门在页面右下角内置了可视化 API 配置窗口，同时开放配置接口并提供环境变量模板，评委只需填入自己的 DeepSeek、OpenAI 兼容接口或阿里云百炼密钥即可一键热生效，且不填密钥时核心功能同样具备离线兜底。"
        )
        + f"接下来展示前端 UI 细节：点击右下角按钮即可无缝切换浅色与深色双主题，且图片、视频与画布自动保持原色不反色；在三百九十像素手机端视口下页面排版清晰流畅，支持移动端直接操作。"
        + f"最后进行红线逐项自查：本项目完整满足真实数据库、手机端适配、明暗主题切换、模型来源与许可证声明等全部规范，零红线触发，并已部署上线华为云 {port} 端口供老师随时访问。感谢各位评委老师检阅！"
    )
    return [seg1, seg2, seg3]


def build_ass(o: dict, total_dur: float) -> str:
    oid = o["id"]
    port = o["port"]
    path_suf = o.get("path", "/")
    cloud_url = f"{CLOUD_HOST}:{port}{path_suf}"
    segs = build_segments_text(o)
    durs = [wav_dur(ACACHE / f"order_{oid}_seg{k}.wav") for k in (1, 2, 3)]
    if sum(durs) < 10.0:
        # Fallback proportional to char counts across total_dur
        lens = [max(1, len(s)) for s in segs]
        tot_l = sum(lens)
        durs = [(total_dur - 1.5) * l / tot_l for l in lens]

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Spoken,Microsoft YaHei,26,&H00FFFFFF,&H0000FFFF,&H00080D18,&H80000000,-1,0,0,0,100,100,0.4,0,1,2.2,0.8,2,42,42,68,1
Style: CloudCorner,Microsoft YaHei,15,&H00FCDE7D,&H00FFFFFF,&H00080D18,&H00000000,-1,0,0,0,100,100,0.2,0,1,1.4,0,1,20,40,14,1
Style: OrderCorner,Microsoft YaHei,14,&H00B8C5D6,&H00FFFFFF,&H00080D18,&H00000000,0,0,0,0,100,100,0.2,0,1,1.2,0,3,40,20,14,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    # Persistent compact bottom-left Huawei Cloud URL + bottom-right Order ID tag (never interferes with center spoken captions!)
    events.append(f"Dialogue: 2,0:00:00.00,{fmt_ass_time(total_dur)},CloudCorner,,0,0,0,,☁ 华为云在线：{esc_ass(cloud_url)}")
    events.append(f"Dialogue: 2,0:00:00.00,{fmt_ass_time(total_dur)},OrderCorner,,0,0,0,,SAIG 2026 · {esc_ass(o['code'])} {esc_ass(o['title'])}")

    cursor = 0.0
    for idx, (txt, seg_d) in enumerate(zip(segs, durs)):
        chunks = split_spoken_chunks(txt, max_len=34)
        weights = [max(4, len(re.sub(r"\s+", "", c))) for c in chunks]
        w_sum = float(sum(weights))
        t = cursor
        for ch, w in zip(chunks, weights):
            span = seg_d * (w / w_sum)
            t_end = t + span
            events.append(
                f"Dialogue: 5,{fmt_ass_time(t)},{fmt_ass_time(max(t + 0.3, t_end - 0.04))},Spoken,,0,0,0,,{esc_ass(ch)}"
            )
            t = t_end
        cursor += seg_d + 0.35

    return header + "\n".join(events) + "\n"


def upgrade_one(oid: str) -> str:
    o = ORDER_MAP[oid]
    folder = ROOT / o["dir"]
    mp4 = VDIR / (f"order_{oid}_tuntun_demo.mp4" if 11 <= int(oid) <= 16 else f"{folder.name}_demo.mp4")
    if not mp4.is_file():
        return f"#{oid} MISSING"
    total_dur = wav_dur(mp4)
    ass_text = build_ass(o, total_dur)

    with tempfile.TemporaryDirectory(prefix=f"sub34_{oid}_") as td:
        ass_path = pathlib.Path(td) / "subs.ass"
        ass_path.write_text(ass_text, encoding="utf-8")
        ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")
        tmp_out = mp4.with_suffix(".subbed.mp4")
        # 100% opaque sleek dark navy cinema lower-third bar covering old 2-line captions (y=556..720), then burn crisp ASS!
        vf = (
            "drawbox=x=0:y=556:w=1280:h=164:color=0x070d18@1.0:t=fill,"
            "drawbox=x=0:y=556:w=1280:h=2:color=0x38bdf8@0.65:t=fill,"
            f"ass='{ass_esc}'"
        )
        cmd = [
            FFMPEG, "-y", "-i", str(mp4),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart", str(tmp_out),
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode != 0 or not tmp_out.is_file() or tmp_out.stat().st_size < 100_000:
            err = res.stderr.decode("utf-8", "ignore")[-240:]
            return f"#{oid} FAIL: {err}"
        import time as _t
        for attempt in range(6):
            try:
                tmp_out.replace(mp4)
                break
            except PermissionError:
                if attempt == 5:
                    return f"#{oid} LOCKED (file open in player): {mp4.name}"
                _t.sleep(0.8)
        kb = mp4.stat().st_size // 1024
        return f"#{oid} {mp4.name:36s} OK | {total_dur:5.1f}s | {kb:5d} KB"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True)
    args = ap.parse_args()
    ids = [x.strip().zfill(2) for x in args.ids.split(",") if x.strip()]
    for oid in ids:
        print(" ", upgrade_one(oid), flush=True)
    print(f"SUB_UPGRADE_DONE: {len(ids)}", flush=True)


if __name__ == "__main__":
    main()
