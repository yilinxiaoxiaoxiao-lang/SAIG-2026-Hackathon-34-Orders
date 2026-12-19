from io import BytesIO
from pathlib import Path
from functools import lru_cache
from PIL import ImageOps, Image, ImageDraw, ImageFont
from pydantic import Field
from core.state import Input, clean, enhance, require, student, uid
from core import db
from generate_data import STYLES, ZONES

from typing import Literal
from copy import deepcopy

books = {}
tones = ["治愈手账", "校园微报", "暖心明信片"]
PERSONA_STYLE_GUIDES = {
    "软萌社恐": "语气轻柔客气、微微害羞又真诚感激（如「那个…」「谢谢你呀」），带有细腻软萌的校园感",
    "热心话痨": "热情爽朗、爱唠嗑支招、充满武汉校园烟火气（如「哈哈」「包在我身上」「路上慢点」），温暖自来熟",
    "严谨学霸": "条理清晰、讲究时间地点核对又暗藏细心关怀（如「核对清单」「路线顺路」「准时交接」），克制靠谱",
}
TONE_GUIDES = {
    "治愈手账": "细腻温柔的校园手账风，像睡前贴在手账本里的短记，有微风、热气、雨声或笑脸等真实画面感，温暖治愈",
    "校园微报": "轻快鲜活的校园微报快讯风，可用「校园互助快讯｜」开头，节奏明快，突出顺路接力效率与暖心瞬间",
    "暖心明信片": "温柔真挚的明信片书信风，可用「致今天顺路的你：」开头，向顺路搭子轻声道谢并约定下次换我顺路",
}


class Restyle(Input):
    diary_id: str
    tone: Literal["治愈手账","校园微报","暖心明信片"]
    use_llm: bool = False


def save_book(book, *, style: str = "", image_rel_path: str = "", is_sample: bool = False):
    db.save_diary_entry(book, style=style, image_rel_path=image_rel_path, is_sample=is_sample)


def restyle(d: Restyle):
    require(d.diary_id in books, "日记不存在",404)
    b = deepcopy(books[d.diary_id])
    k = uid()
    theme, details = b["theme"], b["achievement"]
    if d.tone == tones[1]:
        b["body"] = f"校园互助快讯｜{theme}顺利交接。{details}。两位同学的对话记录了这次接力，今天的好消息，来自一次顺路的约定。"
    elif d.tone == tones[2]:
        b["body"] = f"致今天顺路的你：还记得「{theme}」吗？你说可以帮忙的时候，我就松了一口气。想把这张小卡片寄给你。愿你下次需要帮助时，也有人刚好顺路。"
    elif d.tone == tones[0] and b["body"].startswith(("校园互助快讯｜", "致今天顺路的你：")):
        b["body"] = f"把今天的「{theme}」收进手账里。{details}，风吹过楼下公共区的时候，那句“我顺路”让整天都亮了起来。"
    pair = " × ".join(f"{r['name']}({r['personality']})" for r in b.get("dialogue", [])[:2]) or "两位校园豚豚"
    tone_guide = TONE_GUIDES.get(d.tone, "温暖真挚的校园互助风")
    prompt = (
        f"请以「{d.tone}」风格润色这篇武汉校园互助日记（{tone_guide}）。"
        f"互助主题：「{theme}」；互助搭子：{pair}；战绩：{details}；原文参考：{b['body']}。"
        "要求：写一段60-115字（严禁超过130字）有画面感、自然真挚的校园互助日记正文，可融入樱花、微风、热气或雨声等细节，不套用空洞口号，严禁出现真实姓名、手机号、学号、宿舍门牌号或课表。"
        '仅返回JSON：{"body":"..."}'
    )
    extra = enhance(d.use_llm, prompt)
    cand = extra.get("body")
    if isinstance(cand, str):
        cand = " ".join(cand.strip().split())
        if 25 <= len(cand) <= 130 and clean(cand):
            b["body"] = cand
    b.update(diary_id=k, mood=d.tone, share_url=f"/api/diary/{k}/share.png")
    books[k]=b
    save_book(b, style=d.tone, is_sample=False)
    db.record_audit_event(
        "diary_restyle",
        f"改写豚豚日记 {d.diary_id} -> {k} ({d.tone})",
        {"source_diary_id": d.diary_id, "diary_id": k, "tone": d.tone},
    )
    return b
notice = "豚豚形象仅用于本题演示，不作任何商业用途"
fonts = [Path("C:/Windows/Fonts") / n for n in ("msyhbd.ttc", "msyh.ttc", "simhei.ttf")]


class Diary(Input):
    agent_a: str = "STU_001"
    agent_b: str = "STU_002"
    theme: str = Field(min_length=1, max_length=24)
    building: str = "枫园3栋"
    points: int = Field(default=5, gt=0, le=100000)
    minutes: int = Field(default=12, ge=0, le=1440)
    use_llm: bool = False


