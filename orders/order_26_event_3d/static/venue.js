const T=THREE, V=T.Vector3, ray=new T.Raycaster(), ground=new T.Plane(new V(0,1,0),0)
const groups=new Map(),history26=[],boxGeo=new T.BoxGeometry()
let cv,web,world,camera,drag,moving,angle,tilt,zoom,panX,panY,preset,frame,aisleMesh
function setupVenue(){
 stopTour()
 if(world)world.traverse(o=>{if(o.isMesh&&o.geometry!==boxGeo)o.geometry.dispose();o.shadow?.dispose();o.material?.map?.dispose();o.material?.dispose()})
 world=new T.Scene()
 groups.clear()
 history26.length=0
 drag=null
 const {length_m:L,width_m:W}=plan.brief,m=plan.market
 $('three').classList.toggle('sun',m)
 $('pins').replaceChildren()
 world.add(new T.HemisphereLight(0xffffff,m?0xffdfbf:0xc2d8ff,1.85))
 const sun=new T.DirectionalLight(m?0xfff0cd:0xfff4e3,2.1),size=Math.max(L,W)
 sun.position.set(-size,size*1.8,size*.65)
 sun.castShadow=true
 Object.assign(sun.shadow.camera,{left:-size*2,right:size*2,top:size*2,bottom:-size*2,far:size*6})
 sun.shadow.mapSize.set(2048,2048)
 sun.shadow.normalBias=.018
 sun.shadow.radius=3
 world.add(sun)
 const rim=new T.DirectionalLight(m?0xffdbac:0x91beff,1.1)
 rim.position.set(size,.6*size,-size)
 world.add(rim)
 const shadow=new T.Mesh(new T.PlaneGeometry(L+6,W+6),new T.ShadowMaterial({opacity:.38}))
 shadow.rotation.x=-Math.PI/2
 shadow.position.set(L/2,-.39,W/2)
 shadow.receiveShadow=true
 world.add(shadow)
 function box(parent,x,y,z,w,d,h,color,lit=false){
  const material=new T.MeshStandardMaterial({color,roughness:.6,metalness:.08})
  if(lit){material.emissive.set(color);material.emissiveIntensity=.7}
  const o=new T.Mesh(boxGeo,material)
  o.scale.set(w,h,d)
  o.position.set(x+w/2,z+h/2,y+d/2)
  o.castShadow=parent!==world||z<-.1
  o.receiveShadow=true
  parent.add(o)
  return o
 }
 box(world,0,0,-.36,L,W,.32,m?'#947457':'#1d395c')
 box(world,0,0,-.06,L,W,.06,m?'#e6c99c':'#879ab0')
 for(let i=0;i<=L;i++)box(world,i,0,0,.023,W,.004,m?'#c0a786':'#566e88')
 for(let i=0;i<=W;i++)box(world,0,i,0,L,.023,.004,m?'#c0a786':'#566e88')
 const a=plan.aisle
 aisleMesh=box(world,a.x,a.y,.005,a.width,a.depth,.005,m?'#92d4bc':'#6eb4d4')
 const vertical=a.depth===W
 for(let i=.3;i<(vertical?W:L)-.45;i+=.85)
  box(world,vertical?L/2:i,vertical?i:W/2,.011,vertical?.055:.45,vertical?.45:.055,.01,'#ffffff')
 for(const p of plan.points){
  const g=new T.Group()
  g.name=p.point_id
  world.add(g)
  const pin=document.createElement('span')
  pin.textContent=g.name
  $('pins').append(pin)
  g.userData={p,pin,top:0}
  groups.set(g.name,g)
 }
 const palette=m?{'#177161':'#219579','#cfac82':'#d5aa76','#b06a41':'#a66033'}:
 {'#164589':'#123884','#c1d3df':'#8099b4','#293b44':'#162a45','#8297ae':'#385675'}
 for(const [id,x,y,z,w,d,h,color] of plan.scene){
  const g=groups.get(id),u=g.userData,p=u.p
  const o=box(g,x-p.x,y-p.y,z,w,d,h,palette[color]||color,['#ffda87','#6ce6f5'].includes(color))
  u.top=Math.max(u.top,z+h)
  if(color==='#113e4b'){
   const bitmap=document.createElement('canvas')
   bitmap.width=1024;bitmap.height=320
   const c=bitmap.getContext('2d'),grad=c.createLinearGradient(0,0,1024,320)
   grad.addColorStop(0,m?'#064339':'#091958');grad.addColorStop(.6,m?'#09816c':'#134dcd');grad.addColorStop(1,m?'#16b398':'#006dd9')
   c.fillStyle=grad;c.fillRect(0,0,1024,320)
   c.shadowColor='#70efff';c.shadowBlur=10;c.strokeStyle='#acffff';c.lineWidth=2
   for(let j=0;j<15;j++){
    if(j===9){c.strokeStyle='#ffe0a0';c.shadowColor='#ffae42';c.shadowBlur=16;c.lineWidth=3}
    c.beginPath()
    for(let i=0;i<=1024;i+=4)c.lineTo(i,130+48*Math.sin(i/105+j*.11)+j*4)
    c.stroke()
   }
   const tex=new T.CanvasTexture(bitmap)
   tex.colorSpace=T.SRGBColorSpace
   o.material.dispose()
   o.material=new T.MeshBasicMaterial({map:tex})
  }
  if(id==='P01'&&Math.abs(h-.26)<.001&&w<.06&&d<.06){
   const side=p.rotation%180,span=(side?p.depth:p.width)/12
   const index=Math.round((side?y-p.y:x-p.x)/span)
   o.scale.y=Math.hypot(span,h)
   o.rotation[side?'x':'z']=(index%2?1:-1)*Math.atan2(span,h)
   o.position[side?'z':'x']+=span/2
  }
  if(z===0&&h<.08&&w===p.width){
   u.base=o
   if(!m)box(g,0,d-.045,.066,w,.045,.025,'#ffda87',true)
  }
 }
 buildLayers()
 setMode(false)
 setAngle(0)
}
function setMode(value){
 stopTour()
 moving=value
 $('orbit').classList.toggle('active',!moving)
 $('move').classList.toggle('active',moving)
 cv.style.cursor=moving?'move':'grab'
 view(0)
}
function setAngle(i){
 stopTour()
 preset=i===4?0:i
 const front={南:0,东:Math.PI/2,北:Math.PI,西:-Math.PI/2}[plan.brief.entrance]
 angle=front+(preset===0?-.35:0)
 tilt=[.66,.16,Math.PI/2-.0001,.05][preset]
 zoom=1;panX=panY=0
 if(i===4)select('')
 draw()
}
function draw(){
 if(!frame)frame=requestAnimationFrame(paint)
}
function issue(){
 const overlap=(p,q)=>p.x<q.x+q.width&&q.x<p.x+p.width&&p.y<q.y+q.depth&&q.y<p.y+p.depth
 for(const p of plan.points)if(overlap(p,plan.aisle))return p.point_id+' 占用主通道，需留足 '+plan.aisle.width_m+' m'
 for(const p of plan.points)for(const q of plan.points)if(p!==q&&overlap(p,q))return p.point_id+' 与 '+q.point_id+' 重叠'
 return ''
}
function paint(){
 frame=0
 if(tab||!world)return
 const w=cv.clientWidth,h=cv.clientHeight,{length_m:L,width_m:W}=plan.brief
 if(!w||!h)return
 if(web.domElement.width!==Math.floor(w*web.getPixelRatio())||web.domElement.height!==Math.floor(h*web.getPixelRatio()))web.setSize(w,h,false)
 const s=Math.sin(angle),c=Math.cos(angle),a=Math.sin(tilt),b=Math.cos(tilt)
 const focus=new V(L/2,1.48,W/2),dir=new V(s*b,a,c*b)
 if(preset===1){
  const p=plan.points[0]
  focus.set(p.x+p.width/2,1.7,p.y+p.depth/2)
 }
 if(preset===3){
  camera=new T.PerspectiveCamera(65,w/h,.03,500)
  camera.position.set(L/2,1.65,W/2)
  const {entrance}=plan.brief
  camera.position.x+=({西:-1,东:1}[entrance]||0)*(L/2+.4)
  camera.position.z+=({北:-1,南:1}[entrance]||0)*(W/2+.4)
  camera.lookAt(camera.position.clone().sub(dir))
 }else{
  const span=preset===1?Math.max(5,Math.max(plan.points[0].width,plan.points[0].depth)*1.35*h/w):
    Math.max((L*Math.abs(c)+W*Math.abs(s))*h/(w-78),((L*Math.abs(s)+W*Math.abs(c))*a+3.6*b)*h/(h-119))
  camera=new T.OrthographicCamera(-span*w/h/2,span*w/h/2,span/2,-span/2,.01,500)
  camera.position.copy(focus).addScaledVector(dir,preset===1?Math.max(plan.points[0].width,plan.points[0].depth)*.52:150)
  camera.lookAt(focus)
 }
 camera.zoom=zoom
 camera.setViewOffset(w,h,-panX,4-panY,w,h)
 if(tour26)tourCamera(w,h)
 camera.updateMatrixWorld()
 fireColor26()
 const {layerFlow,layerPower}=layers26
 if(layerPower.visible)layerPower.userData.update()
 if(layerFlow.visible){
  markers26.forEach((o,i)=>o.position.copy(flow26Path.getPoint((performance.now()/5500+i/markers26.length)%1)))
  draw()
 }
 const error=issue()
 aisleMesh.material.color.set(error.includes('通道')?'#fb6440':plan.market?'#92d4bc':'#6eb4d4')
 $('check').textContent=error||(plan.aisle.width_m<2.4?'⚠ 主通道不足 2.4 m':'✓ 主通道 '+plan.aisle.width_m+' m 畅通'+(history26.length?' · 未同步':''))
 $('check').classList.toggle('warning',!!error||plan.aisle.width_m<2.4)
 $('sync').disabled=!!error||!history26.length
 $('undo').disabled=!history26.length
 $('editing').hidden=!moving&&!history26.length
 $('coords').hidden=!selected
 for(const g of groups.values()){
  const {p,pin,top,base}=g.userData,on=selected===g.name
  g.position.set(p.x,0,p.y)
  if(base)base.material.emissive.set(on?'#fe7925':'#000000')
  const v=new V(p.x+p.width/2,top+.32,p.y+p.depth/2).project(camera)
  pin.hidden=!!tour26||layerPower.visible&&['P01','P02','P06','P07'].includes(g.name)||v.z>1||v.z< -1||preset===3&&!moving||preset===1&&g.name!=='P01'
  pin.style.left=(1+v.x)*w/2+'px';pin.style.top=(1-v.y)*h/2+'px'
  pin.classList.toggle('chosen',on)
  if(on)$('coords').textContent=g.name+' '+p.name+'  ('+p.x.toFixed(2)+', '+p.y.toFixed(2)+') m  ·  '+p.width+' × '+p.depth+' m'
 }
 web.render(world,camera)
}
function pointer(e){
 const r=cv.getBoundingClientRect()
 ray.setFromCamera({x:2*(e.clientX-r.left)/r.width-1,y:1-2*(e.clientY-r.top)/r.height},camera)
 return ray.ray.intersectPlane(ground,new V())
}
function pick(e){
 for(const g of groups.values()){
  const r=g.userData.pin.getBoundingClientRect()
  if(e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom)return g.name
 }
 return ray.intersectObjects([...groups.values()],true)[0]?.object.parent.name||''
}
function relocate(p,x,y){
 const dx=x-p.x,dy=y-p.y
 for(const row of plan.scene)if(row[0]===p.point_id){row[1]+=dx;row[2]+=dy}
 p.x=x;p.y=y
 draw()
}
function initVenue(){
 cv=$('cv')
 web=new T.WebGLRenderer({canvas:cv,alpha:true,antialias:true,preserveDrawingBuffer:true})
 web.setPixelRatio(Math.min(devicePixelRatio,2))
 web.shadowMap.enabled=true
 web.shadowMap.type=T.PCFSoftShadowMap
 $('orbit').onclick=()=>setMode(false)
 $('move').onclick=()=>setMode(true)
 Array.from($('angles').children).forEach((el,i)=>el.onclick=()=>setAngle(i))
 $('undo').onclick=()=>{const {p,x,y}=history26.pop();relocate(p,x,y);select(p.point_id)}
 cv.oncontextmenu=e=>e.preventDefault()
 cv.onpointerdown=e=>{
  if(!camera||drag)return
  if(tour26){stopTour();cancelAnimationFrame(frame);paint()}
  const start=pointer(e),id=pick(e),right=e.button===2
  const p=moving&&!right&&start&&groups.get(id)?.userData.p
  drag={start,id,right,p,x:p?.x,y:p?.y,angle,tilt,panX,panY,sx:e.clientX,sy:e.clientY}
  cv.setPointerCapture(e.pointerId)
  if(moving&&!right)select(id)
 }
 cv.onpointermove=e=>{
  if(!drag)return
  const d=drag,dx=e.clientX-d.sx,dy=e.clientY-d.sy
  if(d.right){panX=d.panX+dx;panY=d.panY+dy}
  else if(d.p){
   const v=pointer(e),p=d.p
   if(!v)return
   const clamp=(v,max)=>Math.min(max,Math.max(0,Math.round(v*100)/100))
   relocate(p,clamp(d.x+v.x-d.start.x,plan.brief.length_m-p.width),clamp(d.y+v.z-d.start.z,plan.brief.width_m-p.depth))
  }else if(!moving){
   angle=d.angle+dx*.009
   tilt=Math.min(1.5707,Math.max(preset===3?-.9:.04,d.tilt+dy*.007))
  }
  draw()
 }
 cv.onpointerup=e=>{
  if(!drag)return
  const {p,x,y,right,id,sx,sy}=drag
  if(p&&(p.x!==x||p.y!==y))history26.push({p,x,y})
  if(!right&&!moving&&Math.hypot(e.clientX-sx,e.clientY-sy)<4)select(id)
  drag=null;draw()
 }
 cv.onlostpointercapture=cv.onpointercancel=()=>{
  if(drag?.p)relocate(drag.p,drag.x,drag.y)
  drag=null
 }
 cv.onwheel=e=>{stopTour();e.preventDefault();zoom=Math.max(.18,Math.min(12,zoom*Math.exp(-e.deltaY*.001)));draw()}
 new ResizeObserver(draw).observe(cv)
 $('sync').onclick=async()=>{
  const main=document.querySelector('main')
  main.inert=true
  try{
   const r=await api('plans/'+plan.plan_id+'/layout','POST',plan.points.map(({point_id,x,y})=>({point_id,x,y})))
   show(r.plan)
   notice('已另存平面图 · '+r.job.message)
   if(r.job.status==='running')watchRender(plan,false)
  }finally{main.inert=false}
 }
 $('model').onclick=async()=>{
  if(history26.length)return notice('请先同步重绘，或撤销布局修改')
  if(plan.downloads['scene.glb'])return location.assign(plan.downloads['scene.glb'])
  const current=plan
  const r=await api('blender/render','POST',{plan_id:current.plan_id})
  notice(r.message)
  if(r.status==='running'||r.status==='busy')watchRender(current,true)
 }
}
async function watchRender(current,download){
 const id=current.plan_id
 while(plan===current){
  $('model').textContent='Blender 渲染中…'
  try{
   await new Promise(resolve=>setTimeout(resolve,1800))
   const {job}=await api('blender/status?plan_id='+id)
   if(plan!==current)return
   if(job==='running')continue
   if(job!=='done')return notice('模型尚未生成，请稍后重试或查看 Blender 日志')
   current.rendered=true
   current.downloads['scene.glb']='/api/plans/'+id+'/download/scene.glb'
   if(tab===4)view(4)
   notice('Blender 渲染和 GLB 导出完成')
   if(download)location.assign(current.downloads['scene.glb'])
   return
  }finally{
   $('model').textContent='📦 下载 Blender 3D 模型 (.glb)'
  }
 }
}

