import {portraitOptions} from './portrait-motion.mjs?v=8.3'

// The app replaces whole views. Keep one canvas across questions and the mobile dialog.
let player, loading, active, resetPose
let visible=false
const motion=matchMedia('(prefers-reduced-motion: reduce)')
const paused=()=>localStorage.readerMotion ? localStorage.readerMotion==='off' : motion.matches
const mediaURL=name=>new URL('./api/reader/'+name,import.meta.url).href

function loadEngine(frame){
 // The Cubism 2 bundle installs its own global PIXI. Isolate it from the study player's Cubism 4.
 frame.hidden=true
 document.body.append(frame)
 const runtime=frame.contentWindow
 return new Promise((resolve,reject)=>{
  const script=runtime.document.createElement('script')
  script.src=mediaURL('engine.js')
  script.onload=()=>resolve(runtime.ReadingCompanion)
  script.onerror=()=>reject(Error('伴读组件加载失败'))
  runtime.document.head.append(script)
 })
}

async function createPlayer(){
 const canvas=document.createElement('canvas')
 const frame=document.createElement('iframe')
 try{
  const reader=await loadEngine(frame)
  const model=await reader.mount({canvas,...portraitOptions})
  return {node:canvas,model,play:()=>model.play(),pause:()=>model.pause(),
   destroy(){try{model.destroy()}finally{frame.remove()}}}
 }catch{
  frame.remove()
  // The fallback is rendered from the same forward-facing clip.
  const video=document.createElement('video')
  video.muted=video.loop=video.playsInline=true
  video.setAttribute('aria-hidden','true')
  video.addEventListener('error',()=>{
   if(player?.node===video && active)active.dataset.state='missing'
  })
  video.src=mediaURL('reader.webm')
  return {node:video,play:()=>video.play().catch(()=>{}),pause:()=>video.pause(),
   destroy(){video.removeAttribute('src');video.load()}}
 }
}

function syncPlayback(){
 if(!active)return
 const label=paused()?'播放':'暂停'
 const control=active.querySelector('.reader-play')
 control.textContent=label
 control.setAttribute('aria-label',label+'伴读动画')
 if(!player)return
 if(visible&&!document.hidden&&!paused()&&!active.hasAttribute('folded'))player.play()
 else player.pause()
}

function attach(){
 if(!active || !visible || active.hasAttribute('folded'))return
 if(!player){
  loading??=createPlayer().then(result=>{
   loading=null
   if(!active){result.destroy();return}
   player=result
   attach()
  })
  return
 }
 const portrait=active.querySelector('.reader-portrait')
 const fresh=!portrait.contains(player.node)
 if(fresh)portrait.replaceChildren(player.node)
 active.dataset.state=player.model?'live':player.node.error?'missing':'loop'
 syncPlayback()
 if(fresh&&active.hasAttribute('review'))glance(0,true)
}

const observer=new IntersectionObserver(entries=>{
 for(const entry of entries){
  if(entry.target!==active)continue
  visible=entry.isIntersecting
  if(visible)attach()
  else syncPlayback()
 }
})
document.addEventListener('visibilitychange',syncPlayback)
motion.addEventListener('change',syncPlayback)

function glance(x=0,respond=false){
 const model=player?.model
 if(!model?.playing)return
 clearTimeout(resetPose)
 model.setPose({ANGLE_X:x*2,EYE_BALL_X:x*7,BZX:respond?1.6:0})
 resetPose=setTimeout(()=>model.setPose({}),respond?550:700)
}

export function readerCue(message,respond=false){
 if(!active)return
 active.querySelector('.reader-note').textContent=message
 glance(0,respond)
}

class StudyReader extends HTMLElement{
 connectedCallback(){
  active=this
  this.toggleAttribute('folded',localStorage.readerFold==='yes')
  this.querySelector('.reader-play').onclick=()=>{
   localStorage.readerMotion=paused()?'on':'off'
   syncPlayback()
  }
  this.querySelector('.reader-fold').onclick=()=>{
   const folded=this.toggleAttribute('folded')
   localStorage.readerFold=folded?'yes':'no'
   this.updateFold()
   if(!folded)attach()
   syncPlayback()
  }
  let last=0
  this.querySelector('.reader-portrait').onpointermove=e=>{
   if(e.pointerType!=='mouse'||e.timeStamp-last<90)return
   last=e.timeStamp
   const box=e.currentTarget.getBoundingClientRect()
   glance(2*(e.clientX-box.left)/box.width-1)
  }
  this.updateFold()
  syncPlayback()
  observer.observe(this)
 }
 updateFold(){
  const button=this.querySelector('.reader-fold')
  const folded=this.hasAttribute('folded')
  button.textContent=folded?'展开伴读':'收起'
  button.setAttribute('aria-expanded',String(!folded))
 }
 disconnectedCallback(){
  observer.unobserve(this)
  if(active!==this)return
  active=null
  visible=false
  player?.pause()
  clearTimeout(resetPose)
  queueMicrotask(()=>{
   if(active){player?.model?.setPose({});return}
   player?.destroy()
   player=null
  })
 }
}
customElements.define('study-reader',StudyReader)
