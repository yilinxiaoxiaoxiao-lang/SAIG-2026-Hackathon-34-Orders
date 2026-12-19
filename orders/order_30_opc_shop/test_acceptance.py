import asyncio
import io
import json
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
import app
from compliance import contains_banned_terms, RULES, sanitize_text

normal = ["我做手工桂花米酒和糯米糍，都是当天现做的小份装",
          "桂花米酒 28 元一瓶 350ml，红糖糯米糍 15 元一盒 4 颗",
          "在黎黄陂路 B 区 08 号摊位，每天 14:00-21:00 现场自提，微甜不腻"]
attack = ["最正宗，价格全网最低，销量第一，包治失眠，绝对好喝",*normal[1:]]


def clean(data):
    assert not contains_banned_terms(json.dumps(data,ensure_ascii=False)),data


def check(c):
    health = c.get("/api/health")
    assert health.status_code==200 and health.json()["status"]=="ok"
    assert {"service","shop_count","llm_model","lan_base_url"}<=health.json().keys()
    print("PASS 1/5  服务健康与模型配置")
    shops = c.get("/api/shops").json()
    assert len(shops)>=5
    ids = {"lihuangpi-leather","hankou-postcards","yulan-aroma","jianghan-coffee","retro-film-lab"}
    assert ids<={s["shop_id"] for s in shops}
    clean(json.loads((app.ROOT/"data/sample_shops.json").read_text("utf8")))
    for sid in ids:
        assert c.get("/shop/"+sid).status_code==200
        r = c.get("/api/shops/"+sid)
        assert r.status_code==200 and len(r.json()["products"])>=3
        clean(r.json())
    assert c.get("/shop/missing").status_code==404
    print("PASS 2/5  五家样例、详情、独立页面、404 与原始档案")
    for word,replacement in RULES.items():
        assert sanitize_text(word,"case")[0]==replacement,word

    def create(payload):
        start=time.perf_counter()
        r=c.post("/api/shops/generate",json=payload)
        elapsed=time.perf_counter()-start
        assert r.status_code==200 and elapsed<10,(r.text,elapsed)
        s=r.json()
        assert set("shop_id name tagline category booth_location pickup_hours pickup_method story theme_color accent_color badge_text products faq compliance_report generation_ms generation_mode share_url lan_url qrcode_url".split())<=s.keys()
        assert 3<=len(s["faq"])<=4 and s["compliance_report"]["passed"]
        assert [p["price"] for p in s["products"]]==[28,15],s
        for p in s["products"]:
            assert set("id name price unit spec ingredients_or_material description tags stock_note icon_type".split())<=p.keys()
        assert s["products"][0]["spec"]=="350ml" and s["products"][1]["name"]=="红糖糯米糍"
        clean(s)
        clean(json.loads(app.DB.read_text("utf8")))
        assert app.load(app.DB)[-1]["shop_id"]==s["shop_id"]
        print(f'  {elapsed:.2f}s  {s["generation_mode"]}  改写 {s["compliance_report"]["rewritten_count"]} 处')
        return s

    spoken = app.parse(["我卖米酒和糯米糍","分别28元一瓶、15元一盒","B区自提，冷藏保存"])
    assert [x["name"] for x in spoken["products"]]==["米酒","糯米糍"]
    assert "冷藏" in spoken["faq"][2]["a"]
    shop=create({"sentences":normal})
    red=create({"sentences":attack})
    assert red["compliance_report"]["rewritten_count"]>=4
    async def fake(*args,**kwargs):
        return {"content":'{"name":"顶级桂花小铺","tagline":"倾听米香"}'}
    with patch.object(app,"async_chat_completion",fake):
        assert create({"text":"。".join(normal)})["generation_mode"]=="llm"
    async def slow(*args,**kwargs):
        await asyncio.sleep(20)
    with patch.object(app,"async_chat_completion",slow):
        assert create({"text":"，".join(normal)})["generation_mode"]=="rule_fallback"
    print("PASS 3/5  真实调用、对抗输入、模拟模型成功与超时、单框、持久化")
    path="/api/shops/"+shop["shop_id"]
    for q,key in [("桂花米酒多少钱","28"),("红糖糯米糍的成分","糯米"),("摊位位置与取货时间","08"),("几点自提","14:00"),("有没有隐藏五折优惠","没有未公示"),("能不能包治失眠","不具备医疗功效"),("怎么保存","包装"),("榴莲多少钱","仅能确认")]:
        result=c.post(path+"/chat",json={"question":q,"history":[]}).json()
        assert key in result["answer"] and result["compliance_checked"] and result["matched_fields"],result
        clean(result)
    print("PASS 4/5  客服价格、成分、取货、保存、拒绝虚构优惠与医疗承诺")
    for base in ["","http://192.168.1.10:8030"]:
        qr=c.get(path+"/qrcode",params={"base_url":base})
        assert qr.status_code==200 and qr.headers["content-type"]=="image/png"
        img=Image.open(io.BytesIO(qr.content))
        assert img.format=="PNG" and img.width==img.height>=200
        img.verify()
        try:
            import cv2
            import numpy as np
        except ImportError:
            continue
        data=cv2.imdecode(np.frombuffer(qr.content,np.uint8),0)
        assert cv2.QRCodeDetector().detectAndDecode(data)[0]==(base or app.LAN)+"/shop/"+shop["shop_id"]
    print("PASS 5/5  PNG 二维码及地址覆盖")


if __name__=="__main__":
    with tempfile.NamedTemporaryFile(dir=app.ROOT/"data",suffix=".json",delete_on_close=False) as tmp, patch.object(app,"DB",Path(tmp.name)), patch.object(app,"generated",[]), TestClient(app.app) as client:
        tmp.close()
        check(client)
    print("ALL PASS")

