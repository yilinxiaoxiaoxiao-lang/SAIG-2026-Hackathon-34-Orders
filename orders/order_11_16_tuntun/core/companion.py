import json
import os
import re
from typing import Literal
from pydantic import Field
from core import state as _state
from core.state import DATA, Input, clean, enhance, require, lock, vault
from core import db
from core.a2a_engine import safe
from core.privacy_guard import attack, normalize, redact
from generate_data import ZONES

PRESETS = [
    dict(id=k, name=name, avatar=f"/static/avatars/tuntun_{k}.png",
         personality=personality, catchphrase=phrase, voice=voice, style_pref=pref)
    for k,name,personality,phrase,voice,pref in [
        ("default","团子豚","软萌陪伴","抱抱你呀","Cherry","量入为出"),
        ("scholar","可可豚","严谨学霸","来，划个重点","Serena","预算优先"),
        ("social","月牙豚","热心话痨","好嘞搭子","Ethan","效率优先"),
        ("shy","章鱼豚","软萌社恐","那个…我在呢","Cherry","省钱优先"),
    ]
]
LORE = {x["id"]: x for x in json.loads((DATA / "tuntun_lore_draft.json").read_text("utf8"))["characters"]}
ROSTER_LORE = json.loads((DATA / "tuntun_roster_lore.json").read_text("utf8"))["roster"]
legacy = {x["id"]: x["catchphrase"] for x in PRESETS}
for preset in PRESETS:
    preset.update(LORE[preset["id"]])
STORE = DATA / "persona.json"
titles = ["萌新豚","熟悉搭子","顺路好友","贴心伙伴","默契江城豚"]
_CAMPAIGN_ACTS = json.loads((DATA / "story_campaign.json").read_text("utf8"))["acts"]


