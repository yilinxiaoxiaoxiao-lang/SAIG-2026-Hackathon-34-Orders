"""Live Edge smoke test for cached dialogue, interruption and mute persistence."""
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors, responses = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: responses.append(r) if r.url.endswith("/speak") else None)
    page.goto("http://127.0.0.1:8011/")
    page.wait_for_selector("#campus[data-loaded=true]")
    assert page.is_checked("#ai")
    page.evaluate("""() => {
      window.probe={whistles:0,playing:0,started:0};
      const whistle=storySfx.playWhistle;
      storySfx.playWhistle=()=>{probe.whistles++;whistle()};
      const start=AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start=function(...args){
        if (!this.loop && this.buffer.duration>1 && this.buffer.sampleRate===this.context.sampleRate
            && this.buffer.duration!==5) {
          probe.playing++;probe.started++;window.ac=this.context;window.nodes??=[];nodes.push(this);
          this.addEventListener("ended",()=>probe.playing--);
        }
        return start.apply(this,args);
      }
    }""")
    page.click("#pin-fraud")
    for i in range(1,5):
        if i>1:
            page.click("#choices button:first-child")
        page.wait_for_function("n=>probe.started>=n",arg=i,timeout=8000)
    page.wait_for_timeout(300)
    page.wait_for_function("ac.state==='running' && ac.currentTime>0 && probe.playing===1",timeout=12000)
    print(page.evaluate("()=>[ac.state,ac.currentTime,nodes.map(n=>n.buffer.duration)]"),flush=True)
    probe=page.evaluate("probe")
    print(probe,flush=True)
    assert probe["whistles"]==1 and probe["playing"]==1
    assert len(responses)==4
    for response in responses:
        body=response.request.post_data_json
        print(response.status,response.headers["x-tts-cache"],body["voice"],body["text"][:28],flush=True)
        assert response.status==200 and response.headers["x-tts-cache"]=="HIT"
        assert response.headers["content-type"]=="audio/wav" and body["cache_only"]
    assert body["text"].startswith("咳咳……") and "口哨" not in body["text"]
    page.screenshot(path=".runtime/edge-story.png")
    page.click("#storySound")
    page.wait_for_function("probe.playing===0")
    page.click("#choices button:first-child")
    page.wait_for_timeout(550)
    assert len(responses)==4
    page.reload()
    page.wait_for_selector("#campus[data-loaded=true]")
    assert page.get_attribute("#storySound","aria-pressed")=="false"
    page.click("#storySound")
    with page.expect_response("**/api/tuntun/speak"):
        page.click("#pin-breakfast")
    assert len(responses)==5 and responses[-1].headers["x-tts-cache"]=="HIT"
    page.click("#returnCampus")
    page.wait_for_timeout(700)
    assert not errors,errors
    print("Edge PASS | DeepSeek checked | mute persisted | 0 console errors | 0 page errors")
    browser.close()

