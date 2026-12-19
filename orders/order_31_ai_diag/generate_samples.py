import json
from diag_engine import Q, ROOT, report
from report_exporter import markdown, pdf

SAMPLES = {}
for slug,name,team,choices,detail in [
    ("01_catering","味巷小馆连锁餐饮","12 家门店、110 人",[0,2,3,3,2,1,1,1],"晚市结束后按门店核对生鲜损耗，次日早班由店长复核。"),
    ("02_hardware_trade","宏达精密五金进出口有限公司","38 人",[1,1,2,2,1,2,2,2],"欧洲询盘常漏填螺纹公差和表面处理，报价前要查阶梯价。"),
    ("03_cultural_studio","山海拾光文创设计工作室","16 人",[2,1,4,1,0,0,0,0],"地方纹样要区分展览授权与商品包装授权。")]:
    a = {q["id"]:q["options"][i] for q,i in zip(Q,choices)}
    a["company_and_industry"] = name+" · "+a["company_and_industry"]
    a["team_size"] += " · "+team
    a["follow_up"] = detail
    SAMPLES["sample_"+slug] = a

if __name__=="__main__":
    folder = ROOT/"sample_reports"
    folder.mkdir(exist_ok=True)
    for rid,a in SAMPLES.items():
        r=report(a,rid)
        base=folder/rid
        base.with_suffix(".json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
        base.with_suffix(".md").write_bytes(markdown(r))
        base.with_suffix(".pdf").write_bytes(pdf(r))
        print(rid,r["maturity_assessment"]["score"])
