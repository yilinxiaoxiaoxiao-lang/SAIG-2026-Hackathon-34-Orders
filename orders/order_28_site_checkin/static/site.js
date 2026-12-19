"use strict";
const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
for (const link of $$(".suite [data-port]")) {
  link.href = location.protocol + '//' + location.hostname + ':' + link.dataset.port;
}
const shapes = {
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  scan:'<path d="M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m8 0h3a2 2 0 0 0 2-2v-3M6 12h12"/>',
  list:'<path d="M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5" stroke-width="2.2"/>',
  pin:'<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.7"/>',
  history:'<path d="M3 11a9 9 0 1 1 2 7M3 4v7h6M12 7v5l4 2"/>',
  box:'<path d="m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5"/>',
  down:'<path d="m6 9 6 6 6-6"/>', right:'<path d="m9 6 6 6-6 6"/>',
  file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h5"/>',
  table:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 9v11"/>',
  shield:'<path d="m12 2 8 3v6q0 7-8 11-8-4-8-11V5Z"/><path d="M12 7v5m0 4v-.2"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2"/>',
  download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
  upload:'<path d="M12 15V3m-5 5 5-5 5 5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
  search:'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
  close:'<path d="M6 6l12 12M18 6 6 18"/>',
  completed:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  mismatch:'<path d="M10.3 4a2 2 0 0 1 3.4 0l8 14a2 2 0 0 1-1.7 3H4a2 2 0 0 1-1.7-3Z"/><path d="M12 9v4m0 4v-.1"/>',
  camera:'<path d="M4 7h3l2-3h6l2 3h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z"/><circle cx="12" cy="13" r="4"/>',
  image:'<rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="9" r="1.5"/><path d="m4 18 5-5 3 3 4-5 5 6"/>',
};
shapes.missing = shapes.clock;
const icon = key => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shapes[key]}</svg>`;
$$("[data-icon]").forEach(el => el.outerHTML = icon(el.dataset.icon));
const labels = {all:"全部点位", completed:"已完成", mismatch:"明显不符", missing:"未打卡"};
const states = Object.keys(labels).slice(1);
const esc = str => String(str).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const badge = p => `<span class="badge ${p.status}">${icon(p.status)}${labels[p.status]}</span>`;
const phone = matchMedia("(max-width: 760px)");
const project = localStorage.getItem("saig28:project") === "site" ? "site" : "demo";
$("#project").value = project;
const url = path => `/api/${path}${path.includes("?")?"&":"?"}project=${project}`;
let data, selected, pending, page, busy = false, active = "all", layout = "list";
let records = [], toastTimer, historyRequest = 0, progressRequest = 0;
const current = () => data.points.find(p => p.id === selected);
const time = p => p.created ? p.created.slice(5,16).replace("T"," ") : "—";
const menu = open => {
  $("#options").hidden = !open;
  $("#export").setAttribute("aria-expanded", String(open));
};
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast").hidden = true, 3200);
}
async function request(path, options={}) {
  const r = await fetch(url(path), {cache:"no-store", ...options});
  const result = await r.json();
  if (!r.ok) throw new Error(typeof result.detail === "string" ? result.detail : "请求未完成，请检查输入后重试");
  return result;
}
function navigate(name, scroll=true) {
  if (!data || busy) return;
  page = name;
  for (const n of ["board","check","history"]) $("#"+n).hidden = n !== name;
  $$("[data-page]").forEach(btn => btn.setAttribute("aria-current", btn.dataset.page === page ? "page" : "false"));
  if (page === "history") loadHistory();
  if (page === "check") renderPicker();
  if (scroll) window.scrollTo(0,0);
}
function summary() {
  const s = data.summary;
  $("#percent").textContent = s.completion_rate;
  $("#arc").setAttribute("stroke-dasharray", s.completion_rate + " 100");
  $("#stats").innerHTML = states.map(k => `<button data-filter="${k}" class="${k}">
    <span>${icon(k)}${labels[k]}</span><strong>${s[k]}</strong><small>个点位</small></button>`).join("");
  $("#filters").innerHTML = Object.keys(labels).map(k => `<button data-filter="${k}">${labels[k]}<b>${k==="all"?s.total:s[k]}</b></button>`).join("");
}
// Coordinates on the 1344 × 756 original. The purple bay is 08 per the legend.
const plan = {
  P01:[133,600,"主入口"], P02:[319,532,"主舞台"], P03:[173,522,"签到台"],
  P04:[210,600,"打卡装置"], P05:[169,666,"休息区"], P06:[319,679,"展位"],
  P07:[426,600,"互动区"], P08:[486,600,"媒体墙"], P09:[450,684,"音控台"], P10:[487,684,"导视牌"]
};
const tip = $("#pin-tip");
function renderVenue() {
  tip.hidden = true;
  for (const selector of ["#pins","#shortcuts"]) {
    const onMap = selector === "#pins";
    $(selector).innerHTML = data.points.map(p => {
      const [x,y,name] = plan[p.id];
      const position = onMap ? `style="left:${x/1344*100}%;top:${y/756*100}%"` : "";
      const action = p.status==="missing" ? "data-pick" : "data-detail";
      return `<button class="anchor ${p.status}" data-anchor="${p.id}" ${action}="${p.id}" ${position}
        aria-label="${p.id} ${esc(p.name)}，${labels[p.status]}"><b>${p.id}</b>${onMap?"":`<span>${name}</span>`}</button>`;
    }).join("");
  }
}
function previewAnchor(e) {
  const btn = e.target.closest("[data-anchor]");
  if (!btn || e.pointerType==="touch") return;
  const p = data.points.find(item=>item.id===btn.dataset.anchor);
  tip.innerHTML = `<img src="${p.thumbnail || p.reference}" alt=""><strong>${p.id} · ${esc(p.name)}</strong>
    <span>${labels[p.status]} · ${p.thumbnail ? "查看对比" : "参照图 / 去打卡"}</span>`;
  tip.hidden = false;
  const r = btn.getBoundingClientRect();
  tip.style.left = Math.max(8,Math.min(innerWidth-tip.offsetWidth-8,r.left+r.width/2-tip.offsetWidth/2))+"px";
  tip.style.top = (r.top>tip.offsetHeight+54 ? r.top-tip.offsetHeight-10 : r.bottom+10)+"px";
}
const venue = $(".venue");
for (const event of ["pointerover","focusin"]) venue.addEventListener(event,previewAnchor);
for (const event of ["pointerout","focusout","click"]) venue.addEventListener(event,()=>tip.hidden=true);
window.addEventListener("scroll",()=>tip.hidden=true,{passive:true});

function row(p, history=false) {
  const missing = p.status === "missing";
  const message = missing ? "等待上传现场照" : p.difference.split(/[，；]/)[0];
  return `<div class="row ${p.status}" data-detail="${history?"r"+p.record_id:p.id}">
    <div class="identity"><span class="code">${p.id}</span><div><strong>${esc(p.name)}</strong><span>${esc(p.zone)}</span></div></div>
    <div class="shot">${missing ? `<span class="noimage" aria-label="暂无现场照">${icon("image")}</span>` :
      `<button data-zoom="${p.photo}" aria-label="放大 ${p.id} ${p.source}"><img src="${p.thumbnail}" alt="${p.id} ${p.source}"></button>`}</div>
    <div>${badge(p)}</div>
    <div class="result" title="${esc(p.difference)}">${esc(message)}</div>
    <time>${time(p)}${p.source && (history || project==="site")?`<small>${p.source}</small>`:""}</time>
    <button class="more" ${missing?`data-pick="${p.id}"`:""}>${missing?"去打卡":"查看详情"}${icon("right")}</button>
  </div>`;
}
function rows(items, history=false) {
  if (!items.length) return `<div class="empty">${icon("search")}${history?"暂时没有打卡记录":"没有符合条件的点位"}<button class="textbtn" ${history?'data-page="check"':"data-clear"}>${history?"前往打卡":"清除筛选"}</button></div>`;
  return `<div class="columns"><span>施工点位</span><span>现场照片</span><span>验收状态</span><span>对照结果</span><span>${history?"提交时间":"最近打卡"}</span><span>操作</span></div>` + items.map(p=>row(p,history)).join("");
}
function renderPoints() {
  const q = $("#search").value.trim().toLowerCase();
  const points = data.points.filter(p => (active==="all" || active===p.status) && (p.id + p.name + p.zone).toLowerCase().includes(q));
  $$("[data-filter]").forEach(btn => btn.setAttribute("aria-pressed", String(active===btn.dataset.filter)));
  $$("[data-view]").forEach(btn => btn.setAttribute("aria-pressed", String(layout===btn.dataset.view)));
  $("#points").className = layout;
  $("#points").innerHTML = rows(points);
}
async function loadHistory(more=false) {
  const seq = ++historyRequest;
  const filter = $("#history-filter").value;
  const args = new URLSearchParams();
  if (filter) args.set("point_id", filter);
  if (more && records.length) args.set("before", records.at(-1).record_id);
  try {
    const log = await request("history?" + args);
    if (seq !== historyRequest) return;
    records = more ? [...records,...log.items] : log.items;
    $("#log").innerHTML = rows(records,true) + (log.has_more ? '<button class="textbtn loadmore" data-more>加载更早记录</button>' : "");
  } catch { $("#log").innerHTML = '<div class="empty">记录读取失败<button class="textbtn" data-page="history">重试</button></div>'; }
}
async function refresh() {
  const seq = ++progressRequest;
  try {
    const next = await request("progress");
    if (seq !== progressRequest) return;
    $("#online").className = "live";
    $("#online").textContent = "本地在线";
    $("#alert").hidden = true;
    $("#loading").hidden = true;
    $("#updated").textContent = "更新于 " + next.as_of.slice(11,19);
    if (data && next.version === data.version) return;
    data = next;
    if (!page) {
      $$(".scope").forEach(el => el.textContent = data.project_name);
      $("#history-filter").innerHTML = '<option value="">全部点位</option>' + data.points.map(p=>`<option value="${p.id}">${p.id} ${esc(p.name)}</option>`).join("");
      navigate(phone.matches ? "check" : "board", false);
    }
    summary();
    renderVenue();
    renderPoints();
    if (page==="check") renderPicker();
    if (page==="history") loadHistory();
  } catch (err) {
    if (seq !== progressRequest) return;
    $("#online").className = "offline";
    $("#online").textContent = "连接异常";
    $("#alert").innerHTML = '未能同步进度，请检查本地服务。<button class="textbtn" data-retry>重新连接</button>';
    $("#alert").hidden = false;
    $("#loading").hidden = true;
  }
}
function renderPicker() {
  $("#picker").innerHTML = data.points.map(p => `<button data-pick="${p.id}" aria-pressed="${p.id===selected}">
     <span class="code">${p.id}</span><span>${esc(p.name)}</span><i class="${p.status}" title="${labels[p.status]}" aria-label="${labels[p.status]}">${icon(p.status)}</i>
    </button>`).join("");
  if (!selected) renderCapture();
}
function release() {
  if (pending?.file) URL.revokeObjectURL(pending.src);
  pending = null;
  for (const id of ["camera","upload"]) $("#"+id).value = "";
}
function pick(id) {
  if (busy) return;
  $("#detail").close();
  release();
  selected = id;
  if (page !== "check") navigate("check"); else renderPicker();
  renderCapture();
  if (matchMedia("(max-width: 900px)").matches) $("#capture").scrollIntoView({block:"start"});
}
function figure(src, label) {
  return `<figure>${src?`<button data-zoom="${src}" aria-label="放大${label}"><img src="${src}" alt="${label}"></button>`:`<div class="placeholder">${icon("camera")}等待现场照</div>`}<figcaption>${label}</figcaption></figure>`;
}
function renderCapture() {
  const p = current();
  $("#chosen").textContent = p ? p.id : "";
  $("#target").innerHTML = p ? `<h3>${p.name}</h3><p>${p.zone} · ${p.primary_color_name}</p>
    <div class="comparison">${figure(p.reference,"标准参照图")}${figure(pending?.src,pending?.label || "现场照片")}</div>
    <p class="hint">${p.must_check.join(" · ")}</p>` : '<div class="empty">'+icon("scan")+'请先选择施工点位</div>';
  $$(".photo-actions button,[data-sample]").forEach(b => b.disabled = !p || busy);
  $("#submit").disabled = !pending || busy;
  $("#feedback").textContent = !p ? "" : (pending?.sample ? "本次记录将标注为模拟照" : "请按参照图正面取景，主体完整入镜。");
}
function sample(type) {
  const p = current();
  if (!p || busy) return;
  release();
  pending = {sample:type, src:p[type+"_sample"], label:type==="ok"?"合格模拟照":"不符模拟照"};
  renderCapture();
}
function chooseFile(file) {
  if (!file || !selected || busy) return;
  release();
  if (file.size > 15*1024*1024) {
    renderCapture();
    $("#feedback").textContent = "照片超过 15 MB，请压缩后重试。";
    return;
  }
  pending = {file, src:URL.createObjectURL(file), label:"现场照片"};
  renderCapture();
  const preview = $("#target figure:last-child img");
  preview.onerror = () => {
    if (pending?.file !== file || busy) return;
    release();
    renderCapture();
    $("#feedback").textContent = "照片无法预览，请重新选择 JPG、PNG、WebP 或 BMP 文件。";
  };
}
async function submit() {
  if (!selected || !pending || busy) return;
  const body = new FormData();
  body.append("point_id", selected);
  if (pending.file) body.append("photo", pending.file);
  else body.append("sample", pending.sample);
  busy = true;
  $("#project").disabled = true;
  renderCapture();
  $("#submit").textContent = "正在比对效果图…";
  try {
    const result = await request("checkin", {method:"POST", body});
    release();
    selected = null;
    detail(result, true);
    await refresh();
  } catch (err) {
    toast(err instanceof TypeError ? "无法上传，请检查连接或重新选择照片" : err.message);
  } finally {
    busy = false;
    $("#project").disabled = false;
    $("#submit").innerHTML = "<em>3</em>提交打卡";
    renderPicker();
    renderCapture();
  }
}

function modal(content) {
  const dialog = $("#detail");
  dialog.innerHTML = `<button class="iconbtn" data-dismiss aria-label="关闭">${icon("close")}</button>${content}`;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function detail(p, submitted=false) {
  const m = p.metrics;
  modal(`<div class="detail-body">
    <div class="eyebrow">${submitted?"打卡已归档":"点位详情"} · ${data.project_name} · ${p.id}</div>
    <h2 id="dialog-title">${esc(p.name)} ${badge(p)}</h2>
    <p>${esc(p.zone)}　${p.created?esc(time(p)+" · "+p.source):"等待打卡"}</p>
    <div class="comparison">${figure(p.reference,"标准参照图")}${figure(p.photo,p.source==="模拟照"?"现场模拟照":"现场照片")}</div>
    <div class="assessment ${p.status}"><strong>${esc(p.difference)}</strong>
      ${p.suggestion?`<p>${esc(p.suggestion)}</p>`:""}
      ${p.manager_tip?`<p>负责人提醒 · ${esc(p.manager_tip)}</p>`:""}
    </div>
    ${m?`<details><summary>查看比对指标</summary><dl>${Object.entries({"色相直方图相关性":m.hist_corr,"主色区 ΔE":m.delta_e,"结构相似度":m.ssim,"边缘密度比":m.edge_ratio,"偏斜角度":m.tilt_deg+"°","变化区域":m.changed_pct+"%"}).map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl></details>`:""}
    <h3>现场复核清单</h3>
    <p>${p.dimensions} · ${p.primary_color_name}</p>
    <ul>${p.must_check.map(t=>`<li>${esc(t)}</li>`).join("")}</ul>
    <p class="fine">图像对照仅供复查。结构、用电及通道安全须由现场人员确认。</p>
    </div>
    <div class="dialog-actions">
      <button class="btn" ${submitted?'data-page="board"':`data-log="${p.id}"`}>${submitted?"查看总览":"打卡记录"}</button>
      <button class="btn primary" ${submitted && p.status==="completed" ? 'data-next' : `data-pick="${p.id}"`}>${icon("camera")}${submitted && p.status==="completed"?"继续打卡":p.created?"重新打卡":"去打卡"}</button>
    </div>`);
}
async function copyReport() {
  try {
    const {text} = await request("report");
    let copied = false;
    try {
      await navigator.clipboard.writeText(text);
      copied = true;
    } catch {
      const temp = document.createElement("textarea");
      temp.value = text;
      temp.style.cssText = "position:fixed;top:0;opacity:0";
      document.body.append(temp);
      temp.select();
      try { copied = document.execCommand("copy"); } catch {}
      temp.remove();
    }
    if (copied) toast("已复制微信汇报，仅含文字");
    else {
      modal(`<div class="detail-body"><h2 id="dialog-title">请长按复制微信汇报</h2><textarea readonly>${esc(text)}</textarea></div>`);
      $("#detail textarea").select();
    }
  } catch { toast("汇报读取失败，请检查连接"); }
}
document.addEventListener("click", e => {
  const el = e.target.closest("button, a, [data-detail]");
  if (!e.target.closest(".exports") || e.target.closest("a")) menu(false);
  if (e.target.matches("dialog") && e.target.id==="zoom") e.target.close();
  if (!el) return;
  const a = el.dataset;
  if ("dismiss" in a) el.closest("dialog").close();
  else if (a.zoom) {
    $("#zoom img").src = a.zoom;
    $("#zoom").showModal();
  }
  else if (a.page) { $("#detail").close(); navigate(a.page); }
  else if (a.pick) pick(a.pick);
  else if (a.sample) sample(a.sample);
  else if ("next" in a) { $("#detail").close(); navigate("check"); }
  else if (a.log) { $("#detail").close(); $("#history-filter").value=a.log; navigate("history"); }
  else if ("more" in a) loadHistory(true);
  else if ("retry" in a) refresh();
  else if (a.filter || "clear" in a) {
    if ("clear" in a) $("#search").value="";
    active=a.filter || "all";
    renderPoints();
  }
  else if (a.view) { layout=a.view; renderPoints(); }
  else {
    const id = el.closest("[data-detail]")?.dataset.detail;
    if (id) {
      const item = id.startsWith("r") ? records.find(p=>"r"+p.record_id===id) : data.points.find(p=>p.id===id);
      if (item) detail(item);
    }
  }
});
$("#search").addEventListener("input", renderPoints);
$("#history-filter").onchange = () => loadHistory();
$("#project").onchange = e => {
  if (pending && !confirm("切换项目会放弃当前未提交的照片。继续切换？")) {
    e.target.value = project;
    return;
  }
  localStorage.setItem("saig28:project", e.target.value);
  location.reload();
};
$("#export").onclick = () => menu($("#options").hidden);
document.addEventListener("keydown", e => { if (e.key==="Escape") menu(false); });
for (const fmt of ["html","csv"]) $("#"+fmt).href = url("export/"+fmt);
$("#copy").onclick = copyReport;
$("#take").onclick = () => $("#camera").click();
$("#browse").onclick = () => $("#upload").click();
for (const k of ["camera","upload"]) $("#"+k).onchange = e => chooseFile(e.target.files[0]);
$("#submit").onclick = submit;
refresh();
setInterval(() => { if (!document.hidden && !busy) refresh(); }, 6000);
document.addEventListener("visibilitychange", () => { if (!document.hidden && !busy) refresh(); });
