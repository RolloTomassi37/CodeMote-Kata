import * as T from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js'

// A small physical desk figurine. Dimensions are in head radii, front is +Z.
function teacher(){
  const body=new T.Group(), head=new T.Group()
  body.add(head)
  head.position.y=1.38
  const skin=0xffdbc2, hair=0x873c2e, green=0x155454, cream=0xfff5d9, gold=0xffc568
  function mesh(parent,geo,color,x,y,z,flat=false){
    const material=flat?new T.MeshBasicMaterial({color}):new T.MeshStandardMaterial({color,roughness:.7,metalness:color===gold?.28:0})
    const m=new T.Mesh(geo,material)
    m.position.set(x,y,z)
    parent.add(m)
    return m
  }
  function ball(p,c,x,y,z,w,h,d,basic){
    const m=mesh(p,new T.SphereGeometry(1,32,24),c,x,y,z,basic)
    m.scale.set(w,h,d)
    return m
  }
  function line(p,c,pts,r){
    const curve=new T.CatmullRomCurve3(pts.map(v=>new T.Vector3(...v)))
    return mesh(p,new T.TubeGeometry(curve,20,r,8,false),c,0,0,0)
  }
  function lock(pts,width,color){
    const curve=new T.CatmullRomCurve3(pts.map(v=>new T.Vector3(...v)))
    const shape=new T.SphereGeometry(1,24,24)
    const pos=shape.attributes.position
    for(let i=0;i<pos.count;i++){
      const t=(1-pos.getY(i))/2,v=curve.getPointAt(t)
      const side=new T.Vector3().crossVectors(curve.getTangentAt(t),new T.Vector3(0,0,1)).normalize()
      v.addScaledVector(side,pos.getX(i)*width*(1.25-.65*t))
      pos.setXYZ(i,v.x,v.y,v.z+pos.getZ(i)*width*.60)
    }
    shape.computeVertexNormals()
    const m=mesh(head,shape,color,0,0,0)
    m.material.side=T.DoubleSide
    return m
  }
  // Bob, cheeks and separate fringe locks.
  ball(head,0x672c25,0,.08,-.31,1.13,1.08,.89)
  ball(head,skin,0,-.04,.025,1,.93,.91)
  ball(head,hair,0,.38,-.1,1.102,.865,1.012)
  const eyes=[],smiles=[]
  for(const s of [-1,1]){
    ball(head,skin,s*.93,-.27,.04,.16,.20,.11)
    ball(head,0xeb937e,s*.615,-.37,.668,.128,.046,.012).rotation.y=s*.63
    ball(head,gold,s*.967,-.47,.23,.042,.09,.042)
    const eye=new T.Group()
    eye.position.set(s*.385,-.15,.851)
    eye.rotation.y=s*.375
    head.add(eye); eyes.push(eye)
    ball(eye,0x382d38,0,.006,0,.152,.211,.055)
    ball(eye,0x22615d,0,-.015,.018,.135,.18,.046)
    ball(eye,0x101e2c,0,.025,.044,.102,.139,.04)
    ball(eye,0x61dec0,0,-.112,.066,.068,.028,.012,true)
    ball(eye,0xffffff,-.048,.085,.083,.045,.047,.012,true)
    ball(eye,0xffffff,.06,-.042,.081,.018,.018,.012,true)
    line(eye,0x48232a,[[-s*.147,.065,0],[0,.192,.03],[s*.131,.124,.015],[s*.183,.137,0]],.019)
    const smile=line(head,0x492728,[[s*.235,-.155,.922],[s*.38,-.055,.89],[s*.54,-.14,.81]],.025)
    smiles.push(smile);smile.visible=false
    line(head,0x673930,[[s*.23,.153,.921],[s*.374,.195,.867],[s*.52,.155,.789]],.021)
    for(let i=0;i<3;i++){
      const z=.34-i*.235
      lock([[s*.49,.98,z],[s*.93,.5,z],[s*1.01,-.26,z+.035],[s*.86,-.90,z+.06],[s*.70,-.94,z+.15]],.24, [0x9d4930,0x81352a,0x6b3024][i])
    }
    lock([[s*.56,.925,.44],[s*.85,.52,.534],[s*.89,-.02,.536],[s*.757,-.65,.61]],.19,0xa34c34)
  }
  lock([[-.38,1.06,.41],[-.18,.87,.766],[.45,.54,.865],[.89,.31,.56]],.36,0xad5435)
  lock([[-.23,1.13,.33],[.47,.87,.53],[.86,.56,.54],[.99,.18,.46]],.235,0x974129)
  lock([[-.26,1.02,.51],[-.025,.73,.9],[.37,.43,.926],[.67,.24,.755]],.175,0xb25535)
  lock([[-.31,.99,.51],[-.45,.69,.804],[-.695,.36,.738],[-.875,.084,.631]],.238,0xa24a30)
  lock([[-.315,.856,.684],[-.294,.57,.91],[-.417,.259,.89]],.137,0xbb623e)
  for(let i=0;i<2;i++)line(head,gold,[[-.865,.335-i*.12,.671],[-.739,.395-i*.12,.821],[-.578,.45-i*.12,.88]],.024)
  line(head,0x893d39,[[-.12,-.44,.842],[0,-.49,.829],[.12,-.44,.842]],.018)
  ball(head,0xffc5a7,0,-.305,.91,.035,.025,.03)
  // Outfit, sleeves, collar, music folio and hands.
  ball(body,green,0,-.423,0,.706,1.02,.459)
  mesh(body,new T.CylinderGeometry(.62,.833,.65,48),0x193f4d,0,-1.234,0)
  ball(body,cream,0,.136,.275,.367,.562,.212)
  ball(body,cream,0,.47,.041,.355,.23,.342)
  for(const s of [-1,1]){
    line(body,0x227168,[[s*.349,.343,.238],[s*.292,.13,.439],[0,-.477,.485]],.061)
    ball(body,green,s*.654,-.21,.02,.246,.605,.265).rotation.z=s*.194
    ball(body,green,s*.617,-.621,.30,.239,.23,.439).rotation.y=-s*.526
  }
  ball(body,gold,0,.215,.507,.092,.092,.046)
  ball(body,0x198d86,0,.217,.545,.061,.061,.024)
  const book=new T.Group()
  book.position.set(.011,-.529,.621);book.rotation.z=-.115;body.add(book)
  const box=(x,y,z,w,h,d,c)=>mesh(book,new RoundedBoxGeometry(w,h,d,2,.035),c,x,y,z)
  box(0,0,0,.901,1.12,.15,0x113343)
  box(.042,.018,0,.853,1.066,.104,0xfde9c4)
  box(0,0,.069,.914,1.12,.041,0x145165)
  for(const s of [-1,1]){
    box(s*.393,0,.092,.013,.984,.006,gold)
    box(0,s*.485,.092,.787,.014,.006,gold)
    ball(body,skin,s*.457,-.559,.705,.149,.186,.106).rotation.z=-s*.39
    ball(body,skin,s*.367,-.489,.763,.076,.102,.06).rotation.z=-s*.53
  }
  line(book,gold,[[-.082,-.076,.112],[-.082,.168,.112],[.122,.219,.112],[.122,-.03,.112]],.021)
  for(const s of [-1,1])ball(book,gold,.02+s*.103,-.084+s*.025,.112,.068,.046,.024).rotation.z=.2
  return {body,move(t,phase,reduce){
    const happy=phase==='explain'||phase==='end'
    const think=phase==='retry'||phase==='hint'
    head.rotation.z=(think?.135:happy?-.065:0)+.012*Math.sin(t*1.55)
    head.rotation.y=.036*Math.sin(t*1.22)
    head.position.y=1.38+.017*Math.sin(t*2.2)
    for(const eye of eyes){
      eye.visible=!happy
      eye.scale.y=reduce?1:1-.97*Math.pow(Math.max(0,Math.cos(t*1.45-2.9)),240)
    }
    for(const smile of smiles)smile.visible=happy
  }}
}

