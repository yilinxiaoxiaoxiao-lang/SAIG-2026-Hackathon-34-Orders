import re
import unicodedata

NOTICE = "本报告基于访谈信息生成，仅供试点规划，不构成任何增收、降本或投资回报率承诺。具体成效以试点实测为准。"
SAFE = "具体成效需以小范围试点实测为准。"
RULE = re.compile(r"稳赚|包赚|保本|零风险|必赚|包回本|(?:保证|确保|承诺|担保|一定|必|保底|至少|包你|百分百|100%).{0,24}(?:增长|增收|收入|营收|销售额|降本|成本|节省|节约|提效|效率|提升|提高|回本|盈利|收益|回报|利润|roi|翻倍|%|倍)|(?:roi|回报|收益|回本|提效|降本|增收|利润|盈利).{0,14}(?:保证|确保|保底|担保|承诺达|有保障)", re.I)


def clean(value):
    if isinstance(value, dict):
        return {clean(k): clean(v) for k,v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str):
        normalized = re.sub(r"[\s\u200b-\u200f*\x60_]", "", unicodedata.normalize("NFKC", value))
        return SAFE if RULE.search(normalized) else value
    return value
