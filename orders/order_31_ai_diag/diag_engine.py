import asyncio
import json
import math
import sys
from pathlib import Path
from compliance import NOTICE, clean

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "shared"))
from llm_client import async_chat_completion, chat_completion, extract_json, get_llm_config

Q = json.loads((ROOT/"questions.json").read_text(encoding="utf8"))
KEYS = [q["id"] for q in Q]
CASES = [
("获客 营销 线索","线索分派助手","市场专员","活动报名表与历史沟通","分层跟进清单","渠道和授权状态","重复触达，按客户编号去重并排除退订","哪些行为意味着线索值得交给销售"),
("客服 售后 投诉","售后工单分流助手","客服主管","售后对话与退换规则","带出处的回复草稿和转派单","订单号与政策版本","误判退款资格，争议单转主管","哪些投诉必须转交人工"),
("询盘 报价 跟单","询盘核规格与报价助手","外贸跟单员","多语询盘、SKU目录及有效价表","缺参追问和双语报价草案","材质、尺寸、币种和有效期","错用过期价格，由定价表计算并由经理签发","报价前最常需要确认哪些规格"),
("排班 库存 巡店","库存预警与排班助手","运营主管","销售流水、库存和班次表","缺货清单与次日调班建议","品号、计量单位与班次","异常波动导致误补货，由主管核准数量","每天在哪个时点核对库存差异"),
("提案 素材 设计","授权素材检索助手","创意总监","客户简报、作品归档和授权书","附版权来源的提案素材板","项目标签和授权期限","跨项目侵权，过滤过期及未授权素材","提案选图时最难确认哪类授权"),
("财务 对账 报表","单据差异核对助手","财务专员","订单、发票与结算流水","逐笔差异表和待核原因","税率、单号及金额精度","错配跨期款，按单号精确匹配并人工销账","对账时最常见哪类差异")]
IND = [("餐饮","门店与菜品",[3,5,1]),("五金","五金件与海外客户",[2,1,5]),("文创","设计项目与品牌客户",[4,0,5]),("制造","生产批次与物料",[3,2,5]),("电商","网店与商品",[1,0,3]),("企业服务","合同与客户",[0,1,5])]


def classify(a):
    idx = [next((i for i,v in enumerate(q["options"]) if v in a[q["id"]]),0) for q in Q]
    _,scope,order = next((row for row in IND if row[0] in a[KEYS[0]]), ("其他","业务部门",[0,1,5]))
    pain = a[KEYS[2]]
    hits = sorted((pain.index(s),i) for i,row in enumerate(CASES) for s in row[0].split() if s in pain)
    if any(s in a[KEYS[6]] for s in ["本地","私有","不出域","内网","离线"]):
        idx[6] = 2
    return idx,scope,list(dict.fromkeys([i for _,i in hits]+order))[:3]


def span(low, high, unit=""):
    return f"{low:,}–{high:,}{unit}"


def costs(size, b, private, it):
    phases = ["需求梳理与数据治理","智能体开发与知识库构建","系统集成与联调测试","试点培训与试运行"]
    roles = ["业务分析师","AI 工程师","集成工程师","交付顾问"]
    calls = [40,160,500,1200][size]
    cloud = f"{calls*0.24:.1f}–{calls*0.96:.1f} 元/月"
    comparison = []
    for local in [0,1]:
        days = [b,b*2,b+local*6,b]
        low,high = sum(days),sum(math.ceil(n*1.4) for n in days)
        fee = span(low*1200,high*1200," 元")
        weeks = span(math.ceil(low/(5+it*2)),math.ceil(high/(5+it*2))+1," 周")
        comparison.append(dict(方式=["公有云 API","本地私有化"][local],一次性建设=fee,月度开销=["调用 "+cloud,"算力及维护 2400–4800 元/月"][local],周期=weeks,安全与前提=["一般，需允许脱敏出域并审计","较高，需内网隔离、运维及可用显卡"][local]))
        if local == private:
            rows = [dict(阶段=p,角色=r,人天=span(d,math.ceil(d*1.4)),参考单价="1,200 元/天",费用小计=span(d*1200,math.ceil(d*1.4)*1200," 元")) for p,r,d in zip(phases,roles,days)]
            chosen = dict(total_weeks=weeks,total_budget_cny=fee,effort_breakdown=rows)
    chosen.update(cloud_vs_private_comparison=comparison,
        pricing_basis=f"三项合建共享底座，按混合人天内部估价（8 小时 × 150 元），每周投入 {5+it*2} 人天，上限含一周验收。单项独立实施另计，不叠加。未含硬件采购、系统许可与月费。",
        runtime_cost_basis=f"按团队档位估算每日 {calls} 次，每次输入 1500、输出 500 token，按 30 天及每百万 token 混合假设价 4–16 元，云调用约 {cloud}。本地按单卡每天 8 小时 × 30 天 × 8–16 元/卡时，另加维护 480–960 元/月。均为测算假设，需按峰值压测询价。")
    return chosen


