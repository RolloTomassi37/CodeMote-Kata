import {tutorName} from './tutor-name.js?v=1'
// Optional, device-local sign-in artwork. The player never reads form values.
const scenes = {
  rose: {title:'彩云之玫瑰', lines:['欢迎回来，','指挥官。']},
  tide: {title:'天际的潜水者', lines:['准备好','出发了吗？']},
  wind: {title:'Wind Catcher', lines:['下一程，','一起走吧。']}
}
const glyph = path => '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'+path+'</svg>'
const pause = glyph('<path fill="currentColor" d="M6 4h4v16H6zm8 0h4v16h-4z"/>')
const play = glyph('<path fill="currentColor" d="M6 3l14 9-14 9z"/>')
const swap = glyph('<path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M3 8h17l-4-4M21 16H4l4 4"/>')
const pref = 'arch.greeting'
function read(key){try{return localStorage.getItem(key)}catch{return null}}
function store(key,value){try{localStorage.setItem(key,value)}catch{}}

// Keep only pre-rendered artwork in this origin's storage. A signed-out page never
// fetches protected URLs, and no identity, form field or session token is persisted here.
const version='v1'
const prefKey=pref+'.local'
const smallScreen=()=>matchMedia('(max-width:600px), (pointer:coarse) and (max-height:600px)').matches
const installed=()=>navigator.standalone===true||matchMedia('(display-mode: standalone)').matches
let account, sessionSignal, activeDownload, notice=''

async function localMedia(mode,value){
  const db=await new Promise((resolve,reject)=>{
    const req=indexedDB.open('arch-login-art',1)
    req.onupgradeneeded=()=>req.result.createObjectStore('art')
    req.onsuccess=()=>resolve(req.result)
    req.onerror=()=>reject(req.error)
  })
  try{
    return await new Promise((resolve,reject)=>{
      const tx=db.transaction('art',mode==='read'?'readonly':'readwrite')
      const table=tx.objectStore('art')
      const req=mode==='read'?table.get('current'):mode==='clear'?table.clear():table.put(value,'current')
      tx.oncomplete=()=>resolve(req.result)
      tx.onabort=()=>reject(tx.error)
    })
  }finally{db.close()}
}

async function clearMedia(disable){
  activeDownload?.abort()
  store(prefKey,disable?'off':'')
  store(pref,'')
  store(pref+'.pause','')
  await localMedia('clear')
}

export function displaySettings(){
  const slot=document.querySelector('#art-pref')
  if(!slot||sessionSignal?.aborted||!account||!smallScreen())return
  const enabled=read(prefKey)===version
  slot.hidden=false
  slot.className='row'
  slot.innerHTML='<div class="grow"><strong>本机登录动画</strong><small></small></div><button type="button" class="soft"></button>'
  slot.querySelector('small').textContent=notice||(enabled?'已保存在本机。退出后，在本机打开登录页的人都能看到动画。':'下载约 4.3 MB，仅在本机登录页播放。')
  const button=slot.querySelector('button')
  button.textContent=activeDownload?'取消下载':enabled?'关闭并清除':'开启'
  button.onclick=async()=>{
    if(!activeDownload&&!enabled){store(prefKey,'');return download()}
    button.disabled=true
    try{await clearMedia(true);notice='已关闭并清除本机动画。'}
    catch{notice='本机存储清理失败，请检查浏览器存储权限。'}
    displaySettings()
  }
}

async function download(){
  if(activeDownload||!account||sessionSignal.aborted)return
  const controller=activeDownload=new AbortController()
  const signal=controller.signal,session=sessionSignal
  const cancel=()=>controller.abort()
  session.addEventListener('abort',cancel,{once:true})
  notice='正在保存本机动画…'
  displaySettings()
  try{
    const get=async(file,type)=>{
      const res=await fetch('./api/login-art/'+file,{signal,cache:'no-store',headers:{'X-Study-Account':account}})
      if(!res.ok||res.headers.get('Content-Type')?.split(';')[0]!==type)throw Error()
      return res
    }
    const list=await (await get('list.json','application/json')).json()
    const clips=list.clips.filter(id=>Object.hasOwn(scenes,id))
    if(!clips.length){notice='当前服务器没有可用动画。';return}
    const files={}
    for(const id of clips){
      for(const [ext,type] of [['.jpg','image/jpeg'],['.mp4','video/mp4']]){
        files[id+ext]=await (await get(id+ext,type)).arrayBuffer()
      }
    }
    if(signal.aborted||read(prefKey)==='off')return
    await localMedia('save',{version,clips,files})
    if(signal.aborted||read(prefKey)==='off')return
    store(prefKey,version)
    notice=''
  }catch{
    if(!signal.aborted)notice='下载未完成，请检查网络和设备存储后重试。'
  }finally{
    session.removeEventListener('abort',cancel)
    if(activeDownload===controller)activeDownload=null
    displaySettings()
  }
}

