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
from types import SimpleNamespace
from the_networker import encounters,friendships
host=SimpleNamespace(db=db)
db.execute("INSERT INTO contacts(name) VALUES ('Dana Rivers'),('Charlie West'),('Lee Grant'),('Alex Sato')")
db.commit()
for key in (1,2,3):
    name=store.contact(db,key)['name']
    encounters.save(host,dict(name=name,expected=name,target=key,event='GreenCon' if key!=3 else 'Maker Week',
        topic='You and Dana discussed the design of a solar-powered bike. Dana offered to test the brakes.' if key==1 else 'Wind turbines',
        followup='Send Dana the design sketch.' if key==1 else ''))
friendships.set_link(db,1,3,'Friends')
friendships.set_link(db,1,4,'Acquaintances')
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
    const response=await ask('Who did I meet at GreenCon?')
    await click(response,'Brief me on everyone here')
    const group=page.locator('.briefs').last()
    await group.locator('.briefCard').nth(1).waitFor()
    assert.match(await group.innerText(),/Charlie West/)
    assert.match(await group.innerText(),/Send Dana the design sketch/)
    assert.match(await group.innerText(),/You both know\s+Lee Grant/)
    assert.match(await group.innerText(),/Also connected to\s+Alex Sato/)
    assert.doesNotMatch(await group.innerText(),/#\d/)
    const card=await ask("I'm meeting Dana again. What should I ask about?")
    await card.locator('.briefCard').waitFor()
    await card.getByText('Preparing a question…').waitFor({state:'hidden'})
    await page.evaluate(()=>window.scrollTo(0,document.body.scrollHeight))
    await card.locator('.briefCard').screenshot({path:'runs/brief-desktop.png'})
    await page.setViewportSize({width:390,height:820})
    await page.evaluate(()=>window.scrollTo(0,document.body.scrollHeight))
    await card.locator('.briefCard').screenshot({path:'runs/brief-mobile.png'})
    assert(await page.evaluate(()=>document.body.scrollWidth<=window.innerWidth))
    await click(card,'Log a meeting')
    await page.locator('.meeting').last().getByText('Save to Dana Rivers').waitFor()
    console.log('Checked personal and event prep, follow-up, contextual links and preselected ID.')
    assert.deepEqual(errors,[])
  }catch(e){console.error((await page.innerText('body')).slice(-1000),errors);throw e}
  finally{await browser.close()}
}
run().finally(()=>server.kill())