def report(a, rid):
    (industry,size,_,sysid,data,budget,sec,it),scope,order = classify(a)
    company,team,pain,systems,ready,money,security,time = [a[k] for k in KEYS]
    local = sec == 2
    b = 2+budget+size+(data<2)+(sysid==4)
    scores = [[24,47,77,74,55][sysid]+data*5,20+24*data,28+it*23+budget*4,
              [18,39,72,66,32][sysid]+6*data,30+sec*15+it*9+data*3]
    dims = [dict(name=n,score=s,basis=v) for n,s,v in zip(
        ["业务流程数字化","数据沉淀与可用度","团队 AI 准备度","现有系统集成条件","数据安全与合规基础"],scores,
        [systems+"，按工具覆盖与记录结构评估",ready+"，抽样检查缺失字段",time+"，结合试点预算估计维护能力",systems+"，需验证导出权限与接口",security+"，仅按要求和人员估算，待核验审计记录"])]
    score = round(sum(scores)/5)
    level = ["L1 探索起步","L2 场景试点","L3 流程集成","L4 规模协同"][sum(score>=v for v in [40,60,80])]
    recs = []
    for i,j in enumerate(order):
        _,name,role,src,out,fields,risk,_ = CASES[j]
        d = b*2+local*5+(j in [2,3,5])*2
        h = math.ceil(d*1.4)
        recs.append(dict(priority=f"P{i}",name=name,scenario=f"{role}围绕{scope}处理{src}，先在一个业务组试用。",inputs_outputs=f"{src} → {out}",
            tech_stack=("内网 14B 量化模型" if local else "脱敏云端通用大模型")+" + FastAPI 编排 + FAISS RAG，"+systems+(" 只读接口" if data>=2 and sysid in [2,3] else " 人工整理后 CSV 导入"),
            data_prerequisites=("先转录并统一表头" if data<2 else "导出脱敏快照并去重")+"，校验"+fields,
            implementation_steps=[f"{role}标注 20 份历史样本",f"建立{fields}校验规则与检索索引",f"逐条回放比对{out}，登记误判",f"{role}签字验收后灰度开放，保留手工入口"],
            risk_and_mitigation=risk,effort_days=span(d,h," 人天"),budget_range_cny=span(d*1200,h*1200," 元")))
    route = " → ".join(r["name"] for r in recs)
    summary = f"{company}（{team}）。主要瓶颈为{pain}。先补齐{min(dims,key=lambda x:x['score'])['name']}，再按顺序试点：{route}。首期预算{money}，"+("仅验证 P0 样本，超预算先缩小范围。" if budget==0 else "逐项验收后再扩围。")
    if a.get("follow_up"):
        summary += "首轮回放重点："+a["follow_up"]
    return clean(dict(report_id=rid,company=company,source="行业规则",executive_summary=summary,
        maturity_assessment=dict(score=score,level=level,dimensions=dims),recommendations=recs,
        timeline_and_budget=costs(size,b,local,it),disclaimer=NOTICE))


async def enrich(a, r=None):
    idx,scope,order = classify(a)
    fallback = r or f"结合{scope}，{CASES[order[0]][-1]}？"
    if idx[6]==2 or a[KEYS[6]] not in Q[6]["options"][:2]:
        return fallback
    # Only transmit predefined categories, never company names or free text.
    context = [next((v for v in q["options"] if v in a[q["id"]]),"未分类") for q in Q]
    task = '只返回 JSON {"question":"一句中文业务细节追问，以问号结束"}'
    if r:
        task = '只返回 JSON {"summary":"跨部门试点建议","items":[{"scenario":"具体岗位触发情景","risk":"风险及处置","check":"验收操作"}]}，items 按下列顺序恰好三项：'+str([CASES[j][1] for j in order])
    try:
        res = await asyncio.wait_for(async_chat_completion([{"role":"system","content":task+"。每字段限80字，不写收益数字或承诺。"},{"role":"user","content":str(context)}],timeout=9,max_tokens=850),10)
        obj = extract_json(res["content"])
        def valid(s):
            return isinstance(s,str) and 4<=len(s.strip())<=120 and clean(s)==s
        if not r:
            s = obj["question"]
            return s if valid(s) and s.endswith("？") and s.count("？")==1 else fallback
        items = [(x["scenario"],x["risk"],x["check"]) for x in obj["items"]]
        if len(items)==3 and valid(obj["summary"]) and all(valid(s) for row in items for s in row):
            r["executive_summary"] += " "+obj["summary"]
            for rec,(scene,risk,check) in zip(r["recommendations"],items):
                rec["scenario"] += scene
                rec["risk_and_mitigation"] += "。"+risk
                rec["implementation_steps"][2] += "。"+check
            r["source"] = get_llm_config()["model"]+" + 行业规则"
    except (Exception,):
        return fallback
    return clean(r)
