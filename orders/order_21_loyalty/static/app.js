'use strict';
const $ = s => document.querySelector(s);
const main = $('#main'), modal = $('#modal'), body = $('#dialog-body');
const shapes = {
  store: 'M3 10v11h18V10M2 9l2-6h16l2 6M2 9a3.3 3.3 0 0 0 6.7 0 3.3 3.3 0 0 0 6.6 0A3.3 3.3 0 0 0 22 9M9 21v-6h6v6',
  phone: 'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2M10 5h4M11 19h2',
  help: 'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2.3c-1.4.9-2 1.1-2 2.7M12 17h.01',
  info: 'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M12 11v5M12 7.5h.01',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18M7 14h.01M12 14h.01M17 14h.01M7 17h.01M12 17h.01',
  users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M17 3.5a4 4 0 0 1 0 7M22 21v-2a4 4 0 0 0-3-3.9',
  repeat: 'M3 10V9a4 4 0 0 1 4-4h14m-4-4 4 4-4 4M21 14v1a4 4 0 0 1-4 4H3m4-4-4 4 4 4',
  ticket: 'M3 5h18v5a2 2 0 1 0 0 4v5H3v-5a2 2 0 1 0 0-4ZM15 5v2m0 4v2m0 4v2M7 12l1.5 1.5L12 10',
  receipt: 'M4 3l2 1 3-1 3 1 3-1 3 1 2-1v18l-2-1-3 1-3-1-3 1-3-1-2 1ZM8 8h8M8 12h8M8 16h4',
  bell: 'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21a3 3 0 0 0 4 0',
  search: 'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0M16 16l6 6',
  right: 'M9 5l7 7-7 7', left: 'M15 5l-7 7 7 7', close: 'M6 6l12 12M6 18 18 6',
  shield: 'M12 2 3 6v6q0 6 9 10 9-4 9-10V6ZM8 12l3 3 5-6',
  send: 'M22 2 2 10l9 3 3 9ZM11 13 22 2', gift:'M3 8h18v5H3ZM5 13v8h14v-8M12 8v13M12 8C4 8 4 2 8 2q3 0 4 6c8 0 8-6 4-6q-3 0-4 6'
};
const icon = key => `<svg aria-hidden="true" class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${shapes[key]}"/></svg>`;
document.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon));
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const money = n => '¥' + (n / 100).toFixed(2);
const code = n => 'TXJ' + String(n).padStart(4, '0');
const moment = s => s ? s.slice(0,16).replace('T',' ') : '—';
const fraction = f => f.denominator ? (f.rate * 100).toFixed(2).replace(/\.?0+$/, '') : '—';
const kind = k => k === 'birthday' ? '生日券' : '入会满减券';
const isGuest = () => location.hash === '#guest';
const errorBox = '<p role="alert" class="error"></p>';
const scene = '<img class="scene" src="/static/noodles.png" alt="老街巷口，一碗刚出锅的鱼籽炸酱面">';
let dash, guest, ownerDetail, today, range = 7, page = 1, query = '', filter = 'all', permission = 'all';
let toastTimer, screenVersion = 0, saving = false, guestTab = 'coupons', modalVersion = 0;
let pin = sessionStorage.getItem('txj-pin') || '';
async function api(path, payload) {
  const headers = {};
  if (pin) headers['X-Owner-Pin'] = pin;
  const params = {headers, cache: 'no-store'};
  if (payload !== undefined) {
    params.method = 'POST'; headers['Content-Type'] = 'application/json'; params.body = JSON.stringify(payload);
  }
  const response = await fetch('/api/' + path, params);
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(typeof result.detail === 'string' ? result.detail : '请检查必填项和输入格式');
    error.status = response.status;
    throw error;
  }
  return result;
}
function toast(message) {
  const el = $('#toast');
  el.textContent = message; el.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('show'), 3300);
}
function pop(title, html, wide = false) {
  modalVersion++;
  $('#dialog-title').textContent = title;
  body.innerHTML = html;
  modal.classList.toggle('wide', wide);
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
modal.addEventListener('click', e => {
  if (e.target === modal && !saving) {
    const r = modal.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) modal.close();
  }
});
modal.addEventListener('cancel', e => {if (saving) e.preventDefault()});
modal.addEventListener('close', () => {modalVersion++; body.innerHTML = ''});
function tag(m) {
  const [tone, label] = !m.active ? ['gray','已退出'] : m.can_notify ? ['green','已授权'] :
    m.unsubscribed_at ? ['red','已退订'] : ['gray','未授权'];
  return `<span class="status ${tone}">${label}</span>`;
}
function who(m) {
  return `<span class="who"><span class="avatar ${['red','amber','green','blue'][m.id % 4]}">${esc([...m.name][0])}</span>
    <span><b title="${esc(m.name)}">${esc(m.name)}</b><small>${code(m.id)}</small></span></span>`;
}
const guide = {
  active: ['在册会员', '当前仍在会的街坊人数，包含尚未消费的新会员。退出会员后保留历史流水，停止一切提醒。'],
  overall: ['总体复购率', '累计消费至少两笔的街坊人数 ÷ 累计消费至少一笔的街坊人数。'],
  last_30: ['近 30 天复购率', '含今天的最近 30 个自然日内，消费至少两笔的街坊人数 ÷ 同期消费过的街坊人数。'],
  coupon: ['核销带动复购率', '首次用券后有后续消费的街坊人数 ÷ 至少核销过一次的街坊人数。核销当笔不算后续消费，仅反映回访关联。']
};
function metric(key, symbol, tone, note) {
  const f = dash[key], [label, explanation] = guide[key];
  const number = f ? fraction(f) : dash.active_members;
  return `<button class="card metric" data-action="metric" data-key="${key}" title="${explanation}">
    <span class="metric-label">${label}${icon('info')}</span>
    <span class="symbol ${tone}">${icon(symbol)}</span>
    <span class="number">${number}${f?.denominator ? '<em>%</em>' : ''}</span>
    <small>${f ? `<b>${f.numerator}</b> / ${f.denominator} ${note}` : `累计消费 <b>${dash.purchases}</b> 笔`}</small></button>`;
}
function quick(action, symbol, tone, title, sub) {
  return `<button class="quick ${tone}" data-action="${action}"><span class="symbol">${icon(symbol)}</span>
    <span><b>${title}</b><small>${sub}</small></span>${icon('right')}</button>`;
}
const filters = {all:'全部街坊', active:'在册会员', overall:'累计已复购', last_30:'近30天已复购', coupon:'核销后已复购',
  purchased:'曾消费', recent:'近30天消费', used:'已核销过', available:'有可用券', none:'未消费', exited:'已退出会员'};
