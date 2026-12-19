const {chromium}=require('playwright'), assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1900,height:1650}});
  page.on('pageerror',console.error);
  await page.goto('http://127.0.0.1:8033/');
  await page.waitForSelector('.chip',{timeout:5000});
  const messages=['我爱你','最近有点忙也有点累，但还在慢慢往前走','忙到夜里还在赶，累也说不出','夜里赶的时候我只想快点结束'];
  const sent=[];
  for(const msg of messages){
   sent.push(msg);
   const response=page.waitForResponse(r=>r.url().endsWith('/chat'),{timeout:85000});
   await page.fill('#chatInput',msg);await page.click('#sendBtn');
   const d=await (await response).json(), l=d.draft_preview;
   console.log(sent.length,d.model,l.source,l.title,l.body);
   await page.waitForSelector('#sendBtn:enabled');
   assert.equal(l.raw_body,sent.join('\n\n'));
   assert.equal(await page.inputValue('#letterBody'),l.body);
   assert.equal(l.source,'deepseek_1214');
   assert.notEqual(l.body,l.raw_body);
  }
  const paper=page.locator('.letter-paper');
  await page.waitForTimeout(4500);
  await paper.screenshot({path:'screenshots/33-ai-letter.png'});
  const body=await page.inputValue('#letterBody');
  assert.match(body,/^十年后的自己：/);
  await page.click('#rawVersion');
  assert.equal(await page.textContent('#paperBody'),sent.join('\n\n'));
  await paper.screenshot({path:'screenshots/33-raw-letter.png'});
  await page.click('#aiVersion');
  assert.equal(await page.textContent('#paperBody'),body);
  const org=page.waitForResponse(r=>r.url().endsWith('/organize'),{timeout:85000});
  await page.click('#polish');
  const d=await (await org).json();
  console.log('organize',d.source,d.title,d.body);
  await page.waitForSelector('#polish:enabled');
  assert.equal(d.source,'deepseek_1214');
  assert.equal(d.raw_body,sent.join('\n\n'));
  assert.equal(await page.inputValue('#letterBody'),d.body);
  await page.fill('#paperBody','手动微调的正文');
  await page.click('#rawVersion');await page.click('#aiVersion');
  assert.equal(await page.textContent('#paperBody'),'手动微调的正文');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

