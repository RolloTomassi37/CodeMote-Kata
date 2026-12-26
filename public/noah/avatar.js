(()=>{
'use strict'
const $=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s))
const canvas=$('canvas'), stage=$('#stage'), buttons=all('[data-id]')
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),mix=(a,b,f)=>a+(b-a)*f,smooth=x=>x*x*(3-2*x)
const keys=Object.keys(pack.tracks.normal.channels)
const duration=k=>pack.tracks[k].frames/30
let gl,model,bounds,raf=0,time=0,last=0,started=0,active='normal',pose={},prev={}
let paused=matchMedia('(prefers-reduced-motion: reduce)').matches,full=false,scale=0,px=0,py=0,x=0,y=0,until=0,greeting,drag,gesture=false,taps=0
function mark(){
  for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.id===active))
}
function toggle(btn,val,label){
  btn.title=label;btn.setAttribute('aria-label',label);btn.setAttribute('aria-pressed',String(val))
}
function play(id,line){
  prev={...pose};started=time;active=id;mark()
  clearTimeout(greeting)
  $('.bubble').hidden=!line
  if(line){$('.bubble').textContent=line;greeting=setTimeout(()=>$('.bubble').hidden=true,2000)}
  if(paused){paused=false;resume()}
}
function look(e){
  if(!bounds||paused)return
  const r=canvas.getBoundingClientRect()
  px=clamp((e.clientX-r.left-r.width*.5)/(r.width*.47),-1,1)
  py=clamp((r.top+r.height*(full?.17:.31)-e.clientY)/(r.height*.43),-1,1)
  until=time+1.75
  if(drag&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>8)gesture=true
}
window.addEventListener('pointermove',look,{passive:true})
stage.onpointerdown=e=>{drag={x:e.clientX,y:e.clientY};gesture=false;stage.setPointerCapture(e.pointerId);look(e)}
stage.onpointerup=stage.onpointercancel=()=>{drag=null}
stage.onclick=e=>{
  if(gesture&&e.detail)return
  const i=taps++%3
  play(['shy','happy','embarrass'][i],['嗯，我在听。','一起试试这道题吧！','让我想一想……'][i])
}
for(const b of buttons)b.onclick=()=>play(b.dataset.id)
$('#zoom').onclick=()=>{
  full=!full
  toggle($('#zoom'),full,full?'切换半身视角':'切换全身视角')
  if(paused&&bounds){scale=0;draw(0)}
}
$('#pause').onclick=()=>{paused=!paused;resume()}
document.addEventListener('visibilitychange',resume)
function resume(){
  toggle($('#pause'),paused,paused?'继续动作':'暂停动作')
  $('#pause path').setAttribute('d',paused?'M7 4l12 8-12 8z':'M8 5v14m8-14v14')
  stage.title=paused?'动作已暂停':'轻点打招呼，滑动引导视线'
  cancelAnimationFrame(raf);last=0
  if(bounds&&!paused&&!document.hidden)raf=requestAnimationFrame(frame)
}
function frame(now){
  const dt=last?Math.min(.15,(now-last)/1000):0
  last=now;time+=dt;draw(dt);raf=requestAnimationFrame(frame)
}
function sample(track,k,t){
  const v=track.channels[k]
  if(v.length===1)return v[0]
  const pos=t*30%v.length,i=Math.floor(pos)
  return mix(v[i],v[(i+1)%v.length],pos-i)
}
function animate(dt){
  if(active!=='normal'&&time-started>=duration(active)) {
    prev={...pose};started=time;active='normal';mark()
  }
  const t=time-started,track=pack.tracks[active],fade=smooth(clamp(t/.32))
  const response=1-Math.exp(-dt*7.5)
  x=mix(x,time<until?px:0,response);y=mix(y,time<until?py:0,response)
  // This rig closes its eyelids at 1. The motion tracks carry their own blinks.
  const gaze=active==='normal'?1:.43
  const add={PARAM_ANGLE_X:13*x,PARAM_ANGLE_Y:10*y,PARAM_EYE_BALL_X:.76*x,PARAM_EYE_BALL_Y:.70*y,PARAM_BODY_ANGLE_X:2*x}
  for(const k of keys){
    const a=sample(track,k,t)
    pose[k]=mix(prev[k]??a,a,fade)
    const value=pose[k]+(add[k]||0)*gaze
    model.setParamFloat(k,value)
  }
}
function render(sx,sy,tx,ty){
  gl.viewport(0,0,canvas.width,canvas.height)
  gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)
  model.setMatrix(new Float32Array([sx,0,0,0,0,-sy,0,0,0,0,1,0,tx,ty,0,1]))
  model.update();model.draw()
}
function measure(){
  const n=768,w=model.getCanvasWidth(),h=model.getCanvasHeight(),f=2/Math.max(w,h)
  canvas.width=n;canvas.height=n
  render(f,f,-w*f/2,h*f/2)
  const data=new Uint8Array(n*n*4)
  gl.readPixels(0,0,n,n,gl.RGBA,gl.UNSIGNED_BYTE,data)
  let l=n,r=0,top=n,b=0
  for(let j=0;j<n;j++)for(let i=0;i<n;i++){
    if(data[(j*n+i)*4+3]>15){l=Math.min(l,i);r=Math.max(r,i);top=Math.min(top,n-1-j);b=Math.max(b,n-1-j)}
  }
  if(r<=l||b<=top)throw Error('角色绘制失败，请使用支持 WebGL 的浏览器。')
  const unit=2/(n*f)
  return {cx:w/2+(l+r-n)/2*unit,y:h/2+(top-n/2)*unit,w:(r-l)*unit,h:(b-top)*unit}
}
function draw(dt){
  const W=canvas.clientWidth,H=canvas.clientHeight
  if(!W||!H)return
  const ratio=Math.min(devicePixelRatio||1,2,1500/Math.max(W,H))
  const w=Math.round(W*ratio),h=Math.round(H*ratio)
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;scale=0}
  const target=full?Math.min((H*.93-$('.modes').offsetHeight-34)/bounds.h,W*.94/bounds.w):Math.min(H*1.87/bounds.h,stage.clientWidth*.96/bounds.w)
  scale=scale?mix(scale,target,1-Math.exp(-dt*10)):target
  const sx=2*scale/W,sy=2*scale/H
  animate(dt)
  render(sx,sy,-bounds.cx*sx,1-.09+bounds.y*sy)
}
async function init(){
  gl=canvas.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:true,preserveDrawingBuffer:true})
  if(!gl)throw Error('请使用开启 WebGL 的 Chrome 浏览器。')
  Live2D.init();Live2D.setGL(gl)
  const images=await Promise.all(pack.textures.map(async url=>{const i=new Image();i.src=url;await i.decode();return i}))
  model=Live2DModelWebGL.loadModel(Uint8Array.from(atob(pack.model),c=>c.charCodeAt(0)).buffer)
  images.forEach((img,i)=>{
    const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t)
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true)
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img)
    for(const param of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,param,gl.LINEAR)
    for(const param of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,param,gl.CLAMP_TO_EDGE)
    model.setTexture(i,t)
  })
  bounds=measure()
  draw(0);mark();resume()
  $('#error').hidden=true
  new ResizeObserver(()=>{if(paused)draw(0)}).observe(stage)
  canvas.onwebglcontextlost=e=>{e.preventDefault();cancelAnimationFrame(raf);$('#error').textContent='显示中断，请刷新页面。';$('#error').hidden=false}
  canvas.onwebglcontextrestored=()=>location.reload()
}
window.react2006=(id,line)=>{if(!paused)play(id,line)}
init().catch(e=>{$('#error').textContent=e.message;console.error(e)})

})()