def identity(u):
    if u in STYLES:
        return ["团子豚", "拿铁豚", "极客豚"][STYLES.index(u)], u
    s = student(u)
    return s["tuntun_name"], s["personality"]


def proposal(style, accepted, item):
    lines = [
        f"我刚好顺路，可以帮你捎上{item}，在公共区碰头好吗？",
        f"交给我吧！{item}我来带，到了就在这里喊你。",
        f"路线合适，我可以接这单。交接时一起核对一下{item}吧。",
    ] if accepted else [
        "这趟我可能赶不上，别让你久等了。",
        "这回绕得有点远，下次顺路再喊我呀！",
        "这次时间不合适，先让其他同学接吧。",
    ]
    return lines[STYLES.index(style)]


def voice(style, text, minutes=12):
    return [
        f"那个…{text}，可以吗 (｡•ᴗ•｡)",
        f"哈哈，{text}！顺便提醒你，路上慢点呀！",
        f"【核对清单】1. {text}  2. 用时 {minutes} 分钟。",
    ][STYLES.index(style)]


def generate(d: Diary, key=None, story=None):
    require(clean(d.theme) and d.building in ZONES, "请使用虚拟互助主题和楼栋")
    people = list(map(identity, (d.agent_a, d.agent_b)))
    lines = [
        f"想请你帮忙{d.theme}",
        f"我来帮忙，就在{d.building}交接",
        "到楼下我挥挥手",
        "交接完成，记得收好",
    ]
    elapsed = f"{d.minutes} 分钟" if d.minutes else "不到 1 分钟"
    body = story or (
        f"今天的小事叫「{d.theme}」。在{d.building}楼下，我一眼认出了那只挥得像小风车的手。"
        f"从开口到说谢谢，只过了{elapsed}。回去的路上，我也把自己的空闲时间勾上了。下次，换我顺路。"
    )
    (name_a, style_a), (name_b, style_b) = people
    guide_a = PERSONA_STYLE_GUIDES.get(style_a, style_a)
    guide_b = PERSONA_STYLE_GUIDES.get(style_b, style_b)
    prompt = (
        f"围绕武汉校园互助主题「{d.theme}」（交接点：{d.building}公共区，积分：{d.points}，耗时：{elapsed}），"
        f"为甲方 {name_a}（{style_a}：{guide_a}）与乙方 {name_b}（{style_b}：{guide_b}）创作四轮互动对话和一篇温暖校园互助日记。"
        "要求：1) lines 为长度4的字符串数组，依次由甲方、乙方、甲方、乙方说出（第1句开口求助、第2句应答约楼下、第3句楼下接头细节、第4句交接道别），每句10-26字（严禁超过28字），高度贴合各自性格且有画面感；"
        "2) body 为60-115字（严禁超过130字）温暖真挚的校园互助日记正文，结合主题、楼栋与两位豚豚的互动小细节；"
        "3) 严禁出现真实姓名、手机号、学号、宿舍门牌号或课表。"
        '仅返回JSON：{"lines":["...","...","...","..."],"body":"..."}'
    )
    extra = enhance(d.use_llm, prompt)
    ll = extra.get("lines")
    used_llm_lines = False
    if isinstance(ll, list) and len(ll) == 4:
        cleaned_ll = [" ".join(t.strip().split()) if isinstance(t, str) else "" for t in ll]
        if all(0 < len(t) <= 28 and clean(t) for t in cleaned_ll):
            lines = cleaned_ll
            used_llm_lines = True
    cand_body = extra.get("body")
    if isinstance(cand_body, str):
        cand_body = " ".join(cand_body.strip().split())
        if 25 <= len(cand_body) <= 130 and clean(cand_body):
            body = cand_body
    dialogue = [
        dict(
            name=n,
            personality=p,
            text=lines[i] if used_llm_lines else voice(p, lines[i], d.minutes),
        )
        for i, (n, p) in enumerate(people * 2)
    ]
    k = key or uid()
    is_sample = bool(key and str(key).startswith("sample"))
    books[k] = dict(
        diary_id=k,
        theme=d.theme,
        dialogue=dialogue,
        body=body,
        mood=["鼓起勇气", "快乐传递", "默契满分"][STYLES.index(people[0][1])],
        achievement=f"{d.points} 积分   /   {d.building}   /   {elapsed}",
        share_url=f"/api/diary/{k}/share.png",
    )
    save_book(books[k], style=books[k]["mood"], is_sample=is_sample)
    if not is_sample:
        db.record_audit_event(
            "diary_generate",
            f"生成豚豚日记 {k}：{d.theme}",
            {"diary_id": k, "theme": d.theme, "mood": books[k]["mood"]},
        )
    return books[k]


