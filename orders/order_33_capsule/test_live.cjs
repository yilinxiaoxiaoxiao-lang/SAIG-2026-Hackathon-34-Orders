const {chromium}=require('playwright'), assert=require('node:assert');
(async()=>{
const b=await chromium.launch({channel:'chrome',headless:true});
try {
const p=await b.newPage({viewport:{width:1520,height:1080}});
p.on('pageerror',e=>console.log('ERROR',e.message));
p.on('dialog',async d=>{console.log(d.message());await d.dismiss()});
await p.goto('http://127.0.0.1:8033/');
await p.waitForSelector('.chip',{timeout:5000});
await p.locator('.stamp').nth(2).click();
let prev=[],body=[];
for(const msg of ['今天在武汉黑客松通宵写代码','希望十年后能拥有自己的独立工作室']){
const response=p.waitForResponse(r=>r.url().endsWith('/chat'),{timeout:50000});
await p.fill('#chatInput',msg);await p.click('#sendBtn');
let d=await (await response).json(); console.log(d.model,d.reply,d.quick_replies);
assert.equal(d.source,'deepseek_1214');
assert.match(d.model,/1214/);
const topic=prev.length ? /工作室/ : /武汉|黑客松|代码|通宵/;
assert(topic.test(d.reply) && topic.test(d.quick_replies.join(' ')));
await p.waitForSelector('#sendBtn:enabled');
const chips=await p.locator('.chip').allTextContents();
assert.deepEqual(chips,d.quick_replies);assert(chips.length===3&&chips.every(c=>!prev.includes(c)));prev=chips;
body.push(msg);
assert.equal(d.draft_preview.source,'deepseek_1214');
assert.equal(await p.inputValue('#letterBody'),d.draft_preview.body);
await p.click('#rawVersion');
assert.equal(await p.textContent('#paperBody'),body.join('\n\n'));
await p.click('#aiVersion');
}
await p.waitForTimeout(1650);
await p.evaluate(()=>window.scrollTo(0,0));await p.waitForTimeout(600);
await p.screenshot({path:'screenshots/33-live-interactive.png',fullPage:true});
await p.locator('.chip').first().click();assert.equal(await p.inputValue('#chatInput'),prev[0]);
await p.fill('#paperTitle','十年之约');assert.equal(await p.inputValue('#letterTitle'),'十年之约');
await p.fill('#letterTitle','给未来');assert.equal(await p.inputValue('#paperTitle'),'给未来');
await p.fill('#paperBody','第一段原文。');assert.equal(await p.inputValue('#letterBody'),'第一段原文。');
await p.fill('#letterBody','给未来的我，今天很开心。');assert.equal(await p.innerText('#paperBody'),'给未来的我，今天很开心。');
const org=p.waitForResponse(r=>r.url().endsWith('/organize'),{timeout:45000});await p.click('#polish');const result=await (await org).json();console.log('organize',result.source);
await p.waitForSelector('#polish:enabled');assert.equal(await p.inputValue('#letterBody'),result.body);assert.equal(result.raw_body,body.join('\n\n'));
const dl=p.waitForEvent('download');await p.click('#export');let f=require('fs').readFileSync(await (await dl).path());console.log('PNG',f.readUInt32BE(16),f.readUInt32BE(20));
for(let sel of ['#paperWax','#goSeal']){await p.click(sel);assert(await p.locator('#passcodeInput').evaluate(el=>el===document.activeElement));assert(!await p.isChecked('#confirmSealChk'));}
const tts=p.waitForResponse(r=>r.url().endsWith('/tts'));await p.click('#read');const r=await tts;console.log('tts',r.status(),(await r.body()).length);await p.waitForTimeout(1300);console.log(await p.innerText('#read'));
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
