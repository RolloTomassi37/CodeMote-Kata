const test=require('node:test')
const assert=require('node:assert/strict')
const source=import('../public/study-cues.js')

test('only graded objective attempts yield right and wrong cues',async()=>{
  const {resultEvent}=await source
  assert.equal(resultEvent('choice',1),'right')
  assert.equal(resultEvent('choice',0),'wrong')
  assert.equal(resultEvent('choice',null),'recorded')
  for(const kind of ['case','essay']){
    assert.equal(resultEvent(kind,null),'recorded')
    assert.equal(resultEvent(kind,0),'selfReview')
    assert.equal(resultEvent(kind,.6),'selfGood')
    assert.equal(resultEvent(kind,1),'selfGood')
  }
})
test('feedback, mail, touch and module activity use the curated motions',async()=>{
  const {cue,actions}=await source
  const expected={
    talk1:'main_1',talk2:'main_2',talk3:'main_3',right:'mission_complete',wrong:'main_2',
    mail:'mail',reply:'mail',favorite:'mail',touch:'touch_body',head:'touch_head',
    chapter:'mission',finish:'complete',login:'login',home:'home',idle:'Idle',
    match:'mission_complete',reconsider:'main_2',again:'main_2',known:'mission_complete'
  }
  for(const [event,key] of Object.entries(expected))assert.equal(cue(event).motion,key,event)
  assert.deepEqual(new Set(Object.values(expected)),new Set(Object.keys(actions)))
  assert.equal(cue('review',{due:2}).motion,'mail')
  assert.equal(cue('review',{due:0}).motion,'home')
  assert.match(cue('right',{streak:3}).label,/3/)
})
test('module and subject cues respect context and do not disclose the answer',async()=>{
  const {cue}=await source
  assert.match(cue('chapter',{module:'软件架构'}).line,/软件架构/)
  assert.match(cue('right',{confidence:'guess'}).line,/猜对/)
  const modules=['系统架构','软件工程','计算机基础','数据库','信息安全','综合知识',
    '计算机网络','项目管理','专业英语','法律与知识产权','新技术','嵌入式系统']
  const dialogues=modules.flatMap(module=>[1,2,3].map(i=>cue('talk'+i,{module}).line))
  assert.equal(new Set(dialogues).size,36)
  for(const [number,kind] of ['choice','case','essay'].entries()){
    const card=cue('subject',{kind,answer:'secret'})
    assert.equal(card.motion,'main_'+(number+1))
    assert.doesNotMatch(card.line,/secret|undefined/)
  }
})
