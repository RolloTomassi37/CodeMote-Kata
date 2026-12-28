const {test} = require('node:test')
const assert = require('node:assert/strict')
const {paths} = require('../paths.json')
const history = require('../chronicle.json')

test('each chapter renders only its ordered steps and has an independent recall count', async () => {
  const {createChronicle} = await import('../public/chronicle.js')
  const course = {...history,paths,sources:require('../paths.json').sources}
  for(const path of [...paths, {key:'history',steps:history.events}]){
    global.location={search:'?learn=1&path='+path.key}
    const first=path.steps[0]
    const key=first.unique_id||'path-'+first.id
    const lab=createChronicle({
      api:async()=>({course,today:'2026-12-01',reviews:{[key]:{due:'2026-12-02'}}}),
      questions:()=>[],icon:()=>'',esc:String,btn:(key,text)=>text
    })
    await lab.load()
    const html=lab.render()
    assert.deepEqual([...html.matchAll(/data-event="([^"]+)"/g)].map(m=>m[1]),
      path.steps.map(s=>s.unique_id||'path-'+s.id))
    assert.ok(html.includes('闭卷回忆 · '+(path.steps.length-1)))
  }
  delete global.location
})

test('specific summaries win over generic labels, blocked and unknown items stay out', async () => {
  const {indexPractice} = await import('../public/chronicle.js')
  const items=[
    {id:'a',kind:'case',module:'项目管理',title:'事务隔离级别',preview:'某校引入软件架构'},
    {id:'b',kind:'choice',module:'数据库',preview:'事务隔离级别',blocked:true},
    {id:'c',kind:'choice',module:'数据库',preview:'尚无内容'},
    {id:'d',kind:'essay',module:'项目管理',title:'论微服务架构',preview:'分校开始建设平台'},
    {id:'e',kind:'choice',module:'数据库',preview:'数据库采用 MVCC'}
  ]
  const index=indexPractice(paths,items)
  assert.deepEqual([...index.get('path-tx')].map(q=>q.id).sort(),['a','e'])
  assert.deepEqual(index.get('path-microservice').map(q=>q.id),['d'])
  assert.equal([...index.values()].flat().length,3)
})

test('topic terms are literal and short acronyms do not match inside another word', async () => {
  const {indexPractice} = await import('../public/chronicle.js')
  const simple=[{module:'数据库',steps:[{id:'literal',terms:['B+树','SQL']}]}]
  const bank=['B+树','B树','NoSQL','SQL'].map(preview=>({preview,kind:'choice'}))
  assert.deepEqual(indexPractice(simple,bank).get('path-literal').map(q=>q.preview),['B+树','SQL'])
})