export async function prepare(profile,signal){
  if(signal.aborted)return
  account=profile?.admin?profile.username:null
  sessionSignal=signal
  signal.addEventListener('abort',()=>{account=null},{once:true})
  const state=read(prefKey)
  if(!account){
    if(state&&state!=='off')await clearMedia(false)
    return
  }
  if(!smallScreen()||state==='off')return
  if(state===version){
    const saved=await localMedia('read')
    if(saved?.version===version||signal.aborted)return
    store(prefKey,'')
  }
  if(installed()&&!navigator.connection?.saveData)await download()
}

export async function mount(form,signal){
  if(signal.aborted||!form.isConnected)return
  if(!smallScreen()||read(prefKey)!==version)return
  const media=await localMedia('read')
  if(media?.version!==version)return
  const ids=media.clips.filter(id=>Object.hasOwn(scenes,id))
  if(!ids.length||signal.aborted||!form.isConnected||form.matches(':focus-within'))return

  const host=form.parentElement
  const art=document.createElement('section')
  art.className='login-art'
  art.setAttribute('aria-label','登录动画')
  art.innerHTML='<div class="art-film" aria-hidden="true"></div>'+
    '<div class="art-intro" aria-live="polite"><strong></strong><span></span></div>'+
    '<button type="button" class="art-control"></button>'+
    '<button type="button" class="art-next">'+swap+'<span>切换角色</span></button>'
  art.prepend(form.querySelector('.brand').cloneNode(true))
  const film=art.querySelector('.art-film'),control=art.querySelector('.art-control')
  const next=art.querySelector('.art-next'),caption=art.querySelector('.art-intro')
  const motion=matchMedia('(prefers-reduced-motion: reduce)')
  const viewport=window.visualViewport
  const listen=(node,event,fn)=>node?.addEventListener(event,fn,{signal})
  let current=Math.max(0,ids.indexOf(read(pref))), video
  const urls=[]
  function asset(file,type){
    const url=URL.createObjectURL(new Blob([media.files[file]],{type}))
    urls.push(url)
    return url
  }
  let stopped=motion.matches||navigator.connection?.saveData||read(pref+'.pause')==='1'
  next.hidden=ids.length===1

  function state(playing){
    control.innerHTML=playing?pause:play
    control.setAttribute('aria-label',playing?'暂停动画':'播放动画')
  }
  function release(){
    const old=video
    video=null
    for(const url of urls.splice(0))URL.revokeObjectURL(url)
    if(!old)return
    old.pause()
    old.removeAttribute('src')
    old.load()
    old.remove()
  }
  function detach(){
    release()
    art.remove()
    host.classList.remove('with-art','typing-art')
  }
  function sync(){
    if(!video||signal.aborted)return
    const writing=form.querySelector('input:focus:not([type=checkbox])')
    const keyboard=Boolean(writing&&viewport&&viewport.height<innerHeight*.82)
    host.classList.toggle('typing-art',keyboard)
    if(stopped||document.hidden||keyboard||!art.offsetHeight){
      video.pause()
      state(false)
      return
    }
    const v=video
    if(!v.hasAttribute('src'))v.src=asset(ids[current]+'.mp4','video/mp4')
    v.play().catch(()=>{if(video===v&&v.paused)state(false)})
  }
  function select(){
    release()
    const id=ids[current],scene=scenes[id]
    const v=video=document.createElement('video')
    v.muted=true
    v.defaultMuted=true
    v.playsInline=true
    v.loop=true
    v.preload='none'
    v.disablePictureInPicture=true
    v.setAttribute('webkit-playsinline','')
    art.dataset.clip=id
    caption.firstElementChild.innerText=scene.lines.join('\n')
    caption.lastElementChild.textContent=tutorName
    next.title=tutorName+' · '+scene.title
    next.setAttribute('aria-label','切换角色，当前为'+next.title)
    control.hidden=false
    state(false)
    const still=new Image()
    still.alt=''
    let failed=false
    still.onerror=()=>{if(film.contains(still)&&(failed||!v.hasAttribute('src')))detach()}
    v.onplaying=()=>{if(video===v){v.classList.add('playing');still.hidden=true;state(true)}}
    v.onpause=()=>{if(video===v)state(false)}
    v.onerror=()=>{
      if(video!==v)return
      failed=true
      release()
      if(still.complete&&!still.naturalWidth)return detach()
      still.hidden=false
      control.hidden=true
    }
    film.replaceChildren(still,v)
    still.src=asset(id+'.jpg','image/jpeg')
    sync()
  }
  listen(control,'click',()=>{
    if(!video)return
    stopped=!video.paused
    store(pref+'.pause',stopped?'1':'0')
    sync()
  })
  listen(next,'click',()=>{
    current=(current+1)%ids.length
    store(pref,ids[current])
    select()
  })
  listen(motion,'change',()=>{if(motion.matches){stopped=true;sync()}})
  listen(document,'visibilitychange',sync)
  listen(window,'pagehide',()=>video?.pause())
  listen(window,'pageshow',sync)
  listen(window,'storage',e=>{if(e.key===prefKey&&e.newValue!==version)detach()})
  listen(viewport,'resize',sync)
  listen(window,'resize',sync)
  listen(form,'focusin',sync)
  listen(form,'focusout',()=>requestAnimationFrame(sync))
  signal.addEventListener('abort',detach,{once:true})
  host.classList.add('with-art')
  host.prepend(art)
  select()
}
