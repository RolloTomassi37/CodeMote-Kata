import icons from './icons.js?v=4'
import {companion} from './study-companion.js?v=2'
import {tutorName} from './tutor-name.js?v=1'
import {resultEvent} from './study-cues.js?v=1'
const $=s=>document.querySelector(s),root=$('#root'),sheet=$('#sheet')
const icon=(s,size=20)=>`<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">${icons[s]||''}</svg>`
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const btn=(a,html,cls='',hint='')=>`<button type="button" data-do="${esc(a)}" class="${cls}" ${hint?'aria-label="'+esc(hint)+'" title="'+esc(hint)+'"':''}>${html}</button>`
const round=(a,i,hint,cls='')=>btn(a,icon(i),'circle round '+cls,hint)
const kind={choice:'综合知识',case:'案例分析',essay:'论文写作'}, ks=Object.keys(kind)
const glyph={choice:'book-open',case:'layers-3',essay:'pen-line'}
const source={real:'历年题',recall:'回忆版',mock:'模拟卷'},tabs={home:['house','今日'],bank:['library-big','题库'],review:['history','复习'],coach:['sparkles','私教'],learn:['history','主动学习']}
const badge=k=>`<span class="badge ${k}">${icon(glyph[k]||'bookmark',23)}</span>`
function star(n=40){return `<svg class="sun" width="${n}" height="${n}" viewBox="0 0 100 100" fill="currentColor" aria-hidden="true">${Array.from({length:12},(_,n)=>'<rect width="6" height="100" x="47" rx=".6" transform="rotate('+n*15+' 50 50)"/>').join('')}</svg>`}
const head=(n,cn,en,a='')=>`<div class="label"><span class="num">${pad(n)}</span><div><h2>${cn}</h2><small>${en}</small></div>${a?btn(a,out,'corner','查看'+cn):''}</div>`
const logo=`<svg width="33" height="35" viewBox="0 0 36 38" aria-hidden="true"><path fill="currentColor" d="M1 31L14 5h8L9 31ZM12 31l11-22 12 22h-8l-4-8-4 8Z"/><circle cx="31.5" cy="6.8" r="4.5" fill="currentColor"/></svg>架构自习室`
const fmt=n=>n.toLocaleString('zh-CN'), percent=n=>n==null?'—':n+'%', day=d=>d.toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'}),shortDay=d=>d.toLocaleDateString('zh-CN',{month:'numeric',day:'numeric'})
const duration=t=>[Math.floor(t/60),Math.floor(t%60)].map(n=>String(n).padStart(2,'0')).join(':')
const uuid=()=>crypto.randomUUID()
let saving=0,S,Q,last,mins=Number(localStorage.studyMinutes)||30,page='home',session,at=0,q,attempt,answer='',confidence='sure',shown=false,started,saveTimer,pending=Promise.resolve(),draftError,attemptPayload,toastTimer,formBusy=false,filter={},limit=30,chat=[],chatQ='',version=0
const all=()=>S.questions, fav=id=>S.favorites.includes(id),wrong=id=>last[id]?.score!=null&&last[id].score<0.6
const pretty=q=>[q.term,kind[q.kind],q.number?'第 '+String(q.number).replace(/第|题/g,'').trim()+' 题':''].filter(Boolean).join(' · ')
const chapter=q=>q.topic&&q.topic!==q.module?q.topic:q.module
function toast(s){let t=$('#toast');t.textContent=s;t.classList.add('active');clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('active'),3000)}
function applyTheme(dark){
 const root=document.documentElement
 root.dataset.theme=dark?'atom':'mono'
 // WebKit 冷启动时模块可能先于样式表执行，浏览器栏颜色与两套主题的 --bg 保持一致。
 $('meta[name=theme-color]').content=dark?'#000000':'#f8fafc'
}
applyTheme(localStorage.archTheme==='night')
let authEpoch=0
const accountChannel=typeof BroadcastChannel==='function'?new BroadcastChannel('arch-account'):null
if(accountChannel)accountChannel.onmessage=()=>{if(S||$('#login')?.dataset.step!=='login')auth()}
async function api(path,body){
 const epoch=authEpoch
 const headers=S?{'X-Study-Account':S.profile.username}:{}
 let r
 try{r=await fetch('./api/'+path,body===undefined?{cache:'no-store',headers}:{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(body),keepalive:path==='draft'&&body.text.length<15000})}
 catch{throw Error('连接中断，请检查网络后再试')}
 let j=await r.json().catch(()=>({}))
 if(epoch!==authEpoch)throw Error('登录状态已变化，请刷新。')
 if(!r.ok){if(r.status===401&&path!=='login'&&S){toast('登录已过期，请重新登录');auth()}throw Object.assign(Error(j.error||'服务暂时不可用，请稍后再试'),{status:r.status})}
 return j
}
async function sync(full=false){
 const data=await api('state?minutes='+mins+(S&&!full?'&light=1':''))
 S={...S,...data}
 if(data.questions)Q=Object.fromEntries(all().map(i=>[i.id,i]))
 last=Object.fromEntries(S.attempts.map(i=>[i.qid,i]))
}
let unsaved
let chronicle
let pal
let readerCue=()=>{}
const react=(event,data)=>pal?.react(event,data)
function auth(){
 greeting?.abort()
 pal=null
 authEpoch++;version++;chronicle=null
 if(sheet.open)sheet.close()
 if(q&&$('#writing')&&(saving||saveTimer||draftError))unsaved={account:S?.profile.username,qid:q.id,text:$('#writing').value}
 clearTimeout(saveTimer);saveTimer=null;draftError=false;S=Q=last=session=q=attempt=attemptPayload=null;chat=[];chatQ='';answer='';filter={};page='login';document.body.className='login'
 authView('login')
}
const passwordField=(label='自习室密码')=>`<label for="pass">${label}</label><div class="input">${icon('lock-keyhole',18)}<input id="pass" name="password" type="password" autocomplete="current-password" required maxlength="512" placeholder="输入当前密码">${round('showpass','eye','显示密码')}</div>`
const newPasswordFields=()=>`<label for="newpass">新密码</label><div class="input"><input id="newpass" type="password" autocomplete="new-password" minlength="15" maxlength="256" required placeholder="至少 15 个字符"></div>
 <label for="repeat">确认新密码</label><div class="input"><input id="repeat" type="password" autocomplete="new-password" required maxlength="256" placeholder="再次输入新密码"></div>`
