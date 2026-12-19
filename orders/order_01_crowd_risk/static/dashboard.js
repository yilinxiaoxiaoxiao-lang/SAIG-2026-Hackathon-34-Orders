'use strict';
const $ = id => document.getElementById(id);
const projectUrl=port=>location.protocol+'//'+location.hostname+':'+port+'/';
const board=projectUrl(8010);
const switcher=$('switch');
for(let i=1;i<=10;i++){
  switcher.add(new Option('T01 · #'+String(i).padStart(2,'0')+(i===1?'（当前）':''),8000+i));
}
switcher.onchange=()=>{
  const port=switcher.value;
  switcher.value='';
  if(port && port!==location.port)location.href=projectUrl(port);
};
$('board').href=board;
const imagePath=item=>'/api/'+(item.real?'real-demos':'samples')+'/'+item.id+'/image';
const names = 'ABCD';
const levels = ['蓝色','黄色','橙色','红色'];
const palette = ['#62acff','#f7d456','#ff9e50','#ff7882'];
const icons = {
  shield:'M12 22s8-3 8-11V5l-8-3-8 3v6c0 8 8 11 8 11 M8 12l3 3 5-6',
  pin:'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  history:'M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v5l4 2',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2 M12 17h.01',
  upload:'M4 15v4q0 2 2 2h12q2 0 2-2v-4 M12 16V3 M7 8l5-5 5 5',
  focus:'M8 3H5a2 2 0 0 0-2 2v3 M16 3h3a2 2 0 0 1 2 2v3 M8 21H5a2 2 0 0 1-2-2v-3 M16 21h3a2 2 0 0 0 2-2v-3 M3 12h18 M8 8h8 M8 16h8',
  polygon:'M6 5l11 2 M19 9l-3 9 M14 20 5 17 M3 15l1-8 M2 3h4v4H2z M17 5h4v4h-4z M14 18h4v4h-4z M1 15h4v4H1z',
  line:'M6 18 18 6 M2 16h5v5H2z M17 3h5v5h-5z',
  reset:'M4 4v6h6 M4 10a8.5 8.5 0 1 1 1 7',
  expand:'M3 9V3h6 M15 3h6v6 M3 15v6h6 M21 15v6h-6',
  bolt:'m14 2-11 12h8l-1 8 11-13h-8z',
  reverse:'M3 7h18l-5-5 M21 17H3l5 5',
  pulse:'M2 12h5l3-9 4 18 3-9h5',
  sliders:'M3 6h3m4 0h11M3 12h11m4 0h3M3 18h5m4 0h9M10 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M18 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M12 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  alert:'M10.3 4a2 2 0 0 1 3.4 0l8 14a2 2 0 0 1-1.7 3H4a2 2 0 0 1-1.7-3z M12 9v5 M12 17h.01',
  in:'M5 5l14 14M6 19h13V6',
  out:'M5 19 19 5 M6 5h13v13',
  user:'M15 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M3 21v-2a5 5 0 0 1 5-5h4 M14 18l3 3 5-6',
  trend:'M3 4v16h18 M6 15l5-6 4 3 6-8',
  layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5',
  check:'M5 12l5 5 9-10', x:'m6 6 12 12M18 6 6 18',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2'
};
const icon = key => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[key]}"/></svg>`;
function drawIcons(root=document) {
  root.querySelectorAll('[data-icon]').forEach(i=>i.innerHTML=icon(i.dataset.icon));
}
drawIcons();
const copy = obj => structuredClone(obj);
const canvas=$('scene'), ctx=canvas.getContext('2d'), modal=$('modal');
let samples=[], defaults, state, active=0, busy=false, revision=0, pending=false;
let mode='', draft=[], cursor=null, drag=null, timer, transform;
let scaleSettings={};
function message(text) {
  if(modal.open){
    let box=$('error');
    if(!box){box=document.createElement('p');box.className='error';box.id='error';$('body').append(box)}
    box.textContent=text;
    return;
  }
  clearTimeout(timer);
  ($('viewer')===document.fullscreenElement?$('viewer'):document.body).append($('toast'));
  $('toast').textContent=text;
  $('toast').hidden=false;
  timer=setTimeout(()=>$('toast').hidden=true,3600);
}
function openPanel(title,tpl){
  playback(false);
  $('modalTitle').textContent=title;
  $('body').replaceChildren();
  if(tpl) $('body').append($(tpl+'Tpl').content.cloneNode(true));
  drawIcons($('body'));
  modal.showModal();
  modal.scrollTop=0;
}
$('close').onclick=()=>modal.close();
$('guide').onclick=()=>openPanel('使用说明','guide');
const jsonPost=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
async function api(url,options={}) {
  const r=await fetch('/api/'+url,options), data=await r.json();
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:(data.detail?.[0]?.msg || '无法完成本地分析'));
  return data;
}
async function bitmap(src){
  const im=new Image();
  im.src=src;
  await im.decode();
  return im;
}
function setBusy(value,info='正在本地分析…'){
  busy=value;
  $('busy').hidden=!value;
  $('busy').textContent=info;
  for(const id of ['draw','gate','reset','reverse','settings','review','import']) $(id).disabled=value||!state;
  document.querySelectorAll('.samples button').forEach(b=>b.disabled=value);
  verifyControls();
}
function tick(){$('clock').textContent=new Date().toLocaleTimeString('zh-CN',{hour12:false})}
tick();setInterval(tick,1000);
async function status(){
  try{await api('health');$('health').className='online';$('health').textContent='服务在线'}
  catch{$('health').className='';$('health').textContent='连接中断'}
}
async function loadScene(item, files=[], area=null, interval=2, sample=null){
  if(busy)return;
  if(!sample)playback(false);
  stopEditing();
  original(false);
  setBusy(true);
  ++revision;
  pending=false;
  try{
    if(sample){
      const response=await fetch('/api/'+'verify-pack/'+sample.file);
      if(!response.ok)throw Error('验真图片读取失败');
      files=[new File([await response.blob()],sample.file,{type:'image/jpeg'})];
    }
    const frames=[];
    let result, size;
    for(let j=0;j<Math.max(files.length,1);j++){
      const form=new FormData();
      if(files.length){
        $('busy').textContent=`正在本地分析 ${j+1} / ${files.length}…`;
        form.append('file',files[j]);
        form.append('options', JSON.stringify({image_area:area, interval}));
      }else form.append('scene',item.id);
      result=await api('analyze',{method:'POST',body:form});
      if(size && (size[0]!==result.width||size[1]!==result.height))throw Error('序列图片尺寸不一致，请重新选择');
      size=[result.width,result.height];
      frames.push(...result.previous_points,result.points);
    }
    const [photo,map]=await Promise.all([
      bitmap(item?imagePath(item):'data:image/jpeg;base64,'+result.preview_jpeg),
      bitmap('data:image/png;base64,'+result.heatmap_png)
    ]);
    const selection=result.selection;
    const unit=result.unit;
    selection.thresholds=copy(scaleSettings[unit]||defaults);
    const obs={...selection,width:result.width,height:result.height,frames};
    const data=await api('evaluate',jsonPost(obs));
    state={item,photo,map,obs,boxes:result.boxes,original:copy(selection),data,ms:result.elapsed_ms};
    active=0;
    $('site').textContent=item?item.site:'本地图片';
    $('engine').textContent=result.engine==='HOG'?'HOG 模板 · 离线':'YOLO11n ONNX · 离线';
    $('tag').textContent=item?.real?item.title+' · 模拟实景':item?'模拟场景':frames.length>1?`图片序列 · ${frames.length} 张`:'单张图片';
    $('speed').textContent=`${result.tiled?'2×2 切块 · ':''}${Math.round(result.elapsed_ms)} ms`;
    $('speed').parentElement.title=files.length>1?'最后一帧的识别耗时':'本机分析耗时，含热力图';
    document.querySelectorAll('#samples button').forEach(b=>{
      b.classList.toggle('on',b.dataset.id===item?.id);
      b.setAttribute('aria-pressed',String(b.classList.contains('on')));
    });
    if(sample){
      $('site').textContent='真图验真 #'+numberOf(sample);
      $('tag').textContent=sample.origin;
      if(current<0){
        $('heat').checked=$('dots').checked=true;
        $('opacity').disabled=$('key').hidden=false;
      }
    }else if(current>=0){
      current=-1;
      $('strip').querySelector('[aria-current]')?.removeAttribute('aria-current');
      $('compare').textContent='选择图片或自动轮播，实测全图人数';
    }
    display();
    return result;
  }catch(err){message(err.message)}
  finally{setBusy(false)}
}
async function recalc(change){
  const rev=++revision;
  const obs={...state.obs,...change};
  pending=true;
  $('review').disabled=true;
  try{
    const data=await api('evaluate',jsonPost(obs));
    if(rev!==revision)return false;
    state.obs=obs;
    state.data=data;
    display();
    return true;
  }catch(err){
    if(rev===revision){message(err.message);paint()}
    return false;
  }finally{
    if(rev===revision){pending=false;$('review').disabled=false}
  }
}
function display(){
  const {obs,data}=state, zone=data.zones[active], flux=data.flow;
  $('count').textContent=zone.count;
  $('density').textContent=zone.density.toFixed(2);
  $('density').title=`选区面积 ${zone.area.toFixed(2)} ${data.unit.split('/')[1]}`;
  $('unit').textContent=data.unit;
  $('risk').style.setProperty('--risk-color',palette[zone.level]);
  $('risk').querySelector('span').textContent=zone.label+'预警';
  const limits=[0,...obs.thresholds];
  limits.push(2*limits[3]-limits[2]);
  const ratio=(zone.density-limits[zone.level])/(limits[zone.level+1]-limits[zone.level]);
  $('pointer').style.left=`calc(${25*(zone.level+Math.min(.98,ratio))}% - 2px)`;
  const ticks=document.querySelectorAll('.ticks span');
  obs.thresholds.forEach((v,i)=>ticks[i+1].textContent=String(v));
  $('enter').textContent=flux.entered??'—';
  $('exit').textContent=flux.exited??'—';
  $('flowHint').textContent=obs.frames.length===1?'单图无法判断进出':!obs.line?'请划计数线':`${obs.frames.length} 帧过线统计`;
  $('reverse').hidden=!obs.line;
  $('crossLayer').hidden=!flux.available;
  $('tabs').hidden=data.zones.length<2;
  $('tabs').replaceChildren();
  data.zones.forEach((z,i)=>{
    const b=document.createElement('button');
    b.textContent=`${names[i]} 区 · ${z.count} 人`;
    b.style.color=palette[z.level];
    b.classList.toggle('on',active===i);
    b.onclick=()=>{stopEditing();active=i;display()};
    $('tabs').append(b);
  });
  paint();
  plot();
}
function plot(){
  if(!state)return;
  const z=state.data.zones[active], trend=z.trend;
  const graph=$('plot'), w=graph.clientWidth,h=graph.clientHeight;
  if(!w||!h)return;
  const {observed,future}=trend, points=[...observed,...future];
  const first=observed[0].minute;
  const axis=-first/(10-first);
  const vals=points.map(d=>d.count);
  const delta=Math.max(...vals)-Math.min(...vals);
  const step=Math.max(1,Math.ceil(Math.max(3,delta*1.12)/3/(delta>20?5:1))*(delta>20?5:1));
  const low=Math.max(0,Math.floor((Math.min(...vals)-step*.22)/step)*step);
  const divisions=Math.max(3,Math.ceil((Math.max(...vals)+1-low)/step));
  const high=low+divisions*step;
  const left=String(high).length*7+10, bottom=h-23, right=w-17, top=12;
  const x=m=>left+(right-left)*(m<0?axis*(1-m/first):axis+(1-axis)*m/10);
  const y=n=>top+(bottom-top)*(high-n)/(high-low);
  const coords=d=>`${x(d.minute)},${y(d.count)}`;
  const path=arr=>arr.map(coords).join(' ');
  const pastColor='#4b9dff',futureColor='#44e6e3';
  let chart=`<defs><linearGradient id="wash" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#349bff" stop-opacity=".28"/><stop offset="1" stop-color="#349bff" stop-opacity=".015"/></linearGradient></defs>`;
  for(let i=0;i<=divisions;i++){
    const v=low+i*step;
    chart+=`<path d="M${left} ${y(v)}H${right}" stroke="#2d415d" stroke-dasharray="3 4"/><text x="${left-8}" y="${y(v)+4}" text-anchor="end">${v}</text>`;
  }
  const now=x(0);
  chart+=`<polygon points="${left},${bottom} ${path(points)} ${right},${bottom}" fill="url(#wash)"/>
    <line x1="${now}" x2="${now}" y1="4" y2="${bottom}" stroke="#6685ae" stroke-dasharray="3 3"/>
    <polyline points="${path(observed)}" fill="none" stroke="${pastColor}" stroke-linejoin="round" stroke-width="2.6"/>
    <polyline points="${path([observed.at(-1),...future])}" stroke="${futureColor}" fill="none" stroke-dasharray="6 4" stroke-width="2.3"/>`;
  let last=-100;
  for(const point of points){
    const m=point.minute, col=m<=0?pastColor:futureColor, xpos=x(m);
    const label=m===0?'现在':(m>0?'+':'')+Number(m.toFixed(2));
    chart+=`<circle cx="${xpos}" cy="${y(point.count)}" r="${m===0?4.5:3}" fill="${m===0?col:'#112039'}" stroke="${m===0?'#e9faff':col}" stroke-width="1.8"/>`;
    if(m===0 || (xpos-last>34 && (m>0 || now-xpos>34) && (m===10||right-xpos>34)) || m===10){
      chart+=`<text x="${xpos}" y="${h-4}" text-anchor="middle">${label}${m===10?'分':''}</text>`;
      last=xpos;
    }
  }
  graph.innerHTML=chart;
  graph.setAttribute('aria-label',points.map(d=>`${d.minute} 分钟 ${d.count} 人`).join('，'));
  graph.onpointermove=e=>{
    const px=e.clientX-graph.getBoundingClientRect().left;
    const p=points.reduce((a,b)=>Math.abs(x(a.minute)-px)<Math.abs(x(b.minute)-px)?a:b);
    $('tooltip').textContent=`${p.minute?Math.abs(p.minute).toFixed(2).replace(/\.?0+$/,'')+' 分钟'+(p.minute>0?'后':'前'):'当前'} · ${p.count} 人`;
    $('tooltip').style.left=Math.max(0,Math.min(w-145,x(p.minute)-55))+'px';
    $('tooltip').hidden=false;
  };
  graph.onpointerleave=()=>$('tooltip').hidden=true;
  $('past').textContent=trend.baseline?'当前人数':state.obs.history.length?'模拟历史':'序列人数';
  $('predicted').textContent=trend.baseline?'持平基线':'预测人数';
  let summary=trend.baseline?'单张图片无历史，按当前人数持平展示':z.level===3?'当前已达红色阈值，请人工复核':
    trend.eta?`预计 <b style="color:${palette[z.level+1]}">${trend.eta} 分钟</b>后触及${levels[z.level+1]}阈值（${trend.next_count} 人）`:
    `未来 10 分钟内预计未触及${levels[z.level+1]}阈值`;
  $('eta').innerHTML=`<i>${icon('clock')}</i><span>${summary}</span>`;
}

