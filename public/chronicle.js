// Scenario order follows one fictional project, independently of the dated events.
function scenarioCards(path){
 return path.steps.map((step,i)=>{
  const {name,scene,ask,good,bad,method,recall,bridge}=step
  const correct=Array.from(step.id).reduce((n,c)=>n+c.charCodeAt(0),i)%2
  return {unique_id:'path-'+step.id,step:i+1,group:path.module,text:{headline:name},
   story:{title:ask,opening:scene,turn:method,bridge},
   lesson:{short:name,ask,scene,answer:step.answer,options:correct?[bad,good]:[good,bad],correct,method,recall}}
 })
}

// Only use the same short summaries already available in the signed-in question bank.
export function indexPractice(paths,bank){
 const norm=t=>(t||'').toLowerCase().replace(/\s+/g,' ').trim()
 const broad=new Set(['软件架构','软件体系结构','体系结构','软件架构设计','架构设计','系统需求','数据库系统','关系数据库','软件需求','软件工程过程','安全性','信息安全'])
 const generic=new Set([...paths.map(p=>p.module),'软件架构设计','开发方法','软件架构','开发管理',
  '信息系统基础知识','设计模式','数据库系统','软件的知识产权保护','操作系统','应用数学','安全性和保密性设计'])
 const term=t=>(/^[a-z]/i.test(t)?'\\b':'')+norm(t).replace(/[.*+?^$\{\}()|[\]\\]/g,'\\$&')+(/[a-z]$/i.test(t)?'\\b':'')
 const rules=paths.flatMap(p=>p.steps.map(s=>({
  module:p.module,key:'path-'+s.id,match:new RegExp([...s.terms].sort((a,b)=>b.length-a.length).map(term).join('|'),'g')
 })))
 const index=new Map()
 for(const q of bank){
  if(q.blocked||/⚠|未收录完整|选项（第/.test(q.preview))continue
  const stem=norm(q.preview),title=norm(q.title),topic=norm(q.topic)
  const english=(stem.match(/[a-z]/g)||[]).length>Math.max(14,(stem.match(/[一-鿿]/g)||[]).length*3)
  const fields=[[stem,5],[generic.has(title)?'':title,q.kind==='choice'?2:6],[generic.has(topic)?'':topic,1]]
  let best=0,key
  for(const rule of rules){
   if(english!==(rule.module==='专业英语'))continue
   for(const [value,weight] of fields){
    if(!value)continue
    const hits=value.match(rule.match)
    if(!hits)continue
    const score=weight+Math.min(7,Math.max(...hits.map(s=>broad.has(s)?0:s.length)))+
     Math.min(3,new Set(hits).size-1)*2+Number(rule.module===q.module)
    if(score>best){best=score;key=rule.key}
   }
  }
  if(!key)continue
  if(!index.has(key))index.set(key,[])
  index.get(key).push({q,score:best})
 }
 for(const [key,items] of index)index.set(key,items.sort((a,b)=>b.score-a.score).map(i=>i.q))
 return index
}