const otpField=()=>`<label for="otp">验证器动态码</label><div class="input"><input id="otp" name="otp" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required placeholder="6 位数字"></div>`
const codesView=codes=>`<p>请把这 8 个一次性恢复码保存在独立的安全位置。更换验证器时，输入密码后选择「使用恢复码」。重新绑定成功后，旧码全部失效。</p><div class="codes" tabindex="0">${codes.map(c=>'<code>'+esc(c)+'</code>').join('')}</div><p>离开本页后无法再次查看，可在安全管理中重新生成。</p>`
let greeting
function authView(step,data={}){
 greeting?.abort()
 let title,desc,body,submit,back=true
 if(step==='login'){
  back=false;title='内部账号登录';desc='请输入分配给你的账号和密码。首次登录需使用个人邀请码。'
  body=`<label for="username">账号</label><div class="input">${icon('user-round',18)}<input id="username" name="username" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" required maxlength="32" placeholder="输入内部账号"></div>`+passwordField('密码')+`<label class="remember"><input type="checkbox" id="remember">在这台私人设备上保持登录 7 天</label>`
  submit='下一步'
 }else if(step==='activate'){
  title='设置个人密码';desc='使用管理员单独发给你的邀请码。完成下一步验证器绑定后，新密码才会生效。'
  body=`<label for="enrollCode">一次性邀请码</label><div class="input"><input id="enrollCode" type="password" required autocomplete="off" maxlength="96" placeholder="输入或粘贴邀请码"></div>`+newPasswordFields()
  submit='下一步，绑定验证器'
 }else if(step==='setup'||step==='recover'){
  const first=step==='setup'
  title=first?'首次绑定验证器':'重新绑定验证器'
  desc=first?'输入管理员首次设置时保存的一次性设置码。绑定完成后，此码自动失效。':'输入一组未使用的恢复码。重新绑定成功后，此账号的旧验证器和其他登录会话将失效。'
  body=`<label for="enrollCode">${first?'首次设置码':'一次性恢复码'}</label><div class="input"><input id="enrollCode" autocomplete="off" type="password" required maxlength="96" placeholder="可直接粘贴，保留短横线"></div>`
  submit='获取绑定二维码'
 }else if(step==='bind'){
  title='绑定两步验证';desc='用支持 TOTP 的验证器扫码，再输入 Arch Studio 的 6 位动态码。请勿转发此二维码或密钥。'
  body=`<img class="bindqr" src="${esc(data.qr)}" alt="验证器绑定二维码"><details><summary>在同一台设备上手动输入密钥</summary><p>在验证器中选择手动输入设置密钥，类型选「基于时间」。</p><code class="manualKey">${esc(data.key)}</code></details>${otpField()}`
  submit='确认绑定并登录'
 }else if(step==='otp'){
  title='两步验证';desc='输入验证器中 Arch Studio 的 6 位动态码。每 30 秒更新，同一组码只能使用一次。'
  body=otpField()+btn('recover','使用恢复码','link')
  submit='进入自习室'
 }else if(step==='codes'){
  title='保存恢复码';desc='验证器已绑定 · 登录成功';back=false
  body=codesView(data.codes);submit='已保存，进入自习室'
 }else return auth()
 root.innerHTML=`<div class="welcome"><form class="glass entry secure" id="login" data-step="${step}">
 <div class="line"><div class="brand">${logo}</div><span class="micro">${({login:'登录',setup:'首次设置',activate:'激活 1 / 2',bind:'绑定验证器',recover:'账号恢复',otp:'身份确认',codes:'已验证'})[step]}</span></div>
 <h1>${title}</h1><p>${desc}</p>${body}<div class="error" role="alert"></div>
 <button class="primary wide" type="submit">${submit} ${icon('arrow-right',18)}</button>
 ${back?btn('restart','返回密码登录','link wide'):step==='login'?'<small>'+icon('cloud-check',16)+' 两步验证 · 个人进度跨设备同步</small>':''}</form></div>`
 if(step==='login'){
  const form=$('#login')
  greeting=new AbortController()
  const {signal}=greeting
  import('./login-art.js?v=2').then(({mount})=>mount(form,signal)).catch(()=>{})
 }
 if(['otp','setup','activate','recover'].includes(step))$('#login input')?.focus()
}
async function signIn(form){
 const msg=form.querySelector('.error'),stage=form.dataset.step,button=form.querySelector('[type=submit]')
 button.disabled=true;msg.textContent='正在验证…'
 try{
  let data
  if(stage==='login') data=await api('login',{username:$('#username').value.trim(),password:$('#pass').value,remember:$('#remember').checked})
  else if(stage==='activate'){
   if($('#newpass').value!==$('#repeat').value)throw Error('两次输入的新密码不一致。')
   data=await api('auth/enroll',{code:$('#enrollCode').value,newPassword:$('#newpass').value})
  }else if(stage==='setup'||stage==='recover') data=await api('auth/enroll',{code:$('#enrollCode').value})
  else if(stage!=='codes') data=await api('auth/verify',{code:$('#otp').value})
  if(data?.step)return authView(data.step,data)
  if(data?.ok)accountChannel?.postMessage('login')
  if(data?.codes?.length)return authView('codes',data)
  await boot()
 }catch(e){
  if(e.status===410){auth();$('.error').textContent=e.message}
  else{msg.textContent=e.message;form.querySelector('#otp')?.select()}
 }finally{button.disabled=false}
}
let slide=0,hideTutor=false,split=34,step=0,sheetPage=0
const pad=n=>String(n).padStart(2,'0'),arr=icon('arrow-right',19),out=icon('arrow-up-right',19)
const primary=(a,t)=>btn(a,t+'<i>'+arr+'</i>','cta')
const mobile=matchMedia('(max-width:850px)')
function nav(dock=false){
 const active=q?'bank':page==='bank'&&filter.status==='fav'?'saved':page
 let links=[['home','学习首页','首页','house'],['bank','题库目录','题库','library-big'],['review','学习复盘','复盘','chart-no-axes-column'],['saved','我的收藏','收藏','bookmark']].map(([r,t,short,s])=>btn(r,dock?icon(s,21)+short:t,active===r?'on':''))
 if(dock)links.splice(2,0,btn('coach',icon('sparkles',24),'orb','学习私教'))
 else {
  links.splice(2,0,btn('learn','主动学习',active==='learn'?'on':''))
  links.push(btn('coach','私教',active==='coach'?'on':''))
 }
 return '<nav class="'+(dock?'dock':'deskNav')+'">'+links.join('')+'</nav>'
}
function themeControls(){
 let dark=document.documentElement.dataset.theme==='atom'
 return '<div class="appearance" role="group" aria-label="外观">'+['mono','atom'].map((k,n)=>{
  const label=n?'macOS 毛玻璃':'企业简洁风'
  return `<button type="button" class="${n?'dark':'light'}Key" data-do="theme:${k}" aria-pressed="${dark===!!n}" aria-label="${label}" title="${label}">${icon(n?'moon':'sun',17)}<span>${n?'macOS':'企业'}</span></button>`
 }).join('')+'</div>'
}
function header(){return `<header><div class="wrap top">${btn('home',logo,'brand')}${nav()}<div class="tools">${btn('find',icon('search',17)+'<span>搜索题目</span><kbd>'+(navigator.platform.includes('Mac')?'⌘ K':'Ctrl K')+'</kbd>','searchButton','搜索题目')}${themeControls()}${round('settings','settings-2','自习室设置')}</div></div></header>`}
function foot(){return `<footer><span>${esc(S.profile.username)}　 /　 <span class="modelName">${coachLabel()}</span>　 /　 ${fmt(all().length)} 题</span><div>ARCH STUDIO　<b>${pad(q?at+1:Math.max(1,Object.keys(tabs).indexOf(page)+1))}</b> / ${q?pad(session.ids.length):pad(Object.keys(tabs).length)}</div></footer>`}
function paint(scroll=true,event,context){
 document.body.className=page
 root.innerHTML=header()+'<main class="wrap '+page+'">'+({home,bank,review,coach,learn:()=>chronicle.render()}[page])()+foot()+'</main>'+nav(true)
 if(page==='learn')chronicle.center()
 if(page==='bank')list()
 if(page==='coach')renderChat()
 const selected=page==='bank'&&filter.status==='fav'?'saved':page
 react(event||(scroll?selected:null),context)
 if(scroll)window.scrollTo(0,0)
 if(scroll&&page==='learn')chronicle.resume()
}
function focusSet(){
 const k=ks[slide],draft=Object.keys(S.drafts).find(id=>Q[id]?.kind===k&&!Q[id].blocked)
 const task=S.plan.tasks.find(t=>t.kind===k)
 const qs=all().filter(t=>t.kind===k&&!t.blocked)
 const fresh=qs.filter(t=>!last[t.id])
 const ids=task?.ids|| (fresh.length?fresh:qs).slice(0,k==='choice'?10:1).map(t=>t.id)
 return [...new Set([draft,...ids].filter(Boolean))]
}
function deck(){
 const k=ks[slide],ids=focusSet(),first=Q[ids[0]],resuming=!!S.drafts[ids[0]]
 const label=resuming?'继续上次练习':(first?.module&&first.module.length<=14&&!/未分类|其他|回忆版|综合知识/.test(first.module)?first.module:kind[k]+'专项')
 return `<section class="deck" aria-label="今日专题"><div class="sky"></div><div class="decktop"><span class="tag"><i></i>今日专题</span><div class="swipe">${round('photo','expand','查看完整封面','photoButton')}${round('prevSlide','chevron-left','上一个专题')}${round('nextSlide','chevron-right','下一个专题')}</div></div><div class="caption" aria-live="polite"><div class="overline">${kind[k]}　/　${ids.length} 题</div><h2>${esc(label)}</h2>${primary('start',resuming?'继续作答':'开始练习')}</div><div class="ticks">${ks.map((k,j)=>btn('slide:'+j,'',slide===j?'live':'',kind[k])).join('')}</div></section>`
}
function flip(n){slide=(n+3)%3;$('.deck').outerHTML=deck();$('.edition mark').textContent=pad(slide+1);react('subject',{kind:ks[slide]})}
function learnEntry(){
 return btn('learn',icon('history',22)+'<b>主动学习</b><span>问题时间轴 · 编年史</span><small>12 个模块 / 14 条路线</small>'+icon('arrow-right',19),'learn-entry')
}
function home(){
 const p=S.plan,today=S.attempts.filter(a=>new Date(a.created*1000).toDateString()===new Date().toDateString()),done=today.length
 const used=Math.round(today.reduce((t,a)=>t+a.duration,0)/60),pct=Math.min(100,Math.floor(used/mins*100))
 return `<div class="cover"><div class="mast"><div class="micro">STUDY JOURNAL <span></span> VOL. 01　/　${new Date().getFullYear()}</div>
 <h1 aria-label="Study Atlas"><span>Study</span><span>Atlas<i></i></span></h1>
 <div class="edition"><mark>${pad(slide+1)}</mark><strong>系统架构设计师</strong></div></div>${deck()}</div>
 ${learnEntry()}
 <div class="tiles courses"><article class="tile metric">${head(1,'今日进度','DAILY PROGRESS','review')}
 <div class="meter"><b>${pad(used)}</b><span>/ ${mins} 分钟</span><em>${pct}%</em></div><div class="progress"><i style="width:${pct}%"></i></div><div class="spread detail"><span>已练 <b>${done}</b></span><span>待复习 <b>${p.due.length}</b></span><span>收藏 <b>${S.favorites.length}</b></span></div></article>
 <article class="tile section">${head(2,'练习目录','PRACTICE INDEX','bank')}<div class="catalog">${ks.map(k=>btn('kind:'+k,icon(glyph[k],19)+'<b>'+kind[k]+'</b><span>'+fmt(all().filter(t=>t.kind===k).length)+' 题</span>'+icon('chevron-right',16),'unit')).join('')}</div></article>
 <article class="tile mentor">${head(3,tutorName+' · 私教','AI TUTOR','coach')}<div class="seal">${star(80)}<b>✦</b></div><div class="copy"><h3>${esc(p.headline)}</h3><p>${esc(p.message)}</p></div>${btn('coach','问 '+tutorName+' '+out,'inklink')}</article></div>
 <article class="tile schedule"><div class="line"><h2>今日计划</h2>${timeControl()}</div>${tasks()}<div class="line"><small>${day(new Date())}</small>${primary('plan','按计划练习')}</div></article>`
}
function timeControl(){return `<div class="seg glass" aria-label="计划时长">${[15,30,60].map(n=>btn('time:'+n,n+' 分钟',mins===n?'on':'')).join('')}</div>`}
function tasks(){return S.plan.tasks.map((t,i)=>btn('task:'+i,`${badge(t.kind)}<div class="grow"><strong>${esc(t.title)}</strong><small>${esc(t.description)}</small></div><span class="mini">${t.minutes} 分钟</span>${icon('chevron-right',17)}`,'row')).join('')||'<p>暂无可用的练习</p>'}
function select(name,label,items){return `<label class="filter"><select aria-label="${label}" name="${name}"><option value="">${label}</option>${Object.entries(items).map(([k,v])=>`<option ${filter[name]===k?'selected':''} value="${esc(k)}">${esc(v)}</option>`).join('')}</select>${icon('chevron-down',14)}</label>`}
function group(name){const values=[...new Set(all().map(i=>i[name]))].filter(Boolean);if(name==='term')values.sort((a,b)=>b.slice(0,4)-a.slice(0,4)||a.localeCompare(b,'zh'));return Object.fromEntries(values.map(x=>[x,x]))}
function bank(){
 return `<div class="heading"><h1>题库</h1><span>${fmt(all().length)} 题 · 2009 – 2026</span></div>
 ${learnEntry()}
 <article class="glass panel"><div class="line bankhead"><div class="seg">${Object.entries({'':'全部',...kind}).map(([k,l])=>btn('pick:'+k,l,(filter.kind||'')===k?'on':'')).join('')}</div><div class="input search">${icon('search',19)}<input type="search" placeholder="搜索考点、标题或题干开头" aria-label="查找题目" id="search" value="${esc(filter.text)}"></div></div>
 <div class="filters">${select('term','全部考期',group('term'))}${select('module','全部章节',group('module'))}${select('source','全部类型',source)}${select('origin','全部来源',{a:'AndyNull',l:'原有题库',p:'PeterGuy326'})}${select('status','全部状态',{new:'未练',wrong:'错题',fav:'收藏',draft:'草稿',done:'已练',blocked:'待核对',ready:'可练习',due:'待复习'})}${btn('clear','重置','link')}</div>
 <div id="matches"></div></article>`
}
const filtered=()=>all().filter(i=>['kind','term','source','module'].every(k=>!filter[k]||i[k]===filter[k])&&
 (!filter.origin||i.origins?.includes(filter.origin))&&
 (!filter.text||[i.preview,i.title,i.topic,i.module,i.term,i.id].join(' ').toLowerCase().includes(filter.text.toLowerCase().trim()))&&
 (!filter.status||({wrong:wrong(i.id),new:!last[i.id]&&!i.blocked,fav:fav(i.id),draft:S.drafts[i.id],done:last[i.id],ready:!i.blocked,blocked:i.blocked,due:S.plan.due.includes(i.id)})[filter.status]))
