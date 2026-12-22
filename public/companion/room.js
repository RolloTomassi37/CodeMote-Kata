;(() => {
  const icons = {
    music:'M9 18V5l12-3v13M9 9l12-3M9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 15a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    brush:'M13 5l4 4m-8 5L19 2a2 2 0 1 1 3 3L11 16M9 14c-6-1-3 5-7 7 7 1 12-2 7-7Z',
    log:'M3 5q5-2 9 1 4-3 9-1v15q-5-2-9 1-4-3-9-1ZM12 6v15',
    close:'M5 5l14 14M19 5L5 19',arrow:'M9 6l6 6-6 6',
    hint:'M9 18h6m-5 3h4M9 15c0-3-4-3-4-7a7 7 0 0 1 14 0c0 4-4 4-4 7',
    back:'M20 12H4m7-7-7 7 7 7',cube:'M12 2 2 7v10l10 5 10-5V7ZM2 7l10 5 10-5M12 12v10',
    check:'M4 13l5 5L21 6',moon:'M21 13A9 9 0 1 1 11 3a8 8 0 0 0 10 10',
    sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0'
  }
  const icon=k=>'<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[k]+'"/></svg>'
  const action=(id,k,text,short=false)=>'<button data-act="'+id+'" title="'+text+'" aria-label="'+text+'">'+icon(k)+(short?'':'<span>'+text+'</span>')+'</button>'
  const make=(tag,text,cls)=>{
    const el=document.createElement(tag)
    el.textContent=text
    if(cls)el.className=cls
    return el
  }
  const key='architecture.companion.v1'
  const readPrefs=()=>{
    let p
    try{p=JSON.parse(localStorage.getItem(key))}catch{}
    const image=v=>typeof v==='string'&&/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(v)?v:''
    return {name:typeof p?.name==='string'?p.name.slice(0,12):'林弦',
      mode:['cat','2d','3d'].includes(p?.mode)?p.mode:'2d',
      image:image(p?.image),smile:image(p?.smile),think:image(p?.think),background:image(p?.background)}
  }
  async function picture(file){
    const magic=String.fromCharCode(...new Uint8Array(await file.slice(0,12).arrayBuffer()))
    const type=magic.startsWith('\x89PNG\r\n\x1a\n')?'image/png':magic.startsWith('\xff\xd8\xff')?'image/jpeg':
      magic.startsWith('RIFF')&&magic.endsWith('WEBP')?'image/webp':''
    if(!type||file.size>1500000)
      throw Error('请选择 1.5 MB 以内的 PNG、JPG 或 WebP 图片。')
    const img=new Image()
    img.src=await new Promise((resolve,reject)=>{
      const reader=new FileReader()
      reader.onload=()=>resolve(reader.result)
      reader.onerror=()=>reject(Error('文件读取失败，请重新选择。'))
      reader.readAsDataURL(file.slice(0,file.size,type))
    })
    try{await img.decode()}catch{throw Error('这张图片无法打开，请换一张。')}
    if(img.naturalWidth*img.naturalHeight>16000000)throw Error('图片像素过高，请换一张较小的图片。')
    return img.src
  }
  let script
  async function load3D(dir){
    if(!script)script=new Promise((resolve,reject)=>{
      const s=document.createElement('script')
      s.src=dir+'scene.min.js'
      s.onload=resolve
      s.onerror=()=>{script=null;s.remove();reject(Error('3D 组件加载失败，请切回立绘。'))}
      document.head.append(s)
    })
    await script
  }

  class StudyCompanion extends HTMLElement {
    connectedCallback(){
      if(this.shadowRoot)return
      this.prefs=readPrefs()
      this.round=StudyDialogue.session()
      this.demo=this.hasAttribute('demo')
      this.assetRoot=this.demo?'':'./companion/'
      this.sceneVersion=0
      const s=this.attachShadow({mode:'open'})
      const $=this.$=q=>s.querySelector(q)
      s.innerHTML=`
        <link rel="stylesheet" href="${this.assetRoot}room.css">
        <dialog aria-label="私教对话陪练">
          <main>
            <img class="setting" alt="">
            <header>
              <div class="location">${icon('music')}<strong>音乐教室</strong><i></i><span class="subject"></span></div>
              <nav aria-label="陪练工具">
                ${action('theme','moon','切换配色',true)}
                ${action('history','log','回顾')}
                ${action('custom','brush','装扮')}
                ${this.demo?'':action('exit','close','退出陪练',true)}
              </nav>
            </header>
            <section class="stage">
              <div class="person">
                <img class="teacher" alt="">
                <lake-cat hidden></lake-cat>
                <div class="model" hidden></div>
                <button class="mode" data-act="mode">${icon('cube')}<span></span></button>
              </div>
              <article tabindex="-1" autofocus aria-live="polite" aria-atomic="true">
                <div class="speaker"><span class="name"></span><span class="rule"></span><small class="counter"></small></div>
                <p class="speech"></p>
              </article>
              <div class="responses">
                <div class="answers"></div>
                ${action('hint','hint','给我一点提示')}
              </div>
            </section>
            <div class="notice" role="status"></div>
          </main>
          <section class="drawer" hidden>
            <div class="sheet"><div class="bar"><h2></h2>${action('return','close','返回对话',true)}</div>
              <div class="history"></div>
              <div class="form">
                <label>私教名字<input id="nickname" maxlength="12" autocomplete="off"></label>
                <fieldset><legend>伙伴形象</legend><div class="modes">
                 <button data-act="2d">2D 立绘</button><button data-act="3d">3D 模型</button><button data-act="cat">书猫</button>
                </div></fieldset>
                <div class="files">
                  <label>默认立绘<input type="file" data-file="image" accept="image/png,image/jpeg,image/webp"></label>
                  <details><summary>随回答切换表情</summary>
                   <label>答对时的立绘<input type="file" data-file="smile" accept="image/png,image/jpeg,image/webp"></label>
                   <label>提示时的立绘<input type="file" data-file="think" accept="image/png,image/jpeg,image/webp"></label>
                  </details>
                  <label>教室背景<input type="file" data-file="background" accept="image/png,image/jpeg,image/webp"></label>
                  <label>3D 角色 · 单文件 GLB<input type="file" data-file="model" accept=".glb"></label>
                </div>
                <p>每张图片限 1.5 MB，推荐透明立绘。名字、形象和图片保存在这台设备。GLB 限 16 MB，仅本次使用。左右拖动旋转，双击回正。素材不会上传。</p>
                <div class="bar"><button data-act="reset">恢复默认素材</button><button data-act="return" class="done">完成</button></div>
              </div>
            </div>
          </section>
        </dialog>`
      this.dlg=$('dialog')
      this.dlg.addEventListener('cancel',e=>{
        if(!$('.drawer').hidden||this.demo){e.preventDefault();this.hideDrawer()}
      })
      this.dlg.addEventListener('close',()=>this.remove())
      s.addEventListener('keydown',e=>{
        e.stopPropagation()
        if(!$('.drawer').hidden||e.altKey||e.metaKey||e.ctrlKey||e.repeat)return
        if(/^[1-9]$/.test(e.key))$('.answers')?.children[Number(e.key)-1]?.click()
      })
      s.addEventListener('click',e=>{
        const b=e.target.closest('button[data-act]')
        if(b&&!b.disabled)this.act(b.dataset.act)
        if(e.target===$('.drawer'))this.hideDrawer()
      })
      $('#nickname').addEventListener('input',e=>{
        this.prefs.name=e.target.value.trim()||'林弦'
        this.name();this.store()
      })
      s.addEventListener('change',async e=>{
        const input=e.target, field=input.dataset.file, f=input.files?.[0]
        if(!field||!f)return
        input.value=''
        try{
          if(field==='model'){
            if(!/\.glb$/i.test(f.name)||f.size>16*1024*1024)throw Error('请选择 16 MB 以内的单文件 GLB。')
            this.glb=await f.arrayBuffer()
            this.prefs.mode='3d'
          }else{
            this.prefs[field]=await picture(f)
            if(field!=='background')this.prefs.mode='2d'
          }
          this.store();this.appearance()
        }catch(err){this.notice(err.message)}
      })
      if(this.hasAttribute('night'))$('[data-act=theme]').innerHTML=icon('sun')
      this.dlg.showModal()
      this.render()
      this.appearance()
    }
    disconnectedCallback(){
      clearTimeout(this.timer)
      this.sceneVersion++
      this.controller?.dispose()
      this.glb=null
    }
    notice(text){
      clearTimeout(this.timer)
      this.$('.notice').textContent=text
      this.timer=setTimeout(()=>this.$('.notice').textContent='',4400)
    }
    store(){
      try{localStorage.setItem(key,JSON.stringify(this.prefs))}
      catch{this.notice('本机存储空间不足或被禁用，本次设置仅在此页生效。')}
    }
    name(){
      const name=this.prefs.mode==='cat'&&this.prefs.name==='林弦'?'栗子':this.prefs.name
      this.$('.name').textContent=name
      return name
    }
    showPortrait(){
      if(this.prefs.mode!=='2d')return
      const state=this.round.read()
      const happy=state.phase==='end'||(state.phase==='explain'&&!state.results.at(-1)?.revealed)
      const portrait=happy?this.prefs.smile:state.phase==='ask'?'':this.prefs.think
      const src=portrait||this.prefs.image||this.assetRoot+'lin.png'
      if(this.$('.teacher').getAttribute('src')!==src)this.$('.teacher').src=src
    }
    async appearance(){
      const $=this.$, {mode,background}=this.prefs
      const version=++this.sceneVersion
      this.name()
      $('.setting').src=background||this.assetRoot+'classroom.png'
      $('.teacher').hidden=mode!=='2d'
      this.showPortrait()
      $('lake-cat').hidden=mode!=='cat'
      $('.model').hidden=mode!=='3d'
      $('.mode span').textContent=mode==='3d'?'切换 2D':'切换 3D'
      for(const el of this.shadowRoot.querySelectorAll('.modes button'))el.setAttribute('aria-pressed',String(el.dataset.act===mode))
      this.controller?.dispose();this.controller=null
      if(mode!=='3d')return
      try{
        await load3D(this.assetRoot)
        if(version!==this.sceneVersion)return
        const controller=await globalThis.createStudyModel($('.model'),this.glb)
        if(version!==this.sceneVersion){controller.dispose();return}
        this.controller=controller
        controller.mood($('main').dataset.mood)
      }catch{
        if(version!==this.sceneVersion)return
        this.notice(this.glb?'无法显示该模型，请检查 GLB 文件。已恢复立绘。':'当前设备无法显示 3D，已恢复立绘。')
        this.glb=null;this.prefs.mode='2d';this.appearance();this.store()
      }
    }
    openDrawer(which){
      const $=this.$, history=which==='history'
      $('.drawer').hidden=false
      $('main').inert=true
      $('.history').hidden=!history
      $('.form').hidden=history
      $('h2').textContent=history?'对白回顾':'装扮伙伴'
      if(history){
        const view=$('.history'),current=this.round.read()
        view.replaceChildren()
        for(const x of current.log)view.append(make('b',this.name()),make('p',x.line),make('b','我'),make('p',x.reply))
        view.append(make('b',this.name()),make('p',current.line))
      }else $('#nickname').value=this.prefs.name
      $('.bar button').focus()
      $('.sheet').scrollTop=0
    }
    hideDrawer(){
      const $=this.$
      const key=$('.history').hidden?'custom':'history'
      $('.drawer').hidden=true
      $('main').inert=false
      $('[data-act='+key+']').focus({preventScroll:true})
    }
    async practice(){
      if(this.pending)return
      this.pending=true
      const questions=[]
      const b=this.$('[data-act=bank]')
      b.disabled=true;b.textContent='正在读取练习题…'
      try{
        for(const id of this.bank.ids.slice(0,12)){
          if(!this.isConnected)return
          const q=StudyDialogue.fromQuestion(await this.bank.read(id))
          if(q)questions.push(q)
          if(questions.length===3)break
        }
        if(!questions.length)throw Error('暂时没有适合对白练习的纯文字单选题。')
        this.inBank=true
        this.round=StudyDialogue.session(questions)
      }catch(err){if(this.isConnected)this.notice(err.message)}
      finally{this.pending=false;if(this.isConnected)this.render()}
    }
    act(id){
      if(id==='exit')return this.dlg.close()
      if(id==='history'||id==='custom')return this.openDrawer(id)
      if(id==='return')return this.hideDrawer()
      if(id==='theme'){
        const night=this.toggleAttribute('night')
        this.$('[data-act=theme]').innerHTML=icon(night?'sun':'moon')
        return
      }
      if(id==='reset'){
        this.prefs={name:'林弦',mode:'2d',image:'',smile:'',think:'',background:''}
        this.glb=null;this.$('#nickname').value='林弦'
        this.store();return this.appearance()
      }
      if(['mode','2d','3d','cat'].includes(id)){
        this.prefs.mode=id==='mode'?(this.prefs.mode==='3d'?'2d':'3d'):id
        this.store();return this.appearance()
      }
      if(this.pending)return
      if(id==='bank')return this.practice()
      if(id==='story'){
        this.inBank=false;this.round=StudyDialogue.session()
      }else if(!this.round.act(id))return
      this.render()
      this.$('article').focus({preventScroll:true})
      this.$('main').scrollTop=0
    }
    render(){
      const $=this.$,state=this.round.read()
      const mood=state.phase==='explain'&&state.results.at(-1)?.revealed?'hint':state.phase
      $('main').dataset.phase=state.phase
      $('main').dataset.mood=mood
      this.showPortrait()
      $('.subject').textContent=state.phase==='end'?'本轮小结':state.title
      $('.counter').textContent=(this.inBank?'题库练习':'情景练习')+'　'+(state.index+1)+' / '+state.count
      this.name()
      $('.speech').textContent=state.line
      $('article').scrollTop=0
      const box=$('.answers')
      box.replaceChildren()
      const list=state.options.slice()
      if(this.bank&&!this.inBank&&(state.phase==='end'||!state.log.length))list.push({id:'bank',text:'换成我的题库练习',secondary:true})
      if(this.inBank&&state.phase==='end')list.push({id:'story',text:'回到音乐教室的故事'})
      for(const [i,o] of list.entries()){
        const b=document.createElement('button')
        b.dataset.act=o.id;b.disabled=!!o.disabled
        if(o.secondary)b.className='secondary'
        if(!o.secondary)b.append(make('b',String(i+1)))
        b.append(make('span',o.text))
        b.insertAdjacentHTML('beforeend',icon('arrow'))
        box.append(b)
      }
      box.scrollTop=0
      $('[data-act=hint]').hidden=state.phase!=='ask'
      this.controller?.mood(mood)
    }
  }
  customElements.define('study-companion',StudyCompanion)
})()
