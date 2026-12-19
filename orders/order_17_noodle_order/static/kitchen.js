'use strict';
let orders=[], known=null, selected='pending', refreshSeq=0;
let sound=localStorage.getItem('txj.kitchenAudio')!=='off';
let primed=false;
const soundButton=$('#sound');
function soundLabel(){
  soundButton.innerHTML=icon(sound?'volume':'mute')+(sound?(primed?'语音已开启':'启用语音播报'):'开启语音提示');
  soundButton.setAttribute('aria-pressed',sound&&primed);
}
soundLabel();
soundButton.onclick=()=>{
  sound=!(sound&&primed);primed=true;
  localStorage.setItem('txj.kitchenAudio',sound?'on':'off');
  soundLabel();
  if(sound)speak('语音提示已开启。当前待接单'+orders.filter(o=>o.status==='pending').length+'单');
  else window.speechSynthesis?.cancel();
};
function kitchenSpecs(i){
  const tags=[...(i.options||[]).map(s=>`<span>${esc(s)}</span>`),
    ...(i.addons||[]).map(a=>`<span class="extra">+${esc(a.name)}</span>`)];
  if(i.note)tags.push(`<span class="remark">备注 · ${esc(i.note)}</span>`);
  return tags.length?`<div class="kSpecs">${tags.join('')}</div>`:'';
}
function orderTicket(o){
  const n=o.items.reduce((n,i)=>n+i.qty,0);
  return `<article class="ticket ${o.status}" data-order="${o.id}">
   <div class="split"><h3>#${o.number}</h3><b class="state ${o.status}">${modeText(o)}</b></div>
   <div class="muted inline">${icon('clock')}${timeText(o)}</div>
   <div class="kItems">${o.items.map(i=>`<div class="billLine"><strong>${esc(i.name)}</strong><b>× ${i.qty}</b></div>${kitchenSpecs(i)}`).join('')}</div>
   ${o.note?`<p class="note">整单 · ${esc(o.note)}</p>`:''}
   <div class="split ticketFoot"><span class="muted">共 ${n} 份</span><strong>¥${o.total}</strong></div>
   <div class="actionLine"><button class="outline" data-print="${o.id}">${icon('print')}小票</button>
   ${o.status!=='ready'?`<button class="primary" data-progress="${o.id}">${icon('check')}${o.status==='pending'?'接单':'出餐'}</button>`:''}</div>
  </article>`;
}
const mobileBoard=window.matchMedia('(max-width: 940px)');
function renderBoard(){
  const columns=Object.entries(statusText).map(([key,title])=>({key,title,rows:orders.filter(o=>o.status===key)}));
  $('#kTabs').innerHTML=columns.map(({key,title,rows})=>`<button data-show="${key}" aria-pressed="${selected===key}">${title} ${rows.length}</button>`).join('');
  $('#board').innerHTML=columns.map(({key,title,rows})=>`<section class="lane ${key} ${selected===key?'selected':''}">
    <h2><i></i>${title} <b>${rows.length}</b></h2>
    ${rows.length?rows.map(orderTicket).join(''):emptyState('暂无'+title+'订单')}
    ${key==='ready' && rows.length===60?'<p class="muted">展示近期 60 单</p>':''}</section>`).join('');
}
async function refreshOrders(initial=false){
  const seq=++refreshSeq;
  const r=await api('orders');
  if(seq!==refreshSeq)return;
  const fresh=r.orders.filter(o=>o.status==='pending'&&known&&!known.has(o.id));
  orders=r.orders;known=new Set(orders.map(o=>o.id));
  if(fresh.length){
    const newest=fresh[0];
    const msg='新订单 '+newest.number.split('').join(' ')+'，'+modeText(newest)+'，共'+newest.items.reduce((n,i)=>n+i.qty,0)+'份';
    toast('收到新订单 #'+newest.number+' · '+modeText(newest));
    if(sound)speak(msg,()=>{},true);
    if(mobileBoard.matches&&!modal.open)selected='pending';
  }
  renderBoard();
}
$('#reload').onclick=()=>refreshOrders().then(()=>toast('订单已刷新')).catch(warn);
$('#kTabs').onclick=e=>{const b=e.target.closest('button');if(b){selected=b.dataset.show;renderBoard()}};
$('#board').onclick=async e=>{
  const b=e.target.closest('button');if(!b)return;
  const o=orders.find(o=>o.id===+(b.dataset.print||b.dataset.progress));
  if(!o)return;
  if(b.dataset.print){
    const html=`<article class="slip"><h2>陶仙居 · 鱼籽炸酱面</h2><h3>取餐号 ${o.number}</h3>
      <p>${timeText(o)}　${modeText(o)}</p><hr>
      ${o.items.map(i=>`<div class="billLine"><span>${esc(i.name)}<br>¥${i.price} × ${i.qty}</span><b>¥${i.subtotal}</b></div>${specLabels(i)}`).join('')}
      ${o.note?`<p>备注　${esc(o.note)}</p>`:''}
      <hr><div class="split"><strong>合计</strong><strong>¥${o.total}</strong></div></article>`;
    openModal('小票预览',html+`<button id="printNow" class="primary wide">${icon('print')}打印小票</button>`,'slip');
    $('#printNow').onclick=()=>printSheet(html);return;
  }
  b.disabled=true;
  const target=o.status==='pending'?'accepted':'ready';
  try{
    await api('orders/'+o.id,'PATCH',{status:target});
    if(mobileBoard.matches)selected=target;
    toast('#'+o.number+' '+statusText[target]);
  }catch(e){warn(e)}
  finally{await refreshOrders().catch(warn);b.disabled=false}
};
refreshOrders().catch(warn);
let callSeq=0;
async function refreshCalls(){
  const seq=++callSeq, {calls}=await api('service-calls');
  if(seq!==callSeq)return;
  $('#calls').innerHTML=calls.map(c=>`<div class="callRow">
    <strong>🔔 ${esc(c.table_no)} 需要：${esc(c.request.slice(1).replace('与','和'))}</strong>
    <button data-done="${c.id}">已送达</button></div>`).join('');
}
$('#calls').onclick=async e=>{
  const b=e.target.closest('[data-done]');
  if(!b)return;
  b.disabled=true;
  try{await api('service-calls/'+b.dataset.done+'/done','POST')}
  catch(err){warn(err);b.disabled=false}
  await refreshCalls().catch(warn);
};
refreshCalls().catch(warn);
$('#reload').addEventListener('click',()=>refreshCalls().catch(warn));
watch(t=>{
  if(t==='calls')return refreshCalls();
  if(t!=='menu')return Promise.all([refreshOrders(),refreshCalls()]);
});