function paint(){
  if(!state)return;
  const {obs,photo,map,data}=state;
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const dpr=window.devicePixelRatio||1;
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
    canvas.width=Math.round(w*dpr);
    canvas.height=Math.round(h*dpr);
  }
  const k=Math.min(w/obs.width,h/obs.height), ox=(w-obs.width*k)/2,oy=(h-obs.height*k)/2;
  transform={k,ox,oy};
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,w,h);
  const project=([x,y])=>[ox+x*k,oy+y*k];
  ctx.drawImage(photo,ox,oy,obs.width*k,obs.height*k);
  if($('privacy').checked){
    ctx.save();
    ctx.beginPath();
    ctx.rect(ox,oy,obs.width*k,obs.height*k/4);
    ctx.clip();
    ctx.filter='blur(12px)';
    ctx.drawImage(photo,ox,oy,obs.width*k,obs.height*k);
    ctx.restore();
  }
  if($('original').getAttribute('aria-pressed')==='true')return;
  if($('heat').checked){
    ctx.globalAlpha=Number($('opacity').value)/100;
    ctx.drawImage(map,ox,oy,obs.width*k,obs.height*k);
    ctx.globalAlpha=1;
  }
  function circle(x,y,r,fill,stroke,width=1.5){
    ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
    ctx.fillStyle=fill;ctx.fill();
    ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.stroke();
  }
  function label(text,left,top,color){
    const small=w<540;
    ctx.font=`600 ${small?11:13}px "Segoe UI","Microsoft YaHei",sans-serif`;
    const tw=ctx.measureText(text).width+19,th=small?22:27;
    const x=Math.max(4,Math.min(left,w-tw-4)),y=Math.max(4,Math.min(top,h-th-4));
    ctx.beginPath();ctx.roundRect(x,y,tw,th,5);
    ctx.fillStyle='rgba(5,24,42,.9)';ctx.fill();
    ctx.strokeStyle=color;ctx.lineWidth=1;ctx.stroke();
    ctx.fillStyle=color;ctx.textBaseline='middle';ctx.fillText(text,x+9,y+th/2+.5);
  }
  function edge(vertices,color,close,dashed=false){
    ctx.beginPath();
    vertices.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
    if(close)ctx.closePath();
    ctx.lineJoin='round';
    if(dashed)ctx.setLineDash([8,5]);
    ctx.lineWidth=3.6;ctx.strokeStyle='#05203d88';ctx.stroke();
    ctx.lineWidth=2;ctx.strokeStyle=color;ctx.stroke();
    ctx.setLineDash([]);
  }
  if($('dots').checked){
    ctx.strokeStyle='#69ffffdb';
    ctx.lineWidth=1.2;
    for(const [x,y,r,b] of state.boxes)ctx.strokeRect(...project([x,y]),(r-x)*k,(b-y)*k);
    obs.frames.at(-1).forEach(p=>circle(...project(p),Math.max(2.3,3.5*k),'#18e7ec','#fff',1.1));
  }
  obs.regions.forEach((zone,i)=>{
    if(mode==='draw'&&i===active)return;
    const temp=drag?.type==='regions'&&drag.zone===i?drag.temp:zone;
    const v=temp.map(project);
    const color=i===active?'#37f5f3':'#ffffff';
    edge(v,color,true);
    v.forEach(([x,y])=>circle(x,y,w<540?3:4.5,'#082a45',color,2));
    const [x,y]=v[0];
    const atTop=v.reduce((a,b)=>a[1]<b[1]?a:b);
    const anchor=atTop[1]<55?[x+12,y+10]:[x-12,y-(w<540?33:41)];
    label(`${names[i]}区 · ${data.zones[i].count} 人`,...anchor,color);
  });
  if(obs.line&&mode!=='gate'){
    const [a,b]=(drag?.type==='line'?drag.temp:obs.line).map(project);
    const color='#ffdf63';
    edge([a,b],color,false,true);
    [a,b].forEach(([x,y])=>circle(x,y,4,'#40311a',color,2));
    const cx=(a[0]+b[0])/2,cy=(a[1]+b[1])/2;
    ctx.save();ctx.translate(cx,cy);ctx.rotate(Math.atan2(a[0]-b[0],b[1]-a[1]));
    ctx.lineCap='round';
    edge([[-16,0],[21,0]],color,false);
    edge([[12,-8],[21,0],[12,8]],color,false);
    ctx.restore();
    label('计数线',a[0]-26,a[1]-36,color);
    if($('cross').checked && !drag && data.flow.available){
      for(const [p,q,dir] of data.flow.last_crossings){
        const [px,py]=project(p),[qx,qy]=project(q);
        const length=Math.hypot(qx-px,qy-py);
        const col=dir==='in'?'#36ffcf':'#7abaff';
        const head=Math.min(7,length*.44);
        ctx.save();ctx.translate(px,py);ctx.rotate(Math.atan2(qy-py,qx-px));
        circle(0,0,3,col,'#081d38');
        edge([[0,0],[length,0]],col,false);
        edge([[length-head,-head*.72],[length,0],[length-head,head*.72]],col,false);
        ctx.restore();
      }
    }
  }
  if(mode){
    const v=draft.map(project);
    if(cursor)v.push(project(cursor));
    if(v.length>1)edge(v,'#fff',false,true);
    v.forEach(([x,y],i)=>circle(x,y,i?4:6,'#146ded','#fff',2));
  }
}
function pointer(e){
  const box=canvas.getBoundingClientRect(),{k,ox,oy}=transform;
  const x=(e.clientX-box.left-ox)/k,y=(e.clientY-box.top-oy)/k;
  return [Math.max(0,Math.min(state.obs.width-1,Math.round(x))),Math.max(0,Math.min(state.obs.height-1,Math.round(y)))];
}
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
function hit(point){
  const {regions,line}=state.obs;
  for(const [zone,vertices] of [...regions,line].entries()){
    const n=vertices?.findIndex(p=>distance(point,p)*transform.k<11);
    if(n>=0)return {type:vertices===line?'line':'regions',zone,n,temp:copy(vertices)};
  }
}
function stopEditing(){
  mode='';draft=[];cursor=null;drag=null;
  $('drawing').hidden=true;
  $('stage').classList.remove('editing');
  $('draw').classList.remove('active');$('gate').classList.remove('active');
  $('key').hidden=!$('heat').checked||$('original').getAttribute('aria-pressed')==='true';
  canvas.style.cursor='';
  paint();
}
function edit(which){
  original(false);
  if(mode===which){stopEditing();return}
  stopEditing();
  playback(false);
  mode=which;
  $(mode).classList.add('active');
  $('stage').classList.add('editing');
  $('drawing').hidden=false;$('key').hidden=true;
  $('instruction').textContent=mode==='draw'?`依次点选 ${names[active]} 区顶点，至少 3 个`:'依次点击计数线的两个端点';
  $('finish').disabled=true;
  canvas.focus({preventScroll:true});
}
function place(p){
  if(mode==='draw'&&draft.length>=3&&distance(p,draft[0])*transform.k<12){finish();return}
  if(draft.some(pt=>distance(pt,p)<2))return;
  if(draft.length>=40){message('每个选区最多 40 个顶点');return}
  draft.push(p);cursor=null;
  $('finish').disabled=draft.length<(mode==='draw'?3:2);
  if(mode==='gate'&&draft.length===2)finish();
  else paint();
}
async function changeRegion(zone,points){
  const regions=copy(state.obs.regions);
  regions[zone]=points;
  return recalc({regions,history:[]});
}
async function finish(){
  if(!mode||$('finish').disabled)return;
  const type=mode,points=copy(draft);
  stopEditing();
  if(type==='draw')await changeRegion(active,points);
  else if(await recalc({line:points})){
    message(state.obs.frames.length>1?'计数线已更新，箭头指向进入侧':'计数线已绘制，进出统计需同机位连续图片');
  }
}
canvas.onpointerdown=e=>{
  if(!state||busy||pending||e.button!==0)return;
  if($('original').getAttribute('aria-pressed')==='true')return;
  const p=pointer(e);
  if(mode){place(p);return}
  drag=hit(p);
  if(drag){
    canvas.setPointerCapture(e.pointerId);
    canvas.style.cursor='grabbing';
    e.preventDefault();
  }
};
canvas.onpointermove=e=>{
  if(!state||busy)return;
  const p=pointer(e);
  if(mode){cursor=p;paint()}
  else if(drag){drag.temp[drag.n]=p;paint()}
  else canvas.style.cursor=hit(p)?'grab':'';
};
canvas.onpointerleave=()=>{cursor=null;if(mode)paint()};
canvas.onpointerup=async e=>{
  if(!drag)return;
  const d=drag;drag=null;
  canvas.releasePointerCapture(e.pointerId);
  canvas.style.cursor='';
  if(d.type==='line')await recalc({line:d.temp});
  else if(JSON.stringify(d.temp)!==JSON.stringify(state.obs.regions[d.zone]))await changeRegion(d.zone,d.temp);
};
canvas.onpointercancel=()=>{drag=null;paint()};
canvas.onkeydown=e=>{
  if(!mode)return;
  if(e.key.startsWith('Arrow')){
    e.preventDefault();
    const {width,height}=state.obs,step=e.shiftKey?1:12;
    cursor=cursor||[Math.round(width/2),Math.round(height/2)];
    cursor[0]=Math.max(0,Math.min(width-1,cursor[0]+step*((e.key==='ArrowRight')-(e.key==='ArrowLeft'))));
    cursor[1]=Math.max(0,Math.min(height-1,cursor[1]+step*((e.key==='ArrowDown')-(e.key==='ArrowUp'))));
    paint();
  }
  if(e.key===' '&&cursor){e.preventDefault();place(cursor)}
  if(e.key==='Enter'){e.preventDefault();finish()}
};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!modal.open)stopEditing()});
$('draw').onclick=()=>edit('draw');
$('gate').onclick=()=>edit('gate');
$('cancel').onclick=stopEditing;
$('finish').onclick=finish;
$('undo').onclick=()=>{draft.pop();$('finish').disabled=draft.length<3;paint()};
$('reset').onclick=()=>{
  stopEditing();
  const {regions,line,history}=copy(state.original);
  recalc({regions,line,history});
};
$('reverse').onclick=()=>{stopEditing();recalc({line:copy(state.obs.line).reverse()})};
$('expand').onclick=async()=>{
  try{if(document.fullscreenElement)await document.exitFullscreen();else await $('viewer').requestFullscreen()}
  catch{message('此窗口不支持全屏显示')}
};
function original(on){
  $('original').setAttribute('aria-pressed',String(on));
  $('key').hidden=on||!$('heat').checked||!!mode;
  paint();
}
$('original').onclick=()=>{
  stopEditing();
  original($('original').getAttribute('aria-pressed')!=='true');
};
$('privacy').onchange=paint;
$('heat').onchange=()=>{
  original(false);
  $('key').hidden=!$('heat').checked||!!mode;
  $('opacity').disabled=!$('heat').checked;
  paint();
};
$('dots').onchange=()=>original(false);
$('cross').onchange=()=>original(false);
$('opacity').oninput=()=>{
  const value=$('opacity').value+'%';
  $('alpha').textContent=value;
  $('opacity').style.setProperty('--pct',value);
  paint();
};
new ResizeObserver(paint).observe($('stage'));
new ResizeObserver(plot).observe($('plot'));


