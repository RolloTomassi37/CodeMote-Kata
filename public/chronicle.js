// Navigation and teaching state live here; the existing practice session owns all graded answers.
export function createChronicle({api,esc,btn,icon,questions,practice,toast}){
 let course,reviews,today,active,group='',recalling=false,queue=[],choice=null,shown=false,draft=''
 let overview=true
 const opened=new Set()
 const threads={
  '开发模型':'团队怎么更早发现自己走错了？分别看验证被推迟、技术不可行和用户目标变化这三类风险。',
  '架构评估':'先问需要改哪里，再看不同质量目标如何牵制，最后衡量哪些改进值得投入。',
  '数据管理':'依次看数据如何摆脱物理路径、多个副本怎样协调，以及为什么读写可以分别建模。',
  '服务架构':'从统一接口到独立部署。服务通过网络协作后，一个慢请求可能波及哪些服务？'
 }
 const id=e=>e.unique_id
 const events=()=>course.events
 const selected=()=>events().filter(e=>!group||e.group===group)
 const lookup=k=>events().find(e=>id(e)===k)
 const pending=e=>!reviews[id(e)]||reviews[id(e)].due<=today
 const due=()=>events().filter(pending)
 const button=(key,label,cls='')=>btn('chron:'+key,label,cls)
 const year=e=>e.start_date.year
 const count=n=>String(n).padStart(2,'0')
 const art=()=>`<svg class="era-art" aria-hidden="true" viewBox="0 0 340 128" fill="none" stroke="currentColor" stroke-width="1">
   ${Array.from({length:12},(_,i)=>`<path opacity="${.35+i*.05}" transform="translate(${i*10-20} ${24-i*2})" d="M0 106 86 60 157 94 248 44 196 16 115 60 86 44 0 90Z"/>`).join('')}
   </svg>`
 function related(e){
  const match=new RegExp(e.lesson.match,'i')
  return questions().filter(x=>x.kind==='choice'&&!x.blocked&&!/⚠|未收录完整|选项（第/.test(x.preview)&&match.test(x.preview))
 }
 async function load(){
  const data=await api('chronicle')
  ;({course,reviews,today}=data)
  if(!selected().some(e=>id(e)===active))change(id(selected()[0]))
  if(recalling){
   queue=queue.filter(k=>lookup(k)&&pending(lookup(k)))
   for(const e of due())if(!queue.includes(id(e)))queue.push(id(e))
   if(queue.length&&queue[0]!==active)change(queue[0])
  }
 }
 function change(k){
  active=k;choice=null;shown=false;draft=''
 }
 function center(){
  const rail=document.querySelector('.era-track'),b=rail?.querySelector('[aria-current]')
  const archive=document.querySelector('.era-archive')
  if(archive){
   document.querySelector('#era-jump').onchange=ev=>focusCard(ev.target.value)
   archive.addEventListener('toggle',ev=>{
    if(!ev.target.matches('.chrono-more'))return
    const k=ev.target.closest('.chrono-event').dataset.event
    if(ev.target.open===opened.has(k))return
    if(ev.target.open)opened.add(k)
    else opened.delete(k)
    ev.target.querySelector('summary').textContent=ev.target.open?'收起故事 ↑':'读完故事 ↓'
    focusCard(k,false)
   },true)
   archive.onkeydown=ev=>{
    if(ev.altKey||ev.ctrlKey||ev.metaKey||!['ArrowRight','ArrowLeft'].includes(ev.key))return
    const k=ev.target.closest('.chrono-event')?.dataset.event
    if(!k)return
    ev.preventDefault()
    const line=selected(),index=line.indexOf(lookup(k))
    focusCard(id(line[(index+(ev.key==='ArrowRight'?1:-1)+line.length)%line.length]))
   }
  }
  if(b)rail.scrollLeft=b.offsetLeft-(rail.clientWidth-b.offsetWidth)/2
 }
 function refresh(focus){
  const box=document.querySelector('#chronicle')
  if(!box)return
  box.innerHTML=content()
  center()
  const target=box.querySelector(focus||'.era-stage')
  if(target){
   target.focus({preventScroll:true})
   if(target.getBoundingClientRect().top<0||target.getBoundingClientRect().top>innerHeight*.78)
    target.scrollIntoView({block:'start'})
  }
 }
 function timeline(){
  const line=selected()
  return `<div class="era-filter" role="group" aria-label="筛选主题">
    ${['',...new Set(events().map(e=>e.group))].map(g=>`<button data-do="chron:filter-${esc(g)}" aria-pressed="${g===group}">${esc(g||'全部年代')}</button>`).join('')}
    </div>${overview?'':`<div class="era-track" aria-label="按年份选事件" role="group">
    ${line.map(e=>`<button data-do="chron:go-${id(e)}" ${active===id(e)?'aria-current="step"':''}>
       <b>${year(e)}</b><i></i><span>${esc(e.lesson.short)}</span></button>`).join('')}
    </div>`}`
 }
 function reading(e){
  const s=e.story
  return `<p>${esc(s.turn)}</p><p>${esc(s.bridge)}</p>`
 }
 function archive(){
  const list=selected()
  return `<div class="era-intro">
    <span>${threads[group]||'从一张卡片回到当年的设计现场。'}</span>
    <div class="era-switch">
     <select id="era-jump" aria-label="跳到指定年份和事件">
      ${list.map(e=>`<option value="${id(e)}" ${active===id(e)?'selected':''}>${year(e)} · ${esc(e.text.headline)}</option>`).join('')}
     </select>
     <button data-do="chron:older" aria-label="上一张卡片">${icon('arrow-left',17)}</button>
     <span>${count(list.indexOf(lookup(active))+1)} / ${count(list.length)}</span>
     <button data-do="chron:newer" aria-label="下一张卡片">${icon('arrow-right',17)}</button>
    </div>
   </div>
   <div class="era-archive">
    ${list.map(e=>{
     const s=e.story,k=id(e),n=list.indexOf(e),l=e.lesson
     return `<article class="chrono-event" data-event="${k}" ${active===k?'aria-current="step"':''}>
      <div class="chrono-date">
       <time>${year(e)}</time>
       <span>${esc(s.place)}</span>
      </div>
      <button class="chrono-pin" data-do="chron:focus-${k}" aria-label="定位到 ${year(e)} 年的${esc(e.text.headline)}"><i></i></button>
      <div class="chrono-card" tabindex="-1">
       <div class="chrono-meta"><span>${esc(e.group)}</span>${esc(e.text.headline)}<i>${count(n+1)}</i></div>
       <h2>${esc(s.title)}</h2>
       <div class="chrono-author">${esc(s.people)}</div>
       <p>${esc(s.opening)}</p>
       <details class="chrono-more" ${opened.has(k)?'open':''}>
        <summary>${opened.has(k)?'收起故事 ↑':'读完故事 ↓'}</summary>
        ${reading(e)}
        <div class="era-follow"><b>回忆一下</b><p>${esc(l.recall)}</p></div>
        <div class="era-links">${l.sources.slice(1).map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`).join('')}</div>
       </details>
       <div class="chrono-foot"><a href="${esc(l.sources[0][1])}" target="_blank" rel="noopener noreferrer">${esc(l.sources[0][0])} ↗</a>
        ${button('go-'+k,'进入情境 '+icon('arrow-right',16),'era-try')}</div>
      </div>
     </article>`
    }).join('')}
   </div>`
 }
 function focusCard(k,scroll=true){
  const list=selected(),n=list.findIndex(e=>id(e)===k)
  if(n<0)return
  if(active!==k)change(k)
  const cards=document.querySelectorAll('.chrono-event')
  cards.forEach(card=>{
   if(card.dataset.event===k)card.setAttribute('aria-current','step')
   else card.removeAttribute('aria-current')
  })
  document.querySelector('.era-switch span').textContent=count(n+1)+' / '+count(list.length)
  document.querySelector('#era-jump').value=k
  if(scroll){
   const target=cards[n].querySelector('.chrono-card')
   target.focus({preventScroll:true})
   target.scrollIntoView({block:'center',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
  }
 }
 function resume(){
  if(overview&&active!==id(selected()[0]))focusCard(active)
 }
 function verdict(e){
  const l=e.lesson,r=reviews[id(e)],items=related(e)
  const sources=l.sources.map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`).join('')
  return `<div class="era-result" tabindex="-1">
    ${choice===null?'':`<p class="era-response ${choice===l.correct?'yes':'no'}">${choice===l.correct?'思路吻合。'+esc(l.why):esc(l.miss)+' 再看另一种做法。'+esc(l.why)}</p>`}
    <div class="era-source">${year(e)} · ${esc(e.group)}　/　史料</div>
    <h2>${esc(e.text.headline)}</h2><p>${esc(e.text.text)}</p>
    <details class="chrono-context"><summary>故事背景 · ${esc(e.story.title)}</summary>
    <p>${esc(e.story.opening)}</p>${reading(e)}</details>
    <div class="era-links">${sources}</div>
    <h3>如何解决</h3><p>${esc(l.method)}</p>
    <h3>适用边界</h3><p>${esc(l.limit)}</p>
    ${recalling?`<div class="era-actions">${button('again','还说不清，稍后再试','soft')}${button('known','能解释，'+[1,3,7,14,14][r?.level||0]+' 天后复习','primary')}</div>`:
      `<div class="era-follow"><b>换个条件想想</b><p>${esc(l.recall)}</p></div>`}
    ${items.length?`<div class="era-related">${button('practice',icon('book-open',18)+'关联练习 · '+items.length+' 题 '+icon('arrow-right',16),'soft')}<span>按题干匹配，作答计入题库</span></div>`:'<p class="era-source">当前题库暂无匹配的可练题。</p>'}
    </div>`
 }
 function story(e){
  const l=e.lesson,line=selected(),pos=line.indexOf(e)
  const next=line[pos+1]
  return `<div class="era-stage" tabindex="-1">
    <div class="era-poster">
     <div class="era-tag">${recalling?'RECALL　/　闭卷回忆':'CHRONICLE　/　'+esc(e.group)}</div>
     <div class="era-year">${recalling?'?':year(e)}</div>
     <div class="era-caption">${recalling?'还剩 '+queue.length+' 个问题':esc(l.short)}</div>${art()}
    </div>
    <section class="era-body">
     <div class="era-kicker">${recalling?'先说出方法、理由和局限':'模拟决策　·　'+count(pos+1)+' / '+count(line.length)}</div>
     <h2>${esc(recalling?l.recall:l.ask)}</h2>
     ${recalling?`<textarea rows="3" id="era-draft" aria-label="我的回忆" placeholder="可以口述，也可以写在这里。草稿只在本题保留。">${esc(draft)}</textarea>`:
      `<p>${esc(l.scene)}</p><div class="era-options">${l.options.map((o,j)=>`<button data-do="chron:pick${j}" ${shown?'disabled':''} class="${shown&&l.correct===j?'yes':choice===j?'no':''}"><b>${'AB'[j]}</b><span>${esc(o)}</span>${shown&&l.correct===j?' ✓':choice===j?' ×':''}</button>`).join('')}</div>`}
     ${shown?verdict(e):button('reveal',recalling?'对照讲解 ↓':'直接阅读史料 ↓',recalling?'primary':'era-link')}
     ${recalling?'':`<div class="era-step">${pos?button('prev','← 上一站'):''}${next?button('next',year(next)+' · '+esc(next.lesson.short)+' →'):button('recall','进入闭卷回忆 →')}</div>`}
    </section>
   </div>`
 }
 function content(){
  const n=due().length
  return `<div class="era-head"><div><div class="era-kicker">主动学习　 /　 ${year(events()[0])} — ${year(events().at(-1))}</div>
   <h1>架构师编年史</h1></div>
   <div class="era-actions">${recalling?button('exit','返回编年史','soft'):button('overview',overview?'情境推演':'编年卡片','soft')+button('recall',icon('history',18)+'闭卷回忆 · '+n,'primary')}</div></div>
   ${recalling?'':timeline()}
   ${overview?archive():recalling&&!queue.length?`<div class="era-end"><h2>今天的回忆已完成</h2><p>下次复习日为 ${Object.values(reviews).map(x=>x.due).sort()[0]}。</p>${button('exit','继续读编年史','primary')}</div>`:story(lookup(active))}
   <div class="era-tail"><span>${recalling?'自评单独保存 · 北京时间 · 复习间隔 1、3、7、14 天':'年份对应文献或工程实践，节点等距排列。时间先后不代表直接传承。'}</span>${button('export','导出 TimelineJS 数据 ↗','era-link')}</div>`
 }
 function download(){
  const data={title:course.title,events:events().map(({lesson,text,story,...event})=>({
   ...event,text:{headline:text.headline,text:[story.title,text.text,story.opening,story.turn,story.bridge,lesson.method,lesson.limit,...lesson.sources.map(([t,u])=>t+' '+u)].map(p=>'<p>'+esc(p)+'</p>').join('')}
  }))}
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  a.download='架构师编年史.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
 }
 async function action(key){
  const draftBox=document.querySelector('#era-draft')
  if(draftBox)draft=draftBox.value
  if(key==='export')return download()
  if(key.startsWith('focus-'))return focusCard(key.slice(6))
  if(key==='older'||key==='newer'){
   const line=selected(),index=line.indexOf(lookup(active))
   return focusCard(id(line[(index+(key==='newer'?1:-1)+line.length)%line.length]))
  }
  if(key==='overview'){
   overview=!overview
   refresh('[data-do="chron:overview"]')
   if(overview)focusCard(active)
   return
  }
  if(key==='practice')return practice(related(lookup(active)).map(x=>x.id))
  if(key.startsWith('filter-')){
   group=key.slice(7)
   change(id(selected()[0]))
  }else if(key.startsWith('go-')){
   overview=false
   change(key.slice(3))
   refresh()
   document.querySelector('#chronicle').scrollIntoView({block:'start'})
   return
  }else if(key==='next'||key==='prev'){
   const line=selected(),pos=line.indexOf(lookup(active))
   change(id(line[pos+(key==='next'?1:-1)]))
  }else if(key==='recall'){
   await load()
   // Prioritize overdue material. Interleave topics instead of replaying the timeline.
   const order=due().sort((a,b)=>(reviews[id(a)]?.due||'9999').localeCompare(reviews[id(b)]?.due||'9999'))
   queue=[]
   while(order.length){
    const n=order.findIndex(e=>e.group!==lookup(queue.at(-1))?.group)
    queue.push(id(order.splice(Math.max(0,n),1)[0]))
   }
   overview=false;recalling=true;group='';change(queue[0]||active)
  }else if(key==='exit'){
   recalling=false;overview=true;change(active)
   refresh()
   window.scrollTo(0,0)
   return resume()
  }else if(key==='reveal'||key.startsWith('pick')){
   shown=true
   if(key!=='reveal')choice=Number(key.slice(4))
   return refresh('.era-result')
  }else if(key==='known'||key==='again'){
   if(!recalling||!shown||active!==queue[0])return
   let response
   try{response=await api('chronicle',{event:active,known:key==='known',revision:reviews[active]?.revision||0})}
   catch(e){
    if(e.status!==409)throw e
    await load();change(active);refresh()
    return toast('已刷新其他设备保存的进度')
   }
   ;({reviews,today}=response)
   queue.shift()
   queue=queue.filter(k=>pending(lookup(k)))
   if(key==='again')queue.push(active)
   for(const e of due())if(!queue.includes(id(e)))queue.push(id(e))
   change(queue[0]||active)
   toast(key==='known'?'已保存复习日期':'留在本轮，换个角度再试')
  }
  refresh(key.startsWith('filter-')?'.era-filter [aria-pressed=true]':undefined)
 }
 return {load,action,center,resume,render:()=>'<div id="chronicle">'+content()+'</div>'}
}
