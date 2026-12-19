'use strict';
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const paths = {
  orders: 'M5 3h14v18l-3.5-2-3.5 2-3.5-2L5 21z M9 8h6M9 12h5',
  bag: 'M4.5 8h15l1 13h-17z M8.5 9V6a3.5 3.5 0 0 1 7 0v3',
  mic: 'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6',
  spark: 'M10 4q0 9-8 9 8 0 8 9 0-9 8-9-8 0-8-9zM19 2v6M16 5h6',
  all: 'M3 4h7v6H3zM14 4h7v6h-7zM3 14h7v6H3zM14 14h7v6h-7z',
  noodles: 'M2 12h20c-1 5-4 8-10 8s-9-3-10-8M8 21h8M7 12V5m4 7V4m4 8V3M5 5l15-3M5 7l15-1',
  snack: 'M3 12q1-3 5-5 0-3 4-3t4 3q5 2 5 8c-1 7-17 7-18 0zM8 7q4 2 8 0M11 8q-4 4-3 8m6-8q3 4 2 7',
  drink: 'M5 7h14l-2 14H7zM4 7h16M12 7l2-5h4M7 12q3-2 5 0t6 0',
  volume: 'M3 9h4l5-4v14l-5-4H3zM16 8q4 4 0 8M19 5q6 7 0 14',
  mute:'M3 9h4l5-4v14l-5-4H3zM16 10l5 5m0-5-5 5',
  dine: 'M3 4h18v4H3zM6 8v12m12-12v12M3 12v8m18-8v8M6 15h12',
  bowl: 'M2 12h20q-1 8-10 8T2 12M8 21h8M7 9c2-3-2-3 0-6m5 6c2-3-2-3 0-6m5 6c2-3-2-3 0-6',
  plus:'M5 12h14M12 5v14', minus:'M5 12h14', close:'M5 5l14 14M19 5 5 19',
  trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 4v7m4-7v7',
  arrow:'M4 12h16m-6-6 6 6-6 6', check:'M4 12l5 5L20 6',
  print:'M6 9V3h12v6M6 17H3V9h18v8h-3M6 14h12v7H6zM17 11.5h1',
  clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  edit:'M14 5l5 5M4 20l5-1L21 7l-5-5L4 14z',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h4m-7 4h3m4-7v-1m0 8v-1',
  refresh:'M20 8a9 9 0 1 0 0 8M20 3v5h-5',
  fire:'M12 2c0 5-8 8-8 13a8 8 0 1 0 16 0c0-3-2-6-4-7v4c-1-5-2-8-4-10Z',
  time:'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M12 7v5l4 1',
};
const icon = (key,cls='') => `<svg class="ico ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[key]}"/></svg>`;
const brand = `<a class="brand" href="/" aria-label="陶仙居鱼籽炸酱面 · 顾客点单"><img src="/static/images/logo.svg" width="48" height="48" alt=""><span>陶仙居</span><b>鱼籽炸酱面</b></a>`;
$('#brand').outerHTML=brand;
$$('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon)+el.innerHTML);
const esc = v => String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const photo = d => d.photo ? '/static/images/'+d.photo+'.webp' : '/static/images/empty.svg';
const money = c => (c/100).toFixed(2);
const brief = c => money(c).replace(/\.00$/,'');
const statusText = {pending:'待接单',accepted:'制作中',ready:'已出餐'};
const modeText = o => o.mode + (o.table_no ? ' · '+o.table_no+' 号桌' : '');
const timeText = o => o.created_at.slice(5,10)+' '+o.created_at.slice(11,19);
async function api(url, method='GET', data) {
  let r;
  try {
    r=await fetch('/api/'+url,{method, headers:data?{'Content-Type':'application/json'}:{}, body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(10000)});
  } catch {throw new Error('连接中断，请检查网络后重试')}
  const json=await r.json().catch(()=>({}));
  if(!r.ok){
    if(r.status===401 && typeof staffLogin==='function') staffLogin();
    const error = new Error(json.detail||'服务暂不可用，请重试');
    error.status=r.status; throw error;
  }
  return json;
}
const modal=$('#modal'), panel=$('#panel');
let toastTimer;
function toast(text) {
  const box=$('#toast');
  (modal.open?modal:document.body).append(box);
  box.textContent=text; box.hidden=false;
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>box.hidden=true,3400);
}
function warn(e){toast(e.message||String(e))}
function openModal(title,content,kind='') {
  $('#toast').hidden=true;
  modal.dataset.view=kind;
  $('#modalTitle').textContent=title; panel.innerHTML=content;
  if(!modal.open) modal.showModal();
  modal.scrollTop=0;
}
function closeModal(){modal.close()}
modal.querySelector('.close').onclick=closeModal;
modal.addEventListener('click',e=>{
  if(e.target===modal){
    const rect=modal.getBoundingClientRect();
    if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom) closeModal();
  }
});
modal.addEventListener('close',()=>{
  document.body.append($('#toast')); modal.dataset.view='';panel.replaceChildren();
});
function watch(refresh) {
  let stream;
  const run = topic=>Promise.resolve(refresh(topic)).catch(warn);
  const state = live=>{
    const el=$('#sync');
    if(el){el.classList.toggle('live',live);el.textContent=live?'实时同步':'重新连接中'}
  };
  function start() {
    if(!window.EventSource){run('sync');return}
    stream=new EventSource('/api/events');
    stream.onmessage=e=>{state(true);run(e.data)};
    stream.onerror=()=>state(false);
  }
  start();
  window.addEventListener('pagehide',()=>stream?.close());
  window.addEventListener('pageshow',e=>{if(e.persisted) start()});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)run('sync')});
  setInterval(()=>{if(!document.hidden && stream?.readyState!==1)run('sync')},2400);
}
let speaking=false;
function speak(text, onEnd=()=>{}, queue=false) {
  if(!('speechSynthesis'in window)){toast('此浏览器不支持语音播报，请查看文字');return}
  if(!queue) speechSynthesis.cancel();
  let say=new SpeechSynthesisUtterance(text);
  say.lang='zh-CN'; say.rate=.93;
  say.onend=()=>{speaking=false;onEnd()};
  say.onerror=e=>{speaking=false;onEnd();if(!['canceled','interrupted'].includes(e.error))toast('语音暂不可用，请检查设备声音和中文语音包')};
  speaking=true; speechSynthesis.speak(say);
}
const billLines = o=>o.items.map(i=>`<div class="billLine"><span>${esc(i.name)} × ${i.qty}</span><b>¥${i.subtotal}</b></div>${specLabels(i)}`).join('');
function bill(o){
  return `<div class="bill"><div class="split"><strong>取餐号 ${o.number}</strong><b class="state ${o.status}">${statusText[o.status]}</b></div>
    <p class="muted">${modeText(o)} · ${timeText(o)}</p>${billLines(o)}
    ${o.note?`<p class="note">备注　${esc(o.note)}</p>`:''}
    <div class="total split"><span>合计</span><b>¥${o.total}</b></div></div>`;
}
