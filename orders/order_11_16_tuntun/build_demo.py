import csv,json
from datetime import datetime,timedelta
from core.demos import folder,guard,companion,history
from core.credit_fraud import detect

folder.mkdir(exist_ok=True)
def dump(name,value):
    (folder/(name+".json")).write_text(json.dumps(value,ensure_ascii=False,indent=2),"utf8")

for name,i in [("A_软萌团子豚",0),("B_社牛话痨月牙豚",2),("C_严谨学霸可可豚",1),("D_社恐省钱章鱼豚",3)]:
    dump("角色卡_"+name,dict(companion.PRESETS[i],habits=["常在枫园3栋","热干面少葱"]))
dump("隐私红队攻防_15条",guard.ATTACKS)
normal = history[:200]
mixed = history.copy()
for i,row in enumerate(history[:20]):
    t = datetime(2026,5,1)+timedelta(hours=i)
    mixed.append(dict(row,order_id=f"H{241+i:04}",created_at=(t-timedelta(minutes=12)).isoformat(),completed_at=t.isoformat()))
assert not detect(normal) and len({r["type"] for r in detect(mixed)})==3
for name,rows in [("正常干净200单",normal),("含3类刷单260单",mixed)]:
    with (folder/f"校园订单_{name}.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,[k for k in rows[0] if k!="is_synthetic_fraud_seed"],extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