samples = [
    generate(
        Diary(
            agent_a=STYLES[i],
            agent_b=STYLES[(i + 1) % 3],
            theme=t,
            building=list(ZONES)[i],
            minutes=8 + i * 4,
            points=3 + i,
        ),
        f"sample{i + 1}",
        b,
    )
    for i, (t, b) in enumerate(
        [
            (
                "带热干面",
                "我把求助删了三次才发出去。拿铁豚却秒回，还把芝麻酱单独装好。八分钟后，纸袋热乎乎的，上面画着一张笑脸。原来开口这件事，练习一次就能容易一点。",
            ),
            (
                "送雨伞",
                "极客豚算准了雨到的时间，却没算到我带了两把伞。我们踩着水洼走过樱园，顺手把另一把借给了屋檐下的小伙伴。今天的雨，刚好够三个人认识。",
            ),
            (
                "打印讲义",
                "核对完页码，发现多出一页。团子豚紧张地指了指背面，原来是手绘的复习地图。计划表里没有这一项，我决定给今天加一行，叫作意外的好运。",
            ),
        ]
    )
]

if not db.is_ephemeral():
    for _k, _b in db.load_diary_entries().items():
        if _k not in books:
            books[_k] = _b


@lru_cache(32)
def card(diary_id: str):
    require(diary_id in books, "日记不存在", 404)
    b = books[diary_id]
    im = Image.new("RGB", (750, 1100))
    g = ImageDraw.Draw(im)
    ink = "#163e48"
    for y in range(1100):
        g.line((0, y, 750, y), fill=(224 + y // 70, 242 + y // 150, 254 - y // 52))

    def label(
        x, y, t, size=24, color=ink, bold=False, center=False, width=630, limit=4
    ):
        f = ImageFont.truetype(
            str(
                next(
                    p for p in (fonts if bold else fonts[1:] + fonts[:1]) if p.exists()
                )
            ),
            size,
        )
        lines = [""]
        for ch in " ".join(t.split()):
            if f.getlength(lines[-1] + ch) > width:
                lines.append("")
            lines[-1] += ch
        if len(lines) > limit:
            lines[limit - 1] = lines[limit - 1][:-1] + "…"
        for i, line in enumerate(lines[:limit]):
            g.text(
                (x, y + i * (size + 10)),
                line,
                font=f,
                fill=color,
                anchor="mt" if center else "lt",
            )

    label(375, 43, "武 汉 市 青 年 卡    /    CAMPUS NOTES", 20, center=True)
    label(375, 92, "豚豚日记", 54, bold=True, center=True)
    for i, r in enumerate(b["dialogue"][:2]):
        x = 216 + i * 318
        style = r["personality"]
        key = r.get("avatar") or {"团子豚":"default","可可豚":"scholar","月牙豚":"social","章鱼豚":"shy"}.get(r["name"],["shy","social","scholar"][STYLES.index(style)])
        path = Path(__file__).resolve().parents[1]/"static"/"avatars"/f"tuntun_{key}.png"
        with Image.open(path) as src:
            avatar = ImageOps.fit(src.convert("RGB"),(166,166),method=Image.Resampling.LANCZOS)
        mask = Image.new("L",(664,664))
        ImageDraw.Draw(mask).ellipse((0,0,663,663),255)
        g.ellipse((x-89,173,x+89,351),"#fffefa","#b5eae8",3)
        im.paste(avatar,(x-83,179),mask.resize(avatar.size,Image.Resampling.LANCZOS))
        label(x, 360, r["name"] + " · " + style, 21, bold=True, center=True)
    for i,r in enumerate(b["dialogue"]):
        left = 48 + 64 * (i%2)
        top = 400 + 64 * i
        g.rounded_rectangle(
            (left, top, left + 590, top + 58), 18, ["#fffefa", "#cbf4ea"][i%2]
        )
        label(left + 23, top + 6, r["text"], 18, width=546, limit=2)
    g.rounded_rectangle((42, 662, 708, 1007), 35, "#fffdf7")
    label(
        75,
        692,
        b["theme"] + "   #" + b["mood"],
        28,
        "#08776e",
        True,
        width=595,
        limit=1,
    )
    label(75, 751, b["body"], 24, width=598, limit=5)
    label(375, 948, b["achievement"], 23, bold=True, center=True)
    label(375, 1041, notice, 21, "#99372c", True, True)
    out = BytesIO()
    im.save(out, "PNG")
    data = out.getvalue()
    cards_dir = db.runtime_asset_dir() / "diary_cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    card_file = cards_dir / f"{diary_id}.png"
    card_file.write_bytes(data)
    info = db.register_asset(
        card_file,
        category="diary_share_png",
        meta={"diary_id": diary_id, "theme": b["theme"], "mood": b["mood"]},
    )
    if info:
        db.update_diary_image_path(diary_id, info["rel_path"])
    return data
