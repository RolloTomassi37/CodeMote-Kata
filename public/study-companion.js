import {actions, cue} from './study-cues.js?v=1'
import {createPlayer} from './study-player.js?v=1'
import {tutorName} from './tutor-name.js?v=1'

const skins={rose:'彩云之玫瑰',wind:'Wind Catcher',tide:'天际的潜水者'}
const envelope='<svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" fill="none" aria-hidden="true"><rect x="2.5" y="4.5" width="19" height="15" rx="3"/><path d="m3 6 8 6q1 1 2 0l8-6"/></svg>'
const pref='arch.studyPal.'
function get(key){try{return localStorage.getItem(pref+key)}catch{return null}}
function save(key,value){try{localStorage.setItem(pref+key,value)}catch{}}

export function companion({available,icon,signal,due}){
  const choices=available.filter(key=>Object.hasOwn(skins,key))
  if(!choices.length||signal.aborted)return
  const reduced=matchMedia('(prefers-reduced-motion: reduce)')
  const defaultStatic=()=>reduced.matches||navigator.connection?.saveData
  let enabled=get('enabled')!=='off', paused=get('motion')==='off'||(get('motion')!=='on'&&defaultStatic())
  let skin=choices.includes(get('skin'))?get('skin'):choices[0]
  let current=cue('login',{due:due()}), player, talk=0, state, chat=false, beforePreview
  let topic
  const bar=document.createElement('div'), panel=document.createElement('dialog')
  bar.className='study-pal'
  bar.setAttribute('role','region')
  bar.setAttribute('aria-label','Live2D 伴学')
  bar.innerHTML=`<div class="pal-strip">
    <button type="button" class="pal-face" aria-label="轻触角色互动" title="轻触头部或肩膀"><img alt="" draggable="false"></button>
    <div class="pal-speech" aria-live="polite" aria-atomic="true"><div class="pal-name"><strong></strong><span></span></div><div class="pal-line"></div></div>
    <div class="pal-tools">
      <button type="button" data-pal="talk">${icon('messages-square',17)}对话</button>
      <button type="button" data-pal="mail">${envelope}来信</button>
      <button type="button" data-pal="expand" aria-label="伴学角色与动作" title="伴学角色与动作">${icon('expand',17)}<span>角色</span></button>
    </div></div>`
  const face=bar.querySelector('.pal-face'), poster=face.querySelector('img')
  const strip=bar.firstElementChild
  const previews=['mail','talk1','talk2','talk3','head','touch','start','right','wrong','finish','home','idle']
  const labels={start:'出题',right:'答对',wrong:'答错',finish:'结算',home:'返航'}
  panel.className='pal-panel'
  panel.setAttribute('aria-label','伴学设置')
  panel.innerHTML=`<div class="pal-title"><h2>${tutorName} · 伴学设置</h2><button type="button" data-pal="close" aria-label="关闭伴学设置">${icon('x')}</button></div>
    <div class="pal-stage"></div><div class="pal-caption" aria-live="polite"></div>
    <div class="pal-skins" role="group" aria-label="切换形象">${choices.map(k=>`<button type="button" data-skin-key="${k}"><img alt=""><b>${skins[k]}</b></button>`).join('')}</div>
    <div class="pal-title"><b>动作预览</b><span class="pal-status"></span></div>
    <div class="pal-preview">${previews.map(key=>`<button type="button" data-pal="${key}">${labels[key]||actions[cue(key).motion]}</button>`).join('')}</div>
    <div class="pal-title"><button type="button" data-pal="pause"></button><button type="button" data-pal="off">${icon('eye-off',16)}隐藏伴学</button></div>`
  const pause=panel.querySelector('[data-pal="pause"]')
  function status(next){
    state=next
    poster.hidden=state==='ready'||state==='miss'
    bar.dataset.state=state
    panel.querySelector('.pal-status').textContent=({
      ready:'轻触头部或肩膀互动', loading:'正在加载角色…', paused:'静态形象',
      fallback:'暂用静态形象', miss:'动作不可用，已回到待机'
    })[state]||''
    const retry=state==='fallback'||state==='miss'
    pause.innerHTML=icon(retry?'refresh-cw':paused?'play':'pause',16)+(retry?'重试动画':paused?'开启动画':'暂停动画')
  }
  function load(){
    player?.dispose()
    player=null
    face.dataset.skin=skin
    poster.src='./api/study-art/'+skin+'/portrait.jpg'
    for(const el of panel.querySelectorAll('[data-skin-key]'))el.setAttribute('aria-pressed',String(el.dataset.skinKey===skin))
    status(paused?'paused':'loading')
    if(!paused){
      try{player=createPlayer(face,status)}catch{status('fallback')}
    }
    update()
  }
  function update(){
    if(!enabled||signal.aborted)return
    const {motion,label,line,event}=current
    bar.dataset.event=event
    bar.dataset.action=motion
    bar.querySelector('strong').textContent=tutorName
    bar.querySelector('.pal-name span').textContent=label
    bar.querySelector('.pal-line').textContent=line
    panel.querySelector('.pal-caption').textContent=label+' · '+line
    panel.querySelectorAll('.pal-preview button').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.pal===event)))
    player?.motion(motion)
  }
  // Keep the same canvas when the app replaces a question or opens its tutor sheet.
  function place(){
    if(!enabled||signal.aborted||panel.open)return
    // The lantern portrait owns the chat. Keep the selected skin on the exercise.
    const reader=document.querySelector('study-reader')
    if(reader?.closest('.reader-coach'))return bar.remove()
    const sheet=!reader&&document.querySelector('#sheet.help[open] .tutor')
    const target=sheet||document.querySelector('.era-result')||document.querySelector('.era-body, .era-end, .welcome .entry')
    const inChat=!reader&&chat&&(sheet?.querySelector('#chat')||document.querySelector('.workspace:not(.narrow) aside .follow, .duo .modelLine'))
    const atTop=['history','blocked','favorite'].includes(current.event)
    const anchor=!atTop&&document.querySelector('#feedback')
    const after=document.querySelector('main .cover, main .heading, .era-head, .paper .meta')
    if(inChat&&inChat.getClientRects().length)inChat.before(bar)
    else if(target)target.prepend(bar)
    else if(anchor&&anchor.getClientRects().length)anchor.before(bar)
    else if(after)after.after(bar)
  }
  function react(event,data){
    if(!enabled||signal.aborted)return
    if(data?.module||['home','login','saved','bank','review','learn','coach','finish','subject','start','next','chapter'].includes(event)){
      if(topic!==data?.module)talk=0
      topic=data?.module
    }
    chat=['thinking','reply','unavailable'].includes(event)
    if(event)current=cue(event,{due:due(),...data})
    if(panel.open&&event)beforePreview=current
    place()
    if(!event)return
    update()
  }
  function open(){
    if(!enabled||panel.open)return
    beforePreview=current
    for(const el of panel.querySelectorAll('[data-skin-key]')){
      const image=el.querySelector('img')
      if(!image.hasAttribute('src'))image.src='./api/study-art/'+el.dataset.skinKey+'/portrait.jpg'
    }
    document.body.append(panel)
    panel.querySelector('.pal-stage').append(face)
    panel.showModal()
  }
  function toggle(value){
    enabled=value
    save('enabled',enabled?'on':'off')
    if(enabled){
      current=cue('login',{due:due()})
      place()
      load()
    }else{
      if(panel.open)panel.close()
      bar.remove()
      player?.dispose()
      player=null
    }
  }
  function interact(e){
    const btn=e.target.closest('button')
    if(!btn||signal.aborted)return
    const key=btn.dataset.pal
    if(btn===face){
      const box=face.getBoundingClientRect()
      const head=e.detail===0||e.clientY<box.top+box.height*.59
      current=cue(head?'head':'touch')
    }else if(btn.dataset.skinKey){
      if(btn.dataset.skinKey===skin)return
      skin=btn.dataset.skinKey
      save('skin',skin)
      current=cue('login',{due:due()})
      return load()
    }else if(key==='expand')return open()
    else if(key==='close')return panel.close()
    else if(key==='off')return toggle(false)
    else if(key==='pause'){
      paused=state==='fallback'||state==='miss'?false:!paused
      save('motion',paused?'off':'on')
      return load()
    }else if(key==='talk'){
      current=cue('talk'+(talk++%3+1),{module:topic})
    }else if(key)current=cue(key,{due:due(),kind:'choice',done:1,module:topic})
    else return
    update()
  }
  panel.addEventListener('close',()=>{
    strip.prepend(face)
    panel.remove()
    if(signal.aborted)return
    if(beforePreview!==current){
      current=beforePreview
      update()
    }
    place()
  })
  panel.addEventListener('click',interact)
  bar.addEventListener('click',interact)
  face.addEventListener('pointermove',e=>{
    if(e.pointerType!=='mouse')return
    const box=face.getBoundingClientRect()
    player?.focus((e.clientX-box.left)/box.width,(e.clientY-box.top)/box.height)
  })
  face.addEventListener('pointerleave',()=>player?.focus(.5,.5))
  reduced.addEventListener('change',()=>{
    if(!enabled||get('motion'))return
    paused=defaultStatic()
    load()
  },{signal})
  signal.addEventListener('abort',()=>{
    player?.dispose()
    bar.remove()
    panel.remove()
  },{once:true})
  if(enabled)load()
  return {react,place,toggle:()=>toggle(!enabled),get enabled(){return enabled}}
}