function qrow(i,action='one:'){
 const a=last[i.id]
 return btn(action+i.id,`${badge(i.kind)}<div class="grow"><small>${esc(pretty(i))} · ${source[i.source]} · ${esc(i.module)}</small><strong>${esc(i.kind==='essay'?i.title||i.preview:i.preview||i.title)}</strong></div>
 ${fav(i.id)?icon('bookmark-check',18):''}<span class="mini ${wrong(i.id)?'bad':''}">${i.blocked?'待核对':S.drafts[i.id]?'草稿':a?(a.score==null?'已练':Math.round(a.score*100)+'%'):'未练'}</span>${icon('chevron-right',17)}`,'row item')
}
function list(){
 const set=filtered()
 $('#matches').innerHTML=`<div class="line results"><b>${fmt(set.length)} 题</b><div>${btn('random',icon('shuffle',16)+'随机 10 题','link')}${btn('inorder','顺序练习'+icon('arrow-right',15),'small primary')}</div></div>`+
 (set.length?set.slice(0,limit).map(i=>qrow(i,'from:')).join(''):'<div class="empty">没有找到匹配题目，请调整筛选条件。</div>')+(set.length>limit?btn('more','加载更多','wide soft'):'')
}
function review(){
 const arr=all().filter(i=>last[i.id]).sort((a,b)=>last[b.id].created-last[a.id].created)
 const r=S.plan.review
 return `<div class="heading"><h1>复习</h1><span>按最近一次作答统计</span></div>
 <div class="courses">${[['due','到期复习',S.plan.due.length,'clock-3'],['wrong','错题本',arr.filter(i=>wrong(i.id)).length,'notebook-pen'],['fav','我的收藏',S.favorites.length,'bookmark']].map(([k,l,n,g])=>btn('status:'+k,`${icon(g)}${l}<b>${n}</b>${icon('chevron-right',16)}`,'glass line count')).join('')}</div>
 <article class="glass panel"><div class="line"><h2>最近练习</h2>${btn('status:draft','我的草稿 · '+Object.keys(S.drafts).length,'link')}</div><p>${esc(r.advice)}</p>${arr.length?arr.slice(0,limit).map(i=>qrow(i,'history:')).join('')+(arr.length>limit?btn('more','加载更多','wide soft'):''):'<div class="empty">完成第一次练习后，这里会显示答题记录和复习建议。<br>'+btn('bank','去选题','soft')+'</div>'}</article>`
}
const noahLocal=location.hostname==='127.0.0.1'&&new URLSearchParams(location.search).get('noah')==='1'
function noahLink(current){
 if(!noahLocal||current?.blocked)return ''
 const url='./noah/'+(current?'?qid='+encodeURIComponent(current.id):'')
 return '<div class="line row"><a class="primary" style="display:inline-flex;align-items:center;text-decoration:none" href="'+url+'" target="_blank" rel="noopener noreferrer">'+icon('sparkles',18)+(current?' 用 2006 辅导本题':' 2006 · Live2D 真题陪练')+'</a><small>本机体验 · 进度单独保存</small></div>'
}
function readerPanel(){
 if(!S.studyReader||pal)return ''
 const practice=!!q
 let note=S.plan.headline
 if(practice){
  if(q.blocked)note='这题先核对资料，不会计入成绩。'
  else if(!shown)note=({choice:'先找题干里的限制词。卡住了就点我看下一步。',case:'先标出问题里的动词，再回材料找证据。',essay:'先想一个你做过的项目，再列出关键取舍。'})[q.kind]
  else if(q.kind!=='choice')note='对照参考要点，看看哪里还缺依据。'
  else note=answer===q.answer?'答对啦！试着说说其他选项错在哪里。':'别急，回到题干里找一找漏掉的条件。'
 }
 const tap=practice?(shown?'继续追问':'切换思路提示'):'换一条学习建议'
 const start=!practice&&S.plan.tasks.length
 const cta=practice?(shown?'继续追问':'问 '+tutorName):start?'按计划练习':'换条建议'
 const target=practice?'reader:ask':start?'plan':'reader'
 return `<study-reader${practice&&shown?' review':''}>
  <button type="button" class="reader-portrait" data-do="reader" title="${tap}" aria-label="点击伴读，${tap}">${icon('sparkles',30)}</button>
  <div class="reader-info">
   <div class="reader-heading"><strong>${tutorName}</strong><button type="button" class="reader-play"></button><button type="button" class="reader-fold"></button></div>
   <div class="reader-note" role="status">${esc(note)}</div>
   <div class="reader-links">${btn(target,cta+icon('chevron-right',15),'reader-action')}${start?btn('reader','换条建议','reader-more'):''}</div>
  </div></study-reader>`
}
let suggestion=0
function interactReader(mode){
 if(!q){
  const tips=[...S.plan.tasks.map(t=>t.title+' · '+t.minutes+' 分钟'),S.plan.review.advice,S.plan.headline]
  return readerCue(tips[suggestion++%tips.length],true)
 }
 if(!shown&&mode!=='ask')return action('tip',String((step+1)%3))
 readerCue('把你没想通的地方写下来，我们一起看。',true)
 $('#ask input')?.focus()
}
function coach(){
 return `<div class="heading"><h1>学习私教</h1><span class="modelName">${coachLabel()}</span></div>
 ${learnEntry()}
 ${noahLink()}
 ${location.hostname==='127.0.0.1'&&new URLSearchParams(location.search).get('live2d')==='1'?'<div class="line row"><a class="primary" style="display:inline-flex;align-items:center;text-decoration:none" href="./live2d/index.html" target="_blank" rel="noopener noreferrer">'+icon('sparkles',18)+' Live2D 陪练</a><small>三道示例题 · 不记分</small></div>':''}
 ${location.hostname==='127.0.0.1'&&new URLSearchParams(location.search).get('companion')==='1'?'<div class="line row">'+btn('companion',icon('sparkles',18)+' 对话陪练','primary')+'<small>实验模式 · 不记分，不消耗 AI 额度</small></div>':''}
 <div class="duo"><article class="glass"><div class="line"><h2>学习建议</h2>${timeControl()}</div><p>${esc(S.plan.message)}</p>${tasks()}
 <h2 class="spaced">三科诊断</h2>${S.plan.subjects.map(s=>`<div class="row">${badge(s.kind)}<div class="grow"><strong>${kind[s.kind]} · ${s.skill}</strong><small>${esc(s.advice)}</small></div><b>${percent(s.accuracy)}</b></div>`).join('')}
 ${S.plan.weak.length?'<h2 class="spaced">需要巩固</h2>'+S.plan.weak.slice(0,4).map((w,i)=>btn('weak:'+i,`<span>${esc(w.module)} · ${kind[w.kind]}</span><b>${percent(w.accuracy)}</b>`,'line row')).join(''):''}</article>
 <article class="glass reader-coach">${readerPanel()}<h2>问私教</h2>${chatPanel()}</article></div>`
}
const coachLabel=(ai=S.aiEnabled)=>ai?tutorName:tutorName+' · 本地'
const stamp=t=>new Date(t*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})
function privateRow(){
 if(noahLocal)return btn('security','本机演示 · AI 用量与暂停','row wide')
 return `<button class="row" type="button" data-do="security">${icon('lock-keyhole')}<span class="grow"><strong>安全管理</strong><small>两步验证 · 登录设备 · AI 用量</small></span>${icon('chevron-right',17)}</button>`
}
function profileRow(){
 const p=S.profile
 return `<button data-do="profile" class="row wide account-info" type="button">${icon('user-round',20)}<span class="grow"><strong>${esc(p.displayName)} · ${p.admin?'管理员':'成员'}</strong><small>账号 ${esc(p.username)}　编辑个人资料</small></span>${icon('chevron-right',16)}</button>`
}
function profileEditor(){
 const p=S.profile
 const input=(name,label,value,max,required=false)=>`<label for="${name}">${label}</label><div class="input"><input id="${name}" name="${name}" maxlength="${max}" value="${esc(value)}" ${required?'required':''}></div>`
 dialog('个人资料',`<form id="profile" class="secure">
  <p>账号 ${esc(p.username)} · ${p.admin?'管理员':'成员'}。资料和 AI 用量对管理员可见，答题记录仅本人可见。</p>
  ${input('displayName','姓名或昵称',p.displayName,40,true)}
  ${input('department','部门（选填）',p.department,60)}
  ${input('position','岗位（选填）',p.position,60)}
  <div class="error" role="alert"></div><button class="primary wide" type="submit">保存资料</button></form>`)
}
async function saveProfile(form){
 try{
  const data=await api('profile',Object.fromEntries(new FormData(form)))
  S.profile=data.profile;settings();toast('个人资料已保存')
 }catch(e){form.querySelector('.error').textContent=e.message}
}
function memberList(members){
 if(!members)return ''
 return `<details class="team"><summary>内部成员 · ${members.length} 人</summary>
  ${members.map(m=>`<div class="row account-info"><div class="grow">
   <strong>${esc(m.displayName)}${m.displayName===m.username?'':' · '+esc(m.username)}</strong>
   <small>${[m.admin?'管理员':'成员',m.department,m.position,m.status].filter(Boolean).map(esc).join(' · ')}</small>
   <small>AI 今日 ${m.day} 次　/　本月 ${m.month} 次</small></div></div>`).join('')}
 </details>`
}
async function securityPanel(){
 const {usage:u,sessions,profile,members}=await api('security')
 S.profile=profile
 S.aiEnabled=Boolean(S.aiModel&&!u.paused); S.usage=u
 document.querySelectorAll('.modelName').forEach(el=>el.textContent=coachLabel())
 if($('#ask input'))$('#ask input').placeholder='问 '+tutorName+'…'
 if($('#sharing'))$('#sharing').textContent=sharingText()
 const meter=(label,used,max)=>`<div class="line"><span>${label}</span><b>${used} / ${max} 次</b></div><progress value="${used}" max="${Math.max(max,1)}" aria-label="${label}"></progress>`
 if(noahLocal)return dialog('本机 AI 用量',`<div class="security"><p>仅统计这份本地演示。每分钟最多 ${u.rpm} 次，与线上分开计数。</p>${meter('今日',u.day,u.daily)}${meter('本月',u.month,u.monthly)}${btn('localbudget',u.paused?'恢复本机 AI':'暂停本机 AI','soft')}</div>`)
 dialog('安全管理',`<div class="security">
 <div class="row">${icon('sparkles')}<div class="grow"><strong>${tutorName} · ${u.paused?'已暂停':S.aiEnabled?'已开启':'未配置'}</strong><small>全员共享 · 每分钟 ${u.rpm} 次</small></div>${profile.admin?btn(u.paused?'guard:resume':'pause',u.paused?'恢复 AI':'暂停 AI','soft'):''}</div>
 <div class="line"><span>我的用量 · ${esc(profile.username)}</span><b>今日 ${u.personalDay} 次　/　本月 ${u.personalMonth} 次</b></div>
 ${meter('全员今日',u.day,u.daily)}${meter('全员本月',u.month,u.monthly)}
 ${memberList(members)}
 <p>按北京时间重置。发往模型的请求按次计入，包含超时和失败。达到上限后自动使用本地建议。暂停仅阻止新请求。</p>
 <div class="line"><h3>我的登录设备</h3>${sessions.length>1?btn('guard:others','退出其他设备','link'):''}</div>
 ${sessions.map(s=>`<div class="row">${icon('smartphone',17)}<div class="grow"><strong>${esc(s.device)}${s.current?' · 本机':''}</strong><small>${stamp(s.issued)} 登录　${stamp(s.expires)} 到期</small></div></div>`).join('')}
 <div class="line">${btn('guard:password','修改密码','soft')}${btn('guard:codes','更新恢复码','soft')}</div></div>`)
}
const actionNames={resume:'恢复 AI',others:'退出其他设备',password:'修改密码',codes:'更新恢复码'}
function confirmAction(op){
 dialog(actionNames[op],`<form id="reauth" class="secure" data-op="${op}">
 <p>${op==='resume'?'恢复后，主动提问会消耗 API 额度。':(op==='codes'?'之前的恢复码将全部失效。':'')+'确认后，其他设备将退出登录。'}请输入当前密码和一组新的验证器动态码。</p>
 ${passwordField('当前密码')}
 ${op==='password'?newPasswordFields():''}
 ${otpField()}<div class="error" role="alert"></div><button class="primary wide">确认${actionNames[op]}</button></form>`)
}
async function updateSecurity(op,form){
 try{
  if(op==='password'&&$('#newpass').value!==$('#repeat').value)throw Error('两次输入的新密码不一致。')
  const data=await api('security',form?{op,password:$('#pass').value,code:$('#otp').value,newPassword:$('#newpass')?.value}:{op})
  if(data.codes)return dialog('保存新恢复码',codesView(data.codes)+btn('close','已保存','primary wide'))
  if(op==='resume'||op==='pause'){
   S.aiEnabled=op==='resume'&&!!S.aiModel
  }
  await securityPanel()
  toast(({pause:'已暂停所有设备的 AI 请求',resume:'已恢复 AI',others:'其他设备已退出',password:'密码已修改，请妥善保存新密码'})[op])
 }catch(e){if(form)form.querySelector('.error').textContent=e.message;else throw e}
}
const sharingText=()=>S.aiEnabled?'仅在发送时转交提问、同题最近 3 轮问答、题目文字和简要学习统计。草稿、题图不会自动发送。':'根据题目和练习记录提供本地建议。'
function chatPanel(){return `<div class="modelLine"><b>${icon('sparkles',15)} <span class="modelName">${coachLabel()}</span></b></div>
 <p id="sharing">${sharingText()}</p><div id="chat" aria-live="polite"></div>
 <div class="chips">${(chatQ?['给我一点提示','讲解本题']:['今天怎么练','复盘错题','怎么练案例','论文建议']).map(s=>btn('ask:'+s,s,'soft small')).join('')}</div>
 <form id="ask" class="input"><input required maxlength="4000" placeholder="${'问 '+tutorName+'…'}" aria-label="询问私教"><button aria-label="发送">${icon('send-horizontal')}</button></form>`}
