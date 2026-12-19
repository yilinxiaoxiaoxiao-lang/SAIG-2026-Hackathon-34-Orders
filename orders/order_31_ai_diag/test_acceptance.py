import json
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app import app
from compliance import clean, NOTICE
from diag_engine import ROOT, Q, KEYS
from generate_samples import SAMPLES
from report_exporter import markdown

client = TestClient(app)


def get(url):
    res = client.get(url)
    assert res.status_code==200, url
    return res


def step(a):
    res = client.post("/api/interview",json=a)
    assert res.status_code==200
    return res.json()


def validate(r):
    assert r==clean(r) and r["disclaimer"]==NOTICE and r["executive_summary"]
    m = r["maturity_assessment"]
    assert len(m["dimensions"])==5 and m["level"].startswith("L") and 0<=m["score"]<=100
    assert all(d["basis"] and d["name"] and 0<=d["score"]<=100 for d in m["dimensions"])
    assert [x["priority"] for x in r["recommendations"]]==["P0","P1","P2"]
    for rec in r["recommendations"]:
        assert all(rec[k] for k in "name scenario inputs_outputs tech_stack data_prerequisites implementation_steps risk_and_mitigation effort_days budget_range_cny".split())
        assert 3<=len(rec["implementation_steps"])<=4
    t=r["timeline_and_budget"]
    assert t["total_weeks"] and t["total_budget_cny"] and "token" in t["runtime_cost_basis"]
    for key,count in [("effort_breakdown",4),("cloud_vs_private_comparison",2)]:
        assert len(t[key])==count and all(len(row)==5 and all(row.values()) for row in t[key])
    for i in range(2):
        def amount(s):
            return int(s.replace(",","").split(" ")[0].split("–")[i])
        assert sum(amount(row["费用小计"]) for row in t["effort_breakdown"])==amount(t["total_budget_cny"])
    url="/api/report/"+r["report_id"]
    assert get(url).json()==r
    md=get(url+"/download/md").content
    assert md==markdown(r) and all(v in md.decode() for v in ["成熟度评估","智能体落地方案","人天拆解","私有化",NOTICE])
    pdf=get(url+"/download/pdf").content
    assert pdf.startswith(b"%PDF-") and len(pdf)>3000
    return md,pdf


def main():
    assert get("/api/health").json()==dict(status="ok",service="order_31_ai_diag",port=8031)
    assert "诊断访谈" in get("/").text
    print("PASS 1 health and home")
    data=list(SAMPLES.values())
    a={}
    with patch("diag_engine.async_chat_completion",new_callable=AsyncMock) as mock:
        for i,k in enumerate(KEYS+["follow_up"],1):
            result=step(a)
            assert result["number"]==i<=10 and result["question"]["id"]==k
            a[k]=data[1][k]
        r=step(a)["report"]
        mock.assert_not_called()
    print("PASS 2 nine questions and private route")
    validate(r)
    print("PASS 3 report structure and cost arithmetic")
    assert get("/api/report/"+r["report_id"]+"/download/pdf").headers["content-disposition"].startswith("attachment")
    print("PASS 4 live report MD and PDF")
    samples=get("/api/samples").json()
    assert len(samples)==3
    for x in samples:
        rid=x["report_id"]
        assert rid in SAMPLES
        path=ROOT/"sample_reports"/rid
        r=json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
        md,pdf=validate(r)
        assert path.with_suffix(".md").read_bytes()==md and path.with_suffix(".pdf").read_bytes()==pdf
    print("PASS 5 three samples and nine files")
    for bad in ["保证增收30%","必降本50%","ROI保证3倍","确保三个月回本","承诺提效20％","稳赚","保 证 收 益"]:
        x=client.post("/api/compliance/check",json={"nested":[bad]}).json()
        assert x["blocked"] and bad not in str(x) and x["cleaned"]==clean(x["cleaned"])
    assert clean("预算 30 万元")=="预算 30 万元"
    print("PASS 6 recursive compliance")
    a=dict(data[0])
    a.pop("follow_up")
    with patch("diag_engine.async_chat_completion",new_callable=AsyncMock) as mock:
        mock.return_value={"content":"invalid"}
        assert step(a)["number"]==9
        mock.side_effect=TimeoutError()
        validate(step(dict(a,follow_up=""))["report"])
        mock.side_effect=None
        mock.return_value={"content":json.dumps(dict(question="目前由谁复核各门店差异？"))}
        assert step(a)["question"]["text"].startswith("目前")
        mock.return_value={"content":json.dumps(dict(summary="从晚班试点。",items=[dict(scenario="店长夜间复盘",risk="异常转人工",check="复查原始单据")]*3))}
        custom=step(dict(a,follow_up=""))["report"]
        assert "晚班试点" in custom["executive_summary"]
        assert "味巷" not in str(mock.call_args)
        validate(custom)
    print("PASS 7 skip, malformed JSON, timeout and simulated LLM success")
    print("100% PASS")


if __name__=="__main__":
    main()