// Local u crosses the aisle. v runs from the emergency exit to the entrance.
let layers26={}, tour26, route26, flow26Path, markers26, fireColor26
function buildLayers(){
 for(const id of ['layerFire','layerPower','layerFlow','layerScale']){
  const g=new T.Group()
  g.name=id
  g.visible=$(id).getAttribute('aria-pressed')==='true'
  layers26[id]=g
  world.add(g)
  $(id).onclick=()=>{
   g.visible=!g.visible
   $(id).setAttribute('aria-pressed',g.visible)
   draw()
  }
 }
 const {layerFire:fire,layerPower:power,layerFlow:flow,layerScale:scale}=layers26
 const {length_m:L,width_m:W,entrance}=plan.brief,a=plan.aisle
 const vert='南北'.includes(entrance),sign='南东'.includes(entrance)?1:-1
 const run=vert?W:L,half=a.width_m/2
 const at=(u,v,h=.08)=>new V(L/2+sign*(vert?u:v-run/2),h,W/2+sign*(vert?v-run/2:u))
 function mesh(parent,geo,color,pos,opacity=1){
  const o=new T.Mesh(geo,new T.MeshBasicMaterial({color,transparent:opacity<1,opacity,depthWrite:opacity===1}))
  o.position.copy(pos);parent.add(o)
  return o
 }
 function line(parent,points,color,r=.048){
  const path=new T.CurvePath()
  points.slice(1).forEach((p,i)=>path.add(new T.LineCurve3(points[i],p)))
  mesh(parent,new T.TubeGeometry(path,100,r,6,false),color,new V())
  return path
 }
 function badge(parent,pos,text,color){
  const c=document.createElement('canvas')
  c.width=512;c.height=96
  const ctx=c.getContext('2d')
  ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(0,0,512,96,18);ctx.fill()
  ctx.font='bold 46px Microsoft YaHei';ctx.fillStyle='white';ctx.textAlign='center'
  ctx.fillText(text,256,65,486)
  const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace
  const o=new T.Sprite(new T.SpriteMaterial({map,depthTest:false,depthWrite:false}))
  o.renderOrder=5;o.position.copy(pos);o.scale.set(3.25,.61,1);parent.add(o)
  return o
 }
 fireColor26=()=>{
  const ok=a.width_m>=2.4&&!issue().includes('通道')
  fire.userData.strip.material.color.set(ok?0x00df90:0xff172d)
  fire.userData.good.visible=ok&&!tour26&&preset!==3
  fire.userData.bad.visible=!ok&&!tour26&&preset!==3
 }
 fire.userData.strip=mesh(fire,new T.BoxGeometry(a.width,.02,a.depth),0x00df90,at(0,run/2,.038),.76)
 fire.userData.good=badge(fire,at(.26,run+.35,.8),'安全出口  EXIT','#007e56')
 fire.userData.bad=badge(fire,at(.26,run+.35,.8),'通道不足  2.4m','#c11d27')
 for(let v=1;v<run-.5;v+=1.8){
  line(fire,[at(-.36,v),at(0,v+.46),at(.36,v)],0xffffff,.06)
 }
 const corner=new V(.1,.16,.1)
 mesh(power,new T.BoxGeometry(.52,1,.5),0xff831d,new V(.25,.5,.25))
 badge(power,new V(1.25,1.5,.25),'⚡ 配电箱','#9a4205')
 const lines=plan.quotation.lines
 const kw=['P01','P02','P06','P07'].map((id,i)=>lines.reduce((sum,r)=>{
  const [w,,h]=r.spec_size.split(' ')[0].split('×').map(Number)
  let load=0
  if(i===0 && r.item_code==='H02')load=w*h*.35
  if(i===1 && r.item_code==='H03')load=4
  if(i>=2 && r.point_id===id)load=.3
  return sum+load*r.quantity
 },0))
 const connections=[0,1,5,6].map((idx,i)=>{
  const p=plan.points[idx],g=groups.get(p.point_id)
  const label=badge(power,new V(),p.point_id+' '+['LED','控台','展亭','展亭'][i]+' '+kw[i].toFixed(2)+' kW','#b74b07')
  const bars=[0,1,2].map(()=>mesh(power,boxGeo,0xff831d,new V()))
  return ()=>{
   const x=p.x+p.width/2,z=p.y+p.depth/2
   label.position.set(x,g.userData.top+.4,z)
   const path=[corner,new V(x,.16,.1),new V(x,.16,z),new V(x,g.userData.top+.2,z)]
   bars.forEach((o,j)=>{
    o.position.lerpVectors(path[j],path[j+1],.5)
    o.scale.set(.09,.09,.09).setComponent([0,2,1][j],path[j].distanceTo(path[j+1]))
   })
  }
 })
 power.userData.update=()=>connections.forEach(fn=>fn())
 // Approach the check-in and seating edges, then follow the cross aisle to both booths.
 const side=((vert?L:W)-a.width_m)/2
 const stops=[[0,1],[-half,.84],[0,.72],[-half,.54],[0,.38],[half+side*.26,.38],[half+side*.75,.38]]
 flow26Path=line(flow,stops.map(([u,v])=>at(u,v*run,.18)),0x00cfff,.085)
 markers26=Array.from({length:5},()=>mesh(flow,new T.SphereGeometry(.14,12,8),0xffed87,new V()))
 for(const [i,[u,v]] of [[-half-.15,.74],[half-.12,.64],[-half+.12,.46],[-half-1,.38],[half+.12,.29],[half-.15,.12],[-half+.2,.91]].entries()){
  const person=new T.Group()
  person.position.copy(at(u,run*v,.01));scale.add(person)
  const ink=i%3===1?0xf0b57c:0x233144
  mesh(person,new T.SphereGeometry(.145,16,12),ink,new V(0,1.555,0))
  mesh(person,new T.CylinderGeometry(.205,.155,.64,12),ink,new V(0,1.085,0))
  for(const side of [-1,1]){
   mesh(person,new T.CylinderGeometry(.074,.058,.8,10),ink,new V(side*.094,.4,0))
   mesh(person,new T.CapsuleGeometry(.054,.47,4,8),ink,new V(side*.218,1.095,0)).rotation.z=side*.09
  }
  for(let j=1;j<=5;j++)mesh(person,new T.CircleGeometry(.09*j,24),0x101725,new V(0,.055+j*.001,0),.075).rotation.x=-Math.PI/2
 }
 const center=i=>{
  const p=plan.points[i]
  return new V(p.x+p.width/2,i===0?2:1.25,p.y+p.depth/2)
 }
 route26={
  path:new T.CatmullRomCurve3([[0,1.03],[-.42,.88],[-.32,.76],[.06,.59],[.28,.43],[.1,.3],[0,.14]].map(([u,v])=>at(u*half,v*run,1.65))),
  look:()=>new T.CatmullRomCurve3([at(0,.55*run,1.6),center(4),center(2),center(0),center(0),at(0,0,1.65),center(5)])
 }
 $('tour').onclick=()=>{
  if(tour26)return stopTour()
  setMode(false);select('')
  tour26={start:performance.now(),from:camera.clone(),look:route26.look()}
  $('tourState').hidden=false
  $('tour').textContent='⏸ 停止走场'
  $('tour').setAttribute('aria-pressed','true')
  draw()
 }
}
function stopTour(){
 if(!tour26)return
 tour26=null
 $('tourState').hidden=true
 $('tour').textContent='▶ 第一人称走场'
 $('tour').setAttribute('aria-pressed','false')
 draw()
}
function tourCamera(w,h){
 const {start,from,look}=tour26
 const elapsed=(performance.now()-start)/1000
 const t=Math.max(0,(elapsed-1)/12)
 if(t>=1){stopTour();return}
 const k=T.MathUtils.smoothstep(elapsed,0,1)
 const eye=route26.path.getPointAt(t)
 const cam=new T.PerspectiveCamera(74,w/h,.025,500)
 cam.position.copy(eye);cam.lookAt(look.getPoint(t))
 if(k<1){
  const origin=from.position.clone()
  if(from.isOrthographicCamera){
   const span=(from.top-from.bottom)/from.zoom
   const distance=150*(1-k)+span*.76*k
   origin.addScaledVector(from.getWorldDirection(new V()),150-distance)
   cam.fov=T.MathUtils.lerp(2*Math.atan(span/(2*distance))*180/Math.PI,74,k)
  }else cam.fov=T.MathUtils.lerp(from.getEffectiveFOV(),74,k)
  cam.position.lerpVectors(origin,eye,k)
  cam.quaternion.slerpQuaternions(from.quaternion,cam.quaternion.clone(),k)
  cam.setViewOffset(w,h,-panX*(1-k),(4-panY)*(1-k),w,h)
 }
 camera=cam
 draw()
}