function renderChat(){
 const el=$('#chat');if(!el)return
 el.innerHTML=chat.filter(x=>x.q===chatQ).map(m=>`<div class="${m.user?'me':'reply'}">${m.mode?'<small>'+esc(m.label)+'</small>':''}${esc(m.text)}</div>`).join('')
 el.scrollTop=el.scrollHeight
 document.querySelectorAll('#ask button,[data-do^="ask:"]').forEach(b=>b.disabled=formBusy)
}
async function ask(message){
 if(!message.trim()||formBusy)return
 formBusy=true
 const qid=chatQ, ai=S.aiEnabled, name=tutorName
 const history=ai?chat.filter(m=>m.q===qid&&m.mode==='ai').slice(-3).map(m=>({question:m.question.slice(0,1200),reply:m.text.slice(0,1600)})):[]
 const reply={q:qid,question:message,text:ai?name+' 正在思考…':'正在查看练习记录…'}
 const stillHere=()=>chat.includes(reply)&&chatQ===qid&&(qid?!!q:page==='coach')
 chat.push({user:true,text:message,q:qid},reply);renderChat()
 readerCue('我在看你的问题，稍等一下。')
 react('thinking')
 try{
  const data=await api('coach',{message,minutes:mins,qid,history,local:!ai})
  reply.mode=data.mode
  reply.label=coachLabel(data.mode==='ai')
  reply.text=data.reply
 }catch(e){reply.text=e.message}
 finally{
  formBusy=false;renderChat()
  if(stillHere()){
   readerCue(reply.mode?'回复写好了，看看还有哪里想追问。':'这次没能答复，请看下方提示。',true)
   react(reply.mode?'reply':'unavailable')
  }
 }
}
function dialog(title,body){
 sheet.innerHTML=`<div class="line"><h2>${esc(title)}</h2>${round('close','x','关闭')}</div>${body}`
 if(!sheet.open)sheet.showModal()
}
function settings(){
 const palPref=pal?btn('studyPal',icon('messages-square')+'<span class="grow"><strong>'+tutorName+' · Live2D 伴学</strong><small>仅在此设备上显示，独立于登录动画。</small></span><b>'+(pal.enabled?'关闭':'开启')+'</b>','row wide'):''
 if(S.studyPreview)return dialog('本机伴学测试',`<p>使用本机题库和本地私教，作答记录不会同步到线上。退出后可从本机启动器再次进入。</p>${palPref}${btn('logout','退出本机测试','soft wide')}`)
 if(noahLocal)return dialog('本机演示',`${privateRow()}<p>此处作答、草稿、收藏仅保存在本机，不与线上账户同步。</p>${btn('status:blocked','待核对的资料 · '+all().filter(i=>i.blocked).length,'row wide')}${btn('logout','退出本机会话','soft wide')}`)
 dialog('自习室设置',`${profileRow()}${privateRow()}<div class="row">${icon('cloud-check')}<div><strong>已连接私人服务器</strong><small>题库、收藏、草稿和练习记录在登录后同步。答题需要网络。</small></div></div>
 <div class="row">${icon('smartphone')}<div><strong>添加到主屏幕</strong><small>iPhone 和 iPad 请在 Safari 点击分享，选择“添加到主屏幕”。Chrome 可通过地址栏安装。</small></div></div>
 ${palPref}${S.profile.admin?'<div id="art-pref" hidden></div>':''}
 <div class="line row"><strong>阅读字号</strong><div class="seg">${[16,18,20].map(n=>btn('size:'+n,n,(localStorage.archSize||'18')==n?'on':'')).join('')}</div></div>
 ${btn('status:blocked','待核对的资料 · '+all().filter(i=>i.blocked).length+icon('chevron-right',16),'row wide')}
 <p class="fine">个人学习使用。题目来自本地资料、<a href="https://github.com/AndyNull/ruankao-architect-practice/blob/main/NOTICE.md" target="_blank" rel="noopener">AndyNull</a>、<a href="https://github.com/wujiaming88/awesome-ruankao" target="_blank" rel="noopener">Awesome 软考</a>（<a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>）和 <a href="https://github.com/PeterGuy326/senior-software-architect-review" target="_blank" rel="noopener">PeterGuy326</a>，经格式整理、归类和去重。回忆版与参考解析可能有误。</p>
 ${btn('logout',icon('log-out',17)+'退出登录','soft wide')}`)
 if($('#art-pref'))import('./login-art.js?v=2').then(m=>m.displaySettings()).catch(()=>{})
}
function size(){document.documentElement.style.setProperty('--reading',(localStorage.archSize||'18')+'px')}
size()
function shuffle(arr){let l=arr.slice();for(let j=l.length-1;j>0;j--){let k=Math.floor(Math.random()*(j+1));[l[k],l[j]]=[l[j],l[k]]}return l}
function begin(ids,history=false){
 if(!ids.length)return toast('当前条件下没有可练题目')
 session={ids,done:{},page,scroll:scrollY,streak:0}
 return openq(0,history)
}
async function openq(n,history=false){
 if(n<0||!session)return
 if(n>=session.ids.length)return finish()
 await flush()
 const req=++version,id=session.ids[n]
 const question=await api('question/'+encodeURIComponent(id))
 if(req!==version)return
 const previous=q
 q=question;at=n;started=Date.now();attemptPayload=null;attempt=session.done[id]||(history?last[id]:null);confidence=attempt?.confidence||'sure'
 answer=attempt?.answer||S.drafts[id]||'';shown=!!attempt||q.blocked
 document.body.className='practice';step=0;chatQ=q.id;slide=ks.indexOf(q.kind)
 renderQuestion();window.scrollTo(0,0)
 const event=q.blocked?'blocked':attempt?'history':!previous?'start':previous.module!==q.module?'chapter':previous.kind!==q.kind?'subject':'next'
 react(event,{kind:q.kind,module:q.module,count:n+1})
}
function guide(){
 const chapterName=chapter(q)||kind[q.kind],subjective=q.kind!=='choice'
 let options=Object.keys(q.options||{}), tips
 if(q.kind==='case'){
  tips=[['先分清验收目标', '先看第一个问题，回到材料中找到能支持判断的一句话。'+(q.parts?.length?'本题有 '+q.parts.length+' 个小问。':'')],['由条件推到方案','列出每个约束，分别说明它影响的架构选择和可能的风险。'],['检查是否答全','逐个对照问题中的动词和数量要求，补上理由和验证方法。']]
 }else if(q.kind==='essay'){
  tips=[['先选一个项目','围绕「'+(q.title||chapterName)+'」，交代你负责的决策和当时的项目限制。'],['展开一次技术取舍','比较两个备选方案，说明关键约束怎样决定最终选型。'],['补上验证依据','给出真实的验证方法、结果和局限，再逐条回应写作要求。']]
 }else{
  let inverse=/不属于|不正确|错误的|不包括|不符合|不能|不恰当/.test(q.stem)
  tips=[['先看判断方向',inverse?'题干含否定条件，先确认要选出符合条件还是例外的一项。':'先读「'+chapterName+'」的题干，圈出要判断的对象和限制词，尝试先说出结论。'],[q.figure?'对照题图':'逐项排除',q.figure?'跟着题图中的标记逐项核对对象、方向和数量关系。需要时可点击图片放大。':'为每个选项写出成立条件，优先排除与题干限制冲突的选项。'],['检查最犹豫的两项','试着为两个候选项各找一个适用场景。题干中哪条信息能区分它们？']]
 }
 const tip=shown?(q.blocked?['这道题需要核对','请先核对题目来源和缺失内容。本题不参与评分。']:subjective?['对照参考要点','对照材料逐项检查你的证据和推理过程，按题目要求自评。']:['判断依据',(answer===q.answer?'选项 '+answer+' 与参考答案一致。':'你选了 '+answer+'，参考答案是 '+q.answer+'。')+' '+(q.analysis||'回看题干中的限制条件，试着说明其他选项为什么不成立。').slice(0,170)+(q.analysis?.length>170?'…':'')]):tips[step]
 return `<div class="stepHead">${star(38)}<b>${shown?'作答复盘':'思路提示'}</b><span>${shown?kind[q.kind]:pad(step+1)+' / 03'}</span></div>
 ${shown?'':'<div class="steps">'+tips.map((_,j)=>btn('tip:'+j,'',step>=j?'live':'','第 '+(j+1)+' 步')).join('')+'</div>'}
 <div class="tip"><h3>${esc(tip[0])}</h3><p>${esc(tip[1])}</p></div>
 ${shown?'':btn('tip:'+((step+1)%3),step===2?'回顾第一步 '+icon('rotate-ccw',16):'下一步提示 '+arr,'soft')}
 `
}
function tutoring(inSheet=false){return `<div class="tutor"><div class="spread">${head(at+1,'本题私教','AI TUTOR')}${inSheet?round('close','x','关闭'):round('fold','panel-right-close','收起私教','fold')}</div>
 ${readerPanel()}${noahLink(q)}<div class="guide">${guide()}</div><div class="follow"><small>继续追问</small>${chatPanel()}</div></div>`}
