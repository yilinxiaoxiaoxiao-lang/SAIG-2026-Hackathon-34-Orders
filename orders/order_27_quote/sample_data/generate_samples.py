import sys,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from quote_engine import fix,inject,audit
from excel_io import workbook

items="签到背景板 异形KT板立体打卡墙 桁架喷绘 P2.6高清LED屏 主舞台拉绒地毯 亚克力发光字 立式指引牌 户外注水道旗 展品陈列台 音响灯光套组 氛围灯带 现场搭建与拆撤物流 花艺桌饰 礼宾隔离带 折叠椅".split()
book=[dict(item_name=name,standard_price=p,unit=u,keywords=w) for name,p,u,w in zip(items,[95,168,85,480,32,260,120,95,380,6800,26,2200,180,60,12],"㎡㎡㎡㎡㎡字块面套套米项组套把","签到板 KT板 桁架 LED屏 地毯 发光字 指引牌 道旗 陈列台 音响 灯带 物流 花艺 隔离带 椅子".split())]
points=[]
rows=[]
for i,name in enumerate("迎宾签到区 签到打卡墙 主舞台背景桁架 主舞台P2.6高清LED屏 主舞台地面 品牌标识 会场导视 户外注水道旗 新品展示区 音控区".split()):
    b=book[i]
    p=dict(point_code=f"P{i+1:02}",point_name=name,item_name=b["item_name"],quantity=[1,1,1,1,1,6,8,20,4,1][i],required="是")
    if i<5:
        p.update(length=[6,5,12,8,12][i],width=[3,3,4.5,4,6][i])
    points.append(p)
    rows.append(dict(p,row_id=i+1,spec="哑光覆膜 10mm 黑底高清 室内租赁 灰色阻燃 暖白光 双面 3米 白色烤漆 全天含调试".split()[i],unit=b["unit"],unit_price=b["standard_price"],pricing_mode="area" if i<5 else "unit",remark=""))
clean=fix(dict(project="2026 蜂鸟创意品牌盛典",rows=rows,points=points,price_book=book,tax_rate=0.06))
bad=inject(clean,True)
assert not audit(clean)["issues"] and len(audit(bad)["issues"])==5
for name,data,kind in [("price_book",book,"price-book"),("point_list",points,"points"),("quote_clean",clean,"quote"),("quote_with_5_errors",bad,"quote")]:
    path=here/("fengniao_"+name)
    path.with_suffix(".json").write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
    path.with_suffix(".xlsx").write_bytes(workbook(data,kind))
    print(name,"OK")
