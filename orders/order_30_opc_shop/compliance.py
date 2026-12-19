import re
import unicodedata

GROUPS = {
    "传统风味":"最正宗",
    "亲民定价":"全网最低 全网最低价 最低价 全城最低 全网最便宜",
    "精选款":"全网第一 销量第一 全城第一 第一 全国第一 世界第一 NO.1 TOP1",
    "注重":"绝对",
    "日常舒缓体验（非医疗用途）":"包治百病 包治 根治",
    "优选":"顶级 最佳 最高级 顶尖 顶配 顶峰 极品 最强 唯一 全网首家 首创 最优 最先进 最便宜 最高 最低 最受欢迎",
    "细腻":"极致",
    "各具手作纹理":"独一无二",
    "诚意新作":"史无前例",
    "用心挑选":"百分百 百分之百 100%",
    "口碑推荐":"最好喝 最好吃 最好用 全城最好 最好",
    "高性价比":"无敌 秒杀一切",
    "多场景适用":"万能",
    "日常风味/生活体验（不涉及医疗功效）":"特效 神效 药到病除 防癌 抗癌 立竿见影 治疗 治愈 治失眠 改善失眠 治病 神奇功效 疗效 降血压",
    "日常耐用":"永不褪色 永久 永不",
    "温和配方（敏感肌请先局部试用）":"绝不过敏 不过敏 零过敏",
    "匠心品质":"国家级 世界级 国际级",
    "请按需选择":"零风险 无副作用 保证有效 一定有效 无效退款",
}
RULES = {w:r for r,words in GROUPS.items() for w in words.split()}
PATTERN = re.compile("|".join(r"[\s\u200b·]*".join(map(re.escape,w))
                              for w in sorted(RULES,key=len,reverse=True)), re.I)


def contains_banned_terms(text):
    return bool(PATTERN.search(unicodedata.normalize("NFKC",str(text))))


def sanitize_text(text, field_name="text"):
    hits = []
    def replace(m):
        word = re.sub(r"[\s\u200b·]", "", m[0]).upper()
        replacement = RULES[word]
        hits.append(dict(original=word[0]+"＊"*(len(word)-1),
                         replacement=replacement,field=field_name))
        return replacement
    while contains_banned_terms(text):
        text = PATTERN.sub(replace,unicodedata.normalize("NFKC",text))
    return text,hits


def sanitize_shop_data(shop_dict, prior=()):
    hits = list(prior)
    def clean(x,path):
        if isinstance(x,dict):
            return {k:clean(v,f"{path}.{k}".strip(".")) for k,v in x.items()}
        if isinstance(x,list):
            return [clean(v,f"{path}[{i}]") for i,v in enumerate(x)]
        if isinstance(x,str):
            value,log = sanitize_text(x,path)
            hits.extend(log)
            return value
        return x
    shop = clean(shop_dict,"")
    previous = shop.pop("compliance_report",{})
    hits.extend(previous.get("hits",[]))
    shop["compliance_report"] = dict(passed=True,rewritten_count=len(hits),hits=hits)
    return shop
