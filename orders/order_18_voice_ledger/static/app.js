'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const page = $('#page'), modal = $('#modal');
const paths = {
  home: 'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z',
  book: 'M6 3h14v18H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM4 18q0-2 2-2h14M9 7h6M9 11h4',
  chart: 'M3 3v18h18M8 16v-5m5 5V5m5 11V8',
  chef: 'M6 14a5 5 0 0 1 1-10 6 6 0 0 1 10 0 5 5 0 0 1 1 10v7H6Zm0 3h12M12 14v-3M9 14l-1-2m7 2 1-2',
  lock: 'M6 10h12a2 2 0 0 1 2 2v8H4v-8a2 2 0 0 1 2-2ZM7.5 10V7a4.5 4.5 0 0 1 9 0v3M12 14v2.5',
  shield: 'M12 2C9 4 6 5 3.5 5.5v6.2c0 4.7 3.9 8.1 8.5 10.3 4.6-2.2 8.5-5.6 8.5-10.3V5.5C18 5 15 4 12 2Zm-4 10 2.7 2.6 5.4-5.3',
  mic: 'M8 6a4 4 0 0 1 8 0v6a4 4 0 0 1-8 0ZM4.5 11.5v.5a7.5 7.5 0 0 0 15 0v-.5M12 19.5v3M9 22.5h6',
  keyboard: 'M3 5h18a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1ZM6 9h.1m3.9 0h.1m3.9 0h.1m3.9 0h.1M6 12h.1m3.9 0h.1m3.9 0h.1m3.9 0h.1M8 15.5h8',
  wave: 'M2 10v4m4-7v10m4-14v18m4-16v14m4-11v8m4-6v4',
  down: 'm6 9 6 6 6-6', next: 'm9 6 6 6-6 6', prev: 'm15 6-6 6 6 6',
  arrow: 'M4 12h16m-6-6 6 6-6 6', close: 'M6 6l12 12M18 6 6 18',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM7 3v4m10-4v4M3 10h18M7 14h2m4 0h2m-8 3h2',
  income: 'M19 8V5q0-2-2-1L5 6a2 2 0 0 0-2 2v10q0 2 2 2h14q2 0 2-2v-8q0-2-2-2H4m17 4h-5a2 2 0 0 0 0 4h5',
  cost: 'm3 7 9-5 9 5v10l-9 5-9-5Zm0 0 9 5 9-5m-9 5v10m-4.5-17.5 9 5',
  profit: 'm3 17 6-6 4 4 8-9m-7 0h7v7',
  bowls: 'M2 12h20c-1 5-4.5 8-10 8S3 17 2 12Zm6 10h8M5 12c1-5 8-5 9 0m-2-3 6-7m-2 10 6-7M7 6c-1-1 1-2 0-3',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4',
  rain: 'M6 15a4.5 4.5 0 0 1 0-9 6.5 6.5 0 0 1 12 2 3.5 3.5 0 0 1 0 7ZM8 18l-1 3m6-3-1 3m6-3-1 3',
  cold: 'M12 2v20M3.5 7l17 10m0-10-17 10M9 4l3 3 3-3M9 20l3-3 3 3',
  hot: 'M9 14V5a3 3 0 0 1 6 0v9a5 5 0 1 1-6 0Zm3 3v-7m6-5h2m-2 4h2',
  plus: 'M5 12h14M12 5v14', trash: 'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  check: 'm4 12 5 5L20 6', up: 'M12 20V4m-6 6 6-6 6 6', fall: 'M12 4v16m-6-6 6 6 6-6',
  user: 'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21a8 7 0 0 1 16 0',
  leaf: 'M4 20l12-12M6 18C-4 4 15 6 21 2c0 15-6 21-15 16Z',
};
function icon(name, size = 18) {
  return `<svg class="ico" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
}
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = cents => (cents / 100).toLocaleString('zh-CN', {minimumFractionDigits:2,maximumFractionDigits:2});
const shift = (iso, n) => new Date(Date.parse(iso) + n * 86400000).toISOString().slice(0,10);
const short = iso => iso.slice(5).replace('-', '/');
const dateLabel = iso => `${+iso.slice(5,7)}月${+iso.slice(8)}日　星期${'日一二三四五六'[new Date(iso).getUTCDay()]}`;
const privacy = `<span class="privacy">${icon('shield',16)}账本保存在本机 · 复杂口述交由 DeepSeek 解析，追问由百炼朗读</span>`;
const nav = {home:['home','记账首页'], ledger:['book','账目流水'], report:['chart','经营报表'], prep:['chef','明日备料']};
let session, route, renderId=0, weather='晴', period='day', day, range, list=[], kind='全部', query='', limit=20;
let timeoutId, expiry, speech, preview, toastTimer, tipId=0;
const channel = 'BroadcastChannel' in window ? new BroadcastChannel('txj-auth') : null;
if (channel) channel.onmessage = () => location.reload();
const show = msg => {
  $('#toast').textContent=msg;
  $('#toast').classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>$('#toast').classList.remove('visible'),3200);
};
async function api(path, options={}) {
  const headers={'X-Ledger-View':session?.view || ''};
  if (options.body && !(options.body instanceof FormData)) {
    headers['Content-Type']='application/json';
    options.body=JSON.stringify(options.body);
  }
  const res=await fetch('/api/'+path, {...options,headers,cache:'no-store'});
  if(res.status===401) { location.reload(); throw Error('账本已锁定'); }
  if(!res.ok) {
    const info=await res.json().catch(()=>({}));
    throw Error(typeof info.detail==='string' ? info.detail : '请检查输入是否完整。');
  }
  if(session) touch();
  return path.startsWith('export?') || path==='voice/speak' ? res : res.json();
}
function touch() {
  clearTimeout(timeoutId);
  expiry=Date.now()+session.expires_in*1000;
  if(!session.demo) timeoutId=setTimeout(()=>location.reload(),session.expires_in*1000+100);
}
function resetState() {
  day=session.today; range=[shift(day,-29),day];
  query=''; kind='全部'; list=[]; period='day'; limit=20; weather='晴';
  touch();
  $('#identity').innerHTML=session.demo
    ? `<span class="demo">演示账本</span><button class="btn" data-do="login">${icon('lock',16)}店主登录</button>`
    : `<span class="owner">${icon('user',16)}${esc(session.name)}</span><button class="btn" data-do="lock">${icon('lock',16)}锁定</button>`;
}
function spark(values, key) {
  const lo=Math.min(...values), span=Math.max(...values)-lo;
  const pts=values.map((v,i)=>[i*17,span?35-(v-lo)*29/span:21]);
  let d=`M0 ${pts[0][1]}`;
  for(let i=1;i<pts.length;i++){
    const [x,y]=pts[i], prev=pts[i-1][1];
    d+=`C${x-10} ${prev},${x-7} ${y},${x} ${y}`;
  }
  return `<svg class="spark" viewBox="0 0 108 45" aria-hidden="true">
    <defs><linearGradient id="g${key}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".22"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
    <path d="${d}V45H0Z" fill="url(#g${key})"/><path d="${d}" fill="none" stroke-width="2" stroke="currentColor"/>
    <circle cx="102" cy="${pts[6][1]}" r="2.6" fill="currentColor"/></svg>`;
}
function metrics(data, home=false) {
  const labels={income:home?'今日营收':'营业收入',cost:'进货成本',profit:home?'今日毛利':'毛利',bowls:'售出碗数'};
  return `<div class="metrics">${Object.entries(labels).map(([key,label])=>{
    const v=data.summary[key], old=data.previous[key], diff=v-old;
    const growth=old?`${icon(diff>=0?'up':'fall',13)}${Math.abs(diff/old*100).toFixed(1)}%`:'—';
    return `<article class="panel metric ${key}">
      <div class="metric-label"><span class="badge">${icon(key,18)}</span>${label}</div>
      <div class="amount">${key==='bowls'?`${v}<small> 碗</small>`:`<em>¥</em>${money(v)}`}</div>
      <div class="compare">${home?'较昨日':period==='day'?'较前日':'较上周'} <span class="${!old||!diff?'':diff>0?'rise':'drop'}">${old&&diff===0?'持平':growth}</span></div>
      ${spark(data.trend.map(r=>r[key]),key)}
    </article>`;
  }).join('')}</div>`;
}
function rowMarkup(r, mode) {
  const income=r.kind==='收入';
  return `<div class="line ${income?'sale':'purchase'}">
    <div class="item"><span class="type">${r.kind}</span><b>${esc(r.item)}</b></div>
    <span class="qty">${r.qty} ${esc(r.unit)}</span>
    ${mode==='preview'?'':`<time>${mode==='full'?short(r.date)+' ':''}${r.time}</time>`}
    <strong>${income?'+':'−'}¥${money(r.amount_cents)}</strong>
    ${mode==='full'?`<button class="plain remove" data-do="delete" data-id="${r.id}" aria-label="删除${esc(r.item)}流水">${icon('trash',16)}</button>`:''}
  </div>`;
}
function lines(rows,mode='recent') {
  return rows.length ? `<div class="lines ${mode}">${rows.map(r=>rowMarkup(r,mode)).join('')}</div>` :
    '<div class="empty">暂无流水</div>';
}
function weatherPicker() {
  const symbols={'晴':'sun','雨':'rain','降温':'cold','高温':'hot'};
  return `<label class="weather">${icon(symbols[weather],18)}<select id="weather" aria-label="明日天气">${Object.keys(symbols).map(w=>`<option ${weather===w?'selected':''}>${w}</option>`).join('')}</select>${icon('down',14)}</label>`;
}
function materials(f, full=false) {
  return `<div class="ingredients ${full?'detailed':''}">${f.materials.map((m,i)=>`
    <div><span class="food f${i}" aria-hidden="true"></span><span>${m.item}</span>
    <strong>${f.samples?m.jin.toFixed(1):'—'} <small>斤</small></strong>
    ${full&&f.samples?`<p>${m.reason}</p>`:''}</div>`).join('')}</div>`;
}
function miniPrep(f) {
  return `<div class="panel-title"><h2>${icon('chef',22)}明日备料</h2>${weatherPicker()}</div>
    <div class="expect">${f.samples?`预计售出 <strong>${f.bowls}</strong> 碗面<span>·</span>${f.weekday}`:'记下面食销量，即可估算用量'}</div>
    ${materials(f)}<a class="more-prep" href="#prep">查看备料建议 ${icon('arrow',17)}</a>`;
}
function home(data,f) {
  return `<section class="hero">
    <img src="/static/wuhan-noodles.png" width="2020" height="778" alt="黄鹤楼和长江大桥前的一碗陶仙居鱼籽炸酱面">
    <div class="voice-control">
      <button class="mic" data-do="speak" aria-label="点击麦克风开始语音记账">${icon('mic',49)}</button>
      <span id="timer">点击开始录音</span>
    </div>
    <div class="hero-copy">
      <h1>说句话，记一笔<span class="sound">${icon('wave',29)}</span></h1>
      <div class="composer">
        <textarea id="transcript" aria-label="记账内容" rows="2" maxlength="400" placeholder="点左侧麦克风直接说话，或直接输入：卖了八碗热干面，每碗八块…"></textarea>
        <div class="edit-tools">
          <button class="text" data-do="upload">📁 上传语音</button>
          <input hidden type="file" id="audioFile" accept=".wav,.mp3,.m4a,.webm,.ogg">
          <button class="text" data-do="examples" aria-expanded="false" aria-controls="samples">试试示例 ${icon('down',14)}</button>
          <button class="btn primary" data-do="parse">识别流水 ${icon('arrow',16)}</button>
        </div>
      </div>
      <div id="speechStatus" role="status"></div><div id="engine"></div>
    </div>
  </section>
  <div id="samples" class="examples panel" hidden>${session.examples.map((t,i)=>
    `<button data-do="sample" value="${i}"><span>${String(i+1).padStart(2,'0')}</span>${esc(t)}${icon('next',16)}</button>`).join('')}</div>
  <div id="preview" aria-live="polite"></div>
  <section><div class="section-head"><h2>今日经营</h2><span class="date">${icon('calendar',16)}${dateLabel(dayToday())}</span>${privacy}</div>
  ${metrics(data,true)}</section>
  <div class="home-grid"><section class="panel recent-box">
    <div class="panel-title"><h2>${icon('book',21)}最近流水</h2><a class="link" href="#ledger">查看全部 ${icon('next',15)}</a></div>
    ${data.entries.length?lines(data.entries.slice(0,5)):`<div class="empty">今天还没有流水<button class="btn" data-do="write">${icon('plus')}记第一笔</button></div>`}
  </section><section class="panel prep-box" id="mini">${miniPrep(f)}</section></div>`;
}
const dayToday = () => session.today;
function heading(title, extra='') {
  return `<div class="heading"><h1>${title}</h1>${extra}</div>`;
}
function historyPage(){
  return `${heading('账目流水',`<button class="btn primary" data-do="write">${icon('plus')}记一笔</button>`)}
    <section class="panel block">
    <div class="filters"><div class="switch">${['全部','收入','支出'].map(k=>`<button data-do="filter" value="${k}" class="${kind===k?'active':''}">${k}</button>`).join('')}</div>
    <div class="dates"><input type="date" id="start" aria-label="起始日期" max="${session.today}" value="${range[0]}"><span>至</span>
    <input type="date" id="end" aria-label="截止日期" max="${session.today}" value="${range[1]}"></div>
    <label class="search">${icon('search',17)}<input type="search" id="query" aria-label="搜索品名" placeholder="搜索品名" value="${esc(query)}"></label></div>
    <div id="results"></div></section>`;
}
function filterList() {
  const result=list.filter(r=>(kind==='全部'||r.kind===kind) && r.item.includes(query.trim()));
  const total=result.reduce((v,r)=>v+(r.kind==='收入'?1:-1)*r.amount_cents,0);
  $('#results').innerHTML=`<div class="list-info">共 ${result.length} 笔　·　收支合计 ¥${money(total)}</div>${lines(result.slice(0,limit),'full')}
    ${result.length>limit?'<button class="btn more" data-do="load">加载更多</button>':''}`;
}
function trend(data) {
  const top=Math.max(1,...data.trend.flatMap(r=>[r.income,r.cost]));
  const max=Math.ceil(top/50000)*50000;
  return `<section class="panel block trend"><div class="panel-title"><h2>${period==='day'?'近七日':'本周'}收支趋势</h2>
    <div class="legend"><i></i>营收<i></i>进货成本</div></div>
    <div class="graph"><div class="ticks">${[4,3,2,1,0].map(i=>`<span>${max*i/400}</span>`).join('')}</div>
    <div class="bars">${data.trend.map(r=>`<button class="bar" data-do="pickday" value="${r.date}" aria-label="${r.date} 营收${money(r.income)}，成本${money(r.cost)}">
      <i style="height:${100*r.income/max}%"></i><i style="height:${100*r.cost/max}%"></i>
      <span>${short(r.date)}</span><b>${short(r.date)}<br>营收 ¥${money(r.income)}<br>成本 ¥${money(r.cost)}</b></button>`).join('')}</div></div>
    </section>`;
}
function reportPage(data) {
  const title=period==='day'?dateLabel(day):`${short(data.start)} — ${short(data.end)}`;
  return `${heading('经营报表',`<button class="btn" data-do="export">${icon('download')}导出报表</button>`)}
    <div class="report-tools"><div class="switch"><button data-do="period" value="day" class="${period==='day'?'active':''}">日报</button>
    <button data-do="period" value="week" class="${period==='week'?'active':''}">周报</button></div>
    <div class="navigate"><button class="plain" data-do="move" value="-1" aria-label="上一期">${icon('prev')}</button>
    <label>${icon('calendar',17)}${title}<input type="date" id="day" aria-label="报表日期" value="${day}" max="${session.today}"></label>
    <button class="plain" data-do="move" value="1" aria-label="下一期" ${data.end>=session.today?'disabled':''}>${icon('next')}</button></div></div>
    ${metrics(data)}<div class="home-grid">${trend(data)}
    <section class="panel block"><div class="panel-title"><h2>畅销榜</h2><span class="muted">按销量</span></div>
    ${data.ranking.slice(0,5).map((r,i)=>`<div class="rank"><b>${i+1}</b>${esc(r.item)}<strong>${r.qty} ${esc(r.unit)}</strong></div>`).join('')||'<div class="empty">暂无销售记录</div>'}</section></div>
    <section class="panel block details"><h2>本期流水 · ${data.entries.length} 笔</h2>${lines(data.entries,'statement')}</section>
    <p class="footnote">毛利按本期营收减进货成本计算，未扣房租、人工等费用。周报从周一统计到周日。</p>`;
}
function prepPage(f) {
  return `${heading('明日备料',`<span class="date">${icon('calendar',16)}${dateLabel(f.date)}</span>`)}
    <section class="panel forecast block">
      <div class="forecast-head"><div><span>预计售出</span><strong>${f.samples?f.bowls:'—'}</strong> 碗面</div>
      <div class="scenario"><span>明日天气</span>${weatherPicker()}</div></div>
      ${materials(f,true)}
      <h2>为什么这样备？</h2><p>${f.reason}</p>
      ${f.samples?`<div class="basis"><span>近 30 天日均 <b>${f.mean} 碗</b></span>
      <span>同星期均值 <b>${f.same_mean===null?'暂无':f.same_mean+' 碗'}</b></span>
      <span>加权预估 <b>${f.baseline} 碗</b></span><span>天气调整 <b>${f.percent>0?'+':''}${f.percent}%</b></span></div>`:''}
    </section><section class="panel kitchen block"><div class="panel-title"><h2>${icon('chef',22)}后厨提示</h2>
    <span class="muted" id="tipSource">本地建议 · 正在获取补充提示</span></div><p id="tip">${f.tip}</p></section>
    <p class="footnote">备料斤数在本机按配方估算。天气由店主选择，模型只接收星期和天气。请按实际库存调整采购量。</p>`;
}
async function refreshTip() {
  const id=++tipId;
  let result;
  try {result=await api('tip?weather='+encodeURIComponent(weather));} catch {result={source:'本地建议'};}
  if(id!==tipId || !$('#tipSource')) return;
  $('#tipSource').textContent=result.source;
  if(result.tip) $('#tip').textContent=result.tip;
}
async function render() {
  silence();
  stopSpeech();
  preview=null;
  const id=++renderId;
  const hash=location.hash.slice(1);
  route=Object.hasOwn(nav,hash)?hash:'home';
  $('#nav').innerHTML=Object.entries(nav).map(([k,[symbol,label]])=>
    `<a href="#${k}" ${route===k?'aria-current="page"':''}>${icon(symbol,19)}${label}</a>`).join('');
  page.setAttribute('aria-busy','true');
  try {
    let html;
    if(route==='home'){
      const [data,f]=await Promise.all([api('report'),api('forecast?weather='+encodeURIComponent(weather))]);
      if(id!==renderId)return;
      session.today=data.end;
      html=home(data,f);
    } else if(route==='ledger'){
      const data=await api(`entries?start=${range[0]}&end=${range[1]}`);
      if(id!==renderId)return;
      list=data.entries; html=historyPage();
    } else if(route==='report'){
      html=reportPage(await api(`report?period=${period}&day=${day}`));
    } else {
      html=prepPage(await api('forecast?weather='+encodeURIComponent(weather)));
    }
    if(id!==renderId)return;
    page.innerHTML=html+(route==='home'?'':`<footer>${privacy}</footer>`);
    if(route==='home') describeEngine();
    if(route==='ledger') filterList();
    if(route==='prep') refreshTip();
  } catch(e) {
    if(id===renderId) page.innerHTML=`<div class="empty">${esc(e.message)}<button class="btn" data-do="retry">重新加载</button></div>`;
  } finally {if(id===renderId) page.setAttribute('aria-busy','false');}
}
function dialog(title, body) {
  modal.innerHTML=`<div class="modal-head"><h2 id="dialogTitle">${title}</h2>
    <button class="plain" data-do="close" aria-label="关闭">${icon('close',21)}</button></div>${body}<div class="err" role="alert"></div>`;
  if(!modal.open) modal.showModal();
  modal.scrollTop=0;
  $('input,textarea',modal)?.focus();
}
function auth(register=false) {
  const title=register?'创建私有账本':'店主登录';
  dialog(title,`<form id="auth" data-mode="${register?'register':'login'}">
    <p>${register?'新账本从零开始。口令仅在本机校验，请妥善保管。':'登录后打开自己的私有账本，演示流水不会带入。'}</p>
    <label>店主账户<input name="name" required maxlength="24" autocomplete="username" placeholder="输入账户名"></label>
    <label>店主口令<input name="password" required minlength="6" maxlength="128" type="password" autocomplete="${register?'new-password':'current-password'}" placeholder="至少 6 位"></label>
    <button class="btn primary wide" type="submit">${icon('lock',16)}${title}</button></form>
    <button class="text wide" data-do="${register?'login':'register'}">${register?'已有账本，返回登录':'首次使用？创建私有账本'}</button>${privacy}`);
}
function toggleExamples(open) {
  $('#samples').hidden=!open;
  $('[data-do=examples]').setAttribute('aria-expanded',String(open));
}
function clearReview() {
  silence();
  parseId++;
  preview=null;
  $('#preview').replaceChildren();
}
function describeEngine() {
  const engine=$('#engine');
  api('voice/status').then(({fallback})=>{
    engine.textContent=fallback.length ? '本地故障时录音将发往 '+fallback.join('或')+' 转写' : '';
  }).catch(()=>{engine.textContent='云端备用状态未知';});

}
let playback, speaker;
function enableSpeaker(){
  try{
    speaker??=new AudioContext();
    if(speaker.state==='suspended')speaker.resume().catch(()=>{});
  }catch{}
}
function silence(){
  if(!playback)return;
  playback.controller.abort();
  playback.source?.stop();
  if(playback.local)window.speechSynthesis?.cancel();
  playback=null;
}
async function readQuestion(text){
  silence();
  const job=playback={controller:new AbortController()};
  try{
    const res=await api('voice/speak',{method:'POST',body:{text},signal:job.controller.signal});
    const bytes=await res.arrayBuffer();
    // DashScope streams WAV with placeholder chunk sizes. Finalize before decoding.
    const view=new DataView(bytes);
    if(bytes.byteLength>=44&&view.getUint32(0)===0x52494646&&view.getUint32(36)===0x64617461){
      view.setUint32(4,bytes.byteLength-8,true);
      view.setUint32(40,bytes.byteLength-44,true);
    }
    const buffer=await speaker.decodeAudioData(bytes);
    if(playback!==job)return;
    if(speaker.state!=='running')throw Error('请点击重新播放');
    job.source=speaker.createBufferSource();
    job.source.buffer=buffer;
    job.source.connect(speaker.destination);
    job.started=speaker.currentTime;
    job.source.start();
  }catch{
    if(playback!==job)return;
    if(window.speechSynthesis){
      const u=new SpeechSynthesisUtterance(text);
      job.local=true;
      u.lang='zh-CN';
      speechSynthesis.speak(u);
    }else show('语音不可用，请查看追问文字');
  }
}
async function parse(answer=null) {
  const text=$('#transcript').value.trim(), box=$('#preview');
  toggleExamples(false);
  if(answer===null)clearReview();
  else silence();
  if(!text)throw Error('请先输入一句话。');
  if(answer!==null&&!answer.trim())throw Error('请补充单价或总价。');
  const request=++parseId;
  const body=answer===null?{text}:{text:answer,draft_id:preview.draft_id};
  const status=$('#speechStatus');
  status.textContent=answer===null?'正在拆分流水…':'正在核对回答…';
  let data;
  try{data=await api('parse',{method:'POST',body});}
  finally{if(request===parseId)status.textContent='';}
  if(request!==parseId||box!==$('#preview')||text!==$('#transcript').value.trim())return;
  const q=data.followup_question, n=data.entries.length;
  const _uid=(window.crypto&&crypto.randomUUID)?crypto.randomUUID():('d-'+Date.now().toString(16)+'-'+Math.random().toString(16).slice(2,10));
  preview={text,token:_uid,draft_id:data.draft_id,question:q};
  const defaults=data.entries.filter(r=>r.note).map(r=>esc(r.item));
  box.innerHTML=(q?`<section class="ask panel">
    <h2>🤖 AI 记账助手语音追问 <button class="text" data-do="replay">重新播放</button></h2>
    <p>${esc(q)}</p>
    <div class="answers"><button class="btn" id="replyMic" data-do="speak">🎙️ 点我语音回答这个问题</button>
    <input id="answer" maxlength="100" aria-label="补充价格" placeholder="也可打字，如四块五一碗">
    <button class="btn" data-do="answer">提交回答</button></div>
    </section>`:'')+`<section class="panel review">
    <div><h2>${icon('book',20)}核对流水 · ${n} 笔 <small>${esc(data.source)}</small></h2>
    ${n?lines(data.entries,'preview'):''}
    ${defaults.length?'<div class="price-note">'+defaults.join('、')+' · 已按本店默认价核算，可微调。修改上方原话中的单价后重新识别即可。</div>':''}</div>
    <div class="review-actions"><button class="btn" data-do="cancel">取消</button>
    ${q?'':`<button class="btn primary" id="commit" data-do="save">确认记账（${n} 笔）</button>`}</div></section>`;
  if(q)readQuestion(q);
}
page.addEventListener('keydown',e=>{
  if(e.target.id==='answer'&&e.key==='Enter'&&!e.isComposing)$('[data-do=answer]').click();
});
let parseId=0;
function voiceJob() {
  const job={controller:new AbortController(),button:$('.mic'),status:$('#speechStatus')};
  speech=job;
  toggleExamples(false);
  job.answer=!!preview?.question;
  silence();
  if(!job.answer)clearReview();
  if(job.answer){
    $('#replyMic').textContent='点击结束回答';
    $('#answer').disabled=true;
    $('[data-do=answer]').disabled=true;
  }
  job.status.textContent='';
  for(const el of page.querySelectorAll('.edit-tools button,#transcript'))el.disabled=true;
  return job;
}
function releaseMic(job) {
  clearInterval(job.timer);
  job.stream?.getTracks().forEach(track=>track.stop());
}
function stopSpeech() {
  const job=speech;
  if(!job)return;
  speech=null;
  job.controller.abort();
  if(job.rec?.state==='recording')job.rec.stop();
  releaseMic(job);
  job.button.classList.remove('recording');
  job.button.setAttribute('aria-label','点击麦克风开始语音记账');
  $('#timer').textContent='点击开始录音';
  job.button.disabled=false;
  if(job.answer&&$('#replyMic')){
    $('#replyMic').textContent='🎙️ 点我语音回答这个问题';
    $('#answer').disabled=false;
    $('[data-do=answer]').disabled=false;
  }
  for(const el of page.querySelectorAll('.edit-tools button,#transcript'))el.disabled=false;
}
async function transcribe(file,job) {
  job.button.disabled=true;
  job.button.classList.remove('recording');
  $('#timer').textContent='正在识别';
  job.status.textContent='本地 Whisper 识别中…';
  try {
    const body=new FormData();
    body.append('file',file);
    const result=await api('voice/transcribe',{method:'POST',body,signal:job.controller.signal});
    if(speech!==job)return;
    if(job.answer){
      $('#answer').value=result.text;
      await parse(result.text);
      return;
    }
    const field=$('#transcript');
    field.value=result.text;
    field.dispatchEvent(new Event('input',{bubbles:true}));
    const engine=result.engine==='faster-whisper-base'?'本地 Whisper base':result.engine;
    job.status.textContent=engine+' · '+result.duration_sec+' 秒 · 请核对品名和金额';
    await parse();
  } catch(e) {
    if(speech===job){
      if(!job.status.textContent.includes('请核对'))job.status.textContent='';
      errorMessage(e);
    }
  } finally {if(speech===job)stopSpeech();}
}
const VIRTUAL_MIC=/steam|virtual|虚拟|网易|cable|voicemeeter|nvidia|stereo mix|立体声混音|oculus/i;
const REAL_MIC=/阵列|array|intel|英特尔|realtek|microphone|麦克风|usb|headset|earphone/i;
async function pickRealMic() {
  let stream=await navigator.mediaDevices.getUserMedia({audio:true});
  try {
    const cur=stream.getAudioTracks()[0]?.label||'';
    if(VIRTUAL_MIC.test(cur)){
      const devs=(await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==='audioinput'&&d.deviceId);
      const real=devs.find(d=>!VIRTUAL_MIC.test(d.label)&&REAL_MIC.test(d.label))
        ||devs.find(d=>!VIRTUAL_MIC.test(d.label)&&d.deviceId!=='default'&&d.deviceId!=='communications');
      if(real){
        stream.getTracks().forEach(t=>t.stop());
        stream=await navigator.mediaDevices.getUserMedia({audio:{deviceId:{exact:real.deviceId}}});
      }
    }
  } catch {}
  return stream;
}
async function listen() {
  if(speech){
    if(speech.rec?.state==='recording')speech.rec.stop();
    return;
  }
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)
    throw Error('无法调用麦克风，请使用本机 Chrome 或 Edge，或上传录音。');
  const job=voiceJob(), chunks=[];
  job.status.textContent='正在连接真实麦克风…';
  try {
    job.stream=await pickRealMic();
    if(job!==speech){releaseMic(job);return;}
    const micLabel=(job.stream.getAudioTracks()[0]?.label||'麦克风').slice(0,22);
    let analyser=null, audioCtx=null, dataArr=null;
    try {
      audioCtx=new (window.AudioContext||window.webkitAudioContext)();
      analyser=audioCtx.createAnalyser(); analyser.fftSize=256;
      audioCtx.createMediaStreamSource(job.stream).connect(analyser);
      dataArr=new Uint8Array(analyser.frequencyBinCount);
      job.audioCtx=audioCtx;
    } catch {}
    const mimeType=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/mp4']
      .find(t=>MediaRecorder.isTypeSupported(t));
    const rec=job.rec=new MediaRecorder(job.stream,mimeType?{mimeType}:{});
    rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
    rec.onerror=()=>{
      if(job===speech){job.status.textContent='录音中断，请重试或上传文件。';stopSpeech();}
    };
    rec.onstop=()=>{
      try{job.audioCtx?.close();}catch{}
      releaseMic(job);
      if(job!==speech)return;
      const ext=rec.mimeType.includes('ogg')?'ogg':rec.mimeType.includes('mp4')?'m4a':'webm';
      transcribe(new File(chunks,'voice.'+ext,{type:rec.mimeType}),job);
    };
    rec.start(250);
    job.button.classList.add('recording');
    job.button.setAttribute('aria-label','点击结束录音');
    const start=performance.now();
    const tick=()=>{
      const elapsed=performance.now()-start;
      let bars='';
      if(analyser&&dataArr){
        analyser.getByteTimeDomainData(dataArr);
        let peak=0; for(let i=0;i<dataArr.length;i++){const v=Math.abs(dataArr[i]-128);if(v>peak)peak=v;}
        const lvl=Math.min(5,Math.round(peak/12));
        bars=' · 音量 '+'█'.repeat(lvl)+'░'.repeat(5-lvl);
      }
      job.status.textContent='已连麦：'+micLabel+bars;
      $('#timer').textContent='正在录音 00:'+String(Math.floor(elapsed/1000)).padStart(2,'0')+' · 点击结束';
      if(elapsed>=59000&&rec.state==='recording')rec.stop();
    };
    tick();job.timer=setInterval(tick,250);
  } catch(e) {
    if(job!==speech)return;
    stopSpeech();
    job.status.textContent=e.name==='NotAllowedError'?'请允许麦克风权限，或上传语音文件。':'麦克风无法使用，请检查设备或上传语音文件。';
  }
}
page.addEventListener('change',e=>{
  if(e.target.id!=='audioFile')return;
  const file=e.target.files[0];
  e.target.value='';
  if(file&&!speech&&!$('#audioFile').disabled)transcribe(file,voiceJob());
});
page.addEventListener('dragover',e=>{if($('#audioFile'))e.preventDefault();});
page.addEventListener('drop',e=>{
  if(!$('#audioFile'))return;
  e.preventDefault();
  const file=e.dataTransfer.files[0];
  if(file&&!speech&&!$('#audioFile').disabled)transcribe(file,voiceJob());
});
window.addEventListener('pagehide',()=>{silence();stopSpeech();});
function errorMessage(e) {
  const msg=e instanceof TypeError?'无法连接本地服务，请检查服务后重试。':e.message;
  if(modal.open && $('.err',modal)) $('.err',modal).textContent=msg;
  else show(msg);
}
async function action(button) {
  const cmd=button.dataset.do, val=button.value;
  if(['speak','answer','parse','sample','replay','upload'].includes(cmd))enableSpeaker();
  if(cmd!=='speak')stopSpeech();
  if(modal.open)$('.err',modal).textContent='';
  switch(cmd){
    case 'login': return auth();
    case 'register': return auth(true);
    case 'lock':
      await api('lock',{method:'POST'});channel?.postMessage('locked');location.replace('/');return;
    case 'close':return modal.close();
    case 'retry':return render();
    case 'write':
      if(route!=='home'){history.pushState(null,'','#home');await render();}
      $('#transcript')?.focus();return;
    case 'examples':return toggleExamples($('#samples').hidden);
    case 'sample':
      $('#transcript').value=session.examples[+val];
      $('#speechStatus').textContent='';
      return parse();
    case 'cancel':clearReview();$('#speechStatus').textContent='';return;
    case 'answer':return parse($('#answer').value);
    case 'replay':return readQuestion(preview.question);
    case 'parse':return parse();
    case 'speak':return listen();
    case 'upload':return $('#audioFile').click();
    case 'save':{
      if(!preview||$('#transcript').value.trim()!==preview.text)return parse();
      const controls=page.querySelectorAll('.hero button,#transcript,[data-do=cancel],#audioFile');
      controls.forEach(el=>el.disabled=true);
      let result;
      try { result=await api('entries',{method:'POST',body:preview}); }
      finally { controls.forEach(el=>el.disabled=false); }
      if(button.isConnected)clearReview();
      show(result.saved?`已记入${session.demo?'演示账本':'私有账本'} ${result.saved} 笔`:'这笔流水已入账');
      range=[shift(session.today,-29),session.today];query='';kind='全部';limit=20;
      await render();return;
    }
    case 'filter':kind=val;limit=20;document.querySelectorAll('[data-do="filter"]').forEach(b=>b.classList.toggle('active',b.value===kind));return filterList();
    case 'load':limit+=20;return filterList();
    case 'delete':{
      const row=list.find(r=>r.id===Number(button.dataset.id));
      dialog('删除这笔流水？',`<p>删除后，相关报表和备料建议将重新计算。此操作无法撤销。</p>${lines([row],'preview')}
        <div class="dialog-actions"><button class="btn" data-do="close">取消</button><button class="btn primary" data-do="remove" value="${row.id}">确认删除</button></div>`);return;
    }
    case 'remove':await api('entries/'+val,{method:'DELETE'});modal.close();show('流水已删除');return render();
    case 'period':period=val;return render();
    case 'move':{const next=shift(day,+val*(period==='day'?1:7));day=next>session.today?session.today:next;return render();}
    case 'pickday':if(val>session.today){show('这一天尚未到来');return;}day=val;period='day';return render();
    case 'export':
      return dialog('导出经营报表',`<p>导出当前${period==='day'?'日报':'周报'}到本机。请妥善保管导出的文件。</p>
        <button class="btn wide" data-do="download" value="xlsx">${icon('download')}Excel · 流水与汇总</button>
        <button class="btn wide" data-do="download" value="csv">${icon('download')}CSV · 流水明细</button>`);
    case 'download':{
      const res=await api(`export?day=${day}&period=${period}&format=${val}`);
      const a=document.createElement('a');
      a.href=URL.createObjectURL(await res.blob());
      a.download=res.headers.get('content-disposition').split('"')[1];a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),30000);modal.close();return;
    }
  }
}
document.addEventListener('click',async e=>{
  const b=e.target.closest('button[data-do]');
  if(!b||b.disabled)return;
  b.disabled=true;
  try{await action(b);}catch(err){errorMessage(err);}finally{b.disabled=false;}
});
document.addEventListener('submit',async e=>{
  e.preventDefault();
  const form=e.target, submit=$('button[type=submit]',form);
  submit.disabled=true;
  try{
    session=await api('auth/'+form.dataset.mode,{method:'POST',body:Object.fromEntries(new FormData(form))});
    modal.close();channel?.postMessage('changed');resetState();
    if(route==='home')await render();else location.hash='home';
    show('已打开本地私有账本');
  }catch(err){errorMessage(err);}finally{submit.disabled=false;}
});
document.addEventListener('input',e=>{
  if(e.target.id==='query'){query=e.target.value;limit=20;filterList();}
  if(e.target.id==='transcript'){
    clearReview();
    $('#speechStatus').textContent='';
  }
});
document.addEventListener('change',async e=>{
  const {id,value}=e.target;
  if(!value)return;
  if(id==='weather'){
    weather=value;
    if(route!=='home')return render();
    const mini=$('#mini');
    try {
      const f=await api('forecast?weather='+encodeURIComponent(value));
      if(weather===value&&mini.isConnected)mini.innerHTML=miniPrep(f);
    } catch(err){errorMessage(err);}
  }
  if(id==='day' && e.target.validity.valid){day=value;await render();}
  if(id==='start'||id==='end'){
    const next=[$('#start').value,$('#end').value];
    if(!next[0]||!next[1]||next[1]<next[0]||next[1]>shift(next[0],365)||next[1]>session.today){
      show('请选择截至今天、最长 366 天的有效范围');e.target.value=range[id==='start'?0:1];return;
    }
    range=next;limit=20;await render();
  }
});
modal.addEventListener('close',()=>{modal.replaceChildren();});
window.addEventListener('hashchange',()=>{modal.close();window.scrollTo(0,0);if(session)render();});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload();});
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden && session && (Date.now()>=expiry || new Date(Date.now()+28800000).toISOString().slice(0,10)!==session.today))location.reload();
});
api('session').then(s=>{session=s;resetState();return render();}).catch(()=>{
  page.innerHTML='<div class="empty">未连接到本地账本，请检查服务并刷新页面。</div>';
});
