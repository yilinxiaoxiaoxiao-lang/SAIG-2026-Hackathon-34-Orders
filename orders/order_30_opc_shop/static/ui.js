const $=id=>document.getElementById(id)
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
async function api(path,data){
 const r=await fetch('/api/shops'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 if(!r.ok)throw Error('请求失败，请检查输入或稍后重试')
 return r.json()
}
const drawings={
 leather:'M45 38H135V102H45Z M45 38L116 22V38 M51 45H128V95H51Z M107 59H140V80H107Z M117 69h3',
 coffee:'M43 49H120V77Q120 103 82 103Q43 103 43 77Z M120 56Q157 52 144 73Q138 83 120 82 M32 105H144 M65 38q-9-8 0-18 M86 37q-9-8 0-18',
 card:'M27 30H151V99H27Z M93 37V92 M112 40h25v21h-25Z M102 72h35 M102 82h26 M36 84V58L60 43L83 58V84Z M51 84V66H65V84',
 aroma:'M58 48H122L118 106H62Z M90 47V37 M90 37Q73 31 92 11Q106 32 90 37Z M72 63H108V90H72Z M83 76H97',
 film:'M24 40H61L69 26H106L115 40H153V100H24Z M33 50H46V57H33Z M90 46a24 24 0 1 0 .1 0 M90 55a15 15 0 1 0 .1 0 M128 48h14',
 bottle:'M77 16H103V43Q119 52 119 65V109H61V65Q61 52 77 43Z M77 26H103 M62 64H118V94H62Z M90 69l10 10-10 10-10-10Z',
 snack:'M27 69Q90 88 153 69L128 98H52Z M36 69Q38 32 72 50Q91 17 109 49Q141 38 145 69 M67 74Q90 37 113 74'
}
function art(s,p,i=0){
 return `<svg class="art" viewBox="0 0 180 126" style="background:${s.accent_color}" aria-label="${esc(p.name)}插画" role="img"><g stroke="${s.theme_color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" fill="none"><circle cx="90" cy="63" r="53" fill="#fff" opacity=".32" stroke="none"/><path d="M18 22h12m-6-6v12m128 67h10m-5-5v10"/><path transform="rotate(${[-6,4,0][i%3]} 90 63)" d="${drawings[p.icon_type]||drawings.card}"/></g><text x="148" y="21" font-family="Georgia" font-size="10" fill="${s.theme_color}">0${i+1}</text></svg>`
}
function shield(s){
 const r=s.compliance_report
 return `<details class="shield"><summary>✓ 合规护盾：0 夸大描述 · 改写 ${r.rewritten_count} 处</summary>${r.hits.map(h=>`<div>${esc(h.field)} ｜ ${esc(h.original)} → ${esc(h.replacement)}</div>`).join('')||'已通过词库检查'}</details>`
}
const example=['我做手工桂花米酒和糯米糍，都是当天现做的小份装','桂花米酒 28 元一瓶 350ml，红糖糯米糍 15 元一盒 4 颗','在黎黄陂路 B 区 08 号摊位，每天 14:00-21:00 现场自提，微甜不腻']
function studio(){
 let active, single=false
 const values=()=>Array.from(document.querySelectorAll('textarea'),t=>t.value.trim())
 function render(one,lines){
  single=one
  $('three').classList.toggle('on',!one)
  $('one').classList.toggle('on',one)
  $('fields').innerHTML=(one?['说说你的摊位']:['卖什么？','价格和规格？','有什么特色，怎么取货？']).map((title,i)=>`<label><b>0${i+1}</b>${title}<textarea required maxlength="${one?1800:600}" rows="${one?10:2}" placeholder="${one?example.join('。'):example[i]}">${esc(lines[i]||'')}</textarea></label>`).join('')
  active=document.querySelector('textarea')
  document.querySelectorAll('textarea').forEach(t=>t.onfocus=()=>active=t)
 }
 render(false,[])
 $('one').onclick=()=>render(true,[values().join('\n')])
 $('three').onclick=()=>{if(single){const a=values()[0].split(/[。\n]+/);render(false,[a[0],a[1],a.slice(2).join('。')])}}
 $('demo').onclick=()=>render(single,single?[example.join('。')]:example)
 $('mic').onclick=()=>{
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
  if(!Speech)return $('status').textContent='浏览器不支持语音，请使用键盘输入。'
  const rec=new Speech();rec.lang='zh-CN'
  rec.onresult=e=>{active.value+=e.results[0][0].transcript;$('status').textContent='语音已填入，请核对文字。'}
  rec.onerror=()=>$('status').textContent='语音不可用，请检查麦克风权限或手动输入。'
  $('status').textContent='正在听，请说话…';rec.start()
 }
 async function list(){
  const shops=await api('')
  $('list').innerHTML=shops.map(s=>`<a class="card" href="/shop/${s.shop_id}">${art(s,s.products[0])}<small>${esc(s.category)}　/　${esc(s.badge_text)}</small><h3>${esc(s.name)} ↗</h3><p>${esc(s.tagline)}</p></a>`).join('')
 }
 list().catch(e=>$('list').textContent=e.message)
 $('studio').onsubmit=async e=>{
  e.preventDefault();$('create').disabled=true;$('result').innerHTML=''
  $('status').textContent='正在整理商品和检查文案…'
  try{
   const s=await api('/generate',single?{text:values()[0]}:{sentences:values()})
   $('status').textContent='已开店 · '+(s.generation_ms/1000).toFixed(2)+' 秒 · '+(s.generation_mode==='llm'?'AI 文案':'本地解析')
   $('result').innerHTML=shield(s)+`<a class="primary" href="/shop/${s.shop_id}">查看「${esc(s.name)}」与分享码 ↗</a>`
   $('result').scrollIntoView({block:'nearest'});await list()
  }catch(err){$('status').textContent=err.message}finally{$('create').disabled=false}
 }
}
async function shop(){
 const path='/'+location.pathname.split('/').pop(),s=await api(path)
 document.title=s.name+' · 巷口市集'
 const url=['localhost','127.0.0.1','[::1]'].includes(location.hostname)?s.lan_url:location.href.split(/[?#]/)[0]
 $('shop').innerHTML=`<section class="cover" style="background:${s.theme_color}">${esc(s.category)}　/　${esc(s.badge_text)}<h1>${esc(s.name)}</h1><h3>${esc(s.tagline)}</h3><p>${esc(s.story)}</p>${shield(s)}</section>
 <div class="strip">${['摊位位置','取货时间','取货方式'].map((k,i)=>`<div><small>${k}</small>${esc([s.booth_location,s.pickup_hours,s.pickup_method][i])}</div>`).join('')}</div>
 <h2>摊上好物</h2><div class="grid">${s.products.map((p,i)=>`<section class="card">${art(s,p,i)}<h3>${esc(p.name)}</h3><span class="price">${p.price==null?'价格待确认':'¥'+p.price}</span> / ${esc(p.unit)}　${esc(p.spec)}<p>${esc(p.description)}</p><small>成分 / 材质 · ${esc(p.ingredients_or_material)}<br>${esc(p.stock_note)}</small><br><button class="ask" data-i="${i}">问客服这款 ↗</button></section>`).join('')}</div>
 <div class="pair"><section class="panel" id="chat"><h2>本店 AI 客服</h2>${['都有什么商品？','在哪里取货？','如何保存？','有优惠吗？'].map(q=>`<button class="chip">${q}</button>`).join('')}<div id="flow" aria-live="polite"><p>你好，我可以帮你查本摊的商品和取货信息。</p></div><form class="send"><input id="question" placeholder="问问这家小店…" aria-label="问题" maxlength="500" required><button class="primary" id="send">发送</button></form></section>
 <section class="panel"><h2>把小店带走</h2><img class="qr" alt="店铺分享二维码" src="${s.qrcode_url}?base_url=${encodeURIComponent(new URL(url).origin)}"><small>请连接同一局域网，再用手机扫码。</small><input readonly aria-label="店铺地址" id="url"><button id="copy">复制店铺链接 ↗</button></section></div>`
 $('url').value=url
 $('copy').onclick=async()=>{try{await navigator.clipboard.writeText(url);$('copy').textContent='已复制'}catch{$('url').select();$('copy').textContent=document.execCommand('copy')?'已复制':'请长按复制'}}
 const history=[]
 function bubble(t,role){
  const p=document.createElement('p');p.textContent=t;p.className=role;$('flow').append(p);$('flow').scrollTop=$('flow').scrollHeight
 }
 async function ask(q){
  if(!q||$('send').disabled)return
  $('chat').scrollIntoView({block:'center'});bubble(q,'user');$('question').value='';$('send').disabled=true
  try{
   const r=await api(path+'/chat',{question:q,history:history.slice(-10)})
   bubble(r.answer,'assistant');history.push({role:'user',content:q},{role:'assistant',content:r.answer})
  }catch(e){bubble(e.message,'assistant')}finally{$('send').disabled=false}
 }
 document.querySelector('.send').onsubmit=e=>{e.preventDefault();ask($('question').value.trim())}
 document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>ask(b.textContent))
 document.querySelectorAll('.ask').forEach(b=>b.onclick=()=>ask(s.products[b.dataset.i].name+'的价格、规格和用料是什么？'))
}
if($('studio'))studio();else shop().catch(e=>$('shop').textContent=e.message)