$('settings').onclick=()=>{
  stopEditing();
  openPanel('预警阈值与面积','settings');
  $('rangeInfo').textContent='密度达到下限即切换级别。低于黄色下限时为蓝色。修改仅在当前页面生效。';
  $('area').value=state.obs.image_area?Number(state.obs.image_area.toFixed(6)):'';
  $('bounds').innerHTML=state.obs.thresholds.map((t,i)=>
    `<label><b style="background:${palette[i+1]}"></b><span>${levels[i+1]}下限</span><input type="number" min=".000001" step="any" max="1000000" value="${t}"></label>`).join('');
  const inputs=[...$('bounds').querySelectorAll('input')];
  function preview(){
    const z=state.data.zones[active];
    $('preview').style.color=palette[z.level];
    $('preview').textContent=`${names[active]} 区 · ${z.density.toFixed(3)} ${state.data.unit} · ${z.label}预警`;
    $('done').disabled=false;
  }
  async function update(){
    const thresholds=inputs.map(i=>i.valueAsNumber);
    const area=$('area').value===''?null:$('area').valueAsNumber;
    $('done').disabled=true;
    if(!thresholds.every((v,i)=>v>0&&v<=1e6&&(!i||v>thresholds[i-1]))||!$('area').validity.valid){
      ++revision;pending=false;$('review').disabled=false;
      $('preview').style.color=palette[3];
      $('preview').textContent='请输入递增的正数阈值及有效面积。保留上次有效设置。';
      return;
    }
    if(await recalc({thresholds,image_area:area})){
      scaleSettings[state.data.unit]=thresholds;
      if($('preview'))preview();
    }
  }
  preview();
  [...inputs,$('area')].forEach(i=>i.oninput=update);
  $('defaults').onclick=()=>{
    inputs.forEach((input,i)=>input.value=defaults[i]);
    $('area').value=state.original.image_area??'';
    update();
  };
  $('done').onclick=()=>modal.close();
};
$('import').onclick=()=>{
  stopEditing();
  openPanel('导入本地图片','import');
  let selected=[];
  function select(files){
    selected=Array.from(files).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN',{numeric:true}));
    const invalid=selected.length<1||selected.length>12||selected.some(f=>f.size>12*1024**2);
    $('filenames').textContent=invalid?'请选择 1–12 张图片，每张不超过 12 MB。':selected.map(f=>f.name).join(' → ');
    $('run').disabled=invalid;
  }
  $('files').onchange=e=>select(e.target.files);
  $('drop').ondragover=e=>e.preventDefault();
  $('drop').ondrop=e=>{e.preventDefault();select(e.dataTransfer.files)};
  $('run').onclick=()=>{
    const area=$('uploadArea').valueAsNumber,interval=$('interval').valueAsNumber;
    if(!$('uploadArea').validity.valid||area>1e6||!$('interval').validity.valid||!interval){message('请检查面积和帧间隔');return}
    modal.close();
    loadScene(null,selected,area||null,interval);
  };
};
async function copyText(button,text){
  try{await navigator.clipboard.writeText(text);button.textContent='摘要已复制'}
  catch{message('请手动复制 '+text)}
}
async function updateLogs(offset=0,show=false){
  try{
    const data=await api('reviews?offset='+offset);
    $('logCount').hidden=!data.total;
    $('logCount').textContent=data.total;
    if(!show||!modal.open||$('modalTitle').textContent!=='复核记录')return;
    $('body').replaceChildren();
    if(!data.total){
      $('body').textContent='暂无复核记录。完成一次人工复核后，记录会保存在本机。';
      return;
    }
    for(const r of data.items){
      const box=document.createElement('div');box.className='entry';
      const title=document.createElement('b'),meta=document.createElement('small'),limits=document.createElement('small');
      title.textContent=`${r.source} · ${r.zone} 区 · ${r.label}预警`;
      meta.textContent=`#${r.id} · ${r.time} · ${r.count} 人 · ${r.density.toFixed(3)} ${r.unit}`;
      limits.textContent='复核时阈值 '+r.thresholds.join(' / ');
      box.append(title,meta,limits,document.createTextNode(r.decision+' · '+r.action));
      const summary=[r.time,'#01 客流风险人工复核',r.source+(r.scene==='local'?'':'（模拟）'),
        r.zone+'区',r.count+' 人',r.density.toFixed(3)+' '+r.unit,r.label+'预警',r.decision,r.action,
        'AI 提示仅供人工复核'].join(' ｜ ');
      const actions=document.createElement('div');
      actions.className='handoff';
      const copyButton=document.createElement('button'),link=document.createElement('a');
      copyButton.textContent='复制警情摘要';
      copyButton.onclick=()=>copyText(copyButton,summary);
      link.href=board+'#ingest?summary='+encodeURIComponent(summary);
      link.target='_blank';link.rel='noopener noreferrer';
      link.textContent='携带摘要前往 #10 指挥舱 ↗';
      actions.append(copyButton,link);box.append(actions);
      $('body').append(box);
    }
    for(const [label,n] of [['上一页',offset-30],['下一页',offset+30]]){
      if(n<0||n>=data.total)continue;
      const button=document.createElement('button');
      button.textContent=label;button.onclick=()=>{modal.scrollTop=0;updateLogs(n,true)};
      $('body').append(button);
    }
  }catch(err){if(show)message(err.message)}
}
$('logs').onclick=()=>{openPanel('复核记录');updateLogs(0,true)};
$('review').onclick=()=>{
  if(pending||busy)return;
  stopEditing();
  const z=state.data.zones[active];
  const payload={scene:state.item?.id||'local',zone:names[active],count:z.count,area:z.area,unit:state.data.unit,thresholds:state.obs.thresholds};
  openPanel('人工复核','review');
  $('snapshot').innerHTML=`<b style="color:${palette[z.level]}">${z.label}预警</b>　${names[active]} 区 · ${z.count} 人 · ${z.density.toFixed(3)} ${state.data.unit}<small>${state.item?state.item.site+' · '+state.item.title:'本地导入'}　阈值 ${state.obs.thresholds.join(' / ')}</small>`;
  const stamp=new Date().toLocaleString('zh-CN',{hour12:false});
  function summary(){
    return [stamp,'#01 客流风险人工复核',state.item?state.item.site+' · '+state.item.title+'（模拟）':'本地导入',
      payload.zone+'区',z.count+' 人',z.density.toFixed(3)+' '+payload.unit,z.label+'预警',
      $('decision').value||'待人工复核',$('action').value||'操作未记录','AI 提示仅供人工复核'].join(' ｜ ');
  }
  function updateSummary(){
    $('save').disabled=!$('decision').value||!$('action').value;
    $('copySummary').textContent='复制警情摘要';
    $('handoff').href=board+'#ingest?summary='+encodeURIComponent(summary());
  }
  $('decision').onchange=$('action').onchange=updateSummary;
  updateSummary();
  $('copySummary').onclick=()=>copyText($('copySummary'),summary());
  $('save').onclick=async()=>{
    $('save').disabled=true;
    try{
      await api('reviews',jsonPost({...payload,decision:$('decision').value,action:$('action').value}));
      modal.close();message('复核记录已保存在本机');updateLogs();
    }catch(err){message(err.message);if($('save'))$('save').disabled=false}
  };
};
function quickImport(files){
  if(busy||modal.open||!files.length)return;
  if(files.length>12)return message('一次最多导入 12 张图片');
  loadScene(null,Array.from(files).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN',{numeric:true})));
}
document.addEventListener('paste',e=>quickImport([...e.clipboardData.files].filter(f=>f.type.startsWith('image/'))));
$('viewer').ondragover=e=>e.preventDefault();
$('viewer').ondrop=e=>{e.preventDefault();quickImport(e.dataTransfer.files)};

function showGallery(items,real){
  $('realTab').setAttribute('aria-pressed',String(real));
  $('baseTab').setAttribute('aria-pressed',String(!real));
  $('samples').replaceChildren();
  $('samples').classList.toggle('photos',real);
  for(const [i,s] of items.entries()){
    const b=document.createElement('button');
    b.dataset.id=s.id;b.title=s.site+' · '+s.title;
    b.innerHTML=`<img src="${imagePath(s)}" alt=""><span class="index">0${i+1}</span><b>${real?b.title:s.title}</b><i>${icon('check')}</i>`;
    b.onclick=()=>loadScene(s);
    $('samples').append(b);
  }
  loadScene(real?items[0]:items.find(s=>s.id==='gate')||items[0]);
}
let pack=[], current=-1, playing=false, advanceTimer;
const checks=new Map();
const numberOf=s=>String(s.index).padStart(2,'0');
function verifyControls(){
  $('prev').disabled=$('next').disabled=busy||!pack.length;
  $('play').disabled=!pack.length||(busy&&!playing);
  for(const b of $('strip').children)b.disabled=busy;
}
function playback(on){
  clearTimeout(advanceTimer);
  playing=on;
  $('play').textContent=on?'⏸ 暂停':'▶ 自动轮播';
  $('play').setAttribute('aria-pressed',String(on));
  verifyControls();
}
function step(delta){
  verify((current<0?(delta<0?pack.length-1:0):current+delta+pack.length)%pack.length);
}
async function verify(i){
  if(busy)return;
  clearTimeout(advanceTimer);
  const s=pack[i], b=$('strip').children[i];
  const prefix=`当前 #${numberOf(s)} [${s.expected?'正例':'反例'}] ｜ 预期：${s.expected?'≥20人密集客流':'≤8人常规通行'}`;
  const strip=$('strip');
  const offset=b.getBoundingClientRect().left-strip.getBoundingClientRect().left;
  if(offset<2||offset+b.offsetWidth>strip.clientWidth-2)
    strip.scrollBy({left:offset-(strip.clientWidth-b.offsetWidth)/2,behavior:'smooth'});
  strip.parentElement.scrollIntoView({block:'nearest',behavior:'smooth'});
  $('compare').textContent=prefix+' ｜ 正在分析…';
  const result=await loadScene(null,[],null,2,s);
  if(!result){
    playback(false);
    $('compare').textContent='#'+numberOf(s)+' 分析失败，请重试';
    return;
  }
  current=i;
  $('strip').querySelector('[aria-current]')?.removeAttribute('aria-current');
  b.setAttribute('aria-current','true');
  const match=(result.count>=20)===s.expected;
  checks.set(i,match);
  b.lastElementChild.textContent=match?'✓':'✕';
  b.classList.toggle('miss',!match);
  const accuracy=Math.round(100*[...checks.values()].filter(Boolean).length/checks.size);
  $('score').textContent=`已验 ${checks.size}/${pack.length} · 视觉准确率 ${accuracy}%`;
  $('compare').textContent=prefix+` ｜ 实测：检出 ${result.count} 人 (${Math.round(result.elapsed_ms)} ms) → ${match?'✓ 判定一致':'✕ 判定偏差'}`;
  if(playing)advanceTimer=setTimeout(()=>step(1),2800);
}
async function initPack(){
  try{
    pack=await api('verify-pack');
    pack.forEach((s,i)=>{
      const b=document.createElement('button'), img=new Image(), label=document.createElement('span');
      img.src=s.url;img.alt='';
      label.textContent=numberOf(s)+(s.expected?' 正':' 反');
      b.className=s.expected?'positive':'negative';
      b.title=s.expected_label+' · '+s.origin;
      b.append(img,label,document.createElement('b'));
      b.onclick=()=>{playback(false);verify(i)};
      $('strip').append(b);
    });
    $('prev').onclick=()=>{playback(false);step(-1)};
    $('next').onclick=()=>{playback(false);step(1)};
    $('play').onclick=()=>{playback(!playing);if(playing)step(1)};
    verifyControls();
  }catch(err){$('compare').textContent=err.message}
}
async function start(){
  status();setInterval(status,30000);
  updateLogs();
  try{
    const [config,gallery]=await Promise.all([api('samples'),api('real-demos')]);
    samples=config.samples;
    defaults=config.thresholds;
    const photos=gallery.demos.map(s=>({...s,real:true}));
    $('realTab').onclick=()=>showGallery(photos,true);
    $('baseTab').onclick=()=>showGallery(samples,false);
    showGallery(photos,true);
    initPack();
  }catch(err){$('busy').textContent=err.message}
}
start();