function showSheet(){
 const left=sheetPage*60, ids=session.ids.slice(left,left+60)
 dialog('答题卡 · '+session.ids.length+' 题',`<p class="fine">带勾的题目已提交，数字下划线表示有草稿。</p><div class="numbers">${ids.map((id,j)=>btn('jump:'+(j+left),String(left+j+1)+(session.done[id]?' ✓':''),(at===left+j?'on ':'')+(S.drafts[id]?'draft':''))).join('')}</div><div class="line">${left?btn('sheetpage:'+(sheetPage-1),'上一页','link'):'<span></span>'}${left+60<session.ids.length?btn('sheetpage:'+(sheetPage+1),'下一页','link'):''}</div>`)
}
function find(){
 dialog('搜索题目','<div class="input">'+icon('search')+'<input type="search" id="find" maxlength="100" placeholder="输入考点、标题、考期或题干" aria-label="搜索题目"></div><div id="hits"></div>')
 hits();$('#find').focus()
}
function hits(){
 let t=$('#find').value.toLowerCase().trim()
 let items=all().filter(x=>[x.preview,x.title,x.topic,x.module,x.term,x.id].join(' ').toLowerCase().includes(t))
 $('#hits').innerHTML=items.slice(0,15).map(x=>qrow(x,'hit:')).join('')+(items.length>15?btn('seeall','查看全部 '+items.length+' 题','soft wide'):items.length?'':'<div class="empty">没有匹配的题目</div>')
}
function studyTop(){
 return `${header()}<main class="wrap study"><div class="studyTitle"><div>${round('back','arrow-left','返回')}<div><small>ARCHITECTURE　 /　 PRACTICE</small><h1>${esc(q.module||kind[q.kind])}<i></i></h1></div></div>
 <div class="segments" style="--size:3;--pos:${ks.indexOf(q.kind)}"><i></i>${ks.map(k=>btn('browse:'+k,kind[k],k===q.kind?'picked':'','浏览'+kind[k])).join('')}</div></div>
 <div class="workspace ${hideTutor?'narrow':''}" style="--split:${split}%">
 <article class="tile sheet paper"><section>
 <div class="spread"><div class="qtag"><mark>${pad(at+1)}</mark><span>/ ${pad(session.ids.length)}</span>${esc(source[q.source])}</div>
 <div class="qtools"><span class="clock">${icon('clock-3',16)}<span id="elapsed">${duration(attempt?.duration||Math.floor((Date.now()-started)/1000))}</span></span>${round('favorite',fav(q.id)?'bookmark-check':'bookmark',fav(q.id)?'取消收藏':'收藏题目',fav(q.id)?'marked':'')}${hideTutor?round('unfold','panel-right-open','展开私教','fold'):''}</div></div>
 <small class="meta">${esc(pretty(q))}</small>`
}





