/* End-to-end check with a disposable ledger, local planner and visible Chat controls. */
const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {spawn,execFileSync}=require('node:child_process')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const dir=fs.mkdtempSync('runs/relationship-chat-')
const db=dir+'/test.db'
execFileSync('uv',['run','--locked','python','-c',`
import sys
from the_networker import store
with store.connect(sys.argv[1]) as db:
    db.execute("INSERT INTO contacts(name) VALUES ('Jo Lake'),('Sam West'),('Lee Chen')")
    db.execute("""INSERT INTO claims(contact,kind,value,quote,source,state,stamp)
                  VALUES(1,'detail','dating Sam West','Jo is dating Sam West','chat past','accepted','')""")
`,db])
const server=spawn('uv',['run','--locked','python','-m','the_networker.workspace','--port','0','--db',db],{stdio:['ignore','pipe','inherit']})
async function run(){
  const url=await new Promise((resolve,reject)=>{
    server.stdout.once('data',buf=>resolve(buf.toString().trim()))
    server.once('exit',()=>reject(Error('Startup failed')))
  })
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'})
  const page=await browser.newPage({viewport:{width:1200,height:880}}), errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('dialog',d=>d.accept())
  page.setDefaultTimeout(35000)
  async function ask(text){
    await page.fill('#query',text)
    await page.press('#query','Enter')
    const response=page.locator('#chat article').filter({hasText:text}).last()
    await response.waitFor()
    return response
  }
  async function review(text,expected,legacy=false){
    const card=await ask(text)
    await card.getByText('Review before saving').waitFor()
    assert.equal(await card.locator('.identityLine').count(),2)
    assert.deepEqual(await card.locator('.captureChoice select').evaluateAll(inputs=>inputs.map(i=>i.value).sort()),expected.sort())
    if(legacy)await card.getByText(/Replaces the earlier/).waitFor()
    for(const choice of await card.locator('.captureChoice input').all())await choice.check()
    await card.getByText('Save selected').click()
    await card.getByText('Show on graph').waitFor()
    return card
  }
  try{
    await page.goto(url)
    await page.getByText('Offline ready').waitFor()
    await page.locator('#connection').filter({hasText:'Connected'}).waitFor()
    await ask('Show me the graph around Jo Lake')
    const diagram=page.locator('#chat #diagram')
    await diagram.waitFor()
    const card=await review('Jo is dating Sam West',['Dating'],true)
    await diagram.getByText('Sam West',{exact:false}).filter({visible:true}).first().waitFor()
    await diagram.getByText('Dating',{exact:true}).filter({visible:true}).first().waitFor()
    await card.getByText('Show on graph').click()
    const answer=await ask('Who is Jo dating?')
    await answer.getByText('Sam West · Dating',{exact:true}).waitFor()
    await review('Sam and Jo broke up but are still friends',['Friends','No longer dating'])
    await diagram.getByText(/No longer dating/).filter({visible:true}).first().waitFor()
    await review('Despite many shared photos, Jo and Sam are no longer friends',['No longer friends'])
    await diagram.getByText(/No longer friends/).filter({visible:true}).first().waitFor()
    assert.deepEqual(errors,[])
    console.log('Verified live pair updates, legacy repair, dating, friendship and history in Chat.')
  }catch(e){console.error((await page.innerText('body')).slice(-1100),errors);throw e}
  finally{await browser.close()}
}
run().finally(()=>server.kill())
