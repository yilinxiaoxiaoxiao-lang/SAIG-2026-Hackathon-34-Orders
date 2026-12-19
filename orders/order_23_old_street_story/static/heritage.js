'use strict';
(()=>{
 let view='photo',photo=0,last,zoom=0,pan=[0,0],drag;
 const atlas=$('atlas'),scene=$('scene'),light=$('light'),buttons=[...$('modes').children];
 const openView=v=>{view=v;render()};
 const mobile=document.body.classList.contains('mobileTour');
 if(mobile){
   let start;
   $('enlarge').addEventListener('touchstart',e=>start=e.touches[0].clientX,{passive:true});
   $('enlarge').addEventListener('touchend',e=>{
     const dx=e.changedTouches[0].clientX-start;
     if(Math.abs(dx)>40){e.preventDefault();showPhoto((photo+(dx<0?1:-1)+active.photos.length)%active.photos.length)}
   },{passive:false});
 }
 buttons.forEach(b=>b.onclick=()=>openView(b.dataset.view));
 $('roam').onclick=()=>{openView('map');scene.scrollIntoView({block:'nearest'})};
 function showPhoto(index){
   photo=index;
   const p=active.photos[index];
   $('featured').src=p.url;$('featured').alt=p.caption;
   $('featured').onload=()=>$('album').classList.toggle('portrait',$('featured').naturalWidth<$('featured').naturalHeight);
   $('album').style.setProperty('--cover','url("'+p.url+'")');
   $('creditLink').href=p.source_url;
   $('creditLink').textContent=p.caption+' · '+p.source_label+' ↗';
   $('strip').replaceChildren(...active.photos.map((item,i)=>{
     const b=el('button'),im=el('img');im.src=item.url;im.alt=item.caption;b.append(im);
     b.setAttribute('aria-pressed',String(i===index));b.onclick=()=>showPhoto(i);return b;
   }));
 }
 $('enlarge').onclick=()=>{
   const img=light.querySelector('img'),link=light.querySelector('a');
   img.src=$('featured').src;img.alt=$('featured').alt;link.href=$('creditLink').href;
   link.textContent=$('creditLink').textContent;light.showModal();
 };
 light.onclick=e=>{if(e.target.tagName!=='A')light.close()};
 function render(){
   if(!active)return;
   const zh=language==='zh',b=active,w=b.walk,next=sites.find(s=>s.id===w.to_id);
   if(last!==b){last=b;photo=0}
   if(!b.photos?.length)view='art';
   scene.dataset.view=view;
   buttons.forEach((btn,i)=>{
     btn.setAttribute('aria-pressed',String(btn.dataset.view===view));
     btn.textContent=(zh?['📷 真实历史与实景照片','🗺️ 高德老街地图选点','🎨 导览插画']:['📷 Photos','🗺️ Amap','🎨 Illustration'])[i];
   });
   $('roam').textContent=zh?'地图漫游':'Map';
   if(mobile){
     buttons.forEach((btn,i)=>btn.textContent=(zh?['📷 实景历史','🗺️ 高德地图','🎨 导览插画']:['📷 Photos','🗺️ Amap','🎨 Art'])[i]);
   }
   $('album').hidden=mobile?view!=='photo':view==='art';atlas.hidden=view!=='map';
   if(view!=='art')showPhoto(photo);
   $('navigate').href=b.amap_url;$('navigate').textContent=zh?'🧭 高德地图导航 ↗':'Amap ↗';
   $('leg').href=w.navigation_url;
   $('leg').textContent=(zh?(b.id==='customs'?'返回 ':'至 ')+shortNames[next.art]:'To '+shortEnglish[next.art])+' · '+w.distance_m+(zh?' 米，约 '+w.minutes+' 分钟':' m, ~'+w.minutes+' min');
   $('leg').title=w.streets.join(' → ')+(zh?'（本地步行估算）':' (estimated)');
   if(view==='map'){
     if(!$('layers').childElementCount)draw();
     else atlas.querySelectorAll('.pin').forEach(pin=>{
       pin.setAttribute('aria-current',String(pin.dataset.id===b.id));
       label(pin,sites.find(s=>s.id===pin.dataset.id)[language]);
     });
   }
 }
 window.renderHeritage=render;
 if(active)render();
 const project=([lng,lat])=>[(lng+180)/360,(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2];
 const point=b=>project([b.lng,b.lat]);
 function draw(){
   const W=atlas.clientWidth,H=atlas.clientHeight;
   if(!W||!active)return;
   const signature=[W,H,zoom,...pan].join(',');
   if($('layers').dataset.bounds===signature)return;
   $('layers').dataset.bounds=signature;
   const xy=sites.map(point),xs=xy.map(p=>p[0]),ys=xy.map(p=>p[1]);
   const bounds=a=>[Math.min(...a),Math.max(...a)];
   const [x0,x1]=bounds(xs),[y0,y1]=bounds(ys);
   const scale=Math.min((W-100)/(x1-x0),(H-100)/(y1-y0))*2**zoom;
   const z=Math.min(19,Math.ceil(Math.log2(scale/256))),tile=scale/2**z;
   const left=(x0+x1)/2*scale-W/2-pan[0],top=(y0+y1)/2*scale-H/2-pan[1];
   const px=([x,y])=>[x*scale-left,y*scale-top],loc=p=>px(project(p));
   const layer=$('layers'),tiles=el('div','tiles'),svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
   layer.replaceChildren(tiles,svg);
   const path=(points,color,width,dash='')=>'<polyline points="'+points.join(' ')+'" fill="none" stroke="'+color+'" stroke-width="'+width+'" stroke-dasharray="'+dash+'" stroke-linecap="round" stroke-linejoin="round"/>';
   const roads=sites.filter(b=>b.id!=='customs').map(b=>b.walk.polyline.map(loc));
   const river=[[114.3042,30.589],[114.3029,30.585],[114.2984,30.576],[114.294,30.565]].map(loc);
   const base=document.createElementNS(svg.namespaceURI,'svg');
   base.innerHTML='<defs><pattern id="block" width="54" height="38" patternUnits="userSpaceOnUse" patternTransform="rotate(34)"><rect width="51" height="35" rx="3" fill="#e7e2d3"/></pattern></defs><rect width="100%" height="100%" fill="url(#block)"/><polygon fill="#bbdcd9" points="'+[...river,[W+400,H+400],[W+400,-400]].join(' ')+'"/>'+roads.map(r=>path(r,'#fffdf5',10)).join('')+
     [[114.303,30.581,'长 江'],[114.295,30.582,'汉 口'],[114.3008,30.579,'沿江大道']].map(([x,y,s])=>{const [a,b]=loc([x,y]);return '<text x="'+a+'" y="'+b+'" fill="#627f79" font-size="13">'+s+'</text>'}).join('');
   layer.prepend(base);
   let lines=roads.map(r=>path(r,'white',5)+path(r,'#ac5034',3,'5 5')).join('');
   const used=[];
   sites.forEach((b,i)=>{
     const [x,y]=px(xy[i]);let a=x,c=y;
     // Keep the original anchor and fan out labels at the dense Lihuangpi junction.
     for(let step=0;step<160 && used.some(([u,v])=>Math.hypot(a-u,c-v)<(mobile?40:33));step++){
       const angle=step*2.4,r=32+step*.65;
       a=x+Math.cos(angle)*r;c=y+Math.sin(angle)*r;
       if(!zoom){a=Math.min(W-20,Math.max(20,a));c=Math.min(H-32,Math.max(21,c))}
     }
     used.push([a,c]);
     lines+=path([[x,y],[a,c]],'#6a5141',1.5)+'<circle cx="'+x+'" cy="'+y+'" r="3" fill="#9e3a2b"/>';
     const pin=el('button','pin',String(i+1).padStart(2,'0'));
     pin.dataset.id=b.id;label(pin,b[language]);pin.setAttribute('aria-current',String(b===active));
     pin.style.left=a+'px';pin.style.top=c+'px';
     pin.onclick=()=>{$('search').value='';photo=0;visit(b)};layer.append(pin);
   });
   svg.innerHTML=lines;
   const note=$('mapNote');note.textContent='汉口街区示意 · 步行估算';
   let pending=0,failed=false;
   for(let i=Math.floor(left/tile);i<(left+W)/tile;i++)for(let j=Math.floor(top/tile);j<(top+H)/tile;j++){
     const img=new Image();pending++;
     img.onload=()=>{if(!--pending&&!failed&&tiles.isConnected){tiles.style.opacity=1;note.textContent='© 高德地图 · 虚线为估算路线'}};
     let server=1;
     img.onerror=()=>{
       if(!tiles.isConnected)return;
       if(server===3||!navigator.onLine){failed=true;return}
       img.src=img.src.replace('webrd0'+server,'webrd0'+(++server));
     };
     img.alt='';img.style.cssText='left:'+(i*tile-left)+'px;top:'+(j*tile-top)+'px;width:'+(tile+.6)+'px;height:'+(tile+.6)+'px';
     img.src='https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x='+i+'&y='+j+'&z='+z;tiles.append(img);
   }
 }
 function changeZoom(n){
   const old=zoom;zoom=Math.max(0,Math.min(3,n));
   pan=zoom?pan.map(v=>v*2**(zoom-old)):[0,0];draw();
 }
 $('plus').onclick=()=>changeZoom(zoom+1);$('minus').onclick=()=>changeZoom(zoom-1);$('fit').onclick=()=>changeZoom(0);
 atlas.onpointerdown=e=>{
   if(e.target.closest('button'))return;
   atlas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY];
 };
 atlas.onpointermove=e=>{if(drag)$('layers').style.transform='translate('+(e.clientX-drag[0])+'px,'+(e.clientY-drag[1])+'px)'};
 atlas.onpointerup=atlas.onpointercancel=e=>{
   if(!drag)return;
   pan=[pan[0]+e.clientX-drag[0],pan[1]+e.clientY-drag[1]];drag=null;$('layers').style.transform='';draw();
 };
 new ResizeObserver(()=>{if(view==='map')draw()}).observe(atlas);
})();

