// Optional integration run against tools/study_preview.py --check (never the live site).
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const dir=path.resolve(__dirname,'../private/study-check')
const launcher=pathToFileURL(path.join(dir,'打开伴学.html')).href
const groups={
  mail:'mail',talk1:'main_1',talk2:'main_2',talk3:'main_3',head:'touch_head',
  touch:'touch_body',start:'mission',right:'mission_complete',wrong:'main_2',
  finish:'complete',home:'home',idle:'Idle'
}

async function fallback(browser,mode,hasReader){
  const page=await browser.newPage({viewport:{width:430,height:932},isMobile:true,hasTouch:true,
    reducedMotion:mode==='paused'?'reduce':'no-preference'})
  const requests=[],errors=[]
  page.setDefaultTimeout(10000)
  page.on('pageerror',e=>errors.push(e.message.slice(0,100)))
  page.on('request',r=>{if(r.url().includes('/api/study-art/'))requests.push(new URL(r.url()).pathname)})
  await page.addInitScript(()=>{Object.defineProperty(navigator,'standalone',{value:true})})
  if(mode==='fallback')await page.route('**/api/study-art/vendor/core.js',route=>route.abort())
  try{
    await page.goto(launcher)
    await page.waitForSelector('.study-pal[data-state="'+mode+'"]')
    await page.locator('[data-do=start]').click()
    await page.locator('.option').first().click()
    await page.locator('[data-do=submit]').click()
    await page.waitForSelector('#feedback')
    await page.waitForSelector('.study-pal[data-state="'+mode+'"] .pal-face img')
    assert.equal(await page.locator('.pal-face canvas').count(),0)
    if(mode==='paused')assert.ok(requests.every(url=>url.endsWith('portrait.jpg')))
    if(mode==='fallback'){
      await page.unroute('**/api/study-art/vendor/core.js')
      await page.locator('[data-pal=expand]').click()
      await page.locator('[data-pal=pause]').click()
      await page.waitForSelector('.pal-face canvas[data-motion]')
      await page.locator('[data-pal=close]').click()
      if(hasReader){
        await page.route('**/api/reader/engine.js',route=>route.abort())
        await page.locator('[data-do=hint]:visible').first().click()
        await page.waitForSelector('#sheet study-reader[data-state=loop] video')
        await page.waitForFunction(()=>document.querySelector('#sheet video')?.currentTime>0)
        assert.equal(await page.locator('#sheet .study-pal').count(),0)
      }
    }
    assert.deepEqual(errors,[])
    console.log('static fallback and practice passed:',mode)
  }finally{await page.context().close()}
}

