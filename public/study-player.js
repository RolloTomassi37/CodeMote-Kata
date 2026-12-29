// The private, same-origin runtime is loaded only for a visible, enabled companion.
const base = new URL('./api/study-art/', import.meta.url)
const cameras = { // Face centres and crop widths in 480-unit model coordinates.
  rose: [186, 103, 145], wind: [210, 129, 137], tide: [216, 149, 202]
}
const release = model => model?.destroy({children:true, texture:true, baseTexture:true})
let runtime
async function libraries(){
  for(const file of ['core', 'pixi', 'pixi-csp', 'display']){
    const url = new URL('vendor/'+file+'.js', base).href
    if(document.querySelector('script[src="'+url+'"]'))continue
    await new Promise((resolve,reject)=>{
      const s=document.createElement('script')
      s.src=url
      s.onload=resolve
      s.onerror=()=>{s.remove();reject(Error('runtime'))}
      document.head.append(s)
    })
  }
  return window.PIXI
}

export function createPlayer(stage, status){
  let renderer, scene, model, frame, last=0, generation=0, serial=0
  let visible=false, stopped=false, failed=false, loading=false, queued='Idle'
  const running=()=>visible&&!document.hidden&&!stopped&&!failed
  const destroy=()=>{
    generation++;serial++
    cancelAnimationFrame(frame)
    if(model)scene.removeChild(model)
    release(model)
    renderer?.view.remove()
    renderer?.destroy(true)
    renderer=scene=model=null
    loading=false
  }
  const fail=()=>{
    if(stopped||failed)return
    failed=true
    destroy()
    status('fallback')
  }
  function tick(now){
    if(!running()||!model)return
    if(now-last>=1000/25-1){
      try{
        model.update(Math.min(80,now-last))
        renderer.render(scene)
        last=now
      }catch{return fail()}
    }
    frame=requestAnimationFrame(tick)
  }
  async function play(group){
    const n=++serial
    queued=group
    if(!model||!running())return
    queued=null
    const manager=model.internalModel.motionManager
    try{
      const clip=await manager.loadMotion(group,0)
      if(n!==serial||!model)return
      if(!running()){queued=group;return}
      if(!clip)throw Error('missing clip')
      clip.setIsLoop(group==='Idle')
      manager.stopAllMotions()
      if(!await model.motion(group,0,3)&&n===serial)throw Error('motion unavailable')
    }catch{
      if(n!==serial)return
      if(group==='Idle')return fail()
      status('miss')
      void play('Idle')
    }
  }
  async function load(){
    const id=++generation
    loading=true
    status('loading')
    try{
      const pixi=await (runtime??=libraries().catch(e=>{runtime=null;throw e}))
      if(generation!==id)return
      // A single canvas, fixed pixel budget and manual clock on all screen densities.
      renderer=new pixi.Renderer({width:640,height:400,backgroundAlpha:0,antialias:false,
        resolution:1,powerPreference:'low-power'})
      renderer.view.addEventListener('webglcontextlost',e=>{
        if(generation===id){e.preventDefault();fail()}
      })
      scene=new pixi.Container()
      const skin=stage.dataset.skin
      const url=new URL(skin+'/model3.json',base)
      const loaded=await pixi.live2d.Live2DModel.from(url.href,{
        autoUpdate:false,autoInteract:false,motionPreload:'NONE'
      })
      if(generation!==id){release(loaded);return}
      model=loaded
      const [x,y,w]=cameras[skin]
      model.scale.set(640*480/(model.internalModel.height*w))
      model.position.set(320-x*640/w,200-y*640/w)
      scene.addChild(model)
      model.internalModel.motionManager.on('motionStart',group=>{
        if(generation===id&&renderer)renderer.view.dataset.motion=group
      })
      renderer.view.setAttribute('aria-hidden','true')
      stage.append(renderer.view)
      loading=false
      if(queued)await play(queued)
      if(generation!==id)return
      status('ready')
      update()
    }catch{if(generation===id)fail()}
  }
  function update(){
    cancelAnimationFrame(frame)
    if(!running())return
    if(!model){if(!loading)void load();return}
    if(queued)void play(queued)
    last=performance.now()-42
    frame=requestAnimationFrame(tick)
  }
  const observer=new IntersectionObserver(entries=>{
    visible=entries.at(-1).isIntersecting
    update()
  })
  observer.observe(stage)
  document.addEventListener('visibilitychange',update)
  return {
    motion(group){void play(group)},
    focus(x,y){
      if(model&&running())model.focus(x*640,y*400)
    },
    dispose(){
      stopped=true
      observer.disconnect()
      document.removeEventListener('visibilitychange',update)
      destroy()
    }
  }
}
