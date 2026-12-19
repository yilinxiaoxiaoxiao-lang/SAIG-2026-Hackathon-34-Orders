"""Build the local 1600 × 1080 demo set from the supplied venue photographs."""
from pathlib import Path
from PIL import Image, ImageEnhance, ImageOps

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_DIR = BASE_DIR / "sample_photos"
ORIGINALS = BASE_DIR / "static" / "real_samples"

CHECKPOINTS = [
    {
        "id": "P01",
        "name": "主入口门头桁架",
        "zone": "A区 · 南广场主入口",
        "primary_color_name": "蜂鸟橙",
        "layout": "arch_gate",
        "dimensions": "宽8.0m × 高4.2m × 进深1.2m",
        "must_check": ["蜂鸟橙主门头喷绘完整", "双立柱桁架包柱垂直", "顶部主标题灯箱点亮"],
        "ref_file": "ref_P01.png",
        "ok_file": "ok_P01.png",
    },
    {
        "id": "P02",
        "name": "主舞台背景LED大屏",
        "zone": "B区 · 中心演艺舞台",
        "primary_color_name": "活力橙与炭黑",
        "layout": "main_stage",
        "dimensions": "宽10.0m × 高5.0m（P3 LED主屏6×3.5m）",
        "must_check": ["居中LED主屏点亮无黑块", "两侧画面完整无缺失", "底部防撞围边平整"],
        "ref_file": "ref_P02.png",
        "ok_file": "ok_P02.png",
    },
    {
        "id": "P03",
        "name": "签到接待台与签到墙",
        "zone": "A区 · 礼宾序厅",
        "primary_color_name": "暖白与橙色",
        "layout": "checkin_wall",
        "dimensions": "背景墙6.0m×3.0m + 接待台3.2m×1.0m",
        "must_check": ["签到长墙画面绷平无褶皱", "前景接待台居中对齐", "台面指引台卡摆放就位"],
        "ref_file": "ref_P03.png",
        "ok_file": "ok_P03.png",
    },
    {
        "id": "P04",
        "name": "品牌打卡装置艺术区",
        "zone": "C区 · 滨江打卡广场",
        "primary_color_name": "橙白",
        "layout": "art_install",
        "dimensions": "立体装置4.0m × 3.2m × 1.5m",
        "must_check": ["几何模块无偏斜", "橙白模块拼接完整", "底座固定牢靠"],
        "ref_file": "ref_P04.png",
        "ok_file": "ok_P04.png",
    },
    {
        "id": "P05",
        "name": "嘉宾休息区与沙发卡座",
        "zone": "B区 · VIP贵宾区",
        "primary_color_name": "米色与墨绿",
        "layout": "vip_lounge",
        "dimensions": "围合区6.0m × 4.5m",
        "must_check": ["L型背景板围合完整", "3组卡座沙发朝向正确", "绿植软装与茶几配套"],
        "ref_file": "ref_P05.png",
        "ok_file": "ok_P05.png",
    },
    {
        "id": "P06",
        "name": "市集文创展陈区A组",
        "zone": "C区 · 蜂鸟创意市集",
        "primary_color_name": "橙白条纹",
        "layout": "market_booths",
        "dimensions": "连排展位 总长12.0m × 高2.8m",
        "must_check": ["木质展架对齐", "橙白条纹顶棚齐整", "电源插座通电正常"],
        "ref_file": "ref_P06.png",
        "ok_file": "ok_P06.png",
    },
    {
        "id": "P07",
        "name": "互动体验与抽奖区",
        "zone": "C区 · 互动游乐廊",
        "primary_color_name": "珊瑚红",
        "layout": "interactive_zone",
        "dimensions": "区域4.5m × 4.0m",
        "must_check": ["互动大屏柱通电亮屏", "抽奖转盘底座稳固", "排队地贴动线清晰"],
        "ref_file": "ref_P07.png",
        "ok_file": "ok_P07.png",
    },
    {
        "id": "P08",
        "name": "媒体采访与直播背景板",
        "zone": "B区 · 媒体间",
        "primary_color_name": "深海蓝",
        "layout": "media_backdrop",
        "dimensions": "宽4.5m × 高3.0m",
        "must_check": ["深蓝线框背景板居中", "话筒架位置正确", "两侧补光灯架安装稳固"],
        "ref_file": "ref_P08.png",
        "ok_file": "ok_P08.png",
    },
    {
        "id": "P09",
        "name": "音响控台与AV技术区",
        "zone": "B区 · 舞台中后场",
        "primary_color_name": "炭黑",
        "layout": "av_console",
        "dimensions": "围挡区3.5m × 2.5m",
        "must_check": ["控台黑色围挡闭合", "调音台与控台就位", "地面过线槽盖板盖实"],
        "ref_file": "ref_P09.png",
        "ok_file": "ok_P09.png",
    },
    {
        "id": "P10",
        "name": "应急通道与安全导视牌",
        "zone": "全区 · 东侧安全出口",
        "primary_color_name": "炭黑与橙色",
        "layout": "safety_exit",
        "dimensions": "通道净宽≥2.4m，导视牌高2.0m",
        "must_check": ["导视立牌醒目", "分区指示箭头清晰", "通道全程无杂物遮挡"],
        "ref_file": "ref_P10.png",
        "ok_file": "ok_P10.png",
    },
]

# Keep the original public sample URLs stable.
BAD_FILES = [
    "bad_P01_color.png", "bad_P02_missing_panel.png", "bad_P03_missing_wall.png",
    "bad_P04_tilted.png", "bad_P05_occluded.png", "bad_P06_color_error.png",
    "bad_P07_tilted.png", "bad_P08_offset.png", "bad_P09_occluded.png", "bad_P10_occluded.png",
]
FAULTS = {"P02": "LED 黑屏、前景遮挡", "P08": "背景板错用棕色木板"}
DEMO_MISMATCH_SAMPLES = [
    dict(checkpoint_id=cp["id"], filename=name, label=FAULTS.get(cp["id"], "错投其他点位照片"))
    for cp, name in zip(CHECKPOINTS, BAD_FILES, strict=True)
]


def generate_all():
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    for i, (cp, bad) in enumerate(zip(CHECKPOINTS, DEMO_MISMATCH_SAMPLES)):
        pid = cp["id"]
        with Image.open(ORIGINALS / f"{pid}_ok.jpg") as src:
            ref = ImageOps.fit(src.convert("RGB"), (1600, 1080), Image.Resampling.LANCZOS)
            ref.save(SAMPLE_DIR / cp["ref_file"], compress_level=2)
            ok = ImageOps.fit(ref.crop((10, 6, 1590, 1074)), ref.size, Image.Resampling.LANCZOS)
            ImageEnhance.Brightness(ok).enhance(.96).save(SAMPLE_DIR / cp["ok_file"], compress_level=2)
        other = CHECKPOINTS[(i + 3) % len(CHECKPOINTS)]["id"]
        source = f"{pid}_mismatch.jpg" if pid in FAULTS else f"{other}_ok.jpg"
        with Image.open(ORIGINALS / source) as src:
            ImageOps.fit(src.convert("RGB"), ref.size, Image.Resampling.LANCZOS).save(
                SAMPLE_DIR / bad["filename"], compress_level=2)


if __name__ == "__main__":
    generate_all()
