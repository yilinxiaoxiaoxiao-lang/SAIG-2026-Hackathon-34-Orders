"""Shared, reviewable copy and validation for print, social and the workbench."""
import re
import unicodedata
from decimal import Decimal, InvalidOperation

BRAND = "陶仙居"
AI = "AI 辅助生成示意图"
DEFAULT = {
    "noodle_title": "鱼籽炸酱面",
    "noodle_line": "酱香裹面，粒粒鱼籽鲜",
    "meal_title": "一人食套餐",
    "meal_line": "一碗面 · 一碟小菜 · 一杯酸梅汤",
    "noodle": "18", "meal": "24", "drink": "5", "pickle": "3",
}
PRICES = {"noodle": "鱼籽炸酱面", "meal": "单人套餐", "drink": "酸梅汤", "pickle": "腌萝卜"}

# The source brief contains examples of disallowed wording. Store the rules
# separately from publishable text, and normalize separators before matching.
_LIMIT = (
    r"\u6700(?:\u6b63\u5b97|\u597d|\u4f73|\u4f18|\u5f3a|\u9ad8|\u68d2|\u7f8e|\u65b0|\u706b|\u4f4e|"
    r"\u53d7\u6b22\u8fce|\u503c\u5f97|\u5177|\u9999|\u9c9c|\u725b|\u8d5e|\u5927|\u5c0f|\u4fbf\u5b9c|"
    r"\u5212\u7b97|\u70ed|\u7f8e\u5473|\u5730\u9053|\u6709|\u53ef\u53e3|\u70ab|\u5168|\u9876|\u7edd|\u8d35|\u5feb)|"
    r"\u7b2c[\u4e00\u58f91]|\u9876\u7ea7|\u9876\u5c16|\u7edd\u5bf9|\u6781\u54c1|\u6781\u81f4|"
    r"\u56fd\u5bb6\u7ea7|\u4e16\u754c\u7ea7|\u552f\u4e00|\u72ec\u4e00\u65e0\u4e8c|\u65e0\u654c|"
    r"\u65e0\u53ef\u66ff\u4ee3|\u9996\u521b|\u9996\u5bb6|\u5929\u4e0b\u65e0\u53cc|\u7edd\u65e0\u4ec5\u6709|"
    r"\u70ed\u9500\u699c\u9996|\u51a0\u519b|\u7a7a\u524d\u7edd\u540e|\u9500\u91cf\u9886\u5148|"
    r"\u5929\u82b1\u677f|\u65e0\u4e0e\u4f26\u6bd4|\u9996\u5c48\u4e00\u6307|\u72ec\u5bb6|\u4e0d\u4e8c\u4e4b\u9009|"
    r"\u5168\u56fd\u9996|\u5168\u7403\u9996|\u9876\u914d|\u9876\u7ea7|\u8d85\u8d8a\u4e00\u5207|no0*1(?!\d)|top0*1(?!\d)|numberone"
)
_CLAIM = (
    r"\u517b\u751f|\u4fdd\u5065|\u6ecb\u8865|\u8865\u8eab|\u98df\u7597|\u7597\u6548|\u836f\u6548|"
    r"\u529f\u6548|\u6cbb\u7597|\u9884\u9632|\u7597\u6108|\u6392\u6bd2|\u517b\u989c|\u7f8e\u5bb9|"
    r"\u7f8e\u767d|\u6297\u8870|\u5ef6\u5bff|\u76ca\u5bff|\u514d\u75ab|\u589e\u5f3a\u4f53\u8d28|"
    r"\u6d88\u708e|\u6d88\u6691|\u89e3\u6691|\u6e05\u70ed|\u53bb\u706b|\u53bb\u6e7f|\u795b\u6e7f|"
    r"\u5065\u813e|\u5f00\u80c3|\u6696\u80c3|\u517b\u80c3|\u62a4\u80c3|\u6d88\u98df|\u6d88\u5316|"
    r"\u8865[\u6c14\u80be\u8840\u94a3\u9499\u8111\u94c1]|\u6ee1\u8840\u590d\u6d3b|\u76ca\u667a|\u660e\u76ee|"
    r"\u62a4\u809d|\u517b\u809d|\u6da6\u80ba|\u8c03\u7406|\u51cf\u80a5|\u7626\u8eab|\u51cf\u8102|\u71c3\u8102|"
    r"\u964d[\u4f4e\u8840\u7cd6\u538b\u8102\u706b\u4e09]|\u63a7\u7cd6|\u6297\u764c|\u9632\u764c|\u52a9\u7720|\u6539\u5584\u7761\u7720|"
    r"\u6297\u6c27\u5316|\u62b5\u6297\u529b|\u65b0\u9648\u4ee3\u8c22|\u8840\u6db2\u5faa\u73af|\u5f3a\u8eab|\u5065\u4f53|\u75b2\u52b3|"
    r"\u517b[\u809d\u80be\u5fc3\u80ba\u8840]|\u6ecb\u9634|\u8865\u5143\u6c14|\u58ee\u9633|\u5b89\u795e|\u5065\u8111|"
    r"\u6da6\u80a0|\u901a\u4fbf|\u7f13\u89e3|\u4fdd\u62a4\u89c6\u529b|\u9632\u75c5|\u6297\u83cc|\u6d88\u80bf|\u8865\u5145\u8425\u517b"
)
RULES = [(re.compile(_LIMIT), "夸大用语"), (re.compile(_CLAIM), "健康类宣称")]


