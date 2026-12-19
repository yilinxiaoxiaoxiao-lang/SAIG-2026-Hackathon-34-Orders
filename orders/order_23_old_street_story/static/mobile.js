'use strict';
Object.assign(lex,{
  stops:['☰ 10站建筑','☰ 10 stops'],play:['播放百炼真人讲解','Bailian audio'],
  autoRead:['自动领读','Auto'],lead:['🚶 领队问你','Your turn'],guide:['老街领队','Street guide']
});
mode='zh';
$('expand').onclick=()=>document.body.classList.add('full');
$('collapse').onclick=()=>document.body.classList.remove('full');
async function routeSummary(){
  const count=sites.reduce((n,b)=>n+b.photos.length,0);
  $('stats').textContent=sites.length+' 站建筑　·　'+count+' 张实景与历史照片　·　中英双语';
  try{
    const res=await fetch('/mcp',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({jsonrpc:'2.0',id:23,method:'tools/call',params:{name:'amap_heritage_map',arguments:{}}})});
    const {route,legs}=(await res.json()).result.structuredContent;
    const meters=legs.reduce((n,l)=>n+l.distance_m,0);
    if(meters>0)$('stats').textContent=route.length+' 站建筑　·　'+count+' 张照片　·　步行约 '+(meters/1000).toFixed(1)+' 公里';
  }catch{/* The building catalog still provides individual walking estimates. */}
}
init().then(()=>{if(active)routeSummary()});
