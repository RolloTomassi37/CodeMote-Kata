// No model calls and no answer key. These lines use only the current UI event.
export const actions = {
  login:'问候', home:'返航', mail:'邮件', main_1:'对话 1', main_2:'对话 2', main_3:'对话 3',
  touch_head:'摸头', touch_body:'触碰', mission:'任务', mission_complete:'完成任务',
  complete:'委托完成', Idle:'待机'
}

const subject = {choice:'综合知识',case:'案例分析',essay:'论文写作'}
const subjectLines = {
  choice:'读完题干，先找出决定答案的那个条件。',
  case:'把场景里的限制圈出来，再逐条写出对应的措施。',
  essay:'从你参与的项目写起，讲清一次关键的架构取舍。'
}
// Three retrieval prompts per bank module. No need to pass stems or options into the player.
const prompts = new Map(Object.entries({
  系统架构:[
    '在这个系统里，你最想保住哪项质量属性？',
    '假如访问量突然增加十倍，哪个组件会先扛不住？',
    '为了换来这个优势，团队要付出什么代价？'
  ],
  软件工程:[
    '如果需求下周就会变，你会先验证什么？',
    '谁最早能发现这个问题？需要给他看什么？',
    '项目快交付才发现需求理解错了，哪个环节可以提前拦住它？'
  ],
  计算机基础:[
    '从发出一条指令开始，哪些部件会参与执行？',
    '这一步是在等计算、等内存，还是等外设？',
    '把其中一个部件提速一倍，整体性能会怎么变？'
  ],
  数据库:[
    '两个用户同时修改同一条记录，可能会看到什么结果？',
    '如果事务执行到一半系统就停了，重启后哪些修改该保留？',
    '为了让查询更快而增加索引，会给写入带来什么影响？'
  ],
  信息安全:[
    '先列出这个场景里需要保护的资产。谁应该能访问？',
    '怎样确认请求来自谁，又怎样判断他能做什么？',
    '出了问题，你会查看哪些记录来还原当时的操作？'
  ],
  综合知识:[
    '把题干改写成一句话，它让你判断什么？',
    '哪两个概念容易混淆？能各举一个例子吗？',
    '改掉哪条条件，原来的结论就不成立了？'
  ],
  计算机网络:[
    '从输入网址到看到网页，数据经过了哪些节点？',
    '如果能连通地址却打不开网页，你会按什么顺序排查？',
    '换成实时通话，你会怎样权衡时延和可靠性？'
  ],
  项目管理:[
    '这项任务晚一天，整个项目也会晚一天吗？',
    '客户临时增加需求，你先找谁确认影响？',
    '工期不变、人员减少，你会调整哪些工作？'
  ],
  专业英语:[
    '先找主语和谓语，谁在执行哪个动作？',
    '把不认识的术语遮住，能从上下文猜出它的作用吗？',
    '哪一个连接词改变了前后两句的关系？'
  ],
  法律与知识产权:[
    '这个场景里，创作者、委托方和使用者分别是谁？',
    '题目讨论的是权利归属，还是被允许使用的范围？',
    '如果合同里另有约定，你会重新检查哪一项判断？'
  ],
  新技术:[
    '在这项技术出现前，团队通常怎么解决同一个问题？',
    '原来的方案在哪个条件下开始吃力？',
    '如果规模缩小到十分之一，还值得引入它吗？'
  ],
  嵌入式系统:[
    '这个设备错过一次响应期限，会有什么后果？',
    '内存、功耗和响应时间，哪项限制最紧？',
    '如果多个任务同时就绪，你会让谁先执行？为什么？'
  ]
}))
export function resultEvent(kind,score){
  if(kind!=='choice')return score==null?'recorded':score>=.6?'selfGood':'selfReview'
  return score===1?'right':score===0?'wrong':'recorded'
}

