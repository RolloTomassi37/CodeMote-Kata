// The story and the read-only bank adapter use the same small dialogue model.
;(() => {
  const story = [
    {
      title:'下单风波',
      ask:'琴行刚收到一笔乐谱订单，通知服务却断线了。客人还在等，我们要怎么办？',
      choices:[
        ['等通知发出去，再告诉客人下单成功。','通知服务可能要很久才恢复。客人一直等不到结果，重复下单怎么办？'],
        ['先保存订单，把通知任务放进队列。'],
        ['直接跳过通知，先让客人离开。','客人能离开了，可是恢复之后，店员要去哪里找那条没发出的通知呢？']
      ],
      hint:'下单要及时，通知可以晚一点，但任务不能丢。我们能把这两件事分开做吗？',
      explain:'订单先落库，通知以后再发。用持久化队列把两步解耦，还得保证任务可靠入队。下一步，看看积分服务怎么样了。',
      principle:'异步解耦'
    },
    {
      title:'双份积分',
      ask:'糟了！积分已经到账，消费者却在确认消息前重启了。同一条消息又来了，还要再加一次吗？',
      choices:[
        ['用订单号和活动编号查重，只发一次。'],
        ['队列又发了一次，就再加一次吧。','那一次消费就能领两份积分了。有没有办法让同一笔奖励只生效一次？'],
        ['把重试关掉，以后就没有重复消息了。','万一消费者在发放前就重启，关掉重试会让客人丢掉积分。']
      ],
      hint:'看看业务里有什么东西，可以唯一标记这一次发放。还记得数据库的唯一约束吗？',
      explain:'对同一活动的同一订单，只允许一条发放记录。用唯一约束防重，把记录和积分变更放进同一个事务，这就是幂等处理。',
      principle:'消费幂等'
    },
    {
      title:'丢失的回信',
      ask:'最后一个难题。数据库里的订单提交了，应用却在发消息前宕机了。怎么让重启后的店员知道还有通知要补发？',
      choices:[
        ['把待发的消息先放在内存里。','应用一旦重启，内存里的清单也会消失。哪种清单能跟订单一起保存下来？'],
        ['让客人再下一次单。','这样有机会重复扣款。客人已经完成下单，应该由我们补发通知。'],
        ['订单和待发事件写进同一个本地事务。']
      ],
      hint:'给数据库加一张“待寄信件”表。它和订单应该同时写入成功，或同时失败。',
      explain:'这就是事务发件箱。订单和待发事件一起提交，后台任务再可靠投递。转发可能重复，正好用上刚学过的消费幂等。',
      principle:'事务发件箱'
    }
  ]

  // Keep the server's official answer as the sole judge. Skip figures and incomplete items.
  function fromQuestion(q){
    if(!q || q.kind!=='choice' || q.blocked || q.figure || !q.stem?.trim() || !q.options) return null
    const entries=Object.entries(q.options)
    if(entries.length<2 || entries.some(([,v])=>typeof v!=='string'||!v.trim()) ||
       !entries.some(([k])=>k===q.answer)) return null
    const principle=q.topic || q.module || '综合知识'
    return {
      title:principle, principle, ask:q.stem,
      choices:entries.map(([k,v])=>k===q.answer?[v]:[v,'你选了「'+v+'」。再读一次题干，哪一条限制最容易被忽略？']),
      hint:'这题考的是「'+principle+'」。先找出题干中的限制条件，特别留意否定词，再逐项排除。',
      explain:'参考答案为「'+q.options[q.answer]+'」。'+(q.analysis||'这道题没有附加解析。')
    }
  }

  function session(questions=story){
    if(!questions.length) throw Error('本轮没有可用的题目')
    let index=0, phase='ask', helped=false, line=questions[0].ask
    const log=[], results=[], missed=new Set()
    function read(){
      const q=questions[index], last=index===questions.length-1
      let options
      if(phase==='ask') options=q.choices.map(([text],i)=>({text,id:'reply'+i,disabled:missed.has(i)}))
      if(phase==='hint'||phase==='retry') options=[{id:'again',text:'我再想想。'},{id:'reveal',text:'带我过一遍思路吧。'}]
      if(phase==='explain') options=[{id:'next',text:last?'看看这一轮的收获。':questions===story?'接下来发生了什么？':'继续下一题。'}]
      if(phase==='end') options=[{id:'restart',text:'再来一轮。'}]
      return {index,count:questions.length,title:q.title,line,phase,options,log:[...log],results:[...results]}
    }
    function act(id){
      const before=read(), q=questions[index]
      const option=before.options.find(o=>o.id===id&&!o.disabled)
      const hint=phase==='ask'&&id==='hint'
      if(!option&&!hint) return false
      if(id==='restart'){
        index=0; helped=false; missed.clear(); log.length=0; results.length=0
        phase='ask'; line=questions[0].ask
        return true
      }
      log.push({line,reply:hint?'给我一点提示。':option.text})
      if(hint){
        helped=true; phase='hint'; line=q.hint
      }else if(id==='again'){
        phase='ask'; line=q.ask
      }else if(id==='next'){
        if(index+1===questions.length){
          phase='end'
          const n=results.filter(x=>x.solo).length
          line='这一轮走完啦！共 '+results.length+' 题，独立答对 '+n+' 题。'+
            (n===results.length?'每个关键点你都自己找出来了。':'下次可以再看看「'+results.find(x=>!x.solo).topic+'」。')
        }else{
          index++; helped=false; missed.clear(); phase='ask'; line=questions[index].ask
        }
      }else{
        const choice=Number(id.slice(5))
        if(id!=='reveal'&&q.choices[choice][1]){
          missed.add(choice); helped=true; phase='retry'; line=q.choices[choice][1]
        }else{
          results.push({topic:q.principle,solo:!helped&&id!=='reveal',revealed:id==='reveal'})
          phase='explain'; line=(id==='reveal'?'一起看一下。':'答对了！')+q.explain
        }
      }
      return true
    }
    return {read,act}
  }
  const api={session,fromQuestion}
  if(typeof module!=='undefined'&&module.exports) module.exports=api
  else globalThis.StudyDialogue=Object.freeze(api)
})()
