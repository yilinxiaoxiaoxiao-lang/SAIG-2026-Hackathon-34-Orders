'use strict';
const tableParam=new URLSearchParams(location.search).get('table')||'';
const tableNo=/^\d{1,3}$/.test(tableParam)?tableParam:'';
const cart=new Map();
let dishes=[],category='',mode='堂食',note='',notice='',sending=false,revision=0,previous=[];
let requestKey='',menuFetch=0,historyFetch=0,chatFetch=0,reading=false;
let tickets=JSON.parse(localStorage.getItem('txj.orders')||'[]');
const dishById = id=>dishes.find(d=>d.id===id);
const count = ()=>[...cart.values()].reduce((n,l)=>n+l.qty,0);
const lineTotal = l=>unitCents(dishById(l.id),l)*l.qty;
const sum = ()=>[...cart.values()].reduce((t,l)=>t+lineTotal(l),0);
const price = (c,exact=false)=>`<b class="price"><small>¥</small>${exact?money(c):brief(c)}</b>`;
const currentDishes = ()=>dishes.filter(d=>!category||d.category===category);
const newKey = ()=>[...crypto.getRandomValues(new Uint8Array(16))].map(b=>b.toString(16).padStart(2,'0')).join('');
function step(d,q,index){
  if(!d.available)return '<span class="muted">已售罄</span>';
  if(q===undefined)return `<button class="chooseSpec" data-detail="${d.id}">选规格 +</button>`;
  return `<div class="step">
    <button data-id="${index}" data-delta="-1" aria-label="减少一份${esc(d.name)}">${icon('minus')}</button><b>${q}</b>
    <button data-id="${index}" data-delta="1" aria-label="加一份${esc(d.name)}">${icon('plus')}</button></div>`;
}
function renderDishes() {
  $('#dishes').innerHTML=currentDishes().map(d=>{
    const badge=!d.available?'售罄':d.tag;
    const tagIcon=badge==='人气'?icon('fire'):'';
    return `<article data-dish="${d.id}" class="dish ${d.available?'':'sold'}">
      <button class="portrait" data-detail="${d.id}" aria-label="查看${esc(d.name)}详情">
        <img src="${photo(d)}" alt="${esc(d.name)}" ${d.id>4?'loading="lazy"':''}>
        ${badge?`<span class="tag ${d.tag==='人气'?'pop':d.tag==='清淡'?'light':''}">${tagIcon}${esc(badge)}</span>`:''}
      </button>
      <div class="dishInfo"><h3>${esc(d.name)}</h3>${care.badge(d)}<p>${esc(d.description)}</p>
        <div class="split priceRow">${price(d.cents)}${step(d)}</div></div></article>`;
  }).join('')||'<p class="muted">这个分类暂时没有菜品</p>';
}
function renderCart() {
  const n=count(), cost=sum(), mobile=modal.open&&modal.dataset.view==='cart';
  const html=`<div class="cartHead split">
    <h2>${icon('orders')}${mobile?'已选 '+n+' 份':'我的餐单'}</h2>
    <button data-clear ${n?'':'disabled'}>${icon('trash')}清空</button></div>
    <div class="switch">${['堂食','打包'].map((m,i)=>`<button data-mode="${m}" aria-pressed="${mode===m}">${icon(i?'bag':'bowl')}${m}${!i&&tableNo?' · '+tableNo+'桌':''}</button>`).join('')}</div>
    ${care.pack(mode==='打包')}
    ${notice?`<p class="alert" role="status">${esc(notice)}</p>`:''}
    ${n?[...cart.values()].map((l,index)=>{
      const d=dishById(l.id);return `<div class="cartItem"><div><strong>${esc(d.name)}</strong>${specLabels(l)}<p>¥${money(lineTotal(l))}</p></div>${step(d,l.qty,index)}</div>`;
    }).join('')+`<input class="cartNote" maxlength="60" placeholder="整单备注，如分开打包" aria-label="整单备注" value="${esc(note)}">`:
    `<div class="cartEmpty"><img alt="" src="/static/images/empty.svg"><span>还没选菜，点选规格加入餐单</span></div>`}
    ${care.pair([...cart.values()])}
    <div class="checkoutBar"><div class="total split"><span><strong>合计</strong><small class="muted">共 ${n} 份</small></span>${price(cost,true)}</div>
    <button class="primary wide" data-submit ${!n||sending?'disabled':''}>${sending?'正在下单…':notice&&n?'核对并确认下单':'确认下单'}${icon('arrow')}</button></div>${care.calls()}`;
  $('#basket').innerHTML=mobile?'':html;
  if(mobile)panel.innerHTML=html;
  $('#dock').innerHTML=`<button class="dockSummary" data-cart aria-label="打开餐单">${icon('bag')}${price(cost,true)}<span class="muted" aria-live="polite">共 ${n} 份</span></button>
  <button class="primary" data-cart>${n?'查看餐单':mode+' · 餐单'}${icon('arrow')}</button>`;
}
function redraw(){renderDishes();renderCart()}
const autoVoice=$('#autoVoice');
autoVoice.checked=localStorage.getItem('txj.voice')!=='0';
autoVoice.onchange=()=>{
  if(!autoVoice.checked)orderVoice.stop();
  localStorage.setItem('txj.voice',autoVoice.checked?'1':'0');
};
function announce(text){
  if(autoVoice.checked)orderVoice.play(text);
}
function speakOrder(){
  if(!autoVoice.checked)return;
  const summary=[...cart.values()].map(l=>dishById(l.id).name+l.qty+'份').join('，');
  announce(summary?summary+'，合计'+money(sum())+'元。':'餐单已清空');
}
function change(line,delta,quiet=false){
  if(sending||!line)return;
  if(delta>0&&count()+delta>99)return toast('每单不超过 99 份');
  const key=variantKey(line), qty=(cart.get(key)?.qty||0)+delta;
  if(qty>0&&!cart.has(key)&&cart.size>=50)return toast('每单不超过 50 行');
  if(qty>0)cart.set(key,{...line,qty});else cart.delete(key);
  if(quiet)return;
  requestKey='';redraw();
  if(document.documentElement.classList.contains('big'))speakOrder();
}
async function loadMenu(){
  const seq=++menuFetch;
  const {items}=await api('menu');
  if(seq!==menuFetch || JSON.stringify(items)===JSON.stringify(dishes))return;
  let changes=[];
  for(const [key,{id}] of cart){
    const old=dishById(id), d=items.find(i=>i.id===id);
    if(!d?.available){cart.delete(key);changes.push(old.name+'已售罄，已从餐单移除')}
    else if(old.cents!==d.cents)changes.push(d.name+'现价 ¥'+money(d.cents));
  }
  if(changes.length){
    notice=changes.join('。');requestKey='';toast(notice);
    if(!cart.size)note='';
  }
  dishes=items;revision++;redraw();
  if(modal.open&&['detail','chat'].includes(modal.dataset.view)){
    ++chatFetch;
    openModal('菜单已更新','<p>请按当前价格和在售状态重新选择。</p><button class="primary wide actionLine" data-dismiss>返回菜单</button>','changed');
  }
}
async function submitOrder(){
  if(sending||!cart.size)return;
  const finalNote=care.orderNote(note,mode==='打包');
  if(finalNote.length>60)return toast('含分装提示的整单备注请控制在 60 字以内');
  const rawNote=note,packed=care.packed;
  sending=true;requestKey||=newKey();
  const body={mode,note:finalNote,table_no:tableNo,request_id:requestKey,items:[...cart.values()].map(l=>({...l,quoted_cents:dishById(l.id).cents}))};
  renderCart();
  try{
    const receipt=await api('orders','POST',body);
    care.remember(body.items,rawNote,receipt.total_cents,body.mode,packed);
    cart.clear();requestKey='';note='';notice='';previous=[];
    tickets=[receipt.token,...tickets.filter(t=>t!==receipt.token)].slice(0,15);
    localStorage.setItem('txj.orders',JSON.stringify(tickets));
    ++historyFetch;
    openModal('下单成功',bill(receipt)+care.calls()+'<button class="primary wide" data-dismiss>继续点餐</button>','success');
    announce('下单成功，您的取餐号是'+receipt.number.split('').join(' ')+'，一共'+receipt.total+'元，请稍候。');
  }catch(e){
    if(e.status===409){requestKey='';await loadMenu().catch(warn)}
    warn(e);
  }finally{sending=false;redraw()}
}
function toggleBig(on){
  document.documentElement.classList.toggle('big',on);
  $('#bigger').setAttribute('aria-pressed',on);
  $('#sizeText').textContent=on?'标准字号':'大字模式';
  $('#bigger').setAttribute('aria-label',on?'切回标准字号':'老人大字模式');
  localStorage.setItem('txj.big',on?'1':'0');
  updatePlaceholder();
}
function updatePlaceholder(){
  const small=matchMedia('(max-width: 410px)').matches;
  $('#ask input').placeholder=small||document.documentElement.classList.contains('big')?'想吃什么口味？':'想吃什么口味？问问点单助手';
}
window.addEventListener('resize',updatePlaceholder);
toggleBig(localStorage.getItem('txj.big')==='1');
$('#bigger').onclick=()=>{
  const on=!document.documentElement.classList.contains('big');
  toggleBig(on);if(on)announce('已开启大字模式，点菜品就能选择口味。');
};
function stopReading(){
  $('#listen').innerHTML=icon('volume')+'听菜单';reading=false;
}
$('#listen').onclick=()=>{
  if(reading)return orderVoice.stop();
  const items=currentDishes();
  if(!items.length)return toast('当前没有菜品');
  orderVoice.stop();
  reading=true;$('#listen').innerHTML=icon('mute')+'停止';
  orderVoice.play(orderVoice.menu(items),stopReading);
};
function detail(id){
  const d=dishById(id);
  openModal(d.name,`<div class="specHead"><img src="${photo(d)}" alt=""><div><p>${esc(d.description)}</p>
    <div class="split">${price(d.cents)}<button id="sayDish">${icon('volume')}听介绍</button></div></div></div>
    ${specForm(d)}<div class="specFoot"><button class="primary wide" id="pick" ${d.available?'':'disabled'}>已售罄</button></div>`,'detail');
  $('#sayDish').onclick=()=>orderVoice.play(d.name+'，'+d.description+'，'+brief(d.cents)+'元'+(d.available?'':'，已售罄'));
  bindSpecs(panel,d,line=>{if(count()<99&&(cart.size<50||cart.has(variantKey(line))))closeModal();change(line,1)});
}
async function showHistory(){
  const seq=++historyFetch,success=modal.dataset.view==='success';
  if(!tickets.length){panel.innerHTML='<p class="muted">这台设备还没有下过单。</p>';return}
  const results=await Promise.allSettled(tickets.slice(0,success?1:10).map(t=>api('receipt/'+t)));
  if(seq!==historyFetch || !modal.open||!['history','success'].includes(modal.dataset.view))return;
  const valid=results.filter(r=>r.status==='fulfilled').map(r=>r.value);
  if(!valid.length){panel.innerHTML='<p class="muted">暂时未查到订单，请稍后再试。</p>';return}
  panel.innerHTML=valid.map(bill).join('')+(success?care.calls()+'<button class="primary wide" data-dismiss>继续点餐</button>':'');
}
$('#history').onclick=()=>{openModal('我的订单','正在查询…','history');showHistory()};
async function ask(text,scene=''){
  const seq=++chatFetch, rev=revision;
  openModal('点单助手','<p role="status">正在按您的口味搭配…</p>','chat');
  try{
    const r=await api('chat','POST',{message:text||'推荐一份招牌面',scene,previous});
    if(seq!==chatFetch||!modal.open||modal.dataset.view!=='chat'||rev!==revision)return;
    const items=r.items;
    previous=items.map(({id,qty})=>({id,qty}));
    panel.innerHTML=`<p class="answer">${esc(r.reply)}</p>
      ${items.map(i=>`<div class="split suggest"><img src="${photo(i)}" alt=""><strong>${esc(i.name)} × ${i.qty}</strong><span>¥${money(i.cents*i.qty)}</span></div>`).join('')}
      ${items.length?`<p class="muted">${r.mode}${r.note?' · '+esc(r.note):''}</p>`:''}
      <div class="actionLine"><button id="readRec" class="outline">${icon('volume')}听推荐</button>
      ${items.length?'<button class="primary" id="addRec">加入餐单</button>':''}</div>
      <form class="split" id="follow"><input aria-label="继续问菜单" placeholder="继续问，如换一种" maxlength="160" required><button class="primary">发送</button></form>`;
    $('#readRec').onclick=()=>orderVoice.play(r.reply);
    announce(r.reply);
    if(items.length)$('#addRec').onclick=async()=>{
      if(sending)return;
      if(count()+items.reduce((n,i)=>n+i.qty,0)>99)return toast('每单不超过 99 份');
      if(items.some(i=>!dishById(i.id)?.available||dishById(i.id).cents!==i.cents)){
        await loadMenu().catch(warn);return toast('菜单已变化，请重新选择');
      }
      if(new Set([...cart.keys(),...items.map(i=>variantKey({id:i.id}))]).size>50)return toast('每单不超过 50 行');
      items.forEach(({id,qty})=>change({id,options:[],addons:[],note:''},qty,true));
      if(scene||r.mode==='打包'||r.note||count()===items.reduce((n,i)=>n+i.qty,0))mode=r.mode;
      if(r.note)note=r.note;
      requestKey='';redraw();closeModal();toast('已加入餐单 · '+mode);
      if(document.documentElement.classList.contains('big'))speakOrder();
    };
    $('#follow').onsubmit=e=>{e.preventDefault();ask($('#follow input').value.trim())};
  }catch(e){if(seq===chatFetch&&modal.dataset.view==='chat')panel.innerHTML='<p>'+esc(e.message)+'</p>'}
}
$('#ask').onsubmit=e=>{e.preventDefault();ask($('#ask input').value.trim());$('#ask input').value=''};
let recognition=null;
function setRecording(on){
  $('.mic').classList.toggle('recording',on);
  $$('.voiceAsk').forEach(b=>{
    b.classList.toggle('recording',on);
    b.textContent=on?'正在听 · 点此结束':'🎙️ 语音点单助手';
  });
}
function voiceAsk(){
  orderVoice.stop();
  if(recognition){recognition.stop();return}
  const Recognize=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Recognize||!window.isSecureContext){toast('语音输入需使用支持的浏览器和安全连接，您也可以打字或点下方搭配');$('#ask input').focus();return}
  const rec=recognition=new Recognize();
  rec.lang='zh-CN';rec.interimResults=false;
  rec.onstart=()=>{setRecording(true);$('#ask input').placeholder='正在听，请说出你的口味'};
  rec.onresult=e=>ask(e.results[0][0].transcript.trim().slice(0,160));
  rec.onend=()=>{recognition=null;setRecording(false);updatePlaceholder()};
  rec.onerror=()=>toast('未能听清，请检查麦克风权限或改用文字');
  try{rec.start()}catch{recognition=null;toast('暂时无法启动麦克风，请改用文字')}
};
$$('.mic,.voiceAsk').forEach(b=>b.onclick=voiceAsk);
document.addEventListener('input',e=>{
  if(e.target.matches('.cartNote')){note=e.target.value;requestKey=''}
});
document.addEventListener('click',e=>{
  const card=e.target.closest('[data-dish]');
  if(card&&!sending)return detail(+card.dataset.dish);
  const b=e.target.closest('button');if(!b||b.disabled||sending)return;
  const x=b.dataset;
  if('cat'in x){
    category=x.cat;$$('#categories button').forEach(t=>t.setAttribute('aria-pressed',t===b));renderDishes();
  }else if(x.scene)ask(b.textContent.trim(),x.scene);
  else if(x.delta){
    const pointerKeyboard=e.detail===0,area=b.closest('#dishes,#basket,#panel')?.id;
    change([...cart.values()][+x.id],+x.delta);
    if(pointerKeyboard)$('#'+area+' [data-id="'+x.id+'"][data-delta="'+x.delta+'"]')?.focus({preventScroll:true});
  }
  else if(x.detail)detail(+x.detail);
  else if(x.mode){if(mode!==x.mode)care.reset();mode=x.mode;requestKey='';renderCart()}
  else if('clear'in x){cart.clear();note='';notice='';requestKey='';redraw()}
  else if('cart'in x){openModal('我的餐单','','cart');renderCart()}
  else if('submit'in x)submitOrder();
  else if('dismiss'in x)closeModal();
});
modal.addEventListener('close',renderCart);
if(tableNo)$('#mobileLink').href='/mobile?table='+tableNo;
care.init({
  table:tableNo,menu:()=>dishes,online:()=>true,busy:()=>sending,
  render:redraw,changed:()=>{requestKey=''},
  add(lines,meal){
    if(count()+lines.reduce((n,l)=>n+l.qty,0)>99||new Set([...cart.keys(),...lines.map(variantKey)]).size>50)
      return toast('每单限 99 份、50 行');
    if(meal&&!cart.size){mode=meal.mode;note=meal.note}
    lines.forEach(l=>change(l,l.qty,true));
    requestKey='';toast('已加入餐单');
    return true;
  }
});
loadMenu().catch(warn);
watch(topic=>{
  if(topic==='calls')return;
  if(topic!=='orders')loadMenu().catch(warn);
  if(topic!=='menu'&&['history','success'].includes(modal.dataset.view))showHistory();
});