const permissions = {all:'全部提醒状态', yes:'已授权', no:'未授权', unsub:'已退订'};
const options = (labels, value) => Object.entries(labels).map(([k,v]) =>
  `<option value="${k}" ${k===value ? 'selected' : ''}>${v}</option>`).join('');
function metricCards() {
  return `
      ${metric('active','users','red')}
      ${metric('overall','repeat','amber','位消费街坊复购')}
      ${metric('last_30','calendar','green','位到店街坊复购')}
      ${metric('coupon','ticket','blue','位用券街坊再到店')}
    `;
}
function renderOwner() {
  const d = new Date(today + 'T00:00:00'), week = '日一二三四五六'[d.getDay()];
  main.innerHTML = `<section class="hero">${scene}
    <div><h1>老顾客复购看板</h1>
    <p>${icon('calendar')}${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日　星期${week}<span class="sep"></span>
    <span class="today">今日已有 <b>${dash.trend.at(-1).visitors}</b> 位街坊到店</span></p></div>
    </section>
    <section class="metrics" aria-label="复购指标">${metricCards()}</section>
    <section class="card live" id="live">${livePanel()}</section>
    <div class="overview">
      <section class="card trends">
        <div class="between"><h2>到店与复购趋势</h2>
          <div class="tabs" aria-label="趋势周期">${[7,30].map(n => `<button data-action="range" data-days="${n}" aria-pressed="${n === range}">近${n}天</button>`).join('')}</div>
        </div>
        <div class="legend"><span><i style="color:#a73d1b"></i>到店人数</span><span><i style="color:#df8c19"></i>复购人数</span></div>
        <div class="graph" id="chart" role="group" aria-label="每日到店及复购人数"></div>
      </section>
      <section class="card tools"><h2>快捷操作</h2>
        ${quick('purchase','receipt','red','记录消费','按实付金额自动积累积分')}
        ${quick('redeem','ticket','amber','优惠券核销','核验生日券、满减券')}
        ${quick('remind','bell','green','发送到店提醒',`仅限 ${dash.eligible} 位已授权街坊`)}
      </section>
    </div>
    <section class="card roster" id="roster">
      <div class="between roster-head">
        <div class="row"><h2>街坊明细</h2><span class="count" id="match-count"></span></div>
        <div class="filterbar">
          <label class="search">${icon('search')}<input id="search" type="search" aria-label="搜索昵称或会员号" value="${esc(query)}" placeholder="搜索昵称或会员号"></label>
          <select id="filter" aria-label="消费筛选">${options(filters,filter)}</select>
          <select id="permission" aria-label="提醒状态">${options(permissions,permission)}</select>
        </div>
      </div>
      <div class="scroll"><table aria-label="会员消费及复购明细">
        <thead><tr>${['街坊 / 会员号','累计消费','近30天','可用积分','核销后复购','最近到店','到店提醒','操作'].map(s => `<th scope="col">${s}</th>`).join('')}</tr></thead>
        <tbody id="members"></tbody></table></div><div class="pager" id="pager"></div>
    </section>`;
  drawChart();
  observer.observe($('#chart'));
  roster();
  $('#search').oninput = e => {query=e.target.value; page=1; roster()};
  $('#filter').onchange = e => {filter=e.target.value; page=1; roster()};
  $('#permission').onchange = e => {permission=e.target.value; page=1; roster()};
}
function roster() {
  const q = query.trim().toLowerCase();
  const list = dash.members.filter(m => {
    const group = {all:true, active:m.active, overall:m.visits>=2, last_30:m.visits_30>=2,
      coupon:m.returned_after_coupon, purchased:m.visits>0, recent:m.visits_30>0, used:m.redeemed>0,
      available:m.available>0, none:!m.visits, exited:!m.active};
    const consent = {all:true, yes:m.can_notify, no:m.active && !m.can_notify && !m.unsubscribed_at,
      unsub:m.active && m.unsubscribed_at};
    return (m.name + ' ' + code(m.id)).toLowerCase().includes(q) && group[filter] && consent[permission];
  });
  const pages = Math.max(1, Math.ceil(list.length/8));
  page = Math.max(1,Math.min(pages,page));
  $('#match-count').textContent = list.length;
  $('#members').innerHTML = list.slice((page-1)*8,page*8).map(m => `<tr>
    <td>${who(m)}</td><td data-label="累计消费">${m.visits} 笔</td><td data-label="近30天">${m.visits_30} 笔</td>
    <td data-label="积分">${m.points}</td><td data-label="核销后复购">${m.returned_after_coupon?'已复购':m.redeemed?'未复购':'未核销'}</td>
    <td>${m.last_visit?.slice(0,10)||'—'}</td><td>${tag(m)}</td>
    <td><button class="text-link" data-action="detail" data-id="${m.id}" aria-label="查看${esc(m.name)}详情">查看详情 ${icon('right')}</button></td></tr>`).join('') ||
    '<tr><td colspan="8" class="empty">没有符合条件的街坊</td></tr>';
  $('#pager').innerHTML = `共 ${list.length} 位
    <button class="plain" data-action="prev" aria-label="上一页" ${page===1?'disabled':''}>${icon('left')}</button>
    ${page} / ${pages}<button class="plain" data-action="next" aria-label="下一页" ${page===pages?'disabled':''}>${icon('right')}</button>`;
}
function showMetric(key) {
  const [label, text] = guide[key], f = dash[key];
  const base = {overall:'purchased', last_30:'recent', coupon:'used'}[key];
  pop(label, `<div class="stack"><p>${text}</p>
    ${f ? `<div class="note">${f.numerator} 人 ÷ ${f.denominator} 人 = <strong>${f.denominator?fraction(f)+'%':'暂无数据'}</strong></div>
    <small>按人去重，保留已退出会员的历史消费。比例最多显示两位小数。</small>` : ''}
    ${[key,base].filter(Boolean).map(k => `<button class="btn ${k===key?'':'outline'}" data-action="list" data-key="${k}">查看${filters[k]}名单 ${icon('right')}</button>`).join('')}</div>`);
}
const observer = new ResizeObserver(() => { if ($('#chart')) drawChart() });
function drawChart() {
  const chart = $('#chart'), data = dash.trend.slice(-range);
  const w = chart.clientWidth, h = chart.clientHeight;
  const left = 30, right = 24, top = 10, base = h-29, dx = (w-left-right)/(data.length-1);
  const ticks = Math.max(1,Math.ceil(Math.max(...data.map(d => d.visitors))/4));
  const x = i => left + i*dx, y = n => base - (base-top) * n/(ticks*4);
  let svg = `<svg aria-hidden="true" viewBox="0 0 ${w} ${h}">`;
  for (let i=0;i<=4;i++) {
    const n = i*ticks;
    svg += `<text x="${left-14}" y="${y(n)+4}" text-anchor="end">${n}</text>
      <line x1="${left}" y1="${y(n)}" x2="${w-right}" y2="${y(n)}" stroke="#e9e0d4" stroke-dasharray="${i?'4 4':'none'}"/>`;
  }
  const indices = range===7 ? [0,1,2,3,4,5,6] : [0,5,10,15,20,25,29];
  indices.forEach((i,j) => {
    if (w<370 && j%2) return;
    const date = data[i].date.split('-');
    svg += `<text x="${x(i)}" y="${h-4}" text-anchor="middle">${+date[1]}/${+date[2]}</text>`;
  });
  for (const [key,color,alpha] of [['visitors','#a73d1b','.15'],['returning','#df8c19','.13']]) {
    let line = `M${x(0)} ${y(data[0][key])}`;
    for(let i=1;i<data.length;i++) {
      line += ` C${x(i-1)+dx*.4} ${y(data[i-1][key])} ${x(i)-dx*.4} ${y(data[i][key])} ${x(i)} ${y(data[i][key])}`;
    }
    svg += `<defs><linearGradient id="fill-${key}" x1="0" x2="0" y1="0" y2="1">
      <stop stop-color="${color}" stop-opacity="${alpha}"/><stop offset="1" stop-color="${color}" stop-opacity="0.01"/></linearGradient></defs>
      <path d="${line} L${w-right} ${base}H${left}Z" fill="url(#fill-${key})"/>
      <path d="${line}" stroke="${color}" stroke-width="${range===7?2.7:2}" fill="none"/>`;
    if (range===7) data.forEach((d,i) => {
      svg += `<circle cx="${x(i)}" cy="${y(d[key])}" r="4" fill="#fffefa" stroke="${color}" stroke-width="2.2"/>`;
    });
  }
  chart.innerHTML = svg + '</svg><div class="graph-tip" hidden></div>';
  const tip = $('.graph-tip');
  data.forEach((d,i) => {
    const b = document.createElement('button');
    b.className = 'hit';
    const from = i ? x(i)-dx/2 : 0;
    b.style.left = from+'px'; b.style.width = ((i===data.length-1?w:x(i)+dx/2)-from)+'px';
    b.setAttribute('aria-label', `${d.date}，到店 ${d.visitors} 人，复购 ${d.returning} 人`);
    b.onmouseenter = b.onfocus = b.onclick = () => {
      tip.innerHTML = `${d.date}<br>到店 ${d.visitors} 人 · 复购 ${d.returning} 人`;
      tip.hidden = false;
      tip.style.left = Math.max(0,Math.min(w-tip.offsetWidth,x(i)-tip.offsetWidth/2))+'px';
    };
    b.onmouseleave = b.onblur = () => tip.hidden = true;
    chart.appendChild(b);
  });
}