// Only accept bounded, self-contained, static glTF 2.0 binaries. Never fetch external resources.
async function importModel(bytes){
  const v=new DataView(bytes)
  if(bytes.byteLength>16777216||v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||
     v.getUint32(8,true)!==bytes.byteLength||v.getUint32(16,true)!==0x4e4f534a) throw Error('GLB')
  const length=v.getUint32(12,true)
  if(length>2e6||length>bytes.byteLength-20)throw Error('header')
  const data=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,length)))
  if(data.buffers?.length!==1||data.buffers[0].uri!=null||data.images?.some(x=>x.uri!=null||!['image/png','image/jpeg','image/webp'].includes(x.mimeType))||
     data.nodes?.length>2000||data.images?.length>32||data.accessors?.reduce((n,a)=>n+a.count,0)>5000000)throw Error('model limits')
  const manager=new T.LoadingManager()
  manager.setURLModifier(url=>{if(!url.startsWith('blob:'))throw Error('embedded textures only');return url})
  const {scene:body}=await new GLTFLoader(manager).parseAsync(bytes,'')
  const box=new T.Box3().setFromObject(body),size=box.getSize(new T.Vector3())
  const f=Math.min(4.15/size.y,3.9/size.x)
  if(!(f>0&&Number.isFinite(f)))throw Error('bounds')
  body.position.sub(box.getCenter(new T.Vector3())).multiplyScalar(f)
  body.scale.multiplyScalar(f)
  return {body,move(){}}
}

