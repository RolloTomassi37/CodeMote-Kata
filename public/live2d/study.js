import { AppDelegate } from './vendor/chunk/index2.js'
const $ = s => document.querySelector(s)
const portrait = $('#touch'), canvas = $('#live2d')
const round = window.StudyDialogue.session()
let paused = matchMedia('(prefers-reduced-motion: reduce)').matches
let renderer, manager, loaded = false, running = false, reaction = null, sayTimer, lookTimer, phase = 'ask'
const info = $('dialog')
let zoom=1.88, updateFrame
const framing=()=>$('.portrait').classList.contains('full')?1:Math.min(1.88,canvas.clientWidth/canvas.clientHeight*3)
function respond(kind, text) {
  reaction = {kind, start: performance.now()}
  clearTimeout(sayTimer)
  $('.bubble').hidden = !text
  $('.bubble').textContent = text || ''
  if(text) sayTimer = setTimeout(() => { $('.bubble').hidden = true }, 2150)
}
function showQuestion() {
  const state = round.read()
  phase = state.phase
  $('.lesson').textContent = phase==='end'?'本轮小结':state.title
  document.querySelectorAll('.progress i').forEach((el,i) => el.classList.toggle('on',i<=state.index))
  $('#speech').textContent = state.line
  $('#hint').hidden = phase !== 'ask'
  $('.choices').replaceChildren(...state.options.map((item,i)=>{
    const b=document.createElement('button'),n=document.createElement('b'),span=document.createElement('span')
    n.textContent='0'+(i+1)
    span.textContent=item.text
    b.disabled=!!item.disabled
    b.append(n,span)
    b.onclick=()=>choose(item.id)
    return b
  }))
}
function choose(id) {
  if(!round.act(id)) return
  showQuestion()
  const happy = phase==='end'||(phase==='explain' && !round.read().results.at(-1)?.revealed)
  respond(happy?'yes':phase==='retry'||phase==='hint'?'think':'idle')
  $('article').focus({preventScroll:true})
}
$('#hint').onclick=()=>choose('hint')
document.addEventListener('keydown',e=>{
  if(info.open||e.ctrlKey||e.metaKey||e.altKey||e.repeat||!/^\d$/.test(e.key)) return
  $('.choices').children[Number(e.key)-1]?.click()
})
function setLabel(button,text,on){
  button.title=text
  button.setAttribute('aria-label',text)
  button.setAttribute('aria-pressed',String(on))
}
$('#view').onclick=()=>{
  const full=$('.portrait').classList.toggle('full')
  setLabel($('#view'),full?'半身视角':'全身视角',full)
  if(!running)updateFrame?.()
}
function reconcile() {
  setLabel($('#pause'),paused?'继续动作':'暂停动作',paused)
  $('#pause path').setAttribute('d',paused?'M7 4l12 8-12 8z':'M8 5v14m8-14v14')
  if(!renderer)return
  const play=!document.hidden && !info.open && (!loaded || !paused)
  if(play && !running){running=true;renderer.run()}
  if(!play && running){running=false;renderer.stop()}
}
$('#pause').onclick=()=>{paused=!paused;reconcile()}
$('#info').onclick=()=>{info.showModal();reconcile()}
info.addEventListener('close',reconcile)
document.addEventListener('visibilitychange',reconcile)
window.addEventListener('pagehide',()=>{if(renderer){renderer.stop();running=false}})
window.addEventListener('pageshow',reconcile)
$('#retry').onclick=()=>location.reload()
portrait.onclick=()=>{
  const lines = {ask:'我在听。你会选哪一项？',hint:'别急，再读读题干。',retry:'换个思路，再试一次。',explain:'记住这个判断依据就好。',end:'辛苦啦，下次见！'}
  respond('tap',lines[phase])
}
function look(e) {
  if(!loaded || !running || info.open)return
  const box=canvas.getBoundingClientRect(),clamp=x=>Math.max(-1,Math.min(1,x))
  manager.onDrag(clamp((e.clientX-box.left-box.width*.5)/(box.width*.4)),clamp((box.top+box.height*.165*zoom-e.clientY)/(box.height*.6)))
  clearTimeout(lookTimer)
  lookTimer=setTimeout(()=>manager.onDrag(0,0),1900)
}
window.addEventListener('pointermove',look,{passive:true})
portrait.addEventListener('pointerdown',look,{passive:true})
document.documentElement.addEventListener('pointerleave',()=>manager?.onDrag(0,0))
function parameterRig(model){
  // Drive the Cubism mesh just before evaluation, after motion, drag and physics.
  const params=model._model.parameters, ids=new Map(Array.from(params.ids,(id,i)=>[id,i]))
  const set=(key,v)=>{if(ids.has(key))model.setParameterValueByIndex(ids.get(key),v)}
  const update=model.update.bind(model)
  let nextBlink=performance.now()+1450
  model.update=()=>{
    const now=performance.now()
    let blink=0
    if(now>=nextBlink){
      const t=(now-nextBlink)/185
      if(t<1)blink=Math.sin(t*Math.PI)**2
      else nextBlink=now+2500+Math.random()*2400
    }
    const f=reaction?(now-reaction.start)/1300:2
    const wave=f>=0&&f<1?Math.sin(Math.PI*f)**2:0
    const joy=reaction?.kind==='tap'||reaction?.kind==='yes'?wave:0
    const think=reaction?.kind==='think'?wave:0
    for(const side of ['L','R']){
      set('ParamEye'+side+'Open',(1-blink)*(1-joy*.96))
      set('ParamEye'+side+'Smile',joy)
      set('ParamBrow'+side+'Y',joy*.55-think*.28)
    }
    set('ParamCheek',joy*.68)
    set('ParamMouthForm',.3+joy*.7-think*.68)
    set('ParamMouthOpenY',joy*.35)
    if(joy||think) set('ParamAngleZ',-13*joy+12*think)
    update()
  }
}
function fail(message) {
  renderer?.stop()
  renderer=null;manager=null;loaded=false;running=false
  portrait.disabled=true
  $('#waiting').hidden=false
  $('#waiting span').textContent=message
  $('#retry').hidden=false
}
async function init(){
  if(!canvas.getContext('webgl2',{premultipliedAlpha:true,preserveDrawingBuffer:true}))throw Error('当前浏览器未启用 WebGL 2。')
  // Only the dedicated demo may contact the official Core host. Hosted builds use local assets.
  const demo=['127.0.0.1','localhost','[::1]'].includes(location.hostname)||location.protocol==='file:'
  const src=demo?'https://cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js':'./vendor/live2dcubismcore.min.js'
  await new Promise((resolve,reject)=>{
    const script=document.createElement('script')
    const failed=()=>reject(Error('无法加载 Cubism Core，请检查网络或本地运行库。'))
    const timer=setTimeout(failed,18000)
    script.onload=()=>{clearTimeout(timer);resolve()}
    script.onerror=()=>{clearTimeout(timer);failed()}
    script.src=src;script.referrerPolicy='no-referrer'
    document.head.appendChild(script)
  })
  renderer=new AppDelegate()
  renderer.initialize()
  renderer.releaseEventListener()
  renderer.changeModel('./arch/arch chan model0.model3.json')
  manager=renderer.subdelegates.at(0).getLive2DManager()
  const instance=manager._models.at(0)
  const start=performance.now()
  while(instance._state!==22){
    if(performance.now()-start>20000)throw Error('模型加载超时，请检查文件是否完整。')
    await new Promise(resolve=>setTimeout(resolve,30))
  }
  parameterRig(instance.getModel())
  const matrix=instance.getModelMatrix(),base=matrix.getArray()[0]
  const draw=instance.draw.bind(instance)
  // Frame the original mesh before rasterization to preserve texture detail.
  instance.draw=projection=>{
    const dest=framing()
    zoom=running?zoom+.22*(dest-zoom):dest
    matrix.scale(base*zoom,base*zoom)
    matrix.translateY(1-zoom+.04*(zoom-1))
    draw(projection)
  }
  updateFrame=()=>renderer?.subdelegates.at(0).update()
  new ResizeObserver(()=>{if(loaded&&!running)requestAnimationFrame(updateFrame)}).observe(canvas)
  renderer.run();running=true;loaded=true
  reconcile()
  portrait.disabled=false
  $('#waiting').hidden=true
  canvas.addEventListener('webglcontextlost',()=>fail('显示已中断，请重新加载模型。'))
}
showQuestion()
reconcile()
init().catch(err=>fail(err.message||'模型初始化失败。'))
