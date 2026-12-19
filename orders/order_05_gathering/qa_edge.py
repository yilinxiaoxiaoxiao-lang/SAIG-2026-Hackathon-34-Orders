from playwright.sync_api import sync_playwright
from pathlib import Path
import time
url='http://127.0.0.1:8005/'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 p=b.new_page(viewport={'width':1440,'height':900},permissions=['clipboard-read','clipboard-write'])
 errors=[]; calls=[]
 p.on('pageerror',lambda e:(errors.append(str(e)),print(e)))
 p.on('request',lambda r:calls.append(r.url))
 t=time.monotonic()
 p.goto(url,wait_until='networkidle',timeout=8000)
 print(round(time.monotonic()-t,2),'networkidle',len(calls))
 p.set_default_timeout(8000)
 def wait(expression):
  for _ in range(160):
   if p.evaluate(expression):return
   p.wait_for_timeout(50)
  raise AssertionError((expression,p.locator('body').inner_text()))
 wait("document.querySelector('#view').naturalWidth && !document.querySelector('#copy').disabled")
 assert [p.inner_text('#'+k) for k in ['total_persons','exempt_count','active_count','max_cluster']]==['18','1','17','11']
 p.screenshot(path='screenshots/05-real-yolo-after.png')
 assert not errors
 assert p.get_attribute('#board','href')=='http://127.0.0.1:8010/'
 p.click('#original');p.wait_for_selector('dialog[open] img');p.click('dialog button')
 p.click('#copy');wait("document.querySelector('#status').innerText.includes('已复制')")
 def ready():
  wait("!document.querySelector('#copy').disabled && document.querySelector('#view').naturalWidth>0")
 def analyze(action):
  with p.expect_response('**/api/analyze-photo') as res:action()
  assert res.value.ok
  ready()
 analyze(lambda:p.click('#gallery button:last-child'))
 analyze(lambda:p.set_input_files('#photoFile','real_samples/real_gather.png'))
 for event in ['drop','paste']:
  analyze(lambda:p.evaluate("""async type=>{
    const transfer=new DataTransfer()
    transfer.items.add(new File([await (await fetch('/api/real-samples/real_gather.png')).blob()],type+'.png',{type:'image/png'}))
    document.dispatchEvent(type==='drop'?new DragEvent(type,{dataTransfer:transfer}):new ClipboardEvent(type,{clipboardData:transfer}))
  }""",event))
  assert p.inner_text('#source')==event+'.png'
 old=p.request.get(url+'api/config').json()
 try:
  p.click('#selectBox')
  r=p.locator('#mask').bounding_box()
  def drag():
   p.mouse.move(r['x']+r['width']*.36,r['y']+r['height']*.32)
   p.mouse.down()
   p.mouse.move(r['x']+r['width']*.6,r['y']+r['height']*.75)
   p.mouse.up()
  analyze(drag)
  print('redraw',p.inner_text('#exempt_count'),p.inner_text('#max_cluster'))
  assert int(p.inner_text('#exempt_count'))>=7
  analyze(lambda:p.click('#defaultRect'))
  assert p.inner_text('#exempt_count')=='1'
  analyze(lambda:p.click('#enabled'))
  assert p.inner_text('#active_count')=='18'
  analyze(lambda:p.click('#enabled'))
  p.click('#sim');p.select_option('#rate','8')
  p.wait_for_selector('.event img');p.click('#pause')
  assert p.inner_text('#count')!='–'
  p.click('.event img');p.wait_for_selector('dialog[open] #past');p.click('dialog button')
  p.click('.event button');assert p.inner_text('#pending')=='0 待复核'
  p.select_option('#scene','queue')
  wait("document.querySelector('#total').innerText==='15' && document.querySelector('#count').innerText==='3'")
  p.click('#pause')
  p.fill('#end','09:00');p.press('#end','Tab')
  wait("!document.querySelector('#period').disabled")
  p.click('#period')
  wait("document.querySelector('#count').innerText==='0'")
  p.click('#restart');p.click('#photos');ready()
  assert p.inner_text('#exempt_count')=='18'
 finally:
  assert p.request.post(url+'api/config',data=old,headers={'X-Local':'1'}).ok
 print('pageerror',errors)
 assert not errors
 b.close()