def scan(text):
    clean = unicodedata.normalize("NFKC", str(text)).casefold()
    clean = re.sub(r"[^a-z0-9\u3400-\u9fff]", "", clean)
    return [category for rule, category in RULES if rule.search(clean)]


def validate(settings):
    if not isinstance(settings, dict) or set(settings) != set(DEFAULT):
        raise ValueError("请填写完整的两组海报文案与四项价格")
    result = {}
    for key, value in settings.items():
        if not isinstance(value, (int, float, str)) or isinstance(value, bool):
            raise ValueError("字段格式有误")
        value = str(value).strip()
        if key in PRICES:
            try:
                if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", value) or Decimal(value) <= 0:
                    raise ValueError
                result[key] = format(Decimal(value).normalize(), "f")
            except (ValueError, InvalidOperation):
                raise ValueError(f"{PRICES[key]}请填写 0.01 至 999.99 元") from None
        else:
            limit = 8 if key.endswith("title") else 20
            hits = scan(value)
            if hits:
                raise ValueError("文案含" + "、".join(hits) + "，请修改后再生成")
            if not 1 <= len(value) <= limit or not re.fullmatch(
                    r"[\u4e00-\u9fa5A-Za-z0-9 ，、。！？：·《》“”‘’（）,.!?&+~—/\-]+", value):
                raise ValueError(f"请输入 1 至 {limit} 个汉字、字母、数字或常用标点")
            result[key] = value
    if scan("".join(result[k] for k in DEFAULT if k not in PRICES)):
        raise ValueError("文案组合含不适合发布的表述，请调整")
    return result


