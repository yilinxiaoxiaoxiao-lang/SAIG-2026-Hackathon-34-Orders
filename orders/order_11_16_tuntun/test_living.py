from io import BytesIO
from pathlib import Path
from PIL import Image
import httpx
client=httpx.Client(base_url="http://127.0.0.1:8011/api/",trust_env=False,timeout=90)
def post(path,**data):
    r=client.post(path,json=data)
    r.raise_for_status()
    return r.json()
for scene in ["lunch","rain","night","parcel"]:
    print(scene,post("companion/wakeup",scene=scene)["reply"])
for text,mode in [("高数好难好无聊","casual"),("热干面不要葱，我想省钱","casual"),("突然下大雨没带伞，找人送到枫园3栋给8积分","dispatch_help")]:
    r=post("companion/chat",message=text,use_llm=False)
    print(r["mode"],r["persona"]["habits"])
    assert r["mode"]==mode
assert "热干面不要葱" in r["persona"]["habits"]
for n,count in [(200,0),(260,3)]:
    f=next(Path("demo_data").glob(f"*{n}单.csv"))
    r=client.post("credit/import-csv",files={"file":(f.name,f.read_bytes())})
    r.raise_for_status()
    d=r.json()
    print(d["order_count"],set(x["type"] for x in d["risks"]))
    assert len(set(x["type"] for x in d["risks"]))==count and d["order_count"]==n
assert post("credit/reset")["order_count"]==240
b=post("diary/generate",theme="雨中送伞",agent_b="STU_013")
data=client.get(b["share_url"].removeprefix("/api/")).content
im=Image.open(BytesIO(data))
assert im.size==(750,1100) and im.format=="PNG"
im.verify()
Path("screenshots/official-card.png").write_bytes(data)
for voice in ["Cherry","Serena","Ethan"]:
    for i in range(2):
        r=client.post("tuntun/speak",json={"text":"你好呀，我是你的江城搭子，今天也一起去江边散步吧！","voice":voice})
        print(voice,r.status_code,r.headers.get("x-tts-cache"),len(r.content),r.elapsed.total_seconds(),flush=True)
        assert r.status_code==200 and len(r.content)>1024 and r.headers["x-tts-voice"]==voice
        if i:assert r.content==previous and r.headers["x-tts-cache"]=="HIT"
        previous=r.content