// Navigation and teaching state live here; the existing practice session owns all graded answers.
export function createChronicle({api,esc,btn,icon,questions,practice,toast,react=()=>{}}){
 let course,reviews,today,active,group='',recalling=false,queue=[],choice=null,shown=false,draft=''
 let overview=true,path,cards=[],practiceIndex,lastPath='plan'
 let pathKey=new URLSearchParams(location.search).get('path')||'plan'
 const paths=()=>course.paths||[]
 const chapter=()=>paths().indexOf(path)+1
 function setPath(k){
  path=k==='history'?null:paths().find(p=>p.key===k)||paths()[0]
  pathKey=path?.key||'history'
  if(path)lastPath=path.key
  cards=path?scenarioCards(path):course.events
 }
 const opened=new Set()
 const threads={
  '开发模型':'团队怎么更早发现自己走错了？分别看验证被推迟、技术不可行和用户目标变化这三类风险。',
  '架构评估':'先问需要改哪里，再看不同质量目标如何牵制，最后衡量哪些改进值得投入。',
  '数据管理':'依次看数据如何摆脱物理路径、多个副本怎样协调，以及为什么读写可以分别建模。',
  '服务架构':'从统一接口到独立部署。服务通过网络协作后，一个慢请求可能波及哪些服务？'
 }
 const id=e=>e.unique_id
 const events=()=>cards
 const selected=()=>events().filter(e=>!group||e.group===group)
 const lookup=k=>events().find(e=>id(e)===k)
 const pending=e=>!reviews[id(e)]||reviews[id(e)].due<=today
 const due=()=>events().filter(pending)
 const button=(key,label,cls='')=>btn('chron:'+key,label,cls)
 const marker=e=>e.step?count(e.step):e.start_date.year
 const label=e=>e.step?'第 '+marker(e)+' 步':marker(e)+' 年'
 const count=n=>String(n).padStart(2,'0')
 const art=()=>`<svg class="era-art" aria-hidden="true" viewBox="0 0 340 128" fill="none" stroke="currentColor" stroke-width="1">
   ${Array.from({length:12},(_,i)=>`<path opacity="${.35+i*.05}" transform="translate(${i*10-20} ${24-i*2})" d="M0 106 86 60 157 94 248 44 196 16 115 60 86 44 0 90Z"/>`).join('')}
   </svg>`
 function related(e){
  if(e.step){
   practiceIndex??=indexPractice(paths(),questions())
   return practiceIndex.get(id(e))||[]
  }
  const match=new RegExp(e.lesson.match,'i')
  return questions().filter(x=>x.kind==='choice'&&!x.blocked&&!/⚠|未收录完整|选项（第/.test(x.preview)&&match.test(x.preview))
 }
 async function load(){
  const data=await api('chronicle')
  ;({course,reviews,today}=data)
  setPath(pathKey)
  practiceIndex=null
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
 function setupFinder(){
  const input=document.querySelector('#era-find'),results=document.querySelector('#era-found')
  if(!input)return
  function search(){
   const term=input.value.trim().toLowerCase()
   results.hidden=!term
   if(!term)return
   const matches=[]
   for(const [i,p] of paths().entries())for(const [j,s] of p.steps.entries()){
    const fields=[s.name,[s.ask,s.method,s.scene,s.recall,s.answer].join(' '),s.terms.join(' '),p.module]
    const rank=fields.findIndex(v=>v.toLowerCase().includes(term))
    if(rank>=0)matches.push({rank,i,j,p,s})
   }
   results.innerHTML=matches.sort((a,b)=>a.rank-b.rank).map(({i,j,p,s})=>
    button('find-'+s.id,`<small>${count(i+1)}.${count(j+1)} · ${esc(p.module)}</small>${esc(s.name)}`)
   ).join('')||'<p>未找到相关知识点，试试更短的词。</p>'
  }
  input.oninput=input.onfocus=search
  input.parentElement.onkeydown=ev=>{
   if(ev.isComposing)return
   if(ev.key==='Escape'){input.focus();results.hidden=true}
   if(ev.target===input&&ev.key==='Enter'&&!results.hidden){
    ev.preventDefault();results.querySelector('button')?.click()
   }
  }
  results.onmousedown=ev=>ev.preventDefault()
  input.parentElement.onfocusout=ev=>{
   if(!input.parentElement.contains(ev.relatedTarget))results.hidden=true
  }
 }
 function center(){
  setupFinder()
  const rail=document.querySelector('.era-track'),b=rail?.querySelector('[aria-current]')
  const picker=document.querySelector('#era-path')
  if(picker)picker.onchange=ev=>action('path-'+ev.target.value)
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
 function refresh(focus,event){
  const box=document.querySelector('#chronicle')
  if(!box)return
  box.innerHTML=content()
  center()
  react(event,{module:path?.module||'架构师编年史'})
  const target=box.querySelector(focus||'.era-stage')
  if(target){
   target.focus({preventScroll:true})
   if(target.getBoundingClientRect().top<0||target.getBoundingClientRect().top>innerHeight*.78)
    target.scrollIntoView({block:'start'})
  }
 }
 function timeline(){
  const line=selected()
  const modes=paths().length?`<div class="era-pathbar">
   <div class="era-filter era-mode" role="group" aria-label="学习方式">
    <button data-do="chron:path-${lastPath}" aria-pressed="${!!path}">问题时间轴</button>
    <button data-do="chron:path-history" aria-pressed="${!path}">历史编年</button>
   </div>
   ${path?`<select id="era-path" aria-label="选择学习路线">
    ${paths().map((p,i)=>`<option value="${esc(p.key)}" ${p===path?'selected':''}>${count(i+1)} · ${esc(p.module)}　${esc(p.title)}</option>`).join('')}
   </select>
   <div class="era-finder">
    <input id="era-find" type="search" autocomplete="off" placeholder="查知识点，如 事务、限流" aria-label="跨章节查找知识点" aria-controls="era-found">
    <div id="era-found" hidden aria-live="polite"></div>
   </div>`:''}
  </div>`:''
  return modes+(path?'':`<div class="era-filter" role="group" aria-label="筛选主题">
    ${['',...new Set(events().map(e=>e.group))].map(g=>`<button data-do="chron:filter-${esc(g)}" aria-pressed="${g===group}">${esc(g||'全部年代')}</button>`).join('')}
    </div>`)+(overview?'':`<div class="era-track" aria-label="${path?'按步骤选问题':'按年份选事件'}" role="group">
    ${line.map(e=>`<button data-do="chron:go-${id(e)}" ${active===id(e)?'aria-current="step"':''}>
       <b>${marker(e)}</b><i></i><span>${esc(e.lesson.short)}</span></button>`).join('')}
    </div>`)
 }
 function inHistory(e){
  if(!e.step)return ''
  return (path.steps[e.step-1].history||[]).map(k=>{
   const event=course.events.find(x=>id(x)===k)
   const s=event.story
   return `<details class="chrono-context"><summary>历史编年 · ${label(event)} · ${esc(event.text.headline)}</summary>
    <p><b>${esc(s.people)}</b>　${esc(s.opening)}</p>${reading(event)}
    <div class="era-links">${event.lesson.sources.map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`).join('')}</div>
   </details>`
  }).join('')
 }
 function reading(e){
  const s=e.story
  if(e.step)return `<p><b>现场选择</b>　${esc(e.lesson.options[e.lesson.correct])}。</p><p><b>为什么</b>　${esc(s.turn)}</p><p><b>${isEnd(e)?'回到起点':'接下来'}</b>　${esc(s.bridge)}</p>`
  return `<p>${esc(s.turn)}</p><p>${esc(s.bridge)}</p>`
 }
 function archive(){
  const list=selected()
  return `<div class="era-intro">
    <span>${path?esc(path.brief):threads[group]||'从一张卡片回到当年的设计现场。'}</span>
    <div class="era-switch">
     <select id="era-jump" aria-label="跳到指定卡片">
      ${list.map(e=>`<option value="${id(e)}" ${active===id(e)?'selected':''}>${marker(e)} · ${esc(e.text.headline)}</option>`).join('')}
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
       ${path?`<b>${label(e)}</b>`:`<time>${marker(e)}</time>`}
       ${path?'':`<span>${esc(s.place)}</span>`}
      </div>
      <button class="chrono-pin" data-do="chron:focus-${k}" aria-label="定位到 ${label(e)} ${esc(e.text.headline)}"><i></i></button>
      <div class="chrono-card" tabindex="-1">
       <div class="chrono-meta"><span>${esc(e.group)}</span>${esc(e.text.headline)}<i>${count(n+1)}</i></div>
       <h2>${esc(s.title)}</h2>
       ${path?'':`<div class="chrono-author">${esc(s.people)}</div>`}
       <p>${esc(s.opening)}</p>
       <details class="chrono-more" ${opened.has(k)?'open':''}>
        <summary>${opened.has(k)?'收起故事 ↑':'读完故事 ↓'}</summary>
        ${reading(e)}
        ${challenge(e,'回忆一下')}
        ${inHistory(e)}
        ${path&&list[n+1]?button('focus-'+id(list[n+1]),'下一步 · '+esc(list[n+1].text.headline)+' →','era-link'):''}
        <div class="era-links">${path?'':l.sources.slice(1).map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`).join('')}</div>
       </details>
       <div class="chrono-foot">${path?`<span>${reviews[k]?(pending(e)?'待复习':'下次回忆 · '+esc(reviews[k].due)):'尚未自评'}</span>`:`<a href="${esc(l.sources[0][1])}" target="_blank" rel="noopener noreferrer">${esc(l.sources[0][0])} ↗</a>`}
        ${button('go-'+k,'进入情境 '+icon('arrow-right',16),'era-try')}</div>
      </div>
     </article>`
    }).join('')}
   </div>${path?pathFooter():''}`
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
 function isEnd(e){
  return e.step===path.steps.length&&chapter()===paths().length
 }
 function furtherReading(){
  return `<details class="chrono-context"><summary>本章延伸阅读</summary><div class="era-links">${path.refs.map(key=>{
   const [label,url]=course.sources[key]
   return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`
  }).join('')}</div></details>`
 }
 function chapterQuestions(){
  return questions().filter(q=>q.module===path.module&&!q.blocked)
 }
 function practiceChoices(items,scope){
  if(!questions().length)return ''
  const module=scope==='module'
  const links=[['choice','综合题'],['case','案例'],['essay','论文']].map(([kind,title])=>{
   const n=items.filter(q=>q.kind===kind).length
   return n?button(scope+'-'+kind,title+' · '+n+' '+icon('arrow-right',15),'soft'):''
  }).join('')
  if(!links)return module?'':'<p class="era-source">没有匹配到可练题目，可从路线末尾进入模块练习。</p>'
  return `<div class="era-related"><span>${module?esc(path.module)+' · 模块练习': '按题干摘要、题名和标签匹配 · 作答计入题库'}</span>${links}</div>`
 }
 function pathFooter(){
  const next=paths()[chapter()]
  return `<div class="era-route-end">${furtherReading()}${practiceChoices(chapterQuestions(),'module')}
   <div class="era-step">${button('recall','本章闭卷回忆 · '+due().length)}
    ${next?button('path-'+next.key,'下一章 · '+esc(next.title)+' →'):button('path-history','读历史编年 →')}</div></div>`
 }
 function challenge(e,title){
  const l=e.lesson
  return `<div class="era-follow"><b>${title}</b><p>${esc(l.recall)}</p>
   ${e.step?`<details class="chrono-context"><summary>参考思路</summary><p>${esc(l.answer)}</p></details>`:''}</div>`
 }
 function rating(e){
  const r=reviews[id(e)]
  return recalling?`<div class="era-actions">${button('again','还说不清，稍后再试','soft')}${button('known','能解释，'+[1,3,7,14,14][r?.level||0]+' 天后复习','primary')}</div>`:
   challenge(e,'换个条件想想')
 }
 function verdict(e){
  const l=e.lesson,items=related(e)
  if(e.step)return `<div class="era-result" tabindex="-1">
    ${choice===null?'':`<p class="era-response ${choice===l.correct?'yes':'no'}">${choice===l.correct?'思路吻合。':'这个选择没有解决当前的约束。再看看另一种做法。'}</p>`}
    <div class="era-source">${label(e)} · ${esc(e.group)}</div>
    <h2>${esc(e.text.headline)}</h2>
    ${recalling?`<div class="era-follow"><b>参考思路</b><p>${esc(l.answer)}</p></div>`:''}${reading(e)}
    ${rating(e)}${practiceChoices(items,'linked')}${inHistory(e)}${furtherReading()}
   </div>`
  const sources=l.sources.map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`).join('')
  return `<div class="era-result" tabindex="-1">
    ${choice===null?'':`<p class="era-response ${choice===l.correct?'yes':'no'}">${choice===l.correct?'思路吻合。'+esc(l.why):esc(l.miss)+' 再看另一种做法。'+esc(l.why)}</p>`}
    <div class="era-source">${marker(e)} · ${esc(e.group)}　/　史料</div>
    <h2>${esc(e.text.headline)}</h2><p>${esc(e.text.text)}</p>
    <details class="chrono-context"><summary>故事背景 · ${esc(e.story.title)}</summary>
    <p>${esc(e.story.opening)}</p>${reading(e)}</details>
    <div class="era-links">${sources}</div>
    <h3>如何解决</h3><p>${esc(l.method)}</p>
    <h3>适用边界</h3><p>${esc(l.limit)}</p>
    ${rating(e)}
    ${items.length?`<div class="era-related">${button('practice',icon('book-open',18)+'关联练习 · '+items.length+' 题 '+icon('arrow-right',16),'soft')}<span>按题干匹配，作答计入题库</span></div>`:'<p class="era-source">当前题库暂无匹配的可练题。</p>'}
    </div>`
 }
 function story(e){
  const l=e.lesson,line=selected(),pos=line.indexOf(e)
  const next=line[pos+1]
  return `<div class="era-stage" tabindex="-1">
    <div class="era-poster">
     <div class="era-tag">${recalling?'RECALL　/　闭卷回忆':(path?'STEP':'CHRONICLE')+'　/　'+esc(e.group)}</div>
     <div class="era-year">${recalling?'?':marker(e)}</div>
     <div class="era-caption">${recalling?'还剩 '+queue.length+' 个问题':esc(l.short)}</div>${art()}
    </div>
    <section class="era-body">
     <div class="era-kicker">${recalling?'先说出方法、理由和局限':'模拟决策　·　'+count(pos+1)+' / '+count(line.length)}</div>
     ${recalling&&path?`<p class="era-situation">${esc(l.scene)}</p>`:''}
     <h2>${esc(recalling?l.recall:l.ask)}</h2>
     ${recalling?`<textarea rows="3" id="era-draft" aria-label="我的回忆" placeholder="可以口述，也可以写在这里。草稿只在本题保留。">${esc(draft)}</textarea>`:
      `<p>${esc(l.scene)}</p><div class="era-options">${l.options.map((o,j)=>`<button data-do="chron:pick${j}" ${shown?'disabled':''} class="${shown&&l.correct===j?'yes':choice===j?'no':''}"><b>${'AB'[j]}</b><span>${esc(o)}</span>${shown&&l.correct===j?' ✓':choice===j?' ×':''}</button>`).join('')}</div>`}
     ${shown?verdict(e):button('reveal',recalling?'对照讲解 ↓':path?'直接阅读讲解 ↓':'直接阅读史料 ↓',recalling?'primary':'era-link')}
     ${recalling?'':`<div class="era-step">${pos?button('prev','← 上一站'):''}${next?button('next',marker(next)+' · '+esc(next.lesson.short)+' →'):button('recall','进入闭卷回忆 →')}</div>`}
    </section>
   </div>`
 }
 function content(){
  const n=due().length
  const upcoming=events().map(e=>reviews[id(e)]?.due).filter(Boolean).sort()[0]
  return `<div class="era-head"><div><div class="era-kicker">主动学习　 /　 ${path?`第 ${count(chapter())} / ${count(paths().length)} 章　·　${esc(path.module)}`:`${marker(events()[0])} — ${marker(events().at(-1))}`}</div>
   <h1>${path?esc(path.title):'架构师编年史'}</h1></div>
   <div class="era-actions">${recalling?button('exit',path?'返回本章':'返回编年史','soft'):button('overview',overview?'情境推演':path?'路线卡片':'编年卡片','soft')+button('recall',icon('history',18)+'闭卷回忆 · '+n,'primary')}</div></div>
   ${recalling?'':timeline()}
   ${overview?archive():recalling&&!queue.length?`<div class="era-end"><h2>今天的回忆已完成</h2><p>下次复习日为 ${esc(upcoming)}。</p>${button('exit',path?'回到本章':'继续读编年史','primary')}</div>`:story(lookup(active))}
   <div class="era-tail"><span>${recalling?'自评单独保存 · 北京时间 · 复习间隔 1、3、7、14 天':path?'以自习室项目的需求变化安排学习顺序，场景为虚构。':'年份对应文献或工程实践，节点等距排列。时间先后不代表直接传承。'}</span>${button('export',path?'导出本章 JSON ↗':'导出 TimelineJS 数据 ↗','era-link')}</div>`
 }
 function download(){
  const data=path?{path,sources:Object.fromEntries(path.refs.map(k=>[k,course.sources[k]]))}:{title:course.title,events:events().map(({lesson,text,story,...event})=>({
   ...event,text:{headline:text.headline,text:[story.title,text.text,story.opening,story.turn,story.bridge,lesson.method,lesson.limit,...lesson.sources.map(([t,u])=>t+' '+u)].map(p=>'<p>'+esc(p)+'</p>').join('')}
  }))}
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  a.download=path?path.title+'.json':'架构师编年史.json';a.click()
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
   refresh('[data-do="chron:overview"]','learn')
   if(overview)focusCard(active)
   return
  }
  if(key.startsWith('find-')){
   const step=key.slice(5)
   const dest=paths().find(p=>p.steps.some(s=>s.id===step))
   if(!dest)return
   setPath(dest.key)
   overview=true;group=''
   change('path-'+step)
   opened.add(active)
   refresh(undefined,'chapter')
   return focusCard(active)
  }
  if(key.startsWith('path-')){
   const k=key.slice(5)
   if(k===pathKey)return
   setPath(k)
   group=''
   overview=true;recalling=false;queue=[]
   change(id(selected()[0]))
   refresh(undefined,'chapter')
   document.querySelector('#chronicle').scrollIntoView({block:'start'})
   return
  }
  if(key.startsWith('linked-')||key.startsWith('module-')){
   const [scope,kind]=key.split('-')
   const list=scope==='module'?chapterQuestions():related(lookup(active))
   return practice(list.filter(x=>x.kind===kind).map(x=>x.id))
  }
  if(key==='practice')return practice(related(lookup(active)).map(x=>x.id))
  if(key.startsWith('filter-')){
   group=key.slice(7)
   change(id(selected()[0]))
  }else if(key.startsWith('go-')){
   overview=false
   change(key.slice(3))
   refresh(undefined,'start')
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
   refresh(undefined,'learn')
   window.scrollTo(0,0)
   return resume()
  }else if(key==='reveal'||key.startsWith('pick')){
   shown=true
   if(key!=='reveal')choice=Number(key.slice(4))
   const event=key==='reveal'?'reference':choice===lookup(active).lesson.correct?'match':'reconsider'
   return refresh('.era-result',event)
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
  const event=key==='again'||key==='known'||key==='recall'?key:'learn'
  refresh(key.startsWith('filter-')?'.era-filter [aria-pressed=true]':undefined,event)
 }
 return {load,action,center,resume,render:()=>'<div id="chronicle">'+content()+'</div>'}
}