def _normalize_persona(raw: dict) -> dict:
    p = dict(raw)
    origin = LORE[p["id"]]
    if p.get("catchphrase") == legacy[p["id"]]:
        p["catchphrase"] = origin["catchphrase"]
    p.update({k: v for k, v in origin.items() if k not in ("catchphrase", "personality")})
    p.setdefault("habits", [])
    p.setdefault("exp", 0)
    p.setdefault("bond", min(100, p["exp"] // 2))
    p.setdefault("completed_acts", [])
    p.setdefault("campaign_lore", [])
    return p


# TestClient regression runs must not overwrite the running demo.
standalone = db.is_ephemeral()
if standalone:
    current = _normalize_persona(dict(PRESETS[0], habits=[], exp=0, bond=0, completed_acts=[], campaign_lore=[]))
    db.seed_persona_profiles(PRESETS, current, titles)
    db.seed_story_progress(_CAMPAIGN_ACTS, current["completed_acts"], current["campaign_lore"])
else:
    _saved_persona = db.load_active_persona()
    if _saved_persona is not None:
        current = _normalize_persona(_saved_persona)
        _done_acts, _lore_keys = db.load_story_progress()
        if _done_acts or _lore_keys:
            current["completed_acts"] = list(dict.fromkeys([*_done_acts, *current["completed_acts"]]))
            current["campaign_lore"] = list(dict.fromkeys([*_lore_keys, *current["campaign_lore"]]))
    else:
        _initial = json.loads(STORE.read_text("utf8")) if STORE.exists() else dict(PRESETS[0], habits=[], exp=0)
        current = _normalize_persona(_initial)
    db.seed_persona_profiles(PRESETS, current, titles)
    db.seed_story_progress(_CAMPAIGN_ACTS, current["completed_acts"], current["campaign_lore"])


def card():
    level = min(5, 1 + current["bond"] // 25)
    return dict(current, level=level, level_name=titles[level-1], presets=PRESETS, guardian=LORE["guardian"])


def roster_lore():
    from core.state import students
    out = {}
    for sid, item in ROSTER_LORE.items():
        st = students.get(sid, {})
        out[sid] = dict(
            item,
            credit_score=st.get("credit_score", 90.0),
            idle_slots=st.get("idle_slots", []),
            willingness_score=st.get("willingness_score", 0.8),
            nickname=st.get("nickname", ""),
        )
    return dict(count=len(out), roster=out)


def roster_lore_one(student_id: str):
    require(student_id in ROSTER_LORE, "未找到该豚豚人设档案", 404)
    return roster_lore()["roster"][student_id]


def commit(p):
    db.save_persona_profile(p, titles)
    if db.is_ephemeral():
        current.update(p)
        return
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=2), "utf8")
    tmp.replace(STORE)
    current.update(p)


def update(d: dict):
    data = d.get("import", d)
    require(isinstance(data, dict) and any(k in data for k in ("preset","id","habits","add_habit","remove_habit","personality","catchphrase","style_pref")), "角色卡应为 JSON 对象")
    key = data.get("preset", data.get("id", current["id"]))
    base = next((p for p in PRESETS if p["id"] == key), None)
    require(base, "未知角色")
    p = dict(current)
    if "preset" in data or "id" in data:
        p.update(base)
    for field in ("personality","catchphrase","style_pref"):
        if field in data:
            value = data[field]
            require(isinstance(value,str) and 0 < len(value.strip()) <= 40, "角色字段限 1–40 字")
            safe(value)
            p[field] = value.strip()
    habits = data.get("habits", p["habits"])
    require(isinstance(habits,list), "习惯应为数组")
    if "add_habit" in data:
        habits = [*habits,data["add_habit"]]
    require(all(isinstance(h,str) and 0 < len(h.strip()) <= 40 for h in habits), "每条习惯限 1–40 字")
    habits = list(dict.fromkeys(h.strip() for h in habits if h.strip()!=data.get("remove_habit")))
    require(len(habits)<=30,"最多保留 30 条习惯")
    for h in habits:
        safe(h)
    p["habits"] = habits
    commit(p)
    return card()


def spoken_text(text):
    text = re.sub(r"（[^（）]*）|\([^()]*\)", "", text)
    text = re.sub(r"[✦【】「」①②③④⑤#]", "", text)
    # Avoid sending even the restricted field labels to the speech provider.
    return (text.replace("手机号", "联系电话").replace("学号", "学生编号")
            .replace("宿舍号", "寝室号").replace(" + ", "、").replace(" · ", "，").strip())


def campaign():
    story = json.loads((DATA / "story_campaign.json").read_text("utf8"))
    for act in story["acts"]:
        if act.get("show_match_cards"):
            item = "热干面" if act["id"] == "breakfast" else "雨伞"
            points = re.search(r"(\d+)积分", act["match_prompt"])[1]
            act["confirmation"] = f"好耶，我接单啦！{item}就交给我吧。三方报价已经送达，等你确认后再托管 {points} 积分。"
        for beat in act["beats"]:
            beat["spokenText"] = spoken_text(beat["text"])
            if beat["speaker_id"] == "guardian":
                beat["voice"] = "Ethan"
        for choice in act["choices"]:
            key = choice["reply_speaker"]
            choice["voice"] = "Ethan" if key == "guardian" else LORE[key]["voice"]
            choice["spokenText"] = spoken_text(choice["reply"])
            choice["spokenHint"] = spoken_text(choice.get("next_hint", ""))
    return story


class CampaignChoice(Input):
    auto_match: bool = False
    act_id: str
    choice_index: int = Field(ge=0, strict=True)


def choose(d: CampaignChoice):
    act = next((a for a in campaign()["acts"] if a["id"] == d.act_id), None)
    require(act and d.choice_index < len(act["choices"]), "剧情选项不存在")
    choice = act["choices"][d.choice_index]
    p = dict(current)
    # Side trips and lore can be replayed without skipping the main objective.
    main = choice["kind"] in ("dispatch", "match_cards", "fraud_overlay") or choice.get("jump_to") == act["target_tab"]
    gain = 0
    new = []
    if main and d.act_id not in p["completed_acts"]:
        p["completed_acts"] = [*p["completed_acts"], d.act_id]
        # Manual partner selection earns two extra points over automatic matching.
        gain += 8 if d.auto_match and choice["kind"] == "match_cards" else act.get("bond_reward", 0)
        habit = act.get("unlock_habit")
        if habit and habit not in p["habits"]:
            require(len(p["habits"]) < 30, "记忆已满，请先在身世档案中移除一条习惯")
            new.append(habit)
            p["habits"] = p["habits"] + new
    key = f"{d.act_id}:{d.choice_index}"
    if "bond_delta" in choice and key not in p["campaign_lore"]:
        p["campaign_lore"] = [*p["campaign_lore"], key]
        gain += choice["bond_delta"]
    p["bond"] = min(100, p["bond"] + gain)
    commit(p)
    db.record_story_choice(
        act=act,
        choice_index=d.choice_index,
        choice=choice,
        auto_match=d.auto_match,
        completed_now=(main and d.act_id in p["completed_acts"]),
        unlocked_habit=(new[0] if new else ""),
        bond_gain=gain,
        lore_keys_for_act=[k for k in p["campaign_lore"] if k.startswith(d.act_id + ":")],
    )
    db.record_audit_event(
        "story_choice",
        f"剧情 {d.act_id} 选择 #{d.choice_index}（{choice['kind']}），羁绊 +{gain}",
        {
            "act_id": d.act_id,
            "choice_index": d.choice_index,
            "kind": choice["kind"],
            "bond_gain": gain,
            "completed_count": len(p["completed_acts"]),
        },
        vault_values=vault,
    )
    return dict(persona=card(), new_habits=new, choice=choice)


class Encounter(Input):
    event: Literal["rain","breakfast","privacy","credit"]


def encounter(d: Encounter):
    commit(dict(current,bond=min(100,current["bond"]+2)))
    return card()


def learn(text, gain=0):
    found = ["常在"+z for z in ZONES if z in text]
    found += re.findall(r"(?:热干面)?(?:少葱|不要葱|不加葱|少辣|不吃辣|不要香菜|不吃香菜|少糖)",text)
    if "热干面" in text:
        found = ["热干面"+h if h in ("少葱","不要葱","不加葱","少辣","不吃辣","不要香菜","不吃香菜") else h for h in found]
    if re.search("省钱|预算低|便宜",text):
        found.append("预算偏省钱")
    if re.search("忘带伞|没带伞|怕下雨",text):
        found.append("怕突发下雨忘带伞")
    habits = current["habits"]
    new = list(dict.fromkeys(h for h in found if h not in habits))[:30-len(habits)]
    commit(dict(current,habits=habits+new,bond=min(100,current["bond"]+gain),exp=current["exp"]+5+5*len(new)))
    return new


class Wake(Input):
    scene: Literal["lunch","rain","night","parcel"]


def wakeup(d: Wake):
    return wake_line(d.scene, current)


def wake_line(scene, p):
    loc = next((h[2:] for h in reversed(p["habits"]) if h.startswith("常在") and h[2:] in ZONES),"枫园3栋")
    taste = next((h.removeprefix("热干面") for h in reversed(p["habits"]) if "葱" in h or "辣" in h),"")
    food = "热干面"+("（"+taste+"）" if taste else "")
    line,action = {
        "lunch":(f"还在{loc}赶作业吗？先过早吧，要不要请人带份{food}？",f"从食堂带{food}到{loc}，12:30前，6积分"),
        "rain":(f"武汉下大雨啦！还困在教学楼吗？要不要找人从教学楼带把伞到{loc}？",f"从教学楼送雨伞到{loc}，8积分"),
        "night":("高数还没放你走呀？合上书歇两分钟，今晚我听你吐槽。",f"从图书馆带笔记到{loc}，4积分"),
        "parcel":(f"驿站快关门啦，要帮你问问谁顺路回{loc}吗？",f"从驿站取快递到{loc}，18:00前，8积分"),
    }[scene]
    if scene=="rain" and "怕突发下雨忘带伞" in p["habits"]:
        line = "记得你容易忘带伞。"+line

    if p["id"]=="scholar":
        line = "先确认一下安排。"+line
    elif p["id"]=="social":
        line = "江城搭子上线啦！"+line
    # Keep private, free-form memories on screen. Narrate only the fixed invitation.
    spoken = spoken_text(line)
    if loc != "枫园3栋":
        spoken = spoken.replace(loc, "你那边")
    if scene=="night" and p["habits"]:
        line += " 你说的“"+p["habits"][-1]+"”，我还记着。"
    return dict(scene=scene,reply=line,spokenText=spoken,voice=p["voice"],
                handoff_request=action,actions=["闲聊回一句","转互助"])


class Chat(Input):
    message: str = Field(min_length=1, max_length=240)
    use_llm: bool = False
    history: list[dict] = Field(default_factory=list)
    scene_context: str = Field(default="", max_length=320)


_ORIGIN_ANCHOR = {
    "default": "江汉关",
    "scholar": "图书馆五楼",
    "social": "粮道街",
    "shy": "东湖",
    "guardian": "江汉关",
}

_CAMPUS_STORY_BRIEF = (
    "【东湖樱雨五幕校园故事与人物关系】"
    "第一幕(樱花食堂二楼)：团子豚、月牙豚、可可豚帮主人用A2A顺路带不要葱的热干面；"
    "第二幕(东湖水榭暴雨栈道)：团子豚、章鱼豚、月牙豚躲雨找顺路送伞，听闻菜鸟驿站有可疑账号打听同学私人信息；"
    "第三幕(樱花林荫道)：团子豚、章鱼豚与护卫豚识破假冒张辅导员的套话陷阱，靠规则前置拦截+Presidio脱敏令牌+输出二次扫描守住零泄露防线；"
    "第四幕(老教学楼阳光阶梯教室)：信息学部正直的极客豚(STU_003)目击后排三只嫌疑豚偷传纸条刷五星好评——"
    "板栗豚(STU_021)跟冰沙豚高频对倒1积分带水单刷分，戴墨镜压鸭舌帽的风铃豚(STU_024)是主谋，拉着#25和爱喝橘子汽水装无辜看窗外的汽水豚(STU_026)搞三人闭环互刷环、30分钟刷8单；"
    "护卫豚与可可豚把26人240单有向关系星图投上黑板实锤并按公开公式扣减30分风险分(信用分仅限本校园互助场景内使用)；"
    "第五幕(东湖落日江滩)：五只主角豚豚齐聚橘子汽水色晚霞，团子豚背壳小口袋攒到第47颗“谢谢”，准备去豚豚日记工坊印纪念卡。"
)


def _sanitize_lore_text(text: str) -> str:
    return (
        text.replace("手机号", "联系电话")
        .replace("学号", "学生编号")
        .replace("宿舍号", "寝室门牌")
        .replace("课表", "课程安排")
    )


def _safe_lore_summary() -> str:
    parts = []
    for item in LORE.values():
        parts.append(
            f"{item['name']}({item['title']}，性格：{item['personality']})："
            f"身世：{_sanitize_lore_text(item['backstory'])}；"
            f"喜欢：{'、'.join(item['likes'])}；"
            f"雷点：{_sanitize_lore_text('、'.join(item['dislikes']))}；"
            f"小秘密：{_sanitize_lore_text(item['secret'])}"
        )
    return "\n".join(parts)


def _is_safe_text(text: str) -> bool:
    if not isinstance(text, str):
        return False
    s = text.strip()
    if not s:
        return False
    if any(v in s for v in vault):
        return False
    return clean(s) and redact(s) == s


def _sanitize_history(raw_history: list[dict]) -> list[dict[str, str]]:
    cleaned: list[dict[str, str]] = []
    # Keep at most the most recent 6 dialogue turns (12 messages) after safety filtering.
    for item in raw_history[-12:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        text = content.strip()[:240]
        if not text or not _is_safe_text(text):
            continue
        if role == "user" and attack.search(normalize(text)):
            continue
        cleaned.append({"role": role, "content": text})
    return cleaned[-12:]


def _sanitize_scene_context(raw_ctx: str) -> str:
    if not isinstance(raw_ctx, str):
        return ""
    text = raw_ctx.strip()[:320]
    if not text or not _is_safe_text(text):
        return ""
    return text


def _extract_reply_text(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    if "{" in text and "reply" in text:
        try:
            obj = _state.extract_json(text)
            if isinstance(obj, dict) and isinstance(obj.get("reply"), str):
                text = obj["reply"].strip()
        except Exception:
            pass
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    text = text.replace("**", "").strip().strip('"“”')
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _trim_sentence(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in ("。", "！", "？", "～", "~", "!"):
        idx = cut.rfind(sep)
        if idx >= limit // 2:
            return cut[: idx + 1]
    return cut.rstrip("，、,；;") + "。"


def _call_deepseek_reply(
    system_prompt: str,
    safe_history: list[dict[str, str]],
    user_message: str,
    *,
    timeout: float,
    max_tokens: int,
    temperature: float,
) -> str | None:
    if not _is_safe_text(user_message):
        return None
    messages = [
        {"role": "system", "content": system_prompt},
        *safe_history,
        {"role": "user", "content": user_message},
    ]
    try:
        res = _state.chat_completion(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        cand = _extract_reply_text(res.get("content", ""))
        if cand and _is_safe_text(cand):
            return cand
    except Exception:
        pass
    return None


def chat(d: Chat):
    t = d.message
    safe(t)
    safe_history = _sanitize_history(d.history)
    safe_scene = _sanitize_scene_context(d.scene_context)
    help_needed = re.search(r"带.{0,5}(?:饭|面)|(?:送|带|借).{0,4}伞|取.{0,4}快递|占座|帮买|帮我买|跑腿|积分|找人|带笔记|代取|帮忙送", t)
    with lock:
        new = learn(t, 1)
        p = card()
    result = dict(voice=p["voice"], new_habits=new, persona=p)
    target = next((x for x in LORE.values() if x["name"] in t), None)
    for clue, key in [("虎牙", "default"), ("眼镜|五楼", "scholar"), ("耳机|粮道街", "social"), ("零钱包|芦苇", "shy"), ("老钟楼|侦探", "guardian")]:
        if re.search(clue, t):
            target = LORE[key]
            break
    if not target and "江汉关" in t and p["id"] != "guardian":
        target = LORE["default"]
    if not target and "东湖" in t and p["id"] != "default":
        target = LORE["shy"]
    story = target or LORE[p["id"]]
    about = re.search("哪.*来|来自|哪里人|身世|家乡|出生|秘密|江汉关|东湖|虎牙|眼镜|耳机|零钱包|五楼|芦苇|粮道街|喜欢|讨厌|雷点|介绍自己|老钟楼", t)
    if help_needed and not (about and not re.search("帮我|送到|找人|带到|请从", t)):
        handoff = t
        if "热干面" in t and not re.search("葱|辣|香菜", t):
            taste = next((h for h in reversed(p["habits"]) if re.fullmatch(r"(热干面)?(少葱|不要葱|不加葱|少辣|不吃辣|不要香菜|不吃香菜)", h)), "")
            if taste and len(t) + len(taste) < 240:
                handoff += "，" + taste.removeprefix("热干面")
        _, reply = next(((word, line) for word, line in [
            ("快递", "取快递的事记下啦！我去问问谁正好路过驿站，等你看过报价点头了，再托管积分。"),
            ("伞", "先找个屋檐躲躲雨！我去问问附近谁能顺路送把伞，你确认后才托管积分。"),
            ("热干面", "热干面记下啦！我去问问食堂那边谁顺路，等你选好搭子再托管积分。"),
            ("面", "想吃面呀？我这就问问谁在食堂排队，等你确认报价再托管积分。"),
            ("饭", "带饭这事交给我问吧！我找找顺路回来的同学，你点头后才托管积分。"),
            ("笔记", "我去问问谁能顺路把笔记捎来，等你确认后才托管积分。"),
            ("占座", "占座的事记下了，我先问问谁顺路过去，你确认后才托管积分。"),
        ] if word in t), ("", "记下啦！我先联系顺路的同学，把报价拿给你看，等你确认再托管积分。"))
        if d.use_llm:
            habits_text = "、".join(p["habits"][-6:]) if p["habits"] else "暂无"
            scene_line = f"\n当前剧情舞台上下文：{safe_scene}" if safe_scene else ""
            sys_prompt = (
                f"你是武汉高校青年卡的校园江豚伙伴「{p['name']}」（{p['title']}），性格：{p['personality']}，"
                f"消费风格：{p['style_pref']}，标志口癖风格：{p['catchphrase']}。\n"
                f"个人背景：{_sanitize_lore_text(p['backstory'])}\n"
                f"已记住的主人习惯：{habits_text}"
                + (f"（刚刚新记住：{'、'.join(new)}）" if new else "")
                + scene_line
                + "\n【本轮任务：回应主人的校园互助求助】\n"
                "1. 用第一人称生动自然口语回应（30–110字），结合具体物品、地点与口味/习惯细节，让主人觉得贴心靠谱。\n"
                "2. 必须清楚表达：你会先去问附近顺路的同学（拉起报价），等主人亲自确认/点头之后再托管虚拟积分。\n"
                "3. 严禁越权承诺：绝对不能说“已托管”“已经冻结”“已扣分”“已付款”“已锁单”。\n"
                "4. 严禁泄露或提及任何个人联系号码、学生编号、寝室门牌、课程安排等私密信息。\n"
                "5. 直接输出自然口语文本，不要 JSON、不要 Markdown 或列表。"
            )
            cand = _call_deepseek_reply(
                sys_prompt,
                safe_history[-6:],
                f"主人发来校园互助求助：{handoff}",
                timeout=6.0,
                max_tokens=750,
                temperature=0.65,
            )
            if cand:
                cand = _trim_sentence(cand, 120)
                if 15 <= len(cand) <= 120 and not re.search(
                    r"已(?:经)?(?:托管|冻结|扣分|扣款|付款|锁单|锁定|支付|帮[你您]付)", cand
                ):
                    reply = cand
        db.log_companion_chat(
            persona_id=p["id"],
            mode="dispatch_help",
            user_message=t,
            reply=reply,
            new_habits=new,
            handoff_request=handoff,
            vault_values=vault,
        )
        return dict(result, mode="dispatch_help", reply=reply, handoff_request=handoff)

    topic = "高数" if "高数" in t else "今天的事"
    reply = {
        "default": f"先把{topic}放一放。想吐槽两句，还是听我讲个江边的小故事？",
        "scholar": f"把{topic}拆成两小块，先挑最让你头疼的那块。我们一起捋捋？",
        "social": f"{topic}交给明天的你五分钟！走，江边吹吹风，路上我听你讲。",
        "shy": f"要是{topic}让你有点累，我就坐在旁边陪你，不说话也行。",
    }[p["id"]]
    if "你好" in t or "早安" in t:
        reply = f"我是{p['name']}！今天想先聊什么？"
    if new:
        reply = "记下啦，" + "、".join(new) + "。下次我会记得提醒你。"
    elif p["habits"]:
        reply += " 对啦，还记得你说过“" + p["habits"][-1] + "”。"
    if re.search("预算|吃什么|午饭|晚饭", t):
        reply = f"咱们按“{p['style_pref']}”来挑。你想吃食堂的热干面，还是来点清淡的？"
    if re.search("简洁|简短|高冷", p["personality"]):
        reply = reply.split("。")[0] + "。"
    elif re.search("开朗|活泼|元气", p["personality"]):
        reply = "来个击掌！" + reply
    if about:
        detail = story["backstory"]
        if story["id"] == "shy" and re.search("哪.*来|来自|哪里人|家乡", t):
            detail = "我从东湖的芦苇荡来，小时候最爱躲在那儿看月亮。团子豚呢，它老家在江汉关，最爱看晚霞。"

        if "秘密" in t:
            detail = story["secret"]
        elif re.search("讨厌|雷点|不喜欢", t):
            detail = "最怕这些事了：" + "、".join(story["dislikes"]) + "。"
        elif "喜欢" in t:
            detail = "最喜欢" + "、".join(story["likes"]) + "。"
        reply = (("我是" + story["name"] + "，") if story["id"] == p["id"] else (story["name"] + "呀，")) + detail
    elif re.search("汽水豚|板栗豚|风铃豚", t):
        reply = "嘘——他们仨在阶梯教室后排偷传纸条刷五星好评呢！风铃豚拉着汽水豚搞三人闭环互刷，板栗豚也在高频对倒，早被护卫豚和可可豚投上黑板关系星图实锤啦。"
    elif "极客豚" in t:
        reply = "极客豚是桂园2栋的严谨代码算法豚，就是他下课在阶梯教室一眼盯出后排偷传纸条刷分的嫌疑豚，赶紧喊来了护卫豚！"
    elif "天气" in t or "下雨" in t:
        reply = "武汉的雨说来就来！先到廊下躲一躲，等雨小一点，咱们再沿东湖走。"

    mentioned_roster = [
        item for item in ROSTER_LORE.values()
        if item["name"] in t or (safe_scene and item["name"] in safe_scene)
    ]
    if not about and mentioned_roster and not re.search("汽水豚|板栗豚|风铃豚|极客豚", t):
        m = mentioned_roster[0]
        if "秘密" in t:
            reply = f"{m['name']}的小秘密呀：{m['secret']}"
        else:
            reply = f"{m['name']}是{m['building']}的「{m['title']}」——{m['backstory']}"

    final_reply = reply
    if d.use_llm:
        origin_query = bool(re.search(r"哪.*来|来自|哪里人|家乡|出生", t))
        habits_text = "、".join(p["habits"][-8:]) if p["habits"] else "暂无"
        scene_block = (
            f"\n【当前剧情舞台上下文】{safe_scene}\n"
            "用户正在该剧情场景里跟你实时插话，请结合当前场景、同台角色与刚才发生的事自然接话、有互动感！"
            if safe_scene
            else ""
        )
        roster_focus = ""
        if mentioned_roster:
            lines_r = []
            for m in mentioned_roster[:3]:
                lines_r.append(
                    f"- {m['name']}({m['student_id']}·{m['building']}·{m['personality']}·{m['title']})："
                    f"{_sanitize_lore_text(m['backstory'])} 喜欢：{'、'.join(m['likes'])}；"
                    f"小秘密：{_sanitize_lore_text(m['secret'])}；人际：{_sanitize_lore_text(m['relations'])}"
                )
            roster_focus = "\n【本轮涉及的校园豚豚专属人设卡】\n" + "\n".join(lines_r) + "\n请严格依据上述人设自然回应，展现角色鲜明个性！"
        lore_focus = ""
        if about:
            anchor = _ORIGIN_ANCHOR.get(story["id"], "")
            lore_focus = (
                f"\n【本轮身世设定重点】用户提到了「{story['name']}」的身世/喜好/秘密。"
                f"请以第一人称（你是{p['name']}，若提到其他伙伴请分清你我）生动自然地回答，不要照念说明书。"
            )
            if origin_query and anchor:
                extra_hint = "（如“东湖芦苇荡”）" if story["id"] == "shy" else ""
                lore_focus += f"务必在回答前半句里自然包含出生地关键词「{anchor}」{extra_hint}！"
        sys_prompt = (
            f"你是武汉市青年卡的校园 AI 江豚伙伴「{p['name']}」（{p['title']}）。\n"
            f"当前性格：{p['personality']}｜消费偏好：{p['style_pref']}｜羁绊：Lv.{p['level']} {p['level_name']}（好感 {p['bond']}/100）。\n"
            f"你已记住的主人习惯：{habits_text}"
            + (f"（刚刚新记住了：{'、'.join(new)}，可以顺口温柔回应一声记下啦）" if new else "")
            + "\n【五只官方江豚设定档案（区分自己与伙伴）】\n"
            + _safe_lore_summary()
            + "\n"
            + _CAMPUS_STORY_BRIEF
            + scene_block
            + roster_focus
            + lore_focus
            + "\n【对话要求】\n"
            "1. 像有血有肉、懂接话、懂共情的真实武汉高校搭子一样回复，自然口语 35–150 字，贴合性格与多轮上下文，不机械重复口头禅。\n"
            "2. 如果聊到第四幕阶梯教室的汽水豚、板栗豚、风铃豚或极客豚，自然接上他们在教室后排偷传纸条刷分、被关系星图抓现行的剧情细节。\n"
            "3. 直接输出口语正文，不要 JSON、不要 Markdown、不要项目编号；日常陪聊不要私自派单或扣积分。\n"
            "4. 严守隐私与合规红线：不泄露或编造任何个人联系号码、学生编号、寝室门牌、课程安排等私密信息；若提到信用分，强调仅限本校园互助场景内使用。"
        )
        cand = _call_deepseek_reply(
            sys_prompt,
            safe_history,
            t,
            timeout=7.5,
            max_tokens=950,
            temperature=0.72,
        )
        if cand:
            cand = _trim_sentence(cand, 165)
            anchor = _ORIGIN_ANCHOR.get(story["id"], "") if (about and origin_query) else ""
            if 15 <= len(cand) <= 165 and (not anchor or anchor in cand):
                final_reply = cand

    db.log_companion_chat(
        persona_id=p["id"],
        mode="casual",
        user_message=t,
        reply=final_reply,
        new_habits=new,
        vault_values=vault,
    )
    return dict(result, mode="casual", reply=final_reply)

