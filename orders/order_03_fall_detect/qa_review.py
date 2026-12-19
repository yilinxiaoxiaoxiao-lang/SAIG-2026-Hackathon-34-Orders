"""Run with port 8003 free. All review writes go to an in-memory SQLite database."""
import threading
from playwright.sync_api import sync_playwright, expect
import app

def serve(server):
    app.DB = ":memory:"
    server.db = app.connect()
    try:
        server.serve_forever()
    finally:
        server.db.close()

def check(browser, w, h):
    ctx = browser.new_context(viewport=dict(width=w,height=h), permissions=["clipboard-read","clipboard-write"])
    page = ctx.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror",lambda e: errors.append(str(e)))
    q = page.locator
    def layout():
        bad = page.evaluate("""() => [...document.querySelectorAll('html,body,header,main,nav,section,article,aside,#targets,.event,dialog,.row,.head,.stats')].filter(e=>e.clientWidth && e.scrollWidth>e.clientWidth).map(e=>[e.id||e.tagName,e.scrollWidth,e.clientWidth])""")
        assert not bad,bad
    def photo(action,low):
        with page.expect_response("**/api/analyze-photo") as response:
            action()
        r=response.value.json()
        for item in r.get("results",[r]):
            assert all(len(p["keypoints"])==17 for p in item["poses"])
            print(w,item["count"],item["low_posture_count"],item["ms"],[(p["torso_angle_deg"],p["aspect_wh"]) for p in item["poses"] if p["low_posture"]])
        expect(q("#lows")).to_have_text(str(low))
        expect(q("#notice")).to_be_empty()
        q("#picture").evaluate("img=>img.decode()")
        layout()
    photo(lambda:page.goto("http://127.0.0.1:8003/"),1)
    expect(q("#board")).to_have_attribute("href","http://127.0.0.1:8010/")
    expect(q("#switch option")).to_have_count(10)
    if w==1440:
        page.screenshot(path="screenshots/03-real-pose-after.png")
    photo(lambda:q("#samples button").last.click(),0)
    expect(q("#save")).to_be_disabled()
    paths=["real_samples/real_"+s+".png" for s in ("fall","walk")]
    photo(lambda:q("#files").set_input_files(paths),1)
    q("#batch").select_option("1")
    expect(q("#lows")).to_have_text("0")
    q("#batch").select_option("0")
    for i,decision in enumerate(["确认需救助","排除误报"]):
        if i:
            photo(lambda:page.evaluate("""async()=>{const d=new DataTransfer();d.items.add(new File([await (await fetch('/api/real-samples/real_fall.png')).blob()],'drop.png',{type:'image/png'}));document.dispatchEvent(new DragEvent('drop',{dataTransfer:d,cancelable:true}))}"""),1)
        camera=f"测试点位-{w}-{i}"
        q("#point").fill(camera)
        before=q(".event").count()
        q("#save").click()
        expect(q(".event")).to_have_count(before+1)
        row=q(".event").first
        expect(row).to_contain_text(camera)
        expect(q("#count")).to_have_text("1 条待复核")
        layout()
        row.get_by_text("人工复核",exact=True).click()
        layout()
        q("#reviewer").fill("测试岗")
        q("#note").fill("模拟画面")
        q("#reviewForm").get_by_text(decision).click()
        expect(q("#count")).to_have_text("0 条待复核")
        expect(row).to_contain_text(decision)
        row.get_by_text("复制救助联动摘要").click()
        expect(row).to_contain_text("已复制")
        clip=page.evaluate("navigator.clipboard.readText()")
        assert all(x in clip for x in (camera,decision,"单图提示",f"#{before+1}")),clip
        row.get_by_text("查看记录").click()
        expect(q("#detail")).to_contain_text("模拟画面")
        expect(q("#reviewForm")).to_be_hidden()
        layout()
        q("#close").click()
    page.evaluate("""async()=>{const b=await (await fetch('/api/real-samples/real_walk.png')).blob();await navigator.clipboard.write([new ClipboardItem({'image/png':b})])}""")
    photo(lambda:page.keyboard.press("Control+v"),0)
    q("#seqTab").click()
    expect(q("#stamp")).to_contain_text("0.25")
    layout()
    assert not errors,errors
    print(w,h,"PASS pageerror=0 overflow=0")
    ctx.close()

if __name__=="__main__":
    with app.HTTPServer(("127.0.0.1",8003),app.Handler) as server:
        t=threading.Thread(target=serve,args=(server,),daemon=True)
        t.start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel="msedge",headless=True)
                for dims in [(1440,900),(390,844)]:
                    check(browser,*dims)
                browser.close()
        finally:
            server.shutdown()
            t.join()
