from playwright.sync_api import sync_playwright
from pathlib import Path
import time
base='http://127.0.0.1:8003'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True)
 for w,h in [(1440,900),(390,844)]:
  p=b.new_page(viewport=dict(width=w,height=h))
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
  p.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
  def wait(expr):
   for _ in range(200):
    if p.evaluate(expr):return
    p.wait_for_timeout(50)
   raise AssertionError((expr,errors,p.inner_text("#notice")))
  p.goto(base)
  wait("current && pack.length===10")
  if w==1440:
   for row in p.request.get(base+'/api/verify-pack').json():
    r=p.request.get(base+row['url'])
    assert r.body()==Path('verify_pack',row['file']).read_bytes()
    assert r.headers['content-type']==('image/png' if row['file'].endswith('.png') else 'image/jpeg')
   for name in ['manifest.json','other.jpg','..%2Fapp.py']:
    assert p.request.get(base+'/api/verify-pack/'+name).status==404
   assert p.request.post(base+'/api/verify-pack',data={'test':True}).status==404
  for i in range(10):
   with p.expect_response('**/api/analyze-photo') as resp:
    if i==2:p.click('#auto')
    elif i!=3:p.locator('#strip button').nth(i).click()
   r=resp.value.json()
   if i==3:
    p.click('#auto')
    delay=p.evaluate("""()=>{let a=performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/api/analyze-photo'));return a.at(-1).startTime-a.at(-2).responseEnd}""")
    assert delay>=2799,delay
   wait(f"scores.size==={i+1} && !verifying")
   assert r['poses'] and all(len(q['keypoints'])==17 for q in r['poses'])
   assert p.eval_on_selector('#picture','async img=>{await img.decode();return img.src.split(",")[1]}')==r['annotated_base64']
   assert p.evaluate("document.documentElement.scrollWidth<=innerWidth && strip.scrollWidth<=strip.clientWidth && scores.get(cursor) && current.result.low_posture_count>=0")
   assert '100%' in p.inner_text('#accuracy')
   print(w,i+1,r['count'],r['low_posture_count'],flush=True)
  p.click('#next')
  wait("cursor===0 && !verifying")
  assert p.locator('#strip em.pass').count()==10
  p.evaluate('window.scrollTo(0,0)')
  p.screenshot(path=f'screenshots/verify_{w}.png',full_page=True)
  p.click('#prev')
  wait("cursor===9 && !verifying")
  assert not errors,errors
  print(w,delay,p.inner_text('#accuracy'),errors,flush=True)
  p.close()
 b.close()



