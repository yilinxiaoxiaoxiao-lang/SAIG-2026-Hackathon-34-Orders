from io import BytesIO
from copy import deepcopy
from decimal import Decimal as D
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app import app,root,sample
from quote_engine import amount_to_rmb_upper,rmb_upper_to_amount

client=TestClient(app)
def post(path,q):
    r=client.post("/api/"+path,json=q)
    assert r.status_code==200,r.text
    return r.json()

def codes(a):
    return {x["code"] for x in a["issues"]}

def run():
    r=client.get("/api/health")
    assert r.status_code==200 and r.json()==dict(status="ok",service="order_27_quote",port=8027,privacy_mode="local_offline_only")
    assert client.get("/").text.count("历史报价单不外传")==2
    print("PASS health / privacy")
    for t in [0,3,6,9,13,"0.06","6%","7.5%"]:
        q=dict(rows=[dict(length="2.34565",width=1,unit="㎡",quantity=2,unit_price=50),dict(pricing_mode="unit",quantity=3,unit_price="1.005",point_code="B")],tax_rate=t)
        a=post("audit",q)
        assert a["rows"][0]["computed_area"]==2.3457 and a["rows"][0]["billable_qty"]==4.6914
        assert a["rows"][1]["computed_area"] is None and a["rows"][1]["computed_subtotal"]==3.02
        tax={0:0,3:7.13,6:14.26,9:21.38,13:30.89,"7.5%":17.82}.get(t,14.26)
        assert a["subtotal_excl_tax"]==237.59 and a["tax_amount"]==tax and D(str(a["total_incl_tax"]))==D("237.59")+D(str(tax)),a
    print("PASS decimal / rates")
    for n,s in zip(["12345.67","10000","10050.05","100000","0"],"壹万贰仟叁佰肆拾伍元陆角柒分 壹万元整 壹万零伍拾元零伍分 壹拾万元整 零元整".split()):
        assert amount_to_rmb_upper(D(n))=="人民币"+s
        assert rmb_upper_to_amount(s.replace("元","圆").replace("整","正"))==D(n)
    for n in ["0.01","100000001.10","1010010101010.07","-20.49","9999999999999999.99"]:
        assert rmb_upper_to_amount(amount_to_rmb_upper(D(n)))==D(n)
    clean=sample("quote_clean")
    bad=sample("quote_with_5_errors")
    assert "RMB_UPPER_MISMATCH" in codes(post("audit",dict(clean,reported_rmb_upper="叁园整")))
    print("PASS RMB")
    expected=set("MISSING_POINT DUPLICATE_ITEM AREA_MISMATCH PRICE_ANOMALY RMB_UPPER_MISMATCH".split())
    a=post("audit",bad)
    assert codes(a)==expected and len(a["issues"])==5 and a["difference"]==100
    penny=deepcopy(clean)
    penny["rows"][0]["reported_subtotal"]="1710.01"
    assert codes(post("audit",penny))=={"SUBTOTAL_MISMATCH"}
    assert not post("audit",clean)["issues"]
    assert len(post("autofix",bad)["after"]["issues"])==3
    print("PASS sample 5/5 / clean 0 / repair")
    preflight=post("export/review",{"quote":clean})
    assert preflight["passed"] and len(preflight["checks"])==4
    warning=deepcopy(clean)
    warning["rows"][3]["unit_price"]=780
    warning=post("autofix",warning)["quote"]
    checked=post("export/review",warning)
    assert checked["audit"]["error_count"]==0 and checked["audit"]["warning_count"]==1
    for blocked in (bad,warning,penny,dict(clean,rows=[]),dict(clean,points=[]),dict(clean,price_book=[]),
                    dict(clean,price_book=clean["price_book"][1:])):
        assert not post("export/review",blocked)["passed"]
        refused=client.post("/api/export/excel",json={"quote":blocked,"passed":True,"issues":[]})
        assert refused.status_code==422 and "复核未通过" in refused.json()["detail"]
        assert "content-disposition" not in refused.headers
    print("PASS fresh review / errors / warning only / missing baselines / stale pass rejected")
    for _ in range(12):
        a=post("inject-errors",clean)["audit"]
        assert codes(a)==expected and len(a["issues"])==5
    q=deepcopy(clean)
    q["rows"][1]["quantity"]=0
    q["rows"][2]["length"]=11
    q["rows"][4]["reported_subtotal"]=10
    q.update(reported_total_incl_tax=100,reported_tax_rate=9)
    assert set("DIM_MISMATCH QUANTITY_INVALID SUBTOTAL_MISMATCH TOTAL_MISMATCH TAX_RATE_MISMATCH".split())<=codes(post("audit",q))
    assert "TAX_RATE_MISMATCH" in codes(post("audit",dict(clean,reported_total_incl_tax=100)))
    print("PASS mentor 5/5 / implied tax")
    for kind,file in [("quote","quote_with_5_errors"),("points","point_list"),("price-book","price_book")]:
        path=root/"sample_data"/("fengniao_"+file+".xlsx")
        r=client.post("/api/upload/"+kind,files={"file":(path.name,path.read_bytes())})
        assert r.status_code==200,r.text
        if kind=="quote":
            assert codes(r.json()["audit"])==expected and len(r.json()["audit"]["issues"])==5
            loc={x["code"]:x["location"] for x in r.json()["audit"]["issues"]}
            assert loc["AREA_MISMATCH"]=="I4、M4" and loc["PRICE_ANOMALY"]=="L5" and loc["RMB_UPPER_MISMATCH"]=="B16"
        else:
            assert len(r.json()[kind.replace("-","_")])==(10 if kind=="points" else 15)
    data=client.post("/api/export/excel",json=clean).content
    wb=load_workbook(BytesIO(data))
    assert wb.sheetnames==["正式报价单","错漏稽核报告"] and wb.active["M2"].data_type=="f"
    assert [row[1] for row in list(wb.worksheets[1].values)[1:]]==["通过"]*4
    ws=load_workbook(BytesIO(data),data_only=True).active
    assert ws["B15"].value==41577.44 and ws["B16"].value==clean["reported_rmb_upper"]
    assert not client.post("/api/upload/quote",files={"file":("roundtrip.xlsx",data)}).json()["audit"]["issues"]
    print("PASS Excel imports / formulas / cached totals / roundtrip")
    log=[dict(where="L5",title="单价",before="780",after="480",total=41577.44)]
    data=client.post("/api/export/excel",json=dict(clean,changes=log)).content
    sheet=load_workbook(BytesIO(data),data_only=True)["修改记录"]
    assert sheet["B2"].value=="L5" and sheet["F2"].value==41577.44
    print("PASS source cells / one-cent correction / change history")
    with patch("llm_client.async_chat_completion",new_callable=AsyncMock) as llm:
        assert post("ai-review",dict(bad,offline_only=True))["mode"]=="offline_rule_fallback"
        llm.assert_not_called()
        llm.side_effect=TimeoutError()
        assert post("ai-review",bad)["mode"]=="offline_rule_fallback"
        if llm.called:
            assert "桁架" not in str(llm.call_args) and "52410" not in str(llm.call_args)
    r=post("ai-review",bad)
    assert r["report"].strip() and r["mode"] in ("deepseek_1214","offline_rule_fallback")
    print("PASS AI offline / default",r["mode"])
    print("ALL PASS")

if __name__=="__main__":
    run()