function tickets(m) {
  const labels = {available:'可使用', expired:'已过期', used:'已核销', pending:'未生效'};
  return m.coupons.map(c => `<div class="ticket ${c.status==='available' && m.active?'':'spent'}">
    <strong>¥${c.discount_cents/100}</strong><div><b>${kind(c.kind)}</b> · 满 ${c.min_cents/100} 元
    <small>券号 ${c.id} · ${c.expires_on} 到期</small>${c.redeemed_at?`<small>${moment(c.redeemed_at)} 核销</small>`:''}</div>
    <span class="status ${c.status==='available'&&m.active?'amber':'gray'}">${!m.active && c.status==='available'?'已停用':labels[c.status]}</span></div>`).join('') ||
    '<p class="empty">暂无优惠券</p>';
}
const tabs = {coupons:'优惠券', purchases:'消费与核销', points_log:'积分流水', reminders:'到店提醒', consent_log:'授权记录'};
function activity(m, key) {
  if (key==='coupons') return tickets(m);
  return m[key].map(line => {
    if (key==='purchases') return `<div class="entry">
      <div class="between"><span>${esc(line.note?.match(/^\[.+?\]/)?.[0])} ${line.kind?`${kind(line.kind)} #${line.coupon_id} 已核销`:line.summary?'点单消费':'到店消费'}</span><b>实付 ${money(line.paid_cents)}</b></div>
      ${line.summary?`<small>${esc(line.summary)} · ${line.pickup_code?"取餐号 "+esc(line.pickup_code):"后厨未确认"}</small>`:""}
      <small>原价 ${money(line.amount_cents)} · 优惠 ${money(line.discount_cents)} · +${line.points_earned} 积分</small>
      <small>${moment(line.purchased_at)} · 订单 #${line.id}</small></div>`;
    if (key==='points_log') return `<div class="entry"><div class="between"><span>${line.reason}</span><b>+${line.delta} 分</b></div>
      <small>${moment(line.created_at)} ${line.purchase_id?`· 订单 #${line.purchase_id}`:''}</small></div>`;
    if (key==='consent_log') return `<div class="entry"><div class="between">${line.action}<b>${line.consent_notify?'允许微信提醒':'不接收提醒'}</b></div>
      <small>${moment(line.created_at)}</small></div>`;
    return `<div class="entry"><small>微信提醒 · 本地演示 · ${moment(line.created_at)}</small><p>${esc(line.message)}</p></div>`;
  }).join('') || `<div class="empty">暂无${tabs[key]}记录</div>`;
}
function records(m, key, customer=false) {
  const short = {coupons:'券包',purchases:'消费',points_log:'积分',reminders:'提醒',consent_log:'授权'};
  return `<div class="subtabs">${Object.entries(tabs).filter(([k])=>!customer || k!=='consent_log').map(([k,v]) =>
    `<button data-action="records" data-key="${k}" aria-label="${v}" aria-pressed="${k===key}"><span class="long">${v}</span><span class="short">${short[k]}</span>${k==='reminders' && m.reminders.length?` (${m.reminders.length})`:''}</button>`).join('')}</div>
    <div class="lines">${activity(m,key)}</div>`;
}
async function showDetail(mid) {
  pop('街坊详情','<p class="empty">正在读取流水…</p>',true);
  const id = modalVersion;
  const m = await api('members/'+mid);
  if (id!==modalVersion || !modal.open) return;
  ownerDetail = m;
  const actions = [['purchase','记录消费'],['redeem','优惠券核销'],['remind','发送提醒']];
  pop('街坊详情',`<div class="stack">
    <div class="between">${who(m)}${tag(m)}</div>
    <div class="note">${m.joined_at.slice(0,10)} 入会 · ${m.birthday_month?m.birthday_month+' 月生日':'未填写生日'}
    <br>累计消费 ${m.purchases.length} 笔 · 实付 ${money(m.purchases.reduce((s,p)=>s+p.paid_cents,0))} · ${m.points} 积分</div>
    ${m.active ? `<div class="detail-actions">${actions.map(([action,label],i) => `<button class="btn ${i?'outline':''}" data-action="${action}" data-id="${m.id}"
      ${action==='remind'&&!m.can_notify || action==='redeem'&&!m.coupons.some(c=>c.status==='available') ? 'disabled':''}>${label}</button>`).join('')}</div>` : ''}
    <div id="detail-tabs">${records(m,'purchases')}</div></div>`, true);
}
function chooser(list, selected, explicit=false) {
  return `<label><span class="field-title">选择街坊</span><select required name="member" id="pick-member">
    ${explicit && !selected ? '<option value="" selected disabled>请选择要提醒的街坊</option>' : ''}
    ${list.map(m=>`<option value="${m.id}" ${m.id===selected?'selected':''}>${esc(m.name)}　${code(m.id)}${m.available?`　· ${m.available} 张可用券`:''}</option>`).join('')}
    </select></label>`;
}
function makeRequestId() {
  return Array.from(crypto.getRandomValues(new Uint32Array(4)),v=>v.toString(16).padStart(8,'0')).join('');
}
function openOrder(action, mid) {
  const redeem = action==='redeem';
  const list = dash.members.filter(m=>m.active && (!redeem || m.available));
  const title = redeem?'优惠券核销':'记录消费';
  if (mid && !list.some(m=>m.id===mid)) return pop(title, '<p>会员或券状态已变化，请刷新看板后重试。</p>');
  if (!list.length) return pop(title, `<p class="empty">${redeem?'暂无持有可用券的街坊':'请先在顾客端入会'}</p>`);
  pop(title,`<form id="order" class="stack" data-action="${action}" data-request="${makeRequestId()}">
    ${chooser(list,mid)}
    <label><span class="field-title">消费原价（元）</span>
      <input name="amount" id="amount" inputmode="decimal" autocomplete="off" required pattern="[0-9]{1,5}([.][0-9]{1,2})?" placeholder="输入优惠前的金额" title="请输入大于 0 的金额，最多两位小数"></label>
    <label><span class="field-title">优惠券 ${redeem?'':'<small>选填</small>'}</span>
      <select name="coupon" id="pick-coupon" ${redeem?'required':''}></select></label>
    <div class="total" id="summary" aria-live="polite"></div>${errorBox}
    <button class="btn" type="submit" disabled>${redeem?'确认核销并记账':'确认记账'}</button></form>`);
  let coupons = [], serial = 0;
  const form = $('#order'), pick = $('#pick-coupon'), amount = $('#amount'), submit = $('#order button');
  function update() {
    const cents = parseMoney(amount.value);
    const c = coupons.find(item=>item.id===+pick.value);
    const low = c && cents < c.min_cents;
    const paid = Math.max(0, cents-(c?.discount_cents||0));
    const valid = cents>0 && !low && (!redeem||c);
    submit.disabled = !valid || saving;
    $('#summary').innerHTML = `<div class="between"><span>实付金额</span><b>${valid?money(paid):'—'}</b></div>
      <small>${low ? `消费满 ${money(c.min_cents)} 才能使用这张券` : valid?`优惠 ${money(c?.discount_cents||0)} · 本笔可得 ${Math.floor(paid/100)} 积分`:'每实付满 1 元积 1 分，不足 1 元的部分不计分'}</small>`;
  }
  async function loadCoupons() {
    const version = ++serial;
    submit.disabled = true; pick.disabled = true; amount.oninput = null;
    pick.innerHTML = '<option value="">正在查券…</option>'; $('#summary').textContent = '正在核对券状态…';
    form.querySelector('.error').textContent = '';
    try {
      const m = await api('members/'+$('#pick-member').value);
      if (serial!==version || !form.isConnected) return;
      coupons = m.coupons.filter(c=>c.status==='available');
      pick.innerHTML = (redeem?'':'<option value="">本次不使用优惠券</option>') +
        coupons.map(c => `<option value="${c.id}">${kind(c.kind)} · 满${c.min_cents/100}减${c.discount_cents/100} · ${c.expires_on} 到期</option>`).join('');
      if (redeem && !coupons.length) pick.innerHTML = '<option value="">无可用券，请更换街坊</option>';
      pick.disabled = !coupons.length; amount.oninput = update; pick.onchange = update; update();
    } catch (e) {
      if (serial===version && form.isConnected) form.querySelector('.error').textContent = e.message;
    }
  }
  $('#pick-member').onchange = loadCoupons;
  loadCoupons();
}
function parseMoney(s) {
  if (!/^\d{1,5}(\.\d{1,2})?$/.test(s)) return 0;
  const [yuan,fen=''] = s.split('.');
  return Number(yuan)*100+Number(fen.padEnd(2,'0'));
}
function openReminder(mid) {
  const list = dash.members.filter(m=>m.can_notify);
  if (mid && !list.some(m=>m.id===mid)) return pop('发送到店提醒','<p>授权状态已变化，请刷新看板后重试。</p>');
  if (!list.length) return pop('发送到店提醒','<p>目前没有明确授权微信提醒的街坊，不能发送。</p>');
  pop('发送到店提醒',`<form id="reminder" class="stack">
    <div class="note green">${icon('shield')}仅展示已同意微信提醒的街坊。发送时会再次核对授权，退订后立即拦截。</div>
    ${chooser(list,mid,true)}
    <label><span class="field-title">微信提醒内容 <small>最多 180 字</small></span>
      <textarea name="message" required maxlength="180" rows="4">街坊好，陶仙居今天的鱼籽炸酱面出锅啦，路过时欢迎来吃碗热面！</textarea></label>
    <small>仅投递到此会员的本地演示信箱，不调用真实微信。</small>${errorBox}
    <button class="btn" type="submit">${icon('send')}发送模拟提醒</button></form>`);
}
function renderGuest() {
  if (!guest?.active) {
    const again = !!guest;
    main.innerHTML = `<div class="guest-grid">
      <section class="guest-hero"><h1>陶仙居街坊会员</h1><p>一碗好面，常来常有礼</p>${scene}
        <div class="benefits"><span><b>20 分</b>首次入会礼</span><span><b>满 20 减 5</b>新会员券</span><span><b>满 15 减 8</b>生日月礼</span></div>
      </section>
      <form id="join" class="card stack">
        <h2>${again?'重新加入会员':'一键入会'}</h2>
        ${again?`<div class="note">${esc(guest.name)}，你已退出会员，所有到店提醒已停止。重新入会会保留原积分和券，入会礼仅发一次。</div>`:
        `<label><span class="field-title">昵称 <small>选填</small></span><input name="name" maxlength="18" placeholder="怎么称呼你？"></label>
        <label><span class="field-title">生日月 <small>选填，生日当月自动发券</small></span>
          <select name="birth"><option value="">暂不填写</option>${Array.from({length:12},(_,i)=>`<option value="${i+1}">${i+1} 月${i+1===+today.slice(5,7)?'（本月）':''}</option>`).join('')}</select></label>`}
        <div><label class="check"><input type="checkbox" name="joinConsent" required>我自愿加入陶仙居会员，同意记录消费和积分。</label>
        <label class="check"><input type="checkbox" name="notify">我同意通过微信接收到店提醒（选填，可随时退订）。</label></div>
        ${errorBox}<button type="submit" class="btn">${again?'重新入会':'一键入会，领取 20 积分'}</button>
        <small>无需手机号。演示会员与当前浏览器绑定，提醒仅在本地信箱显示。</small>
      </form></div>`;
    return;
  }
  const m = guest, n = m.coupons.filter(c=>c.status==='available').length;
  const birthday = m.birthday_month===+today.slice(5,7);
  const current = m.coupons.find(c=>c.kind==='birthday' && c.period===today.slice(0,4));
  main.innerHTML = `<div class="guest-grid ordering">
    <section class="balance"><div class="between">${who(m)}<b>街坊会员</b></div>
      <div class="between"><div>我的积分<span class="number">${m.points}</span></div>
      <div>可用优惠券<span class="number">${n}</span></div></div>
      <small>每实付满 1 元积 1 分 · ${m.joined_at.slice(0,10)} 入会</small>
    </section>
    <section class="card menu-box" id="meal">正在读取菜单…</section>
    <section class="card stack preferences">
      <div class="between"><h3>微信到店提醒</h3>${tag(m)}</div>
      ${m.can_notify ? `<p class="muted">仅在本地信箱接收提醒，退订后保留积分与优惠券。</p>
        <button class="btn outline" data-action="unsubscribe">立即退订提醒</button>`:
        `<p class="muted">当前不接收任何提醒，不影响会员权益。</p><button class="btn outline" data-action="subscribe">同意通过微信接收到店提醒</button>`}
      <div class="guard between"><small>退出立即停止所有提醒</small><button class="text-link" data-action="exit">退出会员</button></div>
    </section>
  <section class="card history"><div class="between"><h2>我的会员记录</h2><button class="text-link" data-action="refresh">${icon('repeat')} 刷新</button></div>
    ${birthday ? `<div class="note between">${icon('gift')}<span>${current?.status==='used'?'本年生日券已核销':'生日月礼券已自动到账'}</span>
      <button class="text-link" data-action="birthday">查看生日券</button></div>`:
    `<p class="muted">${m.birthday_month?`每年 ${m.birthday_month} 月自动领取生日券，当月有效。`:'未登记生日月，无法自动领取生日券。'}</p>`}
    <div id="guest-tabs">${records(m,guestTab,true)}</div>
  </section></div>`;
  mountMeal($("#meal"));
}
function help() {
  pop('使用帮助', `<div class="stack help-copy">
    <div><h3>顾客微信端</h3>自愿入会，首入得 20 分和一张满 20 减 5 元的券，含当天有效 30 天。选填生日月，当月自动领满 15 减 8 元的券。两张券不能叠加。演示身份保存在当前浏览器。</div>
    <div><h3>店主看板</h3>在「快捷操作」或街坊详情中记账、核销。输入优惠前原价，按实付每满 1 元积 1 分。点击指标卡可核对算法和名单。</div>
    <div><h3>到店与复购趋势</h3>按北京时间的自然日统计到店人数。当天有一笔消费前已有其他消费记录的街坊，计作当天复购。每条线每天按人去重。</div>
    <div><h3>提醒与退出</h3>只给单独勾选微信提醒的街坊投递本地模拟消息，退订和退出均一键生效。随时可在顾客端刷新信箱查收。</div>
    <a class="btn" data-action="close" href="${isGuest()?'#owner':'#guest'}">前往${isGuest()?'店主看板':'顾客微信端'}</a></div>`);
}

