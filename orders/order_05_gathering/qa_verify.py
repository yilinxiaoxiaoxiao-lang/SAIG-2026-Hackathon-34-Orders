from playwright.sync_api import sync_playwright
import time
url='http://127.0.0.1:8005/'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 for w,h in [(1440,900),(390,844)]:
  p=b.new_page(viewport=dict(width=w,height=h))
  errors=[];starts=[];ends=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
  p.on('request',lambda r:starts.append(time.monotonic()) if r.url.endswith('analyze-photo') else None)
  p.on('response',lambda r:ends.append(time.monotonic()) if r.url.endswith('analyze-photo') else None)
  p.goto(url)
  p.wait_for_selector('#copy:enabled')
  pack=p.request.get(url+'api/verify-pack').json()
  assert len(pack)==10 and sum(x['expected'] for x in pack)==6
  for name in ['manifest.json','11_pos.jpg','..%2Fapp.py','01_pos.jpg%5C..%5Capp.py']:
   assert p.request.get(url+'api/verify-pack/'+name).status==404
  def check():
   assert p.evaluate("document.documentElement.scrollWidth<=innerWidth && ['verify','strip','controls'].every(id=>{let el=document.getElementById(id);return el.scrollWidth<=el.clientWidth})")
   assert not errors,errors
  def run(selector):
   with p.expect_response('**/api/analyze-photo') as r:p.click(selector)
   assert r.value.ok and r.value.request.headers['x-local']=='1'
   d=r.value.json()
   p.wait_for_selector('#copy:enabled')
   text=p.inner_text('#compare')
   assert '✓ 判定一致' in text and f"最大簇 {d['max_cluster']} 人" in text,text
   check()
   return d['max_cluster']
  assert run('#strip button:nth-child(1)')>=6
  assert run('#strip button:nth-child(3)')<6
  run('#autoPhoto')
  with p.expect_response('**/api/analyze-photo',timeout=12000) as r:pass
  p.click('#autoPhoto')
  p.wait_for_selector('#copy:enabled')
  delay=starts[-1]-ends[-2]
  assert delay>=2.78,delay
  n=len(starts)
  p.wait_for_timeout(3100)
  assert len(starts)==n
  run('#prevPhoto');run('#nextPhoto')
  for i in [2,6,7,8,9,10]:run(f'#strip button:nth-child({i})')
  assert '已验 10/10 · 视觉准确率 100%'==p.inner_text('#score')
  p.evaluate('scrollTo(0,0)')
  p.screenshot(path=f'screenshots/verify-{w}.png')
  check()
  p.click('#sim');p.wait_for_selector('#verify',state='hidden')
  p.click('#photos');p.wait_for_selector('#copy:enabled')
  check()
  print(w,delay,p.inner_text('#score'),errors,flush=True)
  p.close()
 b.close()