def stories(s):
    n, m, d, p = (s[key] for key in PRICES)
    rows = [
        ("拌开这一碗，鱼籽藏不住了", "鱼籽炸酱面", "拌开才有戏", "hero",
         "先别急着拌", ["挑几粒鱼籽，试试轻轻咬破的口感。", "再从碗底挑起面条，翻两下裹上炸酱。", "带一撮黄瓜丝入口，咸香里多一口脆。"],
         f"这碗面上桌，橙亮的鱼籽堆在酱边上，旁边是一小撮黄瓜丝。你会一筷子全拌开，还是给鱼籽留个角落？\n\n在陶仙居，鱼籽炸酱面 {n} 元一碗。试试把鱼籽分成两份，一份拌进面里，一份留给收尾那一筷子。两种吃法，一碗就能试完。",
         ["鱼籽炸酱面", "拌面日记", "武汉美食"]),
        ("一个人的午饭，也摆成一桌", "一人食", "刚好一桌", "set",
         "一份套餐，三种口感", ["鱼籽炸酱面，拌到面条裹上酱。", "夹两块腌萝卜，脆生生地嚼。", "酸梅汤慢慢喝，留一点酸甜收尾。"],
         f"一个人来吃午饭，坐下先给杯子挪个位置。面碗摆在手边，腌萝卜搁在筷子够得到的地方，旁边留给酸梅汤。\n\n陶仙居的单人套餐 {m} 元。鱼籽炸酱面、腌萝卜、酸梅汤各一份。今天中午，给自己留一张小桌吧。",
         ["一人食", "武汉午餐", "今天吃面"]),
        ("武汉街巷的灯亮了，进来吃碗面吧", "灯亮了", "来吃面吧", "shop",
         "把傍晚留给一碗面", ["一盏暖灯，一张木桌。", "筷子轻轻一挑，面条带着酱香。", "想起谁了？约他下回来坐坐。"],
         "把陶仙居的傍晚画成一张明信片，会是什么样？砖墙、木窗，檐下几盏灯笼，窗口飘出一缕白汽。\n\n我们把想象中的江城小面馆放在封面。翻到下一张，是想请你坐下来慢慢拌的鱼籽炸酱面。你会把这张明信片寄给谁？",
         ["武汉街巷", "江城烟火气", "晚饭吃什么"]),
        ("拌面有顺序吗？试试这三步", "挑、翻、拌", "一碗面的节奏", "hero",
         "筷子从碗底走一圈", ["挑｜从碗边伸筷子，挑起一小束面。", "翻｜把面翻到酱上，一筷一筷来。", "拌｜拨入鱼籽和黄瓜丝，轻轻拌匀。"],
         "端上来的炸酱面，酱和面各占一边。要是头几口只吃到酱，碗底就容易剩下一团白面。\n\n来陶仙居吃鱼籽炸酱面，可以先靠碗边挑一束，翻到酱上，再把鱼籽和黄瓜丝拌进去。喜欢浓一点，就在酱多的地方多绕一圈。",
         ["吃面小技巧", "炸酱面", "拌面三步"]),
        ("炸酱面旁边，想留一口酸甜", "一脆一酸", "面碗旁的好搭档", "set",
         "小碟和杯子都别落下", [f"腌萝卜  ¥{p}  /  碟", "小块萝卜，咬下去咔嚓一声。", f"酸梅汤  ¥{d}  /  杯，酸甜穿插着喝。"],
         f"炸酱裹着面条，吃起来咸香。中途夹一小块腌萝卜，咔嚓一声，再接一口酸梅汤。面碗边的这对搭档，也值得单独拍一张。\n\n在陶仙居可以单点。腌萝卜每碟 {p} 元，酸梅汤每杯 {d} 元。只选一样配面，你站脆口还是酸甜？",
         ["酸梅汤", "佐面小菜", "我的午饭搭子"]),
        ("来陶仙居，照着这张小单点面", "今天吃什么", "点单小抄", "shop",
         "按今天的胃口来", [f"想单吃面｜鱼籽炸酱面  ¥{n}", f"想要三样｜单人套餐  ¥{m}", f"另加小食｜腌萝卜 ¥{p}   酸梅汤 ¥{d}"],
         f"进门还没想好怎么点？先看想不想配一杯酸的。\n\n🍜 只想吃面，鱼籽炸酱面 {n} 元。\n🥢 想来点脆的，腌萝卜 {p} 元一碟。\n🧊 想搭一杯酸甜的，酸梅汤 {d} 元。\n\n三样都想尝，直接点 {m} 元的单人套餐就行。把这页留着，下次来陶仙居慢慢选。",
         ["武汉吃面", "点单攻略", "午饭灵感"]),
    ]
    result = []
    for i, (title, a, b, pic, heading, lines, body, tags) in enumerate(rows, 1):
        tags = ["#" + t for t in ["陶仙居", *tags, "武汉探店"]]
        note = "配图为 AI 辅助生成示意图，菜品与环境以门店实际为准。"
        copy = f"{title}\n\n{body}\n\n{note}\n\n{' '.join(tags)}"
        result.append(dict(id=f"note_{i:02}", title=title, cover_title=a, subtitle=b, photo=pic,
                           heading=heading, lines=lines, body=body, tags=tags, notice=note, copy=copy))
    return result