async function load() {
  const version = ++screenVersion, customer = isGuest();
  observer.disconnect();
  $(customer?'#guest-link':'#owner-link').setAttribute('aria-current','page');
  $(customer?'#owner-link':'#guest-link').removeAttribute('aria-current');
  try {
    if (customer) {
      const [m, health] = await Promise.all([api('me'), api('health')]);
      if (version!==screenVersion) return;
      guest=m; today=health.date; renderGuest();
    } else {
      const d = await api('dashboard');
      if (version!==screenVersion) return;
      dash=d; today=d.date; renderOwner(); syncKitchen();
    }
  } catch (e) {
    if (version!==screenVersion) return;
    if (e.status===401) {
      main.innerHTML = `<form class="card stack" id="unlock" style="max-width:380px;margin:70px auto;padding:25px"><h2>店主验证</h2>
        <label><span class="field-title">店主口令</span><input type="password" name="pin" required autocomplete="current-password"></label>
        ${errorBox}<button type="submit" class="btn">进入看板</button></form>`;
      if (pin) $('#unlock .error').textContent=e.message;
    } else {
      main.innerHTML = `<p class="empty">暂时无法读取账本。<button class="text-link" data-action="refresh">重新加载</button></p>`;
      console.error(e);
    }
  }
}
function showError(e, form) {
  if (form?.isConnected && form.querySelector('.error')) form.querySelector('.error').textContent=e.message;
  else if (modal.open) {
    if (!body.querySelector('.error')) body.insertAdjacentHTML('beforeend',errorBox);
    body.querySelector('.error').textContent=e.message;
  } else toast(e.message);
}
async function transact(trigger, work) {
  if (saving) return;
  saving = true;
  const button = trigger.matches('form')?trigger.querySelector('button[type=submit]'):trigger;
  if (button) button.disabled = true;
  trigger.setAttribute('aria-busy','true');
  const error = trigger.querySelector('.error');
  if (error) error.textContent = '';
  try {
    const message = await work();
    if (modal.open) modal.close();
    await load();
    if (message) toast(message);
  } catch (e) {
    showError(e,trigger);
  } finally {
    saving = false;
    if (button) button.disabled = false;
    trigger.removeAttribute('aria-busy');
  }
}
document.addEventListener('submit', e => {
  e.preventDefault();
  const form=e.target, data=new FormData(form);
  if (form.id==='meal-form') return;
  transact(form,async () => {
    if (form.id==='unlock') {
      pin=data.get('pin'); sessionStorage.setItem('txj-pin',pin); return;
    }
    if (form.id==='join') {
      const m = await api('join',{name:data.get('name')?.trim() || '新街坊',birthday_month:+data.get('birth')||null,
        consent_join:data.has('joinConsent'),consent_notify:data.has('notify')});
      query=''; filter='all'; permission='all'; page=1; guestTab='coupons';
      return `入会成功，当前积分 ${m.points} 分`;
    }
    if (form.id==='order') {
      const result = await api(form.dataset.action==='redeem'?'redeem':'purchases',
        {member_id:+data.get('member'),amount_cents:parseMoney(data.get('amount')),
         coupon_id:+data.get('coupon')||null,request_id:form.dataset.request});
      page=1;
      return `${result.coupon_id?'核销成功':'已记账'} · 实付 ${money(result.paid_cents)} · +${result.points_earned} 积分`;
    }
    if (form.id==='reminder') {
      await api('notify',{member_id:+data.get('member'),message:data.get('message').trim(),channel:'wechat'});
      return '已投递至该街坊的本地演示信箱';
    }
  });
});
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-action]');
  if (!b || b.tagName==='FORM' || saving) return;
  const {action,key,id} = b.dataset;
  try {
    switch (action) {
      case 'close': modal.close(); break;
      case 'sync': await syncKitchen(true); break;
      case 'help': help(); break;
      case 'metric': showMetric(key); break;
      case 'list':
        modal.close(); page=1; query=''; permission='all'; filter=key;
        $('#search').value=''; $('#permission').value='all'; $('#filter').value=filter; roster();
        $('#roster').scrollIntoView({block:'start'}); break;
      case 'range':
        range=+b.dataset.days;
        document.querySelectorAll('[data-days]').forEach(t=>t.setAttribute('aria-pressed',String(+t.dataset.days===range)));
        drawChart(); break;
      case 'prev': case 'next':
        page += action==='next'?1:-1; roster(); $('#roster').scrollIntoView({block:'start'}); break;
      case 'detail': await showDetail(+id); break;
      case 'records': {
        const customer = !!b.closest('#guest-tabs');
        if (customer) guestTab = key;
        const block = b.parentElement.parentElement;
        block.querySelectorAll('[data-key]').forEach(t=>t.setAttribute('aria-pressed',String(t===b)));
        block.querySelector('.lines').innerHTML = activity(customer?guest:ownerDetail,key);
        break;
      }
      case 'purchase': case 'redeem': openOrder(action,+id); break;
      case 'remind': openReminder(+id); break;
      case 'refresh': await load(); break;
      case 'birthday':
        await transact(b,async()=>{
          const c=await api('me/birthday',{}); guestTab='coupons';
          return `生日券 #${c.id} · ${c.status==='used'?'已核销':c.expires_on+' 前有效（含当天）'}`;
        }); break;
      case 'exit': case 'unsubscribe': case 'subscribe':
        await transact(b,async()=>{
          await api('me/'+action, action==='subscribe'?{consent_notify:true}:{});
          return {exit:'已退出会员，所有提醒已停止',unsubscribe:'已退订，立即停止提醒',subscribe:'已同意接收微信到店提醒'}[action];
        }); break;
    }
  } catch (err) {showError(err)}
});
window.addEventListener('hashchange',()=>{if(modal.open) modal.close(); window.scrollTo(0,0); load()});
window.addEventListener('pageshow',e=>{if(e.persisted) load()});
document.addEventListener('visibilitychange',()=>{
  if (document.visibilityState==='visible' && !modal.open && !saving && !$('#meal') && !$('#join') && !$('#unlock') && !$('#search:focus')) load();
});