export function cue(event, {kind,module,due=0,done=0,count=0,reason,streak=0,confidence}={}){
  const topic=module||subject[kind]||'这一节'
  const dialogue=prompts.get(module)
  const reminder=due?'有 '+due+' 道题到期了，去复盘页试着不看解析再做一遍。':'今天没有到期的题，选一个不熟悉的章节吧。'
  const lines={
    login:['login','欢迎回来',due?reminder:'今天从哪一科开始？我陪你先做一道。'],
    home:['home','回到首页','看看今天的计划，按你自己的节奏来。'],
    bank:['main_1','题库目录','选好章节后，可以按顺序练，也可以随机抽十题。'],
    saved:['main_3','我的收藏','重新做一道收藏题，看看能不能说出当时犹豫的原因。'],
    review:[due?'mail':'home','学习复盘',reminder],
    coach:['main_2','学习私教','把卡住的那一步告诉我，我们一起拆开看。'],
    learn:['main_3','主动学习','先想想当时遇到了什么麻烦，再看这个方法为什么出现。'],
    chapter:['mission','切换章节','来到「'+topic+'」。先回想一个它能解决的问题。'],
    subject:[{case:'main_2',essay:'main_3'}[kind]||'main_1',subject[kind],subjectLines[kind]],
    start:['mission','开始练习',subjectLines[kind]||'读完题干，再考虑有哪些选择。'],
    next:['main_1','继续练习','第 '+count+' 题。试着先用自己的话复述问题。'],
    history:['home','回看记录','先说出你的判断依据，再对照上次的作答。'],
    blocked:['main_3','资料待核对','这道题不参与判分。可以对照不同来源阅读。'],
    right:['mission_complete',streak>1?'连对 '+streak+' 题':'回答正确',confidence==='guess'?'这次猜对了。看完解析，再试着把理由说一遍。':streak>1?'节奏很好！下一题也记得检查限制条件。':'答对了！能说说最像正确答案的干扰项错在哪吗？'],
    wrong:['main_2','一起复盘','先别急着记选项。找找漏看的条件，再给这题记个错因。'],
    reason:['complete','错因已记录','记下了「'+reason+'」。重做时，先检查这一点。'],
    redo:['mission','重新作答','暂时忘掉上次选的答案，换个思路试一次。'],
    reference:['main_3','对照参考','看看自己的回答覆盖了几个要点，给论证补一条依据吧。'],
    recorded:['complete','作答已保存','这次没有打分。下次复习时再补一遍关键步骤。'],
    selfGood:['mission_complete','自评已保存','对照遗漏的要点，想想哪一句还能写得更具体。'],
    selfReview:['main_2','自评已保存','挑一个还没写清的要点，用项目里的例子解释一遍。'],
    finish:['complete','本轮完成','完成了 '+done+' 道题。挑一道最犹豫的，回忆一下判断过程。'],
    favorite:['mail','已加入收藏','这题收好了，可以在「我的收藏」里找到它。'],
    hint:['main_1','本题提示','先看提示，再决定要不要展开下一步。'],
    thinking:['main_2','私教思考中','问题收到了，等我梳理一下。'],
    reply:['mail','私教回信','回复到了。读完试着自己讲一遍，还有疑问就接着问。'],
    unavailable:['main_2','暂未收到回复','这次没有收到回复，可以稍后再问。'],
    mail:['mail','学习来信',reminder],
    plan:['mission','今日计划','计划已更新。先完成第一项，再决定是否继续。'],
    recall:['mission','闭卷回忆','合上资料，试着说出方法、理由和局限。'],
    known:['mission_complete','回忆已记录','下次复习时，试着换一个场景来解释它。'],
    again:['main_2','稍后再试','先记住问题发生时的场景，待会儿我们再遇见它。'],
    match:['mission_complete','思路吻合','这个选择回应了关键约束。换个条件，它还合适吗？'],
    reconsider:['main_2','换个角度','先找出没有解决的那条约束，再看另一种思路。'],
    talk1:['main_1','对话 1',dialogue?.[0]||'如果只能保留一个关键词，你会用哪个词记住这个考点？'],
    talk2:['main_2','对话 2',dialogue?.[1]||'假如你是架构师，什么情况下会放弃这个方案？'],
    talk3:['main_3','对话 3',dialogue?.[2]||'换你当一次私教吧。用两句话把这个概念讲给我听。'],
    head:['touch_head','摸头','收到你的鼓励啦。累了就一起休息一会儿吧。'],
    touch:['touch_body','触碰','我在。想换个思路，可以点对话听听我的提问。'],
    idle:['Idle','待机','我就在这里。需要我时，轻轻点一下就好。']
  }
  const [motion,label,line]=lines[event]||lines.idle
  return {event,motion,label,line}
}
