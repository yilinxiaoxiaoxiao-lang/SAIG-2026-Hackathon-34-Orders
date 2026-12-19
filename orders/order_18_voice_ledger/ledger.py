"""Local speech transcript parser, cent-accurate reports and ingredient model."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_CEILING, ROUND_HALF_UP
import re
import unicodedata


EXAMPLES = [
    "今天卖了85碗招牌鱼籽炸酱面，每碗18块，进了20斤鲜碱面花了90块",
    "早上出了三十六碗热干面，一碗六块钱",
    "进货鲜鱼籽八斤，每斤三十二元",
    "过早卖了二十五杯豆浆，每杯两块五",
    "买了五斤葱花，一共花了十八块五毛",
    "牛肉面卖了12碗，收了216元",
    "卖了40个卤蛋，2块钱一个，又买了3桶食用油，共计285元",
    "上午卖出十五份三鲜豆皮，每份八元",
    "采购了12.5斤猪肉，每斤14块，进了6斤黄豆酱花了48块",
    "今儿卖了六十碗鱼籽炸酱面，每碗十八元，还卖了二十瓶汽水，一共六十元",
]
WEEK = "一二三四五六日"
WEATHER = {
    "晴": (103, "晴天出行方便，按客流小幅增加备料。", "备好早高峰用量，余下面条分批下锅。"),
    "雨": (88, "雨天到店客流可能减少，适当少备鲜料。", "先少拌一批面，留出机动份量，随到随做。"),
    "降温": (108, "降温后热面需求可能上升，适当多备。", "提前温好肉酱，热面分小锅勤煮。"),
    "高温": (91, "高温下热面需求可能下降，减少当日鲜料余量。", "鱼籽和肉酱分装冷藏，用多少取多少。"),
}
CN = "零〇一二两三四五六七八九十百千万"
DIGITS = dict(zip("零〇一二两三四五六七八九", [0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9]))
UNITS = "公斤|千克|斤|克|碗|份|杯|瓶|个|盒|包|袋|桶|箱|盘|根|把|件|只|打|条|笼|升|块"
NUMBER = r"(?:\d+(?:\.\d+)?|[" + CN + r"]+(?:点[零〇一二两三四五六七八九]+)?|半)"
QUANTITY = re.compile(fr"({NUMBER})({UNITS})(半)?")
ACTION = re.compile(r"(?:还|又|再|另外|顺便|然后|同时|总共|一共)?"
                    r"(卖出去|卖出|售出|卖掉|卖|出了|销售|收入|进货|进购|进|买入|买进|买|采购|购入|购进|支出)(?:了|是)?")
SALE = {"卖出去", "卖出", "售出", "卖掉", "卖", "出了", "销售", "收入"}
PRICE = re.compile(
    fr"(?P<prefix>(?:(?:每|一|1)(?:{UNITS})|单价|(?:一共|总共|共计|合计|总计|共|总价|共收|总收入)?"
    r"(?:花费|花掉|花|收款|收钱|收到|实收|收|付了|付款|付|用了|用去|计))"
    r"(?:是|为|了|卖)?|一共|总共|共计|合计|总计|共|总价|计)?"
    fr"(?P<value>{NUMBER})(?P<currency>元钱?|块钱?)?"
    r"(?P<jiao>[零一二两三四五六七八九\d](?:毛|角)?)?(?P<fen>[零一二两三四五六七八九\d]分)?"
    fr"(?P<suffix>(?:/|每|一|1)(?:{UNITS}))?$"
)


def number(s: str) -> D:
    if s == "半":
        return D("0.5")
    if s[0].isdigit():
        return D(s)
    whole, _, fraction = s.partition("点")
    if all(c in DIGITS for c in whole):
        val = int("".join(str(DIGITS[c]) for c in whole))
    else:
        val = section = digit = 0
        for c in whole:
            if c in DIGITS:
                digit = DIGITS[c]
            elif c == "万":
                val += (section + digit) * 10000
                section = digit = 0
            else:
                section += (digit or 1) * {"十": 10, "百": 100, "千": 1000}[c]
                digit = 0
        val += section + digit
    return D(str(val) + "." + "".join(str(DIGITS[c]) for c in fraction))


def _entry(segment, kind):
    segment = segment.strip(",")
    q = QUANTITY.search(segment)
    if not q:
        raise ValueError("请说清数量和单位，例如“卖了八碗热干面，每碗六块”。")
    qty, unit = number(q[1]) + (D("0.5") if q[3] else D(0)), q[2]
    if qty <= 0 or qty > 100000 or qty.as_tuple().exponent < -3:
        raise ValueError("数量需大于 0、不超过 10 万，最多三位小数。")
    rest = segment[q.end():].strip(",")
    p = PRICE.search(rest)
    if not p or not (p["currency"] or p["prefix"] or p["suffix"]):
        raise ValueError("请补充金额，例如“每斤四块五”或“共花了九十元”。")
    before = re.sub(r"(?:一共|共计|总共|共)$", "", segment[:q.start()].strip(","))
    item = (before + rest[:p.start()].strip(",")).strip("的,")
    item = re.sub(r"^(?:了|有|新进的|购了|货品)", "", item)
    if (not re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9·]{1,32}", item)
            or re.search(r"\d|元|块钱|每[斤碗份杯]|[十百千两一二四五六七八九][斤碗份杯个]|花了|总共|合计", item)):
        raise ValueError("品名不清或包含多笔金额，请按“卖了数量、品名、单价”分开说。")
    price = number(p["value"])
    if p["jiao"]:
        price += number(p["jiao"][0]) / 10
    if p["fen"]:
        price += number(p["fen"][0]) / 100
    if price.as_tuple().exponent < -2:
        raise ValueError("金额最多精确到分。")
    prefix, suffix = p["prefix"] or "", p["suffix"] or ""
    if (kind == "收入" and re.search("花|付|用去|用了", prefix)
            or kind == "支出" and "收" in prefix):
        raise ValueError("收支说法不一致，请核对销售收款或进货付款。")
    per = (prefix.startswith(("每", "一", "1", "单价")) and not prefix.startswith("一共")) or bool(suffix)
    if (per and prefix.startswith(("每", "一", "1")) and not prefix.startswith(("每"+unit, "一"+unit, "1"+unit))
            or suffix and suffix[1:] != unit):
        raise ValueError("单价单位与数量单位不一致，请核对。")
    cents = int((price * (qty if per else 1) * 100).quantize(D(1), ROUND_HALF_UP))
    if not 0 < cents <= 100_000_000:
        raise ValueError("请核对金额，单笔应在 0.01 到 100 万元之间。")
    return {"kind": kind, "item": item, "qty": float(qty), "unit": unit, "amount_cents": cents}


def parse_text(text: str) -> list[dict]:
    s = unicodedata.normalize("NFKC", text)
    s = re.sub(r"\s+", "", s)
    if not s or len(s) > 400 or re.search(r"昨天|昨日|明天|前天|上周|退货|退了|退款|没卖|没进|[负\-]", s):
        raise ValueError("只支持当天销售和进货的正数流水，请核对口述。")
    s = re.sub(r"[,。!！;、?？]|(?<!\d)\.|\.(?!\d)", ",", s).strip(",")
    s = re.sub(r"今天|今日|今儿个?|今早|早上|上午|中午|下午|傍晚|晚上|早晨|早市|过早|咱们店|我们店|店里|刚才|刚刚|一早", "", s)
    s = re.sub(r"^,?(我们|我|咱|帮我记一下|帮我记一笔|记一笔),?", "", s)
    s = s.replace("块钱", "块").replace("元钱", "元").replace("一共收了", "收了")
    s = re.sub(fr"((?:每|一)(?:{UNITS}))卖(?:了)?", r"\1", s)
    s = re.sub(fr"(?<=.)(?:总收入|收入|收了款)(?=了?{NUMBER}[块元])", "收", s)
    s = re.sub(fr"(?<=.)(?:总支出|支出)(?=了?{NUMBER}[块元])", "付", s)
    s = re.sub(fr"({NUMBER})(块|元)(?:一|每)({UNITS})(?=,|$)", r"每\3\1\2", s)
    s = re.sub(r"(?<=\d)元整", "元", s)
    s = re.sub(r"([元块])([零一二两三四五六七八九\d])毛钱?", r"\1\2角", s)
    # Mark each explicit action. A second amount without an action can inherit
    # the previous kind, as in “卖了十碗热干面六十元、五杯豆浆十元”.
    matches = list(ACTION.finditer(s))
    if not matches:
        raise ValueError("请用“卖了”或“进了”说明收支类型。")
    rows = []
    for i, action in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(s)
        part = (s[:action.start()] if i == 0 else "") + s[action.end():end]
        kind = "收入" if action[1] in SALE else "支出"
        chunks = re.split(r"(?:(?<=[元块角分])|(?<=[元块][零一二两三四五六七八九\d])),+(?:还有|和|以及)?", part.strip(","))
        for index, chunk in enumerate(chunks):
            if index and re.match(r"^(?:合计|总计|总共|一共|共计|共|实收|收|花|付)", chunk):
                prior = rows[-1]
                check = _entry(f"{prior['item']}{prior['qty']}{prior['unit']}{chunk}", kind)
                if check["amount_cents"] != prior["amount_cents"]:
                    raise ValueError("单价和总金额不一致，请核对后再记账。")
            else:
                rows.append(_entry(chunk, kind))
    return rows


def summarize(rows):
    income = sum(r["amount_cents"] for r in rows if r["kind"] == "收入")
    cost = sum(r["amount_cents"] for r in rows if r["kind"] == "支出")
    bowls = sum((D(str(r["qty"])) for r in rows if r["kind"] == "收入" and r["unit"] == "碗"), D(0))
    return dict(income=income, cost=cost, profit=income-cost, bowls=float(bowls), count=len(rows))


def report(rows, day: date, period: str):
    length = 1 if period == "day" else 7
    start = day - timedelta(days=day.weekday()) if length == 7 else day
    end = start + timedelta(days=length-1)
    selected = [r for r in rows if start.isoformat() <= r["date"] <= end.isoformat()]
    previous = [r for r in rows if (start-timedelta(days=length)).isoformat() <= r["date"] < start.isoformat()]
    groups = defaultdict(list)
    ranks = defaultdict(lambda: [D(0), 0])
    for row in rows:
        groups[row["date"]].append(row)
    for r in selected:
        if r["kind"] == "收入":
            bucket = ranks[(r["item"], r["unit"])]
            bucket[0] += D(str(r["qty"]))
            bucket[1] += r["amount_cents"]
    top = [dict(item=k[0], unit=k[1], qty=float(v[0]), amount_cents=v[1])
           for k, v in sorted(ranks.items(), key=lambda pair: pair[1], reverse=True)]
    trend = []
    for n in range(6, -1, -1):
        d = (end - timedelta(days=n)).isoformat()
        trend.append(dict(date=d, **summarize(groups[d])))
    return dict(start=str(start), end=str(end), summary=summarize(selected), previous=summarize(previous),
                trend=trend, ranking=top, entries=selected)


def forecast(rows, today: date, weather: str):
    tomorrow = today + timedelta(days=1)
    by_day = defaultdict(lambda: [D(0), D(0), D(0)])
    cutoff = today - timedelta(days=29)
    for r in rows:
        if r["kind"] != "收入" or r["unit"] != "碗" or "面" not in r["item"]:
            continue
        day = date.fromisoformat(r["date"])
        if cutoff <= day <= today:
            values = by_day[day]
            q = D(str(r["qty"]))
            values[0] += q
            if "鱼籽" in r["item"] or "鱼子" in r["item"]:
                values[1] += q
            if "炸酱" in r["item"] or "杂酱" in r["item"]:
                values[2] += q
    pct, explanation, tip = WEATHER[weather]
    same = [v for d, v in by_day.items() if d.weekday() == tomorrow.weekday()]
    def average(days, idx):
        return sum((v[idx] for v in days), D(0)) / max(1, len(days))
    def base(idx):
        mean = average(by_day.values(), idx)
        return mean * D("0.4") + average(same, idx) * D("0.6") if same else mean
    predicted = base(0) * pct / 100
    def rounded(n):
        return float(n.quantize(D("0.1"), ROUND_HALF_UP))
    materials = []
    for item, idx, rate, dish in [("鲜碱面", 0, "0.32", "全部面食"), ("鱼籽", 1, "0.035", "鱼籽面"),
                                   ("肉酱", 2, "0.065", "炸酱面"), ("葱花", 0, "0.012", "全部面食")]:
        count = base(idx) * pct / 100
        jin = (count * D(rate) * D("1.05")).quantize(D("0.1"), ROUND_CEILING)
        materials.append(dict(item=item, jin=float(jin), rate=rate, servings=rounded(count),
                              reason=f"{dish}约 {rounded(count):g} 碗 × {rate} 斤/碗，另留 5% 余量，向上取到一两。"))
    weekday = "星期" + WEEK[tomorrow.weekday()]
    mean = rounded(average(by_day.values(), 0))
    same_mean = rounded(average(same, 0)) if same else None
    reason = (f"近 30 天有 {len(by_day)} 天面食销量，日均 {mean:g} 碗。"
              + (f"{len(same)} 个{weekday}均售 {same_mean:g} 碗，按日均 40%、同星期 60% 加权。"
                 if same else f"没有{weekday}样本，暂按有记录的日均销量估算。")
              + f"明日{weather}，调整 {pct-100:+d}%。{explanation}")
    if not by_day:
        reason = "近 30 天还没有按碗记录的面食销量。记一笔面食销售后即可估算。"
    return dict(date=str(tomorrow), weekday=weekday, weather=weather, percent=pct-100,
                samples=len(by_day), mean=mean, same_days=len(same), same_mean=same_mean,
                baseline=rounded(base(0)), bowls=int(predicted.quantize(D(1), ROUND_HALF_UP)),
                materials=materials, reason=reason, tip=tip, source="本地公式")