globalThis.createStudyModel=async (host,bytes)=>{
  const scene=new T.Scene(),turn=new T.Group(),camera=new T.OrthographicCamera(-2,2,2,-2,.01,70)
  const renderer=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'})
  const canvas=renderer.domElement
  let model
  try{model=bytes?await importModel(bytes):teacher()}
  catch(e){renderer.dispose();renderer.forceContextLoss();throw e}
  turn.add(model.body);scene.add(turn);turn.position.y=bytes?0:-.59
  const light=(color,intensity,x,y,z)=>{
    const l=new T.DirectionalLight(color,intensity)
    l.position.set(x,y,z);scene.add(l)
  }
  scene.add(new T.HemisphereLight(0xfff5e9,0xe6c9cc,2.08))
  light(0xfff0d8,2.1,-4,6,6);light(0xffbb72,3.3,-3,4,-4);light(0xc7edff,1,4,1,3)
  camera.position.set(0,0,10)
  host.append(canvas)
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.7))
  const pref=matchMedia('(prefers-reduced-motion: reduce)')
  let phase='ask',yaw=0,grip=null,raf,last=0
  const draw=()=>{
    model.move(pref.matches?0:performance.now()/1000,phase,pref.matches)
    turn.rotation.y=yaw
    renderer.render(scene,camera)
  }
  function fit(){
    const w=host.clientWidth,h=host.clientHeight
    if(!w||!h)return
    const half=Math.max(2.24,1.38*h/w)
    camera.top=half;camera.bottom=-half;camera.left=-half*w/h;camera.right=-camera.left
    camera.updateProjectionMatrix()
    renderer.setSize(w,h,false);draw()
  }
  function animate(now){
    if(pref.matches||bytes||!host.isConnected)return
    raf=requestAnimationFrame(animate)
    if(now-last>40){last=now;draw()}
  }
  function motion(){cancelAnimationFrame(raf);draw();animate(performance.now())}
  const observer=new ResizeObserver(fit)
  observer.observe(host);fit();motion()
  pref.addEventListener('change',motion)
  canvas.tabIndex=0
  canvas.setAttribute('aria-label','3D 伙伴，左右拖动或使用方向键旋转，双击回正')
  canvas.onpointerdown=e=>{grip=e.clientX;canvas.setPointerCapture(e.pointerId)}
  canvas.onpointermove=e=>{if(grip!==null){yaw+=(e.clientX-grip)*.012;grip=e.clientX;draw()}}
  canvas.onlostpointercapture=()=>{grip=null}
  canvas.ondblclick=()=>{yaw=0;draw()}
  canvas.onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight','Home'].includes(e.key))return
    e.preventDefault();yaw=e.key==='Home'?0:yaw+(e.key==='ArrowLeft'?-.2:.2);draw()
  }
  return {mood(value){phase=value;draw()},dispose(){
    observer.disconnect();pref.removeEventListener('change',motion);cancelAnimationFrame(raf)
    scene.traverse(o=>{
      o.geometry?.dispose()
      for(const m of [o.material].flat().filter(Boolean)){
        for(const x of Object.values(m))if(x?.isTexture){x.source?.data?.close?.();x.dispose()}
        m.dispose()
      }
    })
    renderer.dispose();renderer.forceContextLoss();canvas.remove()
  }}
}
