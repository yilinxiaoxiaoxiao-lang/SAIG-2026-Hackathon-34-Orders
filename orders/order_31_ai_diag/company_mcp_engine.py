"""Company Due-Diligence MCP Engine for #31 (知序 AI):
Borrows Qiangsheng Independent Due-Diligence V4.0 chapter taxonomy & claim states
(identity / structure / business / supply / trade / partners) + Tavily Web Search + DeepSeek 1214.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.llm_client import chat_completion
from shared.web_search_client import tavily_search
from compliance import clean

# Domestic Chinese industry taxonomy enriched from Qiangsheng V4.0 due-diligence domain patterns
DOMESTIC_INDUSTRIES: dict[str, dict[str, Any]] = {
    "制造与工业供应链": {
        "keywords": ["制造", "工厂", "实业", "烟花", "机械", "精密", "电子", "汽配", "化工", "材料", "设备", "生产", "重工", "集团"],
        "tailored_bottlenecks": ["排产与工单齐套慢", "质检与良率追溯难", "BOM报价与技术标书耗时", "供应链对账与备料波动"],
        "tailored_question": "结合制造/供应链业务特点，您当前最想先用 AI 提效的是「BOM报价/标书」「产线质检与异常预警」还是「客户询盘与排产协同」？",
    },
    "外贸与跨境电商": {
        "keywords": ["外贸", "跨境", "进出口", "国际贸易", "独立站", "亚马逊", "出海", "货代", "报关", "海运", "B2B"],
        "tailored_bottlenecks": ["海外买家背调与询盘分级慢", "多语种客服与时差响应", "多SKU报价单与跟单核对", "社媒与独立站内容产出慢"],
        "tailored_question": "结合外贸/跨境业务特点，当前最痛的环节是「海外买家背调与精准开发」「多语种询盘报价」还是「社媒/独立站视觉内容」？",
    },
    "餐饮与连锁零售": {
        "keywords": ["餐饮", "茶饮", "咖啡", "食品", "门店", "连锁", "零售", "商超", "烘焙", "酒业", "面馆", "零食"],
        "tailored_bottlenecks": ["多门店巡检与出品标准化", "高峰期点单与外卖评价回复", "进销存备料与损耗控制", "私域会员复购与活动策划"],
        "tailored_question": "结合连锁餐饮/零售特点，当前最想优先试点「智能订货与损耗预测」「全平台评价与私域复购」还是「门店SOP与巡检助手」？",
    },
    "文创文旅与内容传媒": {
        "keywords": ["文化", "文创", "文旅", "景区", "传媒", "广告", "设计", "影视", "策展", "MCN", "创意", "出版"],
        "tailored_bottlenecks": ["创意提案与视觉初稿周期长", "版权合规与素材溯源成本高", "多渠道图文/短视频矩阵生产", "活动报价与物料排期核算"],
        "tailored_question": "结合文创/传媒业务，当前最迫切想落地的是「创意提案与视觉样机自动生成」「AIGC版权合规审核」还是「项目报价与物料管控」？",
    },
    "科技软件与SaaS服务": {
        "keywords": ["科技", "软件", "信息", "互联网", "智能", "AI", "数据", "云", "SaaS", "网络", "半导体", "芯片"],
        "tailored_bottlenecks": ["售前方案与定制标书编写", "研发测试与文档维护耗时", "政企客户私有化交付与运维", "技术支持工单分流与知识库"],
        "tailored_question": "结合科技/软件企业特点，您更倾向先做「售前标书与需求拆解助手」「研发知识库与测试提效」还是「客户成功工单分流」？",
    },
    "本地生活与专业服务": {
        "keywords": ["服务", "咨询", "律所", "财税", "教育", "培训", "医疗", "健康", "物业", "酒店", "金融", "保险"],
        "tailored_bottlenecks": ["高频客户咨询与预约分流", "海量合同/案卷/单据审校", "顾问经验难以标准化复制", "老客回访与续费提醒断层"],
        "tailored_question": "结合专业服务行业特点，当前最想先试点「合同/单据智能初审」「7×24客户咨询分诊」还是「内部专家知识库问答」？",
    },
}

QIANGSHENG_CHAPTERS = [
    {"key": "identity", "title": "企业全貌与历史沿革"},
    {"key": "business", "title": "主营业务细分与商业模式"},
    {"key": "structure", "title": "组织架构与渠道布局"},
    {"key": "supply_trade", "title": "供应链 / 市场合作特征"},
]


def classify_domestic_industry(company_name: str, text_blob: str = "") -> str:
    combined = f"{company_name} {text_blob}"
    best_ind, best_hits = "制造与工业供应链", 0
    for ind, cfg in DOMESTIC_INDUSTRIES.items():
        hits = sum(1 for kw in cfg["keywords"] if kw in combined)
        if hits > best_hits:
            best_hits = hits
            best_ind = ind
    return best_ind


def research_company_mcp(company_name: str, extra_hint: str = "") -> dict[str, Any]:
    """MCP Tool: Query public web info via Tavily + structure portrait using Qiangsheng V4.0 taxonomy + DeepSeek 1214."""
    name = " ".join(company_name.strip().split())
    if not name:
        return {"ok": False, "error": "请输入企业名称"}

    # Step 1: Tavily live web search for Chinese enterprise background, history & business segments
    q1 = f"{name} 企业简介 发展历史 主营业务 行业 {extra_hint}".strip()
    tv = tavily_search(q1, max_results=5, include_images=False, timeout=12.0)
    results = tv.get("results") or []
    snippets = "\n".join(f"- [{r['title']}]({r['url']}): {r['snippet']}" for r in results)

    fallback_industry = classify_domestic_industry(name, snippets + " " + extra_hint)
    ind_cfg = DOMESTIC_INDUSTRIES.get(fallback_industry, DOMESTIC_INDUSTRIES["制造与工业供应链"])

    portrait: dict[str, Any] = {
        "company_name": name,
        "industry_category": fallback_industry,
        "sub_sector": extra_hint or "综合细分业务（待访谈核实）",
        "claim_state": "来源支持" if results else "推断待审核",
        "history_overview": f"已检索「{name}」公开网络信息，暂未获取到完整工商年表，建议在访谈中补充成立年份与核心发展阶段。",
        "business_segments": ["核心主营产品/服务线（待确认）", "渠道销售与客户交付"],
        "estimated_scale": "20-100人 · 成长型",
        "digital_readiness_hint": "公开资料有限，建议先摸底核心系统与数据沉淀情况。",
        "chapters": [
            {"key": "identity", "title": "企业全貌与历史沿革", "state": "来源支持" if results else "推断待审核", "summary": f"企业主体：{name}，初判归属「{fallback_industry}」。"},
            {"key": "business", "title": "主营业务细分", "state": "推断待审核", "summary": extra_hint or "待结合业务细分追问进一步确认。"},
            {"key": "structure", "title": "组织与渠道特征", "state": "推断待审核", "summary": "建议确认当前核心团队规模与主要获客/交付渠道。"},
            {"key": "supply_trade", "title": "供应链与市场特征", "state": "推断待审核", "summary": "建议核实上下游协同与系统集成边界。"},
        ],
        "tailored_bottlenecks": ind_cfg["tailored_bottlenecks"],
        "tailored_follow_up": ind_cfg["tailored_question"],
        "web_sources": [{"title": r["title"], "url": r["url"]} for r in results[:4]],
        "mcp_provider": "知序 MCP (Qiangsheng V4.0 背调模型 + Tavily + DeepSeek 1214)",
    }

    # Step 2: DeepSeek 1214 synthesizes structured Qiangsheng-style due-diligence portrait & tailored questions
    try:
        resp = chat_completion(
            [
                {
                    "role": "system",
                    "content": (
                        "你是「知序企业AI顾问」的MCP背调分析引擎（融合强盛背调系统V4.0企业分析框架）。"
                        "请严格依据检索到的公开事实，不编造不存在的财务数据，严禁承诺增收或ROI。只返回一个 JSON 对象（不要多余文字）：\n"
                        '{"industry_category":"必须从以下6类选1个：制造与工业供应链 / 外贸与跨境电商 / 餐饮与连锁零售 / 文创文旅与内容传媒 / 科技软件与SaaS服务 / 本地生活与专业服务",'
                        '"sub_sector":"具体细分赛道（12字内，如 跨境烟花制造出口 / 连锁现制茶饮）",'
                        '"claim_state":"来源支持 或 推断待审核",'
                        '"history_overview":"80字内客观概括该企业历史沿革与核心定位（若公开资料少请诚实说明）",'
                        '"business_segments":["业务细分1","业务细分2","业务细分3"],'
                        '"estimated_scale":"从以下选1个：1-20人 · 精干团队 / 20-100人 · 成长型 / 100-500人 · 中型规模 / 500人以上 · 集团型",'
                        '"digital_readiness_hint":"40字内预判该类企业的典型数字化特征",'
                        '"tailored_bottlenecks":["该行业高频痛点1","痛点2","痛点3","痛点4"],'
                        '"tailored_follow_up":"针对该企业具体业务写1道60字以内直击要害的定制化追问"}'
                    ),
                },
                {
                    "role": "user",
                    "content": f"企业名称：{name}\n补充信息：{extra_hint or '无'}\nTavily全网检索结果：\n{snippets or '无直接检索摘要，请按企业名关键词客观推断并标明推断待审核'}",
                },
            ],
            temperature=0.2,
            max_tokens=750,
            timeout=18.0,
        )
        raw = resp["content"]
        i, j = raw.find("{"), raw.rfind("}")
        if i != -1 and j > i:
            parsed = json.loads(raw[i : j + 1])
            ind = str(parsed.get("industry_category") or "").strip()
            if ind in DOMESTIC_INDUSTRIES:
                portrait["industry_category"] = ind
            for fld in ("sub_sector", "claim_state", "history_overview", "estimated_scale", "digital_readiness_hint", "tailored_follow_up"):
                if parsed.get(fld):
                    portrait[fld] = str(parsed[fld])
            if isinstance(parsed.get("business_segments"), list) and parsed["business_segments"]:
                portrait["business_segments"] = [str(x) for x in parsed["business_segments"][:5]]
            if isinstance(parsed.get("tailored_bottlenecks"), list) and parsed["tailored_bottlenecks"]:
                portrait["tailored_bottlenecks"] = [str(x) for x in parsed["tailored_bottlenecks"][:4]]
            portrait["chapters"] = [
                {"key": "identity", "title": "企业全貌与历史沿革", "state": portrait["claim_state"], "summary": portrait["history_overview"]},
                {"key": "business", "title": "主营业务细分", "state": portrait["claim_state"], "summary": f"所属赛道：{portrait['industry_category']} · {portrait['sub_sector']}；核心业务：{' / '.join(portrait['business_segments'])}"},
                {"key": "structure", "title": "规模与组织预判", "state": "推断待审核", "summary": f"预判规模：{portrait['estimated_scale']}；{portrait['digital_readiness_hint']}"},
                {"key": "supply_trade", "title": "公开信息来源核验", "state": "来源支持" if results else "未知", "summary": f"已抓取 {len(results)} 条全网公开信息源供访谈核实。"},
            ]
    except Exception:
        pass

    return clean({"ok": True, "portrait": portrait})


MCP_TOOLS = [
    {
        "name": "company_due_diligence",
        "description": "输入国内企业名称，自动通过 Tavily 全网检索 + 强盛 V4.0 背调章程 + DeepSeek 1214 输出企业历史沿革、业务细分、国内行业分类、全景画像与行业定制追问。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "company_name": {"type": "string", "description": "企业全称或简称"},
                "extra_hint": {"type": "string", "description": "可选补充线索（地区/主营产品）"},
            },
            "required": ["company_name"],
        },
    }
]
