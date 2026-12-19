import sys
sys.path.insert(0,"../../.qa/deps")
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True,args=["--enable-unsafe-swiftshader"])
    page=browser.new_page(viewport={"width":1440,"height":900})
    page.set_default_timeout(15000)
    errors=[]
    page.on("pageerror",lambda err: (print(err),errors.append(str(err))))
    page.goto("http://127.0.0.1:8026/")
    page.wait_for_selector("#pins span")
    page.wait_for_function("Array.from(document.querySelectorAll('#survey img')).filter(i=>i.naturalWidth).length===4")
    page.wait_for_timeout(900)
    page.screenshot(path="screenshots/26-multi-angle.png")
    for k in ["02_plaza_market","01_summit_hall"]:
        page.click('[id="'+k+'"]')
        assert "4/4" in page.inner_text("#photoCount")
        assert all(k in u for u in page.locator("#survey img").evaluate_all("imgs=>imgs.map(i=>i.src)"))
    page.click('[data-angle="left"] button')
    assert "3/4" in page.inner_text("#photoCount")
    page.set_input_files("#left_photo","demo_venues/venue_A_summit_hall/venue_left.jpg")
    page.wait_for_selector('#supplements img[src^="/uploads/"]')
    page.click('[data-angle="main"] button')
    page.click('#go')
    assert '主视角' in page.inner_text('#toast')
    page.evaluate("""async()=>{
        const dt=new DataTransfer()
        for(const img of document.querySelectorAll('#supplements img,nav img')){
            const blob=await (await fetch(img.src)).blob()
            dt.items.add(new File([blob],'test.jpg',{type:blob.type}))
            if(dt.files.length===4)break
        }
        document.querySelector('aside').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}))
    }""")
    page.wait_for_function("""document.querySelectorAll('#survey img[src^="/uploads/"]').length===4""")
    assert not errors,errors
    print("PASS 1440x900, 3D, presets, clear, replace, missing main, four-file drop")
    browser.close()
