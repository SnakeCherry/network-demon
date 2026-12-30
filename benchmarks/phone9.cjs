// Run from repository root with playwright-core installed under runs/mobile-test.
const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {execFileSync}=require('node:child_process')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const http=require('node:http')
const dir=fs.mkdtempSync('runs/phone9-')
const python=(...args)=>execFileSync('uv',['run','--locked','python',...args],{encoding:'utf8'})
const types={html:'text/html',js:'application/javascript',mjs:'application/javascript',css:'text/css',png:'image/png',webmanifest:'application/manifest+json'}
const server=http.createServer((req,res)=>{
  const name=req.url==='/'?'index.html':req.url.slice(1)
  if(!/^[a-z0-9.]+$/.test(name)||!fs.existsSync('mobile/'+name)) return res.writeHead(404).end()
  res.setHeader('Content-Type',types[name.split('.').pop()])
  res.end(fs.readFileSync('mobile/'+name))
})
async function run(){
  python('-c',`from benchmarks.batch8_baseline import setup,store
from the_networker import mobile
db=store.connect(':memory:')
setup(db)
mobile.export(db,"${dir}/people.json")`)
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH || '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
    args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']})
  try {
    const ctx=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
    const page=await ctx.newPage()
    page.setDefaultTimeout(6000)
    const errors=[]
    page.on('pageerror',err=>errors.push(err.message))
    await page.goto('http://127.0.0.1:'+server.address().port+'/')
    await page.getByText('Offline ready').waitFor()
    await ctx.setOffline(true)
    await page.reload()
    await page.click('#welcome button')
    await page.setInputFiles('#load',dir+'/people.json')
    await page.click('#directory summary')
    await page.getByText('Jo Hall',{exact:false}).first().waitFor()
    async function ask(q){
      await page.fill('#query',q)
      await page.click('#search button')
    }
    await ask('Tell me about Jo Hall')
    await ask('Where do they work?')
    assert.match(await page.locator('#chat article').last().innerText(),/Elm/)
    await page.click('#capture > summary')
    await page.fill('textarea','Jo Hall likes chess.')
    await page.click('#note button')
    await page.setInputFiles('#image','mobile/icon.png')
    await page.waitForFunction(()=>document.querySelector('#count').textContent==='2')
    await page.click('#mic')
    await page.getByText(/Stop & save/).waitFor()
    await page.waitForTimeout(800)
    await page.click('#mic')
    await page.waitForFunction(()=>document.querySelector('#count').textContent==='3')
    await page.reload()
    await page.click('nav [data-page=files]')
    page.once('dialog',dialog=>dialog.accept())
    await page.setInputFiles('#load',dir+'/people.json')
    await page.locator('#query').waitFor()
    await ask('Where do they work?')
    assert.match(await page.locator('#chat article').last().innerText(),/Which person/)
    await page.click('nav [data-page=files]')
    await page.getByText('Jo Hall likes chess.').waitFor()
    assert.equal(await page.locator('#items article').count(),3)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
    const download=page.waitForEvent('download')
    await page.click('#send')
    await (await download).saveAs(dir+'/batch.json')
    const receive=()=>JSON.parse(python('-m','the_networker','--db',dir+'/notes.db','mobile-import',dir+'/batch.json'))
    const first=receive(), replay=receive()
    assert.deepEqual(first,{queued:3,repeated:0})
    assert.deepEqual(replay,{queued:0,repeated:3})
    python('-c',`from benchmarks.dialogue13 import setup,store
from the_networker import mobile
db=store.connect(':memory:')
setup(db)
mobile.export(db,"${dir}/dialogue.json")`)
    page.once('dialog',dialog=>dialog.accept())
    await page.setInputFiles('#load',dir+'/dialogue.json')
    await page.locator('#query').waitFor()
    const {turns}=JSON.parse(fs.readFileSync('benchmarks/dialogue13.json'))
    const start=Date.now()
    for(const [q,ids,detail] of turns){
      await ask(q)
      const frame=page.locator('#chat article').last()
      const texts=await frame.locator('button.result').allInnerTexts()
      assert.deepEqual(await frame.locator('button.result').evaluateAll(nodes=>nodes.map(n=>Number(n.dataset.person))),ids,q)
      assert.ok(texts.join(' ').includes(detail),q)
    }
    console.log(JSON.stringify({offlineTurns:turns.length,elapsedWithAutomationMs:Date.now()-start}))
    if(process.env.ND_TEST_ENCODER==='1'){
      const prompts=JSON.parse(execFileSync('uv',['run','--locked','python','-c',`from benchmarks.batch7 import FINAL,skills,store
from the_networker import mobile
import json
db=store.connect(':memory:')
skills(db)
mobile.export(db,"${dir}/plain.json")
mobile.export(db,"${dir}/prepared.json",topics=[q for q,_ in FINAL])
print(json.dumps(FINAL))`],{encoding:'utf8'}))
      for(const variant of ['plain','prepared']){
        await page.click('nav [data-page=files]')
        page.once('dialog',dialog=>dialog.accept())
        await page.setInputFiles('#load',dir+'/'+variant+'.json')
        await page.locator('#query').waitFor()
        let correct=0, related=0
        for(const [topic,want] of prompts){
          await ask('Who can help with '+topic+'?')
          const frame=page.locator('#chat article').last()
          const texts=await frame.locator('button.result').allInnerTexts()
          const id=texts.length?Number(await frame.locator('button.result').first().getAttribute('data-person')):null
          if(id===want)correct++
          if((await frame.innerText()).includes('MiniLM prepared'))related++
          if(want===null)assert.equal(id,null)
        }
        assert.equal(correct,variant==='plain'?9:17)
        console.log(JSON.stringify({variant,correct,related}))
      }
    }
    assert.deepEqual(errors,[])
    console.log(JSON.stringify({offlineReload:true,followUp:true,first,replay,errors}))
  } finally {await browser.close()}
}
run().finally(()=>server.close())
