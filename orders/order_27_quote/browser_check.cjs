const {chromium}=require(process.env.USERPROFILE+'/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{
const b=await chromium.launch({channel:'chrome',headless:true})
try{
const p=await b.newPage({viewport:{width:1440,height:900}})
p.setDefaultTimeout(6000)
p.on('pageerror',e=>console.error(e))
p.on('dialog',d=>d.accept())
await p.goto('http://127.0.0.1:8027')
const n=async value=>p.waitForFunction(v=>document.querySelector('#n').textContent===v,String(value))
await n(5)
await p.click('[data-view="tax"]:is(button)');await p.click('#correct');await p.click('#buttons [type=submit]');await n(4)
await p.click('#demo');await p.click('[data-load=clean]');await n(0)
await p.click('#demo');await p.click('[data-load=with_5_errors]');await n(5)
await p.click('#autofix');await p.click('#buttons [type=submit]');await n(3)
await p.click('#summary');await p.waitForSelector('#report:text("总体结论")')
await p.click('#rt');await p.click('#add')
await p.fill('#content [name=item_name]','展架')
await p.fill('#content [name=unit_price]','125')
await p.click('#buttons [type=submit]');await p.waitForSelector('#rows10')
console.log('PASS browser',await p.evaluate(()=>[document.body.scrollWidth,innerWidth]))
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
