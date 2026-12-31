/* Run from the repo with the local app runtime and a disposable browser profile. */
const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {spawn,execFileSync}=require('node:child_process')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const dir=fs.mkdtempSync('runs/workflow-')
const db=dir+'/test.db'
const uv=['run','--locked',...(process.env.UV_PROJECT_ENVIRONMENT?['--extra','faces']:[]),'python']
execFileSync('uv',[...uv,'-c',`
import sys
from the_networker import store
db=store.connect(sys.argv[1])
db.execute("INSERT INTO contacts(name) VALUES ('Charlie Lake'),('Charlie West')")
db.commit()
db.close()
`,db])
const server=spawn('uv',[...uv,'-m','the_networker.workspace','--port','0','--db',db],{stdio:['ignore','pipe','inherit']})
async function run(){
  const url=await new Promise((resolve,reject)=>{
    server.stdout.once('data',buf=>resolve(buf.toString().trim()))
    server.once('exit',()=>reject(Error('Startup failed')))
  })
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'})
  const page=await browser.newPage({viewport:{width:1200,height:900}}),errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('dialog',d=>d.accept())
  page.setDefaultTimeout(25000)
  async function ask(text){
    await page.fill('#query',text)
    await page.press('#query','Enter')
    const response=page.locator('#chat article').filter({hasText:text}).last()
    await response.waitFor()
    return response
  }
  const click=(root,name)=>root.getByRole('button',{name,exact:true}).first().click()
  try{
    await page.goto(url)
    await page.getByText('Offline ready').waitFor()
    await page.locator('#connection').filter({hasText:'Connected'}).waitFor()
    const card=await ask('I met Dana Rivers at GreenCon. We spoke about solar energy. I promised to send a report.')
    await card.getByText('Check this introduction').waitFor()
    assert.equal(await card.getByLabel('Name',{exact:true}).inputValue(),'Dana Rivers')
    assert.equal(await card.getByLabel('Event or place').inputValue(),'GreenCon')
    assert.match(await card.getByLabel('What you talked about').inputValue(),/solar energy/)
    await click(card,'Create contact')
    await click(card,'Another person here')
    const second=page.locator('.meeting').last()
    assert.equal(await second.getByLabel('Event or place').inputValue(),'GreenCon')
    await second.getByLabel('Name',{exact:true}).fill('Charlie')
    await second.getByText('Charlie Lake').waitFor()
    await second.getByText('Charlie West').click()
    await second.getByLabel('What you talked about').fill('Building a wind turbine')
    await click(second,'Save to Charlie West')
    await page.getByText('Saved to Charlie West').waitFor()
    const answer=await ask('Who did I meet at GreenCon?')
    await answer.getByText('Dana Rivers',{exact:false}).first().waitFor()
    assert.match(await answer.innerText(),/Charlie West/)
    assert.doesNotMatch(await answer.innerText(),/Charlie Lake/)
    await page.setViewportSize({width:390,height:820})
    await click(page,'Log a meeting')
    await page.locator('.meeting').last().scrollIntoViewIfNeeded()
    assert(await page.evaluate(()=>document.body.scrollWidth<=window.innerWidth))
    await page.screenshot({path:'runs/meeting-mobile.png'})
    console.log('Name-only meeting, repeated event, namesake choice and sourced recall passed.')
    assert.deepEqual(errors,[])
  }catch(e){console.error((await page.innerText('body')).slice(-1000),errors);throw e}
  finally{await browser.close()}
}
run().finally(()=>server.kill())
