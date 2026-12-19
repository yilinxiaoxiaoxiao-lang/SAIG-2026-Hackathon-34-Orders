"""Live integration check. Submits two demo jobs to the configured image provider."""
import io,zipfile,json,sys
from pathlib import Path
from PIL import Image
import httpx

def run(count):
    folder=Path("demo_venues/venue_A_summit_hall")
    with httpx.Client(base_url="http://127.0.0.1:8026",timeout=450,trust_env=False) as c:
        files={"file":("venue.jpg",(folder/"venue.jpg").read_bytes())}
        if count==4:
            for a,fmt in zip(["back","left","right"],["WEBP","BMP","PNG"]):
                buf=io.BytesIO()
                Image.open(folder/f"venue_{a}.jpg").save(buf,fmt)
                files[a+"_photo"]=(a+"."+fmt.lower(),buf.getvalue())
        r=c.post("/api/upload-photo",files=files).raise_for_status().json()
        body=json.loads((folder/"brief.json").read_text("utf8"))
        body.update(photo_url=r["url"],use_llm=False,**{k:r[k] for k in files if k!="file"})
        p=c.post("/api/generate",json=body).raise_for_status().json()
        d=p["downloads"]
        snapshot=c.get(d["plan.json"]).raise_for_status().json()
        photos=snapshot["site_photos"]
        assert len(photos)==count
        with zipfile.ZipFile(io.BytesIO(c.get(d["package.zip"]).raise_for_status().content)) as z:
            assert len([n for n in z.namelist() if n.startswith("site_photos/")])==count
            assert z.testzip() is None
            for item in photos:
                key="photo_url" if item["angle"]=="main" else item["angle"]+"_photo"
                assert z.read("site_photos/"+item["filename"])==c.get(body[key]).content==c.get(item["url"]).content
        print("PASS HTTP archive",count,p["plan_id"],p["visual_source"],flush=True)
        assert "visual_error" not in p and len(p["image_chain"])==2, p.get("visual_error")
if __name__=="__main__":
    for n in (map(int,sys.argv[1:]) if sys.argv[1:] else [1,4]):
        run(n)