const shop = new URL(location.origin);
shop.port = '8017';
const kitchenLink = `<a class="text-link" href="${shop.origin}/kitchen" target="_blank" rel="noopener">后厨大屏 ↗</a>`;
let syncing = false;
function livePanel() {
  const l = dash.order17_live, a = l.dine_in_count, b = l.takeout_count;
  const percent = a+b ? Math.round(100*a/(a+b)) : 0;
  const sum = key => dash.members.reduce((s,m)=>s+m[key],0);
  const stats = [['堂食',a,a+b?percent+'%':'—'],['外卖',b,a+b?100-percent+'%':'—'],
    ['联动实付',money(l.linked_revenue_cents),''],['会员总积分',sum('points'),''],['已核销',sum('redeemed'),'张']];
  return `<div class="live-head"><h2>🔗 #17 扫码点单实时联动</h2>
    <span class="status ${l.online?'green':'gray'}">${l.online===null?'正在连接':l.online?'已连接 · 每 4 秒更新':'离线 · 保留上次数据'}</span>
    <small>${l.checked_at?.slice(11,19)||''}</small>
    <a class="text-link" href="${shop.origin}" target="_blank" rel="noopener">扫码点单 ↗</a>${kitchenLink}
    <button class="btn outline" data-action="sync">${icon('repeat')}立即同步 #17 订单</button></div>
    <div class="live-stats">${stats.map(([k,v,u])=>`<div><small>${k}</small><b>${v}</b> <small>${u}</small></div>`).join('')}</div>
    ${l.pending_count?`<p class="error">${l.pending_count} 笔仅本地记账，需核对后厨。</p>`:''}
    <div class="feed">${l.recent_orders.map(t=>`<div><div class="between"><b>${t.order_type==='dine_in'?'堂食':'外卖'} · ${t.pickup_code?'#'+esc(t.pickup_code):'待核对'}</b>
    <small>${t.created_at.slice(11,16)}</small></div><p title="${esc(t.summary)}">${esc(t.summary)}</p>
    <div class="between"><small>${t.member_id?code(t.member_id):'散客'}</small><strong>${money(t.paid_cents)}</strong></div></div>`).join('')||'<small>等待堂食或外卖订单</small>'}</div>`;
}
async function syncKitchen(manual=false) {
  const target = $('#live');
  if (!target || isGuest() || syncing) return;
  syncing=true;
  try {
    const result = await api('sync/order17',{});
    const next = await api('dashboard');
    if (!target.isConnected || isGuest()) return;
    const changed = JSON.stringify(next.members)!==JSON.stringify(dash.members) || today!==next.date;
    dash=next; today=next.date;
    target.innerHTML=livePanel();
    if (changed) {
      $('.metrics').innerHTML=metricCards();
      $('.today b').textContent=dash.trend.at(-1).visitors;
      $('.tools [data-action="remind"] small').textContent=`仅限 ${dash.eligible} 位已授权街坊`;
      roster(); drawChart();
    }
    if (manual) toast(result.online?`新增 ${result.synced_count} 笔订单`:'暂时无法连接 #17');
  } catch(e) {
    if (target.isConnected) {
      if (e.status===401) return load();
      target.querySelector('.status').textContent='刷新失败，稍后重试';
    }
  } finally { syncing=false; }
}
setInterval(()=>syncKitchen(),4000);

