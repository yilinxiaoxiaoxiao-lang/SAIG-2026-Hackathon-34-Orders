import asyncio
import re
import unicodedata

from llm_client import async_chat_completion, extract_json


async def parse(text):
    text = " ".join(unicodedata.normalize("NFKC", text).split())[:4000]
    result = dict(event_name="商业活动", event_type="开幕式", theme_style="现代极简科技风",
                  length_m=20, width_m=12, height_m=5.5, attendees=150,
                  budget_cny=120000, entrance="南", notes=text[:500])
    limits = dict(length_m=(8,60), width_m=(6,60), height_m=(2.5,20),
                  attendees=(1,100000), budget_cny=(0,1e10))

    def assign(key, value):
        if key in limits:
            try:
                n = float(value)
            except (TypeError, ValueError, OverflowError):
                return
            lo, hi = limits[key]
            if lo <= n <= hi:
                result[key] = int(n) if key == "attendees" else round(n, 2)
        elif key == "entrance":
            if value in ("东","南","西","北"):
                result[key] = value
        elif key in result and isinstance(value,str) and value.strip():
            result[key] = "".join(c for c in value.strip() if c.isprintable())[:50 if key=="event_name" else 500 if key=="notes" else 120] or result[key]

    if not text:
        return result
    try:
        messages = [dict(role="system",content="提取活动需求，仅返回 JSON，未提及字段用 null。尺寸单位米，预算单位元，入口单个方位字，notes 保留额外要求。字段 "+",".join(result)),
                    dict(role="user",content=text)]
        answer = await asyncio.wait_for(async_chat_completion(messages, timeout=8, temperature=0, max_tokens=500), 8)
        for key,value in extract_json(answer["content"]).items():
            assign(key,value)
    except Exception:
        # Offline, incomplete JSON and provider errors all use the same local parser.
        pass

    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))","",text)
    num = r"(\d{1,10}(?:\.\d+)?)"
    sep = r"\s*(?:米|m)?\s*[xX×*乘]\s*"
    dims = re.search(num+sep+num+"(?:"+sep+num+")?",s)
    if dims:
        for key,v in zip(("length_m","width_m","height_m"),dims.groups()):
            assign(key,v)
    for key,pat in [("length_m","长"),("width_m","宽"),("height_m","(?:净高|层高|高)")]:
        if m:=re.search(pat+r"[:约为是 ]*"+num,s):
            assign(key,m[1])
    if m:=re.search(r"(\d{1,6})\s*(?:多|余|左右)?\s*(?:人|位)",s):
        assign("attendees",m[1])
    if m:=re.search(r"(?:预算|经费|费用|报价|[¥￥])[^\d,。]{0,8}"+num+r"\s*([万wW千]?)",s):
        assign("budget_cny",float(m[1])*({"":1,"千":1000}.get(m[2],10000)))
    if m:=re.search(r"(?:入口|进场|大门)[在设于从朝靠向: ]*([东南西北])|([东南西北])(?:侧|边|面)?(?:主入口|门|入口|进场)",s):
        assign("entrance",m[1] or m[2])
    if m:=re.search(r"新品发布会|发布会|市集|峰会|年会|婚礼|论坛|展览|音乐节|开幕式|展会",s):
        assign("event_type",m[0])
        name = re.split(r"[,。!；;]",s[:m.end()])[-1]
        name = re.sub(r"^(?:下周[一二三四五六日天]|周末|明天|我们|想办|要办|举办|一场|做个|办个|计划|\s)+","",name)
        if len(name)>len(m[0]) or result["event_name"]=="商业活动":
            assign("event_name",name)
        if m[0]=="市集" and result["theme_style"]=="现代极简科技风":
            result["theme_style"]="复古市集风" if "复古" in s else "创意市集风"
    if m:=re.search(r"(?:极简科技|现代极简科技|复古集|复古市集|复古咖啡|新中式|工业|简约|科技|复古)风(?:格)?",s):
        assign("theme_style",m[0])
    return result