async function run(){
  const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
  const errors=[]
  try{
    const pg=await browser.newPage({viewport:{width:430,height:932},isMobile:true,hasTouch:true})
    pg.setDefaultTimeout(11000)
    pg.on('pageerror',e=>errors.push(e.message.slice(0,150)))
    pg.on('response',r=>{if(!r.ok()&&r.url().includes('/api/study-art/'))errors.push(r.status()+' '+new URL(r.url()).pathname)})
    const snap=async name=>{
      if(process.env.ART_REVIEW)await pg.screenshot({path:path.join(dir,name+'.png')})
    }
    const tap=selector=>pg.locator(selector).first().click()
    const act=key=>tap(`[data-do="${key}"]:visible`)
    const pal=key=>tap(`[data-pal="${key}"]:visible`)
    const motion=async key=>{
      const canvas=pg.locator('.pal-face canvas')
      await canvas.scrollIntoViewIfNeeded()
      await pg.waitForSelector(`.pal-face canvas[data-motion="${key}"]`)
      assert.equal(await canvas.count(),1)
    }
    const cue=async(key,group)=>{
      await pg.waitForSelector(`.study-pal[data-event="${key}"]`)
      if(group)await motion(group)
    }
    const fits=async()=>{
      const overflow=await pg.evaluate(()=>document.documentElement.scrollWidth>innerWidth||
        Array.from(document.querySelectorAll('.pal-strip,.pal-panel,.pal-tools,study-reader,.reader-info')).some(e=>e.scrollWidth>e.clientWidth+2))
      assert.ok(!overflow,'horizontal overflow')
    }
    const initial=pg.waitForResponse(r=>r.url().includes('/api/state?'))
    await pg.goto(launcher)
    const hasReader=!!(await (await initial).json()).studyReader
    await cue('login','login')
    await snap('home')
    assert.equal(new URL(pg.url()).origin,'http://127.0.0.1:18753')
    await pal('expand')
    for(const skin of process.env.QUICK?[]:['rose','wind','tide']){
      if(skin!=='rose')await tap(`[data-skin-key="${skin}"]`)
      await motion('login')
      assert.match(await pg.locator('.pal-panel h2').textContent(),/ツナコ/)
      const stage=pg.locator('.pal-stage')
      await pg.waitForTimeout(400)
      await snap(skin+'-login')
      for(const [key,group] of Object.entries(groups)){
        await tap(`.pal-preview [data-pal="${key}"]`)
        await motion(group)
        if(['mail','touch','talk2','idle'].includes(key)){
          const a=await stage.screenshot()
          await pg.waitForTimeout(445)
          const b=await stage.screenshot()
          assert(!a.equals(b),'still frame '+skin+'/'+group)
          await snap(skin+'-'+key)
        }
      }
      console.log(skin,'all groups started, sampled frames changed')
    }
    await tap('[data-skin-key="rose"]')
    await motion('login')
    await pal('pause')
    assert.equal(await pg.locator('.pal-face canvas').count(),0)
    await pal('pause')
    await motion('login')
    await pal('close')
    await pg.locator('.pal-face').tap({position:{x:50,y:15}})
    await cue('head','touch_head')
    await pg.locator('.pal-face').tap({position:{x:50,y:105}})
    await cue('touch','touch_body')
    for(const i of [1,2,3,1]){
      await pal('talk');await cue('talk'+i,'main_'+i)
    }
    await pal('mail')
    await cue('mail','mail')
    await act('nextSlide')
    await cue('subject','main_2')
    await act('nextSlide')
    await cue('subject','main_3')
    await act('nextSlide')
    await cue('subject','main_1')
    const selected=pg.waitForResponse(r=>r.url().includes('/api/question/'))
    await act('start')
    await cue('start','mission')
    const q=await (await selected).json()
    assert.equal(q.kind,'choice')
    await snap('question')
    await act('favorite')
    if(await pg.locator('[data-do=favorite].marked').count()===0)await act('favorite')
    await cue('favorite','mail')
    await act('hint')
    if(hasReader){
      await pg.waitForSelector('#sheet study-reader[data-state=live] canvas')
      assert.equal(await pg.locator('#sheet .study-pal').count(),0)
      await tap('#sheet .reader-portrait')
      assert.match(await pg.locator('#sheet .reader-note').textContent(),/第 2 步/)
    }else await cue('hint','main_1')
    await tap('#sheet .chips [data-do^="ask:"]')
    await pg.waitForSelector('#sheet #chat .reply small')
    if(hasReader){
      assert.match(await pg.locator('#sheet .reader-note').textContent(),/回复写好了/)
      assert.equal(await pg.locator('#sheet .study-pal').count(),0)
    }else await cue('reply','mail')
    await snap('reply')
    await tap('#sheet [data-do=close]')
    await act('select:'+Object.keys(q.options).find(k=>k!==q.answer))
    await act('submit')
    await cue('wrong','main_2')
    await pg.waitForTimeout(350)
    await snap('wrong')
    await act('reason:概念混淆')
    await cue('reason','complete')
    await act('redo')
    await cue('redo','mission')
    await act('select:'+q.answer)
    await act('submit')
    await cue('right','mission_complete')
    await pg.waitForTimeout(470)
    await snap('right')
    console.log('practice, hint, mail, feedback, redo and touch passed')
    await act('back')
    await act('kind:case')
    await cue('subject','main_2')
    await tap('select[name=module]')
    await pg.locator('select[name=module]').selectOption({index:1})
    await cue('chapter','mission')
    await pg.locator('select[name=module]').selectOption('数据库')
    await pal('talk')
    await cue('talk1','main_1')
    assert.match(await pg.locator('.pal-line').textContent(),/同一条记录/)
    await pg.locator('select[name=module]').selectOption({index:0})
    await act('inorder')
    await pg.locator('#writing').fill('按场景分解需求。')
    await act('submit')
    await cue('reference','main_3')
    await act('submit')
    await cue('recorded','complete')
    await act('back')
    await act('learn')
    await cue('learn','main_3')
    await act('chron:overview')
    await act('chron:pick0')
    await pg.waitForSelector('.era-result .study-pal')
    await cue(await pg.locator('.era-response.yes').count()?'match':'reconsider')
    await act('chron:recall')
    await cue('recall','mission')
    await act('chron:reveal')
    await cue('reference','main_3')
    await act('chron:again')
    await cue('again','main_2')
    await act('chron:reveal')
    await act('chron:known')
    await cue('known','mission_complete')
    await act('review')
    await cue('review')
    await act('history:'+q.id)
    await cue('history','home')
    await act('redo')
    await act('select:'+q.answer)
    await act('submit')
    await cue('right','mission_complete')
    await act('next')
    await cue('finish','complete')
    await act('back')
    await pg.waitForSelector('main.review')
    await act('coach')
    if(hasReader){
      await pg.waitForSelector('.reader-coach study-reader[data-state=live] canvas')
      assert.equal(await pg.locator('.study-pal').count(),0)
      assert.equal(await pg.locator('.reader-heading strong').textContent(),'ツナコ')
      const portrait=pg.locator('.reader-portrait')
      const before=await portrait.screenshot()
      await pg.waitForTimeout(515)
      assert(!before.equals(await portrait.screenshot()),'tutor is not moving')
      await tap('.reader-play')
      assert.equal(await pg.locator('.reader-play').textContent(),'播放')
      await tap('.reader-play')
      await tap('.reader-fold')
      assert.equal(await portrait.isVisible(),false)
      await tap('.reader-fold')
      await tap('.reader-coach .chips button')
      await pg.waitForSelector('.reader-coach #chat .reply small')
      assert.equal(await pg.locator('.study-pal').count(),0)
      console.log('lantern portrait, phone dialog, tips, reply, pause and folding passed')
    }else{
      await cue('coach','main_2')
      assert.equal(await pg.locator('.pal-name strong').textContent(),'ツナコ')
      assert.equal(await pg.locator('study-reader').count(),0)
    }
    assert.match(await pg.locator('.modelName').first().textContent(),/^ツナコ/)
    await act('theme:atom')
    for(const width of [320,375,430,834,1024,1440]){
      await pg.setViewportSize({width,height:width>950?1000:900})
      await fits()
      await snap('coach-'+width)
      if(hasReader)continue
      await pal('expand')
      await fits()
      await pal('close')
      await pg.waitForSelector('.pal-strip .pal-face')
    }
    await act('bank')
    await cue('bank','main_1')
    await act('pick:choice')
    await act('inorder')
    await cue('start','mission')
    if(hasReader){
      await pg.waitForSelector('aside study-reader[data-state=live] canvas')
      assert.equal(await pg.locator('aside .study-pal').count(),0)
      assert.equal(await pg.locator('.paper .pal-face canvas').count(),1)
    }
    await pg.waitForTimeout(550)
    await snap('desktop')
    await act('settings')
    await act('studyPal')
    assert.equal(await pg.locator('.study-pal').count(),0)
    await act('studyPal')
    await act('close')
    await motion('login')
    await act('settings')
    await act('logout')
    await pg.waitForSelector('#login')
    assert.equal(await pg.locator('.pal-face, .study-pal, study-reader, iframe').count(),0)
    const cached=await pg.evaluate(async()=> {
      const names=await caches.keys()
      const items=await Promise.all(names.map(async key=>(await(await caches.open(key)).keys()).map(r=>r.url)))
      return [names.includes('arch-shell-14'),items.flat().some(url=>url.includes('/api/'))]
    })
    assert.deepEqual(cached,[true,false])
    console.log('case, chronicle, navigation, width checks, logout and PWA passed')
    assert.deepEqual(errors,[])
    await fallback(browser,'paused',hasReader)
    await fallback(browser,'fallback',hasReader)
  }catch(e){
    console.error('Errors:',errors.slice(0,4))
    const page=browser.contexts()[0]?.pages()[0]
    if(page)await page.screenshot({path:path.join(dir,'problem.png')}).catch(()=>{})
    throw e
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack?.slice(0,800));process.exitCode=1})