async function mountMeal(box) {
  let menu;
  try { menu=await api('menu/linked'); }
  catch(e) { box.textContent='读取菜单失败，请刷新重试'; return; }
  if (!box.isConnected) return;
  const dishes=menu.items.filter(d=>d.available);
  const cart=new Map();
  let mode='dine_in', key=makeRequestId();
  box.innerHTML=`<form id="meal-form">
    <div class="between"><h2>堂食 / 外卖一键下单</h2><span class="status ${menu.online?'green':'gray'}">${menu.online?'后厨在线':'离线菜单'}</span></div>
    <div class="tabs"><button type="button" data-mode="dine_in" aria-pressed="true">🍜 堂食点单</button><button type="button" data-mode="takeout" aria-pressed="false">🛵 外卖下单</button></div>
    <input name="table_no" aria-label="桌号" inputmode="numeric" maxlength="3" pattern="[0-9]{1,3}" placeholder="桌号（选填，如 07）">
    <input name="address" aria-label="配送地址" maxlength="100" placeholder="配送地址（仅本地演示）" hidden disabled>
    <div class="dishes">${dishes.map(d=>`<article>
      <img src="${esc((()=>{try{const u=new URL(d.image_url,shop.origin);return u.port==='8017'?shop.origin+u.pathname+u.search:d.image_url;}catch{return d.image_url;}})())}" alt="${esc(d.name)}">
      <b>${esc(d.name)}</b><div class="between"><strong>¥${d.price_yuan}</strong>
      <div class="step" data-id="${d.id}"><button type="button" aria-label="减少${esc(d.name)}" hidden>−</button><span></span><button type="button" aria-label="添加${esc(d.name)}">+</button></div></div>
    </article>`).join('')||'暂无在售菜品'}</div>
    <div class="bill" aria-live="polite"></div>${errorBox}
    <button class="btn full" type="submit" disabled>确认下单并同步后厨</button>
    ${menu.online?'':'<small>当前仅本地记账，后厨不会收到订单。</small>'}
    </form>`;
  const form=box.querySelector('form'), submit=form.querySelector('[type=submit]');
  const table=form.elements.table_no, address=form.elements.address;
  function update() {
    let amount=0, count=0;
    for(const d of dishes) {
      const qty=cart.get(d.id)||0;
      count+=qty; amount+=qty*d.cents;
      const step=form.querySelector(`[data-id="${d.id}"]`);
      step.firstElementChild.hidden=!qty;
      step.querySelector('span').textContent=qty||'';
    }
    const coupon=guest.coupons.filter(c=>c.status==='available' && c.min_cents<=amount)
      .sort((a,b)=>b.discount_cents-a.discount_cents)[0];
    const paid=amount-(coupon?.discount_cents||0);
    form.querySelector('.bill').innerHTML=`<div class="between"><span>${count} 份 · 原价 ${money(amount)}</span><b>实付 ${money(paid)}</b></div>
      <small>${coupon?kind(coupon.kind)+' −'+money(coupon.discount_cents):'自动匹配可用满减券'} · 预计 +${Math.floor(paid/100)} 积分</small>`;
    submit.disabled=!count || saving;
    return coupon;
  }
  form.onclick=e=>{
    const btn=e.target.closest('button');
    if(!btn || saving) return;
    if(btn.dataset.mode) {
      mode=btn.dataset.mode;
      form.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b===btn));
      table.disabled=table.hidden=mode==='takeout';
      address.disabled=address.hidden=mode==='dine_in';
      address.required=!address.disabled;
    } else if(btn.closest('.step')) {
      const step=btn.parentElement, id=+step.dataset.id, add=btn===step.lastElementChild;
      if(add && [...cart.values()].reduce((a,b)=>a+b,0)>=99) return toast('每单限 99 份');
      cart.set(id,(cart.get(id)||0)+(add?1:-1));
      update();
    }
  };
  form.onsubmit=async e=>{
    e.preventDefault();
    if(saving || submit.disabled) return;
    if(!address.disabled && !address.value.trim()) return toast('请填写配送地址');
    const coupon=update();
    const items=dishes.filter(d=>cart.get(d.id)).map(d=>({dish_id:d.id,name:d.name,price_yuan:d.price_yuan,qty:cart.get(d.id)}));
    saving=true; submit.disabled=true;
    try {
      const r=await api('members/'+guest.id+'/order',{order_type:mode,items,request_id:key,
        coupon_id:coupon?.id,...Object.fromEntries(new FormData(form))});
      if(!box.isConnected) return;
      guestTab='purchases';
      await load();
      if(isGuest()) pop(r.synced_to_17?'取餐号 '+r.pickup_code:'已记账 · 后厨未确认',
        `<div class="stack"><div class="total">实付 ${money(r.paid_cents)} · 已优惠 ${money(r.discount_cents)}<h2>+${r.points_earned} 积分已到账</h2></div>
        ${r.synced_to_17?'':'<p>请联系店员核对出餐，请勿重复下单。</p>'}
        <a class="btn" target="_blank" rel="noopener" href="${shop.origin}/kitchen">去 #17 后厨大屏查看 ↗</a></div>`);
    } catch(err) { showError(err,form); }
    finally { saving=false; submit.disabled=false; }
  };
  update();
}
load();
