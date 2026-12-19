"""菜单问答只接受模型选出的在售编号。套餐由门店明确配置，可离线使用。"""
import asyncio
import json
import re
from decimal import Decimal

SCENES = {
    "light": ("想吃清淡的", "堂食", "少油、少盐，不放辣", [(4, 1)]),
    "quick": ("赶时间打包", "打包", "餐具一份", [(2, 1), (7, 1)]),
    "family": ("一家人一起吃", "堂食", "分碗装", [(1, 2), (4, 1), (5, 1), (9, 3)]),
}


def infer(text):
    if re.search("一家|家庭|全家|三人|三口|聚餐|3人", text):
        return "family"
    if re.search("清淡|不辣|不要辣|少油|老人|长辈|清汤", text):
        return "light"
    if re.search("上班|赶时间|赶车|快速|打包|带走", text):
        return "quick"
    return ""


async def choose(client, query, items, prior):
    """Never trust free-form model output, even when a JSON snippet is present."""
    if not client or not items:
        return []
    prompt = [
        {"role": "system", "content": "你是陶仙居点单员。根据当前问题、上次所选编号及在售菜单，选一至三款。"
         '只返回JSON对象 {"ids":[整数编号]}。不编造商品或价格，不写广告、医疗建议或其他文案。'},
        {"role": "user", "content": json.dumps({"在售": [
            [x["id"], x["name"], x["description"], x["price"]] for x in items
        ], "上次编号": prior, "本次问题": query}, ensure_ascii=False)},
    ]
    try:
        result = await asyncio.wait_for(
            client.async_chat_completion(prompt, temperature=0, max_tokens=220, timeout=8), 8.5)
        parsed = json.loads(result["content"])
        ids = parsed["ids"]
        allowed = {x["id"] for x in items}
        if (set(parsed) == {"ids"} and isinstance(ids, list) and 1 <= len(ids) <= 3
                and all(type(key) is int and key in allowed for key in ids) and len(ids) == len(set(ids))):
            return ids
    except Exception:
        # Local model unavailable, timed out, returned a non-JSON answer, etc.
        return []
    return []


def match(query, items):
    named = [i for i in items if i["name"] in query or any(
        word in query and word in i["name"] for word in
        ("鱼籽", "炸酱", "热干", "牛肉", "阳春", "豆皮", "面窝", "卤蛋", "米酒", "梅汤"))]
    return named


def answer(query, scene, past, items, suggested):
    active = {d["id"]: d for d in items if d["available"]}
    source = "rules"
    mode = "打包" if re.search("打包|外带|带走", query) else "堂食"
    note = ""
    title = "可以试试"
    named = match(query, items)
    selected = []
    unavailable = [d["name"] for d in named if not d["available"]]
    budget = re.search(r"(\d{1,4}(?:\.\d{1,2})?)\s*(?:块|元|以内|以下)", query)
    if scene:
        _, mode, note, selected = SCENES[scene]
        title = {"light": "给您配碗清汤面，备注少油、少盐、不放辣。",
                 "quick": "干拌面配卤蛋，方便打包带走。",
                 "family": "给三位配了三碗面，再加一份豆皮和三杯酸梅汤。"}[scene]
        if any(key not in active for key, qty in selected):
            selected = []
            note = ""
            title = "这份搭配有菜品售罄，可以看看"
    elif named:
        selected = [(d["id"], 1) for d in named if d["available"]]
        title = "菜单上有"
    elif budget:
        limit = Decimal(budget[1]) * 100
        fits = [x for x in active.values() if x["cents"] <= limit and
                ("面" not in query or x["category"] == "面食")]
        fits.sort(key=lambda x: (x["category"] != "面食", -x["cents"]))
        if not fits:
            return {"reply": "暂时没有符合这个金额的菜品，换个预算试试吧。", "items": [], "source": source}
        selected = [(fits[0]["id"], 1)]
        title = "按您的预算推荐"
    elif past and re.search("多少钱|价格|刚才|上次|这个|这些|它们|一共|合计", query):
        selected = [(k, q) for k, q in past if k in active]
        title = "刚才选的在售菜品"
    elif re.search("换|别的|其他", query) and past:
        selected = [(k, 1) for k in active if k not in dict(past)][:1]
    elif re.search("饮品|喝|饮料|小吃|配菜|面食|面条", query):
        category = "饮品" if re.search("饮品|喝|饮料", query) else ("面食" if "面" in query else "小吃")
        selected = [(k, 1) for k, d in active.items() if d["category"] == category][:5]
        if not selected:
            return {"reply": "这个分类暂时没有在售菜品。", "items": [], "source": source}
        title = "在售" + category
    elif suggested and all(k in active for k in suggested):
        source = "deepseek"
        selected = [(k, 1) for k in suggested]
    elif "辣" in query and 3 in active:
        selected = [(3, 1)]
    if not selected and not unavailable and active:
        selected = [(next(iter(active)), 1)]
    lines = [{**active[k], "qty": qty} for k, qty in selected if k in active]
    reply = "、".join(unavailable) + "已售罄。" if unavailable else ""
    total = sum(d["cents"] * d["qty"] for d in lines)
    if lines:
        desc = "，" + lines[0]["description"] if len(lines) == 1 and lines[0]["description"] and not scene else ""
        reply += title + "、".join(f"{x['name']} {x['qty']} 份" for x in lines) + desc
        reply += f"。合计 {Decimal(total) / 100:.2f} 元。"
    elif not reply:
        reply = "当前菜品都已售罄，请稍后再来看看。"
    return {"reply": reply, "items": lines, "mode": mode, "note": note, "source": source, "total_cents": total}