function renderQuestion(){
 const choice=q.kind==='choice',manual=shown&&!attempt&&!q.blocked
 const ref=()=>(q.parts||[]).filter(p=>p.answer).map(p=>`<p><strong>${esc(p.label)}</strong><br>${esc(p.answer)}</p>`).join('')+(q.analysis?`<p>${esc(q.analysis)}</p>`:'')

 const style=k=>shown&&!q.blocked&&k===q.answer?'correct':answer===k?(shown&&!q.blocked?'wrong':'selected'):''
 const score=attempt?.score
 const sourceLine=q.sources.map((s,i)=>`<p>${esc(s)}${q.evidence?.[i]?.source?'<br>'+esc(q.evidence[i].source):''}</p>`).join('')
 const reference=ref()
 const note=(q.evidence||[]).find(e=>e.knowledgeZh||e.knowledgeEn)||q
 const tips=[note.knowledgeZh,note.knowledgeEn].filter(Boolean).map(x=>'<p>'+esc(x)+'</p>').join('')
 const scale=q.kind==='case'?25:75
 root.innerHTML=studyTop()+`
 ${q.blocked?`<p class="warning">待核对 · 不参与判分<br>${esc(q.issues.join(' / '))}</p>`:''}
 ${!choice?'<h2>'+esc(q.title)+'</h2>':''}
 <div class="prose question">${esc(q.stem)}</div>
 ${q.figure&&/^data:image\/(png|jpeg|webp|svg\+xml)/.test(q.figure)?`<button class="figure" data-do="figure" aria-label="放大题图"><img src="${esc(q.figure)}" alt="题图，点击放大"></button>`:''}
 ${(q.parts||[]).map(p=>`<div class="part prose"><b>${esc(p.label)}</b> ${esc(p.prompt)}</div>`).join('')}
 ${choice?'<div class="choices options '+(Object.values(q.options).some(v=>v.length>24)?'long':'')+'">'+Object.entries(q.options).map(([key,value])=>btn('select:'+key,`<b>${esc(key)}</b><span>${esc(value)}</span>${style(key)==='correct'?icon('circle-check',18):style(key)==='wrong'?icon('circle-x',18):''}`,'opt option '+style(key))).join('')+'</div>':''}
 <details><summary>题目来源 · ${q.sources.length}</summary>${sourceLine}</details>
 </section><section class="answer">
 ${!choice&&!q.blocked?`<div class="line"><h3>我的作答</h3><small id="saved">${attempt?'已提交':answer?'已同步':'自动保存草稿'}</small></div>
 <textarea id="writing" maxlength="30000" ${shown?'readonly':''} placeholder="${q.kind==='essay'?'写下提纲、摘要或全文…':'按小问分点作答…'}">${esc(answer)}</textarea><small id="length">${answer.length} 字</small>`:''}
 ${shown?`<div id="feedback" class="feedback"><h3>${q.blocked?'资料核对':choice?(score===1?'回答正确':'再看一遍')+' · 参考答案 '+esc(q.answer):'参考要点'}</h3>
 ${q.blocked&&choice?(q.evidence||[]).filter(e=>e.answer).map(e=>'<p>'+esc(({a:'AndyNull',l:'本地',p:'PeterGuy326'})[e.origin]||'来源')+' · 参考选项 '+esc(e.answer||'待补')+'</p>').join(''):''}
 ${reference||'<p>暂无详细解析，请结合题目来源复核。</p>'}
 ${tips?'<details><summary>延伸知识</summary>'+tips+'</details>':''}${attempt?'<small>用时 '+duration(attempt.duration)+(choice?' · 你的选择 '+esc(answer):' · 自评 '+percent(score==null?null:Math.round(score*100)))+'</small>':''}
 </div>`:''}
 ${manual?`<div class="grade"><label>对照参考要点自评（满分 ${scale}）<input id="score" type="number" inputmode="numeric" min="0" max="${scale}" placeholder="可留空"></label>${btn('edit','返回修改','link')}</div>`:''}
 ${attempt&&wrong(q.id)?`<div class="chips reasons"><b>记录错因</b>${['知识盲点','概念混淆','审题失误','计算失误','遗漏要点'].map(v=>btn('reason:'+v,v,attempt.reason===v?'on small':'soft small')).join('')}</div>`:''}
 <div class="actions">
 <div class="conf">${shown&&!manual?btn('redo',icon('rotate-ccw',15)+'重新作答'):'<span>把握程度</span>'+[['sure','确定'],['unsure','犹豫'],['guess','猜测']].map(([k,n])=>btn('confidence:'+k,n,confidence===k?'self':'')).join('')}</div>
 <div class="control">${btn('hint',icon('sparkles',17)+'私教','coachBtn')}${btn('sheet',icon('layout-grid',17)+'答题卡','sheetBtn')}${shown&&!manual?primary('next',at===session.ids.length-1?'结束练习':'下一题'):primary('submit',choice?'提交答案':shown?'保存自评':'对照参考')}</div></div>
 <div class="line minor">${at?btn('prev',icon('chevron-left',17)+'上一题','link'):'<span></span>'}${!attempt&&!q.blocked?btn('next',at===session.ids.length-1?'保存并退出':'跳过此题','link'):btn('hint','询问私教'+icon('sparkles',16),'link')}</div>
 </section></article>
 <div class="divider" role="separator" aria-label="调整私教栏宽度" aria-valuenow="${split}" aria-valuemin="28" aria-valuemax="46" aria-orientation="vertical" tabindex="0">${icon('grip-vertical',17)}</div>
 <aside class="tile">${tutoring()}</aside></div>${foot()}</main>`
 renderChat()
 pal?.place()
}
function queueDraft(){
 clearTimeout(saveTimer);saveTimer=null
 const qid=q?.id,text=answer,epoch=authEpoch
 if(!qid||attempt||q.blocked)return
 if(!saving&&!draftError&&(S.drafts[qid]||'')===text){if($('#saved'))$('#saved').textContent='已同步';return}
 saving++
 pending=pending.then(async()=>{
 try{if(epoch!==authEpoch)return;await api('draft',{qid,text});if(text)S.drafts[qid]=text;else delete S.drafts[qid];draftError=false;if($('#saved')&&answer===text)$('#saved').textContent='已同步'}
 catch{if(epoch!==authEpoch)return;draftError=true;if($('#saved'))$('#saved').textContent='未保存 · 请检查网络'}finally{saving--}
 })
}
async function flush(){
 if(q&&(saveTimer||draftError))queueDraft()
 await pending
 if(draftError)throw Error('草稿未同步，请恢复网络后重试')
}
function showResult(event){
 renderQuestion()
 react(event,{streak:session.streak,confidence})
 const buddy=$('.answer .study-pal')
 if(buddy)buddy.scrollIntoView({block:'start'})
 else $('#feedback').scrollIntoView({block:'center'})
}
async function submit(){
 if(attempt||q.blocked)return
 if(!answer.trim())return toast('请先'+(q.kind==='choice'?'选择一个选项':'填写作答'))
 await flush()
 if(q.kind!=='choice'&&!shown){shown=true;showResult('reference');return}
 let score=null
 if($('#score')&&$('#score').value!==''){
  if(!$('#score').checkValidity())return toast('请填写范围内的整数')
  score=Number($('#score').value)/Number($('#score').max)
 }
 if(!attemptPayload||answer!==attemptPayload.answer||score!==attemptPayload.score||confidence!==attemptPayload.confidence)attemptPayload={id:uuid(),qid:q.id,answer,confidence,score,duration:Math.floor((Date.now()-started)/1000)}
 attempt=await api('attempt',attemptPayload)
 shown=true;delete S.drafts[q.id];session.done[q.id]=last[q.id]=attempt
 const event=resultEvent(q.kind,attempt.score)
 session.streak=event==='right'?session.streak+1:0
 showResult(event)
}
async function finish(){
 await flush()
 if(!Object.keys(session.done).length)return back()
 const done=Object.values(session.done),scored=done.filter(a=>a.score!=null)
 await sync()
 root.innerHTML=`<div class="welcome"><article class="glass entry"><div>${icon('circle-check',45)}</div><h1>本轮练习完成</h1><p>已作答 ${done.length} 题 · 得分率 ${percent(scored.length?Math.round(scored.reduce((sum,a)=>sum+a.score,0)*100/scored.length):null)}</p><p>${esc(S.plan.review.advice)}</p>${btn('back','返回'+tabs[session.page][1],'primary wide')}${btn('review','查看复习','soft wide')}</article></div>`
 q=null;chatQ=''
 react('finish',{done:done.length})
}
async function back(){
 await flush();await sync();page=session.page;const y=session.scroll;session=q=null;chatQ='';paint();window.scrollTo(0,y)
}
async function loadChronicle(){
 const {createChronicle}=await import('./chronicle.js?v=4')
 chronicle??=createChronicle({api,esc,btn,icon,questions:all,practice:ids=>begin(ids),toast,react})
 await chronicle.load()
}
async function action(a,b){
 if(a==='chron'&&page==='learn'&&!q)return chronicle.action(b)
 if(a==='learn')await loadChronicle()
 if(a==='companion' && page==='coach' && S && !q){
  const current=S
  await Promise.all([import('./companion/dialogue.js'),import('./companion/portrait.js'),import('./companion/room.js')])
  if(S!==current || page!=='coach')return
  const room=document.createElement('study-companion')
  const ids=[...new Set([...S.plan.due,...S.plan.tasks.flatMap(t=>t.ids),...all().map(i=>i.id)])]
    .filter(id=>Q[id]?.kind==='choice'&&!Q[id].blocked)
  room.bank={ids,read:id=>api('question/'+encodeURIComponent(id))}
  room.toggleAttribute('night',document.documentElement.dataset.theme==='atom')
  root.append(room)
  return
 }
 if(a==='reader'&&S?.studyReader)return interactReader(b)
 if(a==='close')return sheet.close()
 if(a==='retry')return boot()
 if(a==='showpass'){const reveal=$('#pass').type==='password';$('#pass').type=reveal?'text':'password';$('[data-do="showpass"]').outerHTML=round('showpass',reveal?'eye-off':'eye',reveal?'隐藏密码':'显示密码');return}
 if(a==='theme'){
  const dark=b==='atom';applyTheme(dark)
  document.querySelectorAll('.appearance button').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.do==='theme:'+b)))
  localStorage.archTheme=dark?'night':'day';return
 }
 if(a==='photo'){sheet.className='photo';sheet.innerHTML='<div class="original" role="img" aria-label="云海">'+round('close','x','关闭')+'</div>';return sheet.showModal()}
 if(['slide','prevSlide','nextSlide'].includes(a))return flip(a==='slide'?Number(b):slide+(a==='prevSlide'?-1:1))
 if(a==='find')return find()
 if(a==='sheet'){sheetPage=Math.floor(at/60);return showSheet()}
 if(a==='sheetpage'){sheetPage=Number(b);return showSheet()}
 if(a==='jump'){sheet.close();return openq(Number(b))}
 if(a==='tip'){
  step=Number(b);document.querySelectorAll('.guide').forEach(el=>el.innerHTML=guide())
  const title=$('.tip h3')
  if(title)readerCue('第 '+(step+1)+' 步，'+title.textContent+'。',true)
  react('hint');return
 }
 if(a==='fold'||a==='unfold'){
  hideTutor=a==='fold';$('.workspace').classList.toggle('narrow',hideTutor)
  if(hideTutor)$('.qtools').insertAdjacentHTML('beforeend',round('unfold','panel-right-open','展开私教','fold'))
  else $('.qtools .fold')?.remove()
  pal?.place()
  return
 }
 if(a==='hint'){
  chatQ=q.id;sheet.className='help';$('aside').innerHTML='';sheet.innerHTML=tutoring(true);sheet.showModal();renderChat();react('hint');return
 }
 if(a==='hit'||a==='seeall'||a==='browse'||a in tabs||a==='saved'||a==='status'){
  if(a==='browse'&&b===q?.kind)return
  let search=$('#find')?.value
  if(q){await flush();if(!(a in tabs))await sync();session=q=null;page='bank'}
  if(sheet.open)sheet.close()
  if(a==='hit'){chatQ='';return begin([b])}
  if(a==='seeall'){page='bank';filter={text:search};limit=30;chatQ='';return paint()}
  if(a==='browse')a='kind'
  if(a==='saved'){a='status';b='fav'}
 }
 if(a==='settings')return settings()
 if(a==='studyPal'){pal?.toggle();return settings()}
 if(a==='profile')return profileEditor()
 if(a==='localbudget'&&noahLocal){await api('noah-budget',{op:S.usage.paused?'resume':'pause'});return securityPanel()}
 if(a==='size'){localStorage.archSize=b;size();return settings()}
 if(a==='logout'){await flush();await api('logout',{});accountChannel?.postMessage('logout');auth();return}
 if(a==='restart')return auth()
 if(a==='recover')return authView('recover')
 if(a==='security')return securityPanel()
 if(a==='guard')return confirmAction(b)
 if(a==='pause')return updateSecurity('pause')
 if(a==='ask'){void ask(b);return}
 if(a==='figure'){sheet.className='zooming';dialog('题图','<div class="zoom"><img alt="题目配图" src="'+esc(q.figure)+'"></div>');return}
 if(a==='time'){mins=Number(b);localStorage.studyMinutes=b;await sync();return paint(false,'plan')}
 if(a==='start')return begin(focusSet())
 if(a==='plan')return begin(S.plan.tasks.flatMap(t=>t.ids))
 if(a==='task')return begin(S.plan.tasks[b].ids)
 if(a==='one'||a==='history')return begin([b],a==='history')
 if(a==='from'){let arr=filtered();return begin(arr.slice(arr.findIndex(i=>i.id===b)).filter(i=>i.blocked===Q[b].blocked).map(i=>i.id))}
 if(a==='inorder'||a==='random'){
  let ids=filtered().filter(i=>!i.blocked).map(i=>i.id)
  return begin(a==='random'?shuffle(ids).slice(0,10):ids)
 }
 if(a==='select'&&shown)return
 if(a==='select'&&!shown){readerCue('选了 '+b+'。提交前，再看一眼题目问的是什么。');answer=b;document.querySelectorAll('.option').forEach(el=>el.classList.toggle('selected',el.dataset.do==='select:'+b));clearTimeout(saveTimer);saveTimer=setTimeout(queueDraft,650);return}
 if(a==='confidence'){confidence=b;document.querySelectorAll('[data-do^="confidence:"]').forEach(e=>e.classList.toggle('self',e.dataset.do==='confidence:'+b));return}
 if(a==='submit')return submit()
 if(a==='reason'){attempt=await api('reason',{id:attempt.id,reason:b});last[q.id]=attempt;if(session.done[q.id])session.done[q.id]=attempt;renderQuestion();react('reason',{reason:b});return toast('错因已保存')}
 if(a==='favorite'){const active=!fav(q.id);await api('favorite',{qid:q.id,active});S.favorites=active?[...S.favorites,q.id]:S.favorites.filter(id=>id!==q.id);const e=$('[data-do="favorite"]');e.outerHTML=round('favorite',active?'bookmark-check':'bookmark',active?'取消收藏':'收藏题目',active?'marked':'');if(active)react('favorite');return toast(active?'已收藏':'已取消收藏')}
 if(a==='redo'||a==='edit'){shown=q.blocked;attempt=attemptPayload=null;if(a==='redo'){answer='';confidence='sure';started=Date.now();session.streak=0}renderQuestion();react('redo');return window.scrollTo(0,0)}
 if(a==='prev'||a==='next')return openq(at+(a==='prev'?-1:1))
 if(a==='back')return back()
 if(a==='more'){limit+=30;return page==='bank'?list():paint(false)}
 if(a==='pick'){filter.kind=b;limit=30;return paint(false,b?'subject':'bank',filter)}
 if(a==='clear'){filter={};limit=30;return paint(false)}
 if(sheet.open)sheet.close()
 limit=30;chatQ=''
 if(a in tabs){await sync();page=a;filter={};session=q=null}
 else if(a==='kind'||a==='status'){filter={[a]:b};page='bank'}
 else if(a==='weak'){let w=S.plan.weak[b];filter={kind:w.kind,module:w.module};page='bank'}
 paint(true,a==='kind'?'subject':a==='weak'?'chapter':undefined,filter)
}
sheet.addEventListener('close',()=>{
 if(sheet.open)return
 if(sheet.classList.contains('help')&&q&&$('aside')){$('aside').innerHTML=tutoring()}
 sheet.innerHTML='';sheet.className='';renderChat()
 pal?.place()
})
sheet.addEventListener('click',e=>{if(e.target!==sheet)return;const r=sheet.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)sheet.close()})
let dragging,swipe
function resize(pct){split=Math.min(46,Math.max(28,Math.round(pct)));$('.workspace').style.setProperty('--split',split+'%');$('.divider').setAttribute('aria-valuenow',split)}
document.addEventListener('pointerdown',e=>{
 if(e.target.closest('.divider')){dragging=$('.workspace').getBoundingClientRect();$('.divider').setPointerCapture(e.pointerId);document.body.classList.add('sizing');e.preventDefault()}
 if(e.target.closest('.deck')&&!e.target.closest('button'))swipe=[e.clientX,e.clientY]
})
document.addEventListener('pointermove',e=>{if(dragging&&$('.workspace'))resize((dragging.right-e.clientX-14)/dragging.width*100)})
function release(e){
 if(swipe&&$('.deck')&&e.type==='pointerup'&&Math.abs(e.clientX-swipe[0])>45&&Math.abs(e.clientY-swipe[1])<60)flip(slide+(e.clientX>swipe[0]?-1:1))
 swipe=dragging=null;document.body.classList.remove('sizing')
}
document.addEventListener('pointerup',release);document.addEventListener('pointercancel',release)

