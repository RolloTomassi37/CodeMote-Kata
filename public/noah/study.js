'use strict'
;(()=>{
const $=s=>document.querySelector(s), el=(tag,text,cls)=>{
  const node=document.createElement(tag)
  if(text!=null) node.textContent=text
  if(cls) node.className=cls
  return node
}
const labels={choice:'综合知识',case:'案例分析',essay:'论文写作'}
const sources={real:'历年题',recall:'回忆版',mock:'模拟卷'}
const ticket=location.hash.slice(1)
if(ticket) history.replaceState(null,'',location.pathname+location.search)
let state, all=[], pool=[], q, index=0, start, busy=true, result, historyPairs=[], attempt, draftPending=false
const notice=text=>$('#notice').textContent=text
const react=(...args)=>window.react2006?.(...args)
const pretty=t=>[t.term,sources[t.source],labels[t.kind],t.number?'第 '+t.number+' 题':''].filter(Boolean).join(' · ')
const questionURL=id=>'/noah/?qid='+encodeURIComponent(id)
async function api(path,body){
  const res=await fetch(path,{method:body?'POST':'GET',cache:'no-store',headers:body?{'Content-Type':'application/json',...(state?{'X-Study-Account':state.profile.username}:{})}:{},body:body?JSON.stringify(body):undefined})
  const data=await res.json().catch(()=>({}))
  if(res.status===401)throw Error('本机演示会话已过期，请重新打开本地启动文件。')
  if(!res.ok)throw Error(data.error||'服务暂时不可用，请重试。')
  return data
}
function script(src){
  return new Promise((ok,fail)=>{
    const node=document.createElement('script')
    node.onload=ok;node.onerror=()=>fail(Error('无法加载角色，请重新打开启动文件。'))
    node.src=src;document.head.appendChild(node)
  })
}
function controls(){
  const off=busy||!q
  for(const s of ['#browse','#ask','#send','#hint','#explain','#next'])$(s).disabled=off
  document.querySelectorAll('.answers button').forEach(b=>b.disabled=off||!!result)
  if($('#writing'))$('#writing').readOnly=!!result||busy
  if(!state)return
  const u=state.usage
  $('#model').textContent=state.aiEnabled?(state.aiModel==='gpt-6.3-astra'?'6.3 Astra':state.aiModel):'本地私教'
  $('#usage').textContent='本机今日 AI '+u.day+' / '+u.daily+' 次'
  $('#ask').placeholder=result?'继续追问这道题…':'问私教，先不揭晓答案…'
  $('#hint').hidden=!!result
  $('#explain').hidden=!result
  $('#explain').textContent=q?.kind==='choice'?'✧ 私教讲解':'✧ 私教点评'
}
async function run(action){
  if(busy)return
  busy=true;controls();notice('')
  try{await action()}catch(e){notice(e.message)}
  finally{busy=false;controls()}
}
function show(){
  $('#topic').textContent=[q.module,q.topic===q.module?'':q.topic].filter(Boolean).join(' · ')||labels[q.kind]
  $('#source').textContent=pretty(q)
  $('#count').textContent=(index+1)+' / '+pool.length
  $('.progress i').style.width=(index+1)/pool.length*100+'%'
  $('#speech').textContent=q.stem||q.title
  $('#extra').replaceChildren()
  if(q.figure&&/^data:image\/(png|jpeg|webp|svg\+xml)/.test(q.figure)){
    const image=el('img');image.src=q.figure;image.alt='题目配图';$('#extra').append(image)
  }
  for(const part of q.parts||[])$('#extra').append(el('p',[part.label,part.prompt].filter(Boolean).join(' ')))
  $('.answers').replaceChildren()
  if(q.kind==='choice'){
    for(const [key,text] of Object.entries(q.options||{})){
      const b=el('button');b.dataset.option=key;b.append(el('b',key),el('span',text))
      b.onclick=()=>run(()=>submit(key))
      $('.answers').append(b)
    }
  }else{
    const area=el('textarea');area.id='writing';area.maxLength=30000
    area.placeholder=q.kind==='case'?'按小问分点作答…':'写下论文提纲或正文…'
    area.value=state.drafts[q.id]||''
    area.oninput=()=>{draftPending=true}
    const save=el('button','保存草稿')
    save.onclick=()=>run(async()=>{await saveDraft();notice('草稿已保存到本机。')})
    const submitText=el('button','提交并对照参考')
    submitText.onclick=()=>run(()=>submit(area.value.trim()))
    $('.answers').append(area,save,submitText)
  }
  $('#grade').hidden=true;$('#grade').className='';$('#turns').replaceChildren();$('#ask').value=''
  $('#next').textContent=index+1===pool.length?'回到第一题 ↻':'下一题 →'
}
async function saveDraft(){
  if(!draftPending||!$('#writing'))return
  const text=$('#writing').value
  await api('/api/draft',{qid:q.id,text})
  state.drafts[q.id]=text;draftPending=false
}
async function openQuestion(id,list){
  await saveDraft()
  const data=await api('/api/question/'+encodeURIComponent(id))
  q=data;pool=list;index=list.findIndex(t=>t.id===id)
  start=Date.now();result=null;attempt=null;historyPairs=[];draftPending=false
  history.replaceState(null,'',questionURL(id))
  show();react('normal');window.scrollTo(0,0)
}
async function submit(answer){
  if(!answer)throw Error('请先输入你的作答。')
  if(!attempt||attempt.answer!==answer)attempt={id:crypto.randomUUID(),qid:q.id,answer,confidence:'sure',duration:Math.min(604800,Math.floor((Date.now()-start)/1000))}
  result=await api('/api/attempt',attempt)
  draftPending=false;delete state.drafts[q.id]
  const grade=$('#grade');grade.hidden=false
  if(q.kind==='choice'){
    const ok=result.score===1
    for(const b of document.querySelectorAll('[data-option]')){
      if(b.dataset.option===q.answer)b.className='right'
      else if(b.dataset.option===answer)b.className='wrong'
    }
    grade.className=ok?'right':'wrong'
    grade.textContent=(ok?'答对了！':'你选了 '+answer+'。')+'参考答案是 '+q.answer+'。'+(q.analysis?'\n'+q.analysis:'')
    react(ok?'happy':'sad',ok?'答对啦！':'再看看关键条件。')
  }else{
    grade.textContent=['已保存作答，以下是参考要点。',...(q.parts||[]).map(p=>[p.label,p.answer].filter(Boolean).join(' ')),q.analysis||q.answer||'可以请私教点评你的思路。'].filter(Boolean).join('\n')
    react('happy','一起复盘一下。')
  }
  grade.scrollIntoView({block:'nearest'})
}
async function ask(text){
  if(!text)return
  const who=el('div',text,'me'),reply=el('article'),name=el('b','2006 · 正在思考…')
  reply.append(name);$('#turns').append(who,reply);reply.scrollIntoView({block:'nearest'})
  const model=$('#model').textContent
  const response=result?(q.kind==='choice'?'我的选择是 '+result.answer+'。':'我的作答节选如下\n'+result.answer.slice(0,2600)+'\n'):'只给提示，不要直接给出答案。'
  const message=response+'\n'+text
  if(message.length>4000){who.remove();reply.remove();throw Error('作答与提问合计过长，请缩短追问。')}
  $('#ask').value='';react('embarrass')
  try{
    const data=await api('/api/coach',{qid:q.id,message,history:historyPairs.slice(-3),minutes:30,local:!state.aiEnabled})
    name.textContent='2006 · '+(data.mode==='ai'?model:'本地建议')
    reply.append(document.createTextNode(data.reply))
    if(data.mode==='ai')historyPairs.push({question:message,reply:data.reply})
    react(result?'happy':'normal')
  }catch(e){
    name.textContent='请求没有完成';reply.append(document.createTextNode('请检查连接后再提问。'));$('#ask').value=text
    throw e
  }finally{
    reply.scrollIntoView({block:'nearest'})
    try{state.usage=(await api('/api/security')).usage}catch{notice('本机用量暂未更新。')}
  }
}
function hits(){
  const term=$('#year').value,kind=$('#kind').value,search=$('#search').value.trim().toLowerCase()
  const list=all.filter(t=>t.kind===kind&&(!term||t.term===term)&&[t.preview,t.title,t.module,t.topic].join(' ').toLowerCase().includes(search))
  $('#total').textContent='匹配 '+list.length+' 题 · 题库共 '+state.questions.length+' 题，已排除 '+(state.questions.length-all.length)+' 道待核对题'
  const box=$('#hits');box.replaceChildren();box.scrollTop=0
  let offset=0
  function more(){
    for(const t of list.slice(offset,offset+40)){
      const b=el('button')
      b.append(el('small',pretty(t)+' · '+(t.module||'')),el('span',(t.preview||t.title||'').slice(0,72)))
      b.onclick=()=>{$('#catalog').close();run(()=>openQuestion(t.id,list))}
      box.append(b)
    }
    offset+=40
    if(offset<list.length){
      const b=el('button','再显示 40 题');b.onclick=()=>{b.remove();more()};box.append(b)
    }
  }
  more()
}
$('#browse').disabled=true
$('#browse').onclick=()=>{$('#kind').value=q.kind;hits();$('#catalog').showModal()}
$('#close').onclick=()=>$('#catalog').close()
for(const s of ['#kind','#year','#search'])$(s).oninput=hits
$('#next').onclick=()=>run(()=>openQuestion(pool[(index+1)%pool.length].id,pool))
$('#hint').onclick=()=>run(()=>ask('给我一点提示，从哪个条件入手？'))
$('#explain').onclick=()=>run(()=>ask(q.kind==='choice'?'结合我的选择，讲解本题的判断依据和最易混淆的选项。':'根据本题和我的作答，指出得分点和待补充的内容。'))
$('#chat').onsubmit=e=>{e.preventDefault();run(()=>ask($('#ask').value.trim()))}
window.addEventListener('beforeunload',e=>{if(draftPending||busy){e.preventDefault();e.returnValue=''}})
async function boot(){
  if(ticket)await api('/preview/access',{ticket})
  state=await api('/api/state')
  script('/api/noah-art.js').then(()=>script('avatar.js')).catch(e=>$('#error').textContent=e.message)
  all=state.questions.filter(t=>!t.blocked)
  for(const term of new Set(all.map(t=>t.term).filter(Boolean)))$('#year').append(new Option(term,term))
  const id=new URLSearchParams(location.search).get('qid')
  const first=all.find(t=>t.id===id)||all.find(t=>t.kind==='choice'&&t.module==='系统架构')||all[0]
  if(!first)throw Error('题库没有可练习的题目。')
  await openQuestion(first.id,all.filter(t=>t.kind===first.kind))
  if(id&&first.id!==id)notice('该题待核对或不可用，已切换到可练习的题目。')
  busy=false;controls()
}
boot().catch(e=>{busy=false;$('#error').textContent='请从本机启动文件进入';notice(e.message)})
})()
