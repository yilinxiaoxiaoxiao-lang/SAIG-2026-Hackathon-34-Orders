from pathlib import Path
import httpx, io, zipfile, csv, json
from PIL import Image
from openpyxl import load_workbook

def check():
    c=httpx.Client(base_url="http://127.0.0.1:8026",timeout=30,trust_env=False)
    def get(path):
        return c.get(path).raise_for_status().content
    results={}
    for key in ("01_summit_hall","02_plaza_market"):
        p=json.loads(get("/api/presets/"+key))
        assert len(p["points"])==10
        urls=p["downloads"]
        files={}
        for name in ("venue.png","concept_render.png","four_view.png","floorplan.png","blender_render.png","quotation.xlsx","package.zip","quotation.csv","bom.csv","venue.jpg"):
            response=c.get(urls[name])
            assert response.status_code==200
            files[name]=response.content
            if name.endswith((".png",".jpg")):
                Image.open(io.BytesIO(files[name])).verify()
            print(key,name,response.status_code,len(files[name]))
        with zipfile.ZipFile(io.BytesIO(files["package.zip"])) as z:
            assert z.testzip() is None
            for name,blob in files.items():
                if name!="package.zip":assert z.read(name)==blob
        rows=list(csv.DictReader(io.StringIO(files["quotation.csv"].decode("utf-8-sig"))))
        bom=list(csv.DictReader(io.StringIO(files["bom.csv"].decode("utf-8-sig"))))
        assert len(rows)==len(bom)+3 and len(bom)==12
        for a,b in zip(rows,bom):
            assert all(a[k]==v for k,v in b.items())
        ws=load_workbook(io.BytesIO(files["quotation.xlsx"]),data_only=True)["正式报价单"]
        assert ws["G16"].value==float(rows[-1]["item_code"])==p["quotation"]["grand_total"]
        results[key]=p["visual_source"]
    print(results)
    live=Path("data/live_test_id.txt")
    if live.exists():
        base="/api/plans/"+live.read_text().strip()+"/download/"
        p=json.loads(get(base+"plan.json"))
        assert get(base+"venue.jpg")==get(p["brief"]["photo_url"])
        assert p["rendered"]
        with zipfile.ZipFile(io.BytesIO(get(base+"package.zip"))) as z:
            assert z.read("blender_render.png")==get(base+"blender_render.png")
            assert "four_view.png" not in z.namelist()
        print("PASS live upload, render and refreshed ZIP")
if __name__=="__main__":
    check()
