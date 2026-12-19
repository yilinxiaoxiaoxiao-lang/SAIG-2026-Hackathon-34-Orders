"use strict";
const $ = (q, root=document) => root.querySelector(q);
const $$ = (q, root=document) => [...root.querySelectorAll(q)];
const el = (tag, cls="", text="") => {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
};
const icon = id => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(node.namespaceURI,"use");
  use.setAttribute("href","#"+id);
  node.setAttribute("aria-hidden","true");
  node.append(use);
  return node;
};
const gallery = $("#gallery"), detail = $("#detail"), editor = $("#editor"), form = $("#edit-form");
let catalog, filter="all", current, generating=false, timer;
const label = {poster:"门店海报", menu:"堂食菜单", social:"小红书图文"};
const file = (name, download=false) => "/outputs/"+name+"?v="+catalog.version+(download?"&download=true":"");
function action(text, symbol, cls="outline", url) {
  const node = el(url?"a":"button","btn "+cls);
  if (url) {node.href=url;node.download="";}
  if (symbol) node.append(icon(symbol));
  node.append(text);
  return node;
}
function tell(message) {
  const n = $("#toast");
  n.textContent = message;
  n.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(()=>n.hidden=true,3900);
}
async function api(path, data) {
  const response = await fetch("/api/"+path, data ? {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)
  } : {cache:"no-store"});
  const result = await response.json();
  if (!response.ok) throw Error(result.detail || "读取失败，请重试");
  return result;
}
function decorate() {
  const target = $(".ornament");
  for (let i=0; i<22; i++) {
    const p = document.createElementNS(target.namespaceURI,"path");
    const y=2.85*i;
    p.setAttribute("d","M-18 "+(137+y*1.84)+" C65 "+(149+y*1.05)+" 52 "+(248+y*1.24)+" 193 "+(261+y*1.14)+" S373 "+(201+y*1.5)+" 467 "+(213+y*.81)+" S625 "+(307-y*1.18)+" 744 "+(124+y*1.3));
    target.append(p);
  }
}
function render() {
  const items = catalog.items.filter(item=>filter==="all" || filter===item.kind);
  $("#bundle").href="/api/download?version="+catalog.version;
  $("#bundle").title="下载全部印刷件与小红书图文 · "+(catalog.archive_size/1048576).toFixed(1)+" MB";
  gallery.replaceChildren();
  items.forEach((item,idx)=>{
    const social = item.kind==="social";
    const article = el("article","card "+item.kind);
    const cover = el("button","cover");
    cover.setAttribute("aria-label","预览"+item.title);
    const img=el("img");
    img.alt=item.title + (social?" · 封面图":" · A2 竖版");
    img.src=file(item.preview);
    img.loading=idx<3?"eager":"lazy";
    cover.append(img);
    if (social) {
      const count=el("span","counter");
      count.append(icon("layers"),"2");
      cover.append(count);
    }
    const hover = el("span","hover-preview");
    const expand = el("span");
    expand.append(icon("expand"),"查看详情");
    hover.append(expand);
    cover.append(hover);
    const caption=el("div","caption");
    const name=el("button","name");
    const meta=el("small","",social?"小红书图文 · 2 张":label[item.kind]+" · A2");
    meta.append(el("span","formats",social?" · 3:4":" · PDF / PNG"));
    name.append(el("b","",item.title),meta);
    const shortcut=el(social?"button":"a","icon");
    shortcut.title = social?"查看并复制文案":"下载印刷 PDF";
    shortcut.setAttribute("aria-label",shortcut.title+" · "+item.title);
    shortcut.append(icon(social?"copy":"download"));
    if (social) shortcut.onclick=()=>openDetail(item);
    else {shortcut.href=file(item.pdf,true);shortcut.download="";}
    cover.onclick=name.onclick=()=>openDetail(item);
    caption.append(name,shortcut);
    article.append(cover,caption);
    gallery.append(article);
  });
}
$$("[data-filter]").forEach(button=>button.onclick=()=>{
  filter=button.dataset.filter;
  $$("[data-filter]").forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
  if (catalog) render();
});
$$("[data-mode]").forEach(button=>button.onclick=()=>{
  gallery.classList.toggle("list",button.dataset.mode==="list");
  $$("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
});
$$(".close").forEach(button=>button.onclick=()=>button.closest("dialog").close());
$$("dialog").forEach(dialog=>{
  dialog.addEventListener("click",e=>{
    if(e.target!==dialog || generating) return;
    const box=dialog.getBoundingClientRect();
    if (e.clientX<box.left || e.clientX>box.right || e.clientY<box.top || e.clientY>box.bottom) dialog.close();
  });
});
function choosePage(page) {
  const img=$("#full-image");
  img.src=file(page ? current.inside : current.preview);
  img.alt=current.title+(current.story ? page?" · 正文图":" · 封面图":" · 印刷预览");
  $$("[data-page]").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.page)===page)));
}
$$("[data-page]").forEach(b=>b.onclick=()=>choosePage(Number(b.dataset.page)));
async function copyText(text,button) {
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(text);
    else {
      const temp=el("textarea");
      temp.value=text;
      detail.append(temp);
      temp.select();
      const success=document.execCommand("copy");
      temp.remove();
      if (!success) throw Error();
    }
    button.replaceChildren(icon("ok"),"已复制完整文案");
    setTimeout(()=>button.replaceChildren(icon("copy"),"复制完整文案"),2200);
  } catch {
    const range=document.createRange();
    range.selectNodeContents($("#info .copy"));
    const selection=getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    button.textContent="已选中，请手动复制";
  }
}
function openDetail(item) {
  current=item;
  $("#item-title").textContent=item.title;
  const info=$("#info");
  info.replaceChildren();
  $(".page-tabs").hidden=!item.story;
  choosePage(0);
  if (item.story) {
    const copy=action("复制完整文案","copy","primary");
    copy.onclick=()=>copyText(item.story.copy,copy);
    const downloads=el("div","actions");
    downloads.append(action("封面 PNG","download","outline",file(item.image,true)),
                     action("正文 PNG","download","outline",file(item.body,true)));
    info.append(el("h3","","发布文案"),el("div","copy",item.story.copy),copy,downloads);
  } else {
    const specs=el("dl");
    for (const [k,v] of [["类型",label[item.kind]],["成品尺寸","A2 · 420 × 594 mm"],["图像像素","4961 × 7016 px"],["印刷规格","300 DPI · sRGB"]]) {
      const pair=el("div");
      pair.append(el("dt","",k),el("dd","",v));
      specs.append(pair);
    }
    const edit=action("编辑文案与价格","edit");
    edit.onclick=()=>{detail.close();editSettings();};
    const downloads=el("div","actions");
    downloads.append(action("印刷 PDF","download","primary",file(item.pdf,true)),
                     action("高清 PNG","download","outline",file(item.image,true)));
    info.append(el("h3","","印刷规格"),specs,downloads,edit,
      el("p","sub","配图为 AI 辅助生成示意图。初始价格为示例，印前请核价并打样。文件按成品尺寸排版，无出血。"));
  }
  detail.showModal();
  detail.scrollTop=0;
  info.scrollTop=0;
}
function fill(settings) {
  for (const [key,value] of Object.entries(settings)) form.elements.namedItem(key).value=value;
  $("#edit-status").textContent="";
}
function editSettings() {
  if(!catalog) return tell("物料尚未就绪，请稍后重试");
  fill(catalog.settings);
  editor.showModal();
  editor.scrollTop=0;
}
$("#customize").onclick=editSettings;
$("#restore").onclick=()=>fill(catalog.defaults);
editor.addEventListener("cancel",e=>{if (generating)e.preventDefault();});
form.onsubmit=async e=>{
  e.preventDefault();
  if (generating) return;
  const settings=Object.fromEntries(new FormData(form));
  const message=$("#edit-status");
  generating=true;
  $$("button,input",form).forEach(n=>n.disabled=true);
  $("#generate").textContent="正在生成…";
  message.replaceChildren(el("span","spinner"),"正在检查文案、排版并打包，请稍候。");
  try {
    catalog=await api("generate",{settings,version:catalog.version});
    render();
    editor.close();
    tell("物料已更新，整套下载包已同步。");
  } catch(err) {
    message.textContent=err.message;
    message.scrollIntoView({block:"nearest"});
  } finally {
    generating=false;
    $$("button,input",form).forEach(n=>n.disabled=false);
    $("#generate").textContent="保存并重新生成";
  }
};
$("#check").onclick=async()=>{
  const audit=$("#audit");
  $("#report").showModal();
  audit.replaceChildren(el("span","spinner")," 正在核验印刷文件、角标、元数据与文案…");
  $("#check").disabled=true;
  try{
    const result=await api("check");
    const heading=el("h3",result.ok?"":"bad");
    heading.append(icon(result.ok?"ok":"shield"),result.ok?"全部检查通过":"需要复核");
    const list=el("ul");
    result.checks.forEach(text=>{
      const li=el("li");
      if (result.ok) li.append(icon("ok"));
      li.append(text);
      list.append(li);
    });
    audit.replaceChildren(heading,list,el("p","sub","检查范围为当前交付文件与内置词库。门店售价、菜品供应和发布内容仍需人工确认。"));
  }catch(err){audit.textContent=err.message;}
  finally{$("#check").disabled=false;}
};
decorate();
api("catalog").then(data=>{catalog=data;render();}).catch(()=>{
  const retry=action("重新加载",null);
  retry.onclick=()=>location.reload();
  gallery.replaceChildren(el("p","loading","物料暂时无法读取，请检查本地服务。"),retry);
});