let busy=false
async function run(fn){
 if(busy)return
 busy=true
 try{await fn()}catch(e){toast(e.message)}finally{busy=false}
}
document.addEventListener('click',e=>{let b=e.target.closest('[data-do]');if(b)run(()=>action(...b.dataset.do.split(':')))})
document.addEventListener('change',e=>{if(e.target.matches('.filter select')){filter[e.target.name]=e.target.value;limit=30;list();if(e.target.name==='module')react(filter.module?'chapter':'bank',filter)}})
document.addEventListener('input',e=>{
 if(e.target.id==='find')hits()
 if(e.target.id==='search'){filter.text=e.target.value;limit=30;list()}
 if(e.target.id==='writing'){answer=e.target.value;$('#saved').textContent='待同步';$('#length').textContent=answer.length+' 字';clearTimeout(saveTimer);saveTimer=setTimeout(queueDraft,900)}
})
document.addEventListener('submit',e=>{
 e.preventDefault()
 if(e.target.id==='profile')return run(()=>saveProfile(e.target))
 if(e.target.id==='reauth')return run(()=>updateSecurity(e.target.dataset.op,e.target))
 if(e.target.id==='ask'){if(formBusy)return;const input=$('#ask input');ask(input.value);input.value='';return}
 if(e.target.id==='login')run(()=>signIn(e.target))
})
document.addEventListener('keydown',e=>{
 if($('.pal-panel[open]'))return
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&S&&!sheet.open){e.preventDefault();run(find);return}
 if(e.target.id==='find'&&e.key==='Enter'&&!e.isComposing){e.preventDefault();$('#hits button')?.click();return}
 if(e.target.matches('.divider')&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();resize(split+(e.key==='ArrowLeft'?2:-2));return}
 if(e.isComposing||!q||sheet.open||['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)||e.ctrlKey||e.altKey||e.metaKey)return
 if(e.key==='Escape')run(back)
 if(!shown&&q.kind==='choice'&&q.options[e.key.toUpperCase()])run(()=>action('select',e.key.toUpperCase()))
 if(e.key==='Enter'&&(e.target.tagName!=='BUTTON'||e.target.classList.contains('option'))&&q.kind==='choice')run(()=>action(shown?'next':'submit'))
})
document.addEventListener('visibilitychange',()=>{if(document.hidden&&saveTimer)queueDraft();else if(!document.hidden&&S&&!session&&!sheet.open&&page==='home')run(async()=>{await sync();paint(false)})})
window.addEventListener('beforeunload',e=>{if(saveTimer||draftError||saving){e.preventDefault();e.returnValue=''}})
setInterval(()=>{if($('#elapsed')&&!attempt)$('#elapsed').textContent=duration((Date.now()-started)/1000)},1000)
if(location.hash.startsWith('#tutor='))history.replaceState(null,'',location.pathname+location.search)
async function boot(){
 try{
  await sync(true)
  greeting?.abort()
  greeting=new AbortController()
  const profile=S.profile,signal=greeting.signal
  pal=null
  if(S.studyReader){
   const reader=await import('./study-reader.js?v=8.3').catch(()=>null)
   if(signal.aborted)return
   if(reader)readerCue=reader.readerCue
   else S.studyReader=false
  }
  if(profile.admin&&S.studyArt?.length){
   try{pal=companion({available:S.studyArt,icon,signal,due:()=>S.plan.due.length})}
   catch{ /* Optional art must never block login or practice. */ }
  }
  if(!S.studyPreview)import('./login-art.js?v=2').then(m=>m.prepare(profile,signal)).catch(()=>{})
  page=noahLocal||new URLSearchParams(location.search).get('reader')==='1'?'coach':'home'
  if(new URLSearchParams(location.search).get('learn')==='1'){
   await loadChronicle()
   page='learn'
  }
  paint(true,page==='home'?'login':page)
  if(unsaved?.account!==S.profile.username)unsaved=null
  if(unsaved){
   dialog('找回未同步的草稿','<p>登录过期时还有内容未保存。请复制后核对，服务器上的草稿没有被覆盖。</p><textarea readonly></textarea>')
   $('#sheet textarea').value=unsaved.text;unsaved=null
  }
 }
 catch(err){if(err.message==='请先登录')auth();else root.innerHTML='<div class="welcome"><article class="glass entry"><h2>暂时无法连接自习室</h2><p>'+esc(err.message)+'</p>'+btn('retry','重新连接','primary')+'</article></div>'}
}
if(!noahLocal&&'serviceWorker' in navigator)navigator.serviceWorker.register('./sw.js',{updateViaCache:'none'}).catch(()=>{})
boot()
