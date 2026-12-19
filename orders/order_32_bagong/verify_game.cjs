const { chromium }=require('playwright')
const assert=require('node:assert/strict')
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
 const page=await browser.newPage({viewport:{width:1440,height:900}})
 page.setDefaultTimeout(7000)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 const chat=async selector=>{
  const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/chat')),page.click(selector)])
  const data=await response.json()
  await page.waitForFunction(()=>!document.querySelector('#send').disabled)
  return data
 }
 await page.goto('http://127.0.0.1:8032/')
 await page.waitForSelector('.pin')
 assert.equal(await page.locator('#library button').count(),26)
 const capture=async name=>{
  await page.evaluate(async()=>{await Promise.all([...document.images].map(i=>i.decode()));scrollTo(0,0)})
  await page.waitForTimeout(750)
  const layout=await page.evaluate(()=>{
   const rect=s=>document.querySelector(s).getBoundingClientRect()
   return [Math.min(...[...document.querySelectorAll('.pin')].map(p=>rect('article').top-p.getBoundingClientRect().bottom)),rect('article').bottom,document.querySelector('#reply').scrollHeight-rect('#reply').height]
  })
  console.log(name,layout)
  await page.screenshot({path:'screenshots/32-'+name+'.png'})
  assert(layout[0]>0&&layout[1]<900&&layout[2]<1)
 }
 await page.click('#lady1910')
 await chat('.pin:nth-child(3)')
 await capture('dual-era-1910')
 await page.click('#foreign')
 assert.equal(await page.getAttribute('html','lang'),'en')
 await capture('dual-era-en')
 await page.click('#student')
 for(const i of [1,2,4,5,3]){
  const d=await chat('.pin:nth-child('+i+')')
  console.log(i,d.matched_ids)
  assert(d.matched_ids.length)
 }
 assert.match(await page.innerText('#progress'),/5\/5/)
 assert.match(await page.innerText('#award'),/荣誉住客/)
 await capture('bagong-game-zh')
 await page.click('#foreign')
 assert.equal((await chat('.pin:nth-child(3)')).lang,'en')
 assert.match(await page.innerText('#answer'),/Chino Banov/)
 assert.equal(await page.locator('#refs a').count(),4)
 assert(await page.evaluate(()=>[...document.querySelectorAll('.pin')].every(p=>p.getBoundingClientRect().bottom<document.querySelector('article').getBoundingClientRect().top)))
 await page.click('#listen')
 await page.waitForFunction(()=>document.querySelector('#listen').textContent.includes('Stop'))
 await page.click('#listen')
 await page.click('#late')
 await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('BG-'))
 await page.waitForSelector('#queue details')
 await page.evaluate(()=>scrollTo(0,0))
 await capture('bagong-game-en')
 await page.click('#privacy')
 assert.match(await page.innerText('#answer'),/1F/)
 assert(!((await page.innerText('body')).includes('E00000000')))
 assert((await chat('#rumor')).unknown_history)
 await page.click('#auto')
 await page.fill('#question','巴公房子是谁建的？')
 assert.equal((await chat('#send')).lang,'zh')
 await page.fill('#question','Who built Bagong House?')
 assert.equal((await chat('#send')).lang,'en')
 await page.fill('#question','passport E00000000')
 await page.click('#send')
 assert.equal(await page.inputValue('#question'),'')
 await page.click('#transfer')
 await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('BG-'))
 assert(!(await (await page.request.get('http://127.0.0.1:8032/api/handoff')).text()).includes('E00000000'))
 for(const role of ['student','foreign','lady1910','gent1910']){
  await page.click('#'+role)
  for(const lang of ['zh','en']){
   await page.click('#'+lang)
   for(let n=1;n<=5;n++){
    const d=await chat('.pin:nth-child('+n+')')
    assert.equal(d.lang,lang)
    assert.equal(await page.textContent('#answer'),d.answer)
    assert(await page.innerText('#guestLine')&&await page.innerText('#eraBridge'))
   }
  }
 }
 console.log('40 bilingual scenes PASS')
 await page.setViewportSize({width:390,height:844})
 if(process.env.PREVIEW)await page.screenshot({path:'mobile-preview.png'})
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 assert(await page.evaluate(()=>document.querySelector('#hint').getBoundingClientRect().bottom<document.querySelector('.pin:nth-child(3) i').getBoundingClientRect().top))
 assert(await page.evaluate(()=>window.SpeechRecognition?.name==='LocalRecognition'))
 assert.deepEqual(errors,[])
 console.log('Game PASS')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
