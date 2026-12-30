// Local-only end-to-end check. Chrome gets a synthetic recording, never a live microphone.
const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {spawn,execFileSync}=require('node:child_process')
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const dir=path.resolve(fs.mkdtempSync('runs/voice20-'))
const wav=dir+'/question.wav'
execFileSync('say',['-o',dir+'/test.aiff','Who do I know at Oak?'])
execFileSync('ffmpeg',['-loglevel','error','-i',dir+'/test.aiff','-af','adelay=400:all=1,apad=pad_dur=5','-ar','48000','-ac','1',wav])
const server=spawn('uv',['run','--locked','python','-m','network_demon.workspace','--port','0','--db',dir+'/test.db'],{stdio:['ignore','pipe','ignore']})
async function run(){
  const url=await new Promise((resolve,reject)=>{
    server.stdout.once('data',buf=>resolve(buf.toString().trim()))
    server.once('exit',()=>reject(Error('Server exited')))
  })
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
    args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+wav]})
  try{
    const ctx=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
    const page=await ctx.newPage()
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    page.on('dialog',d=>d.accept())
    page.setDefaultTimeout(45000)
    await page.goto(url)
    await page.getByText('Offline ready').waitFor()
    await page.locator('#connection').filter({hasText:'Connected'}).waitFor()
    await page.getByText('Preview an import',{exact:true}).click()
    await page.setInputFiles('#importFile',{name:'test.vcf',mimeType:'text/vcard',buffer:Buffer.from('BEGIN:VCARD\nFN:Jo Hall\nORG:Oak\nEND:VCARD')})
    await page.click('#preview')
    await page.getByText('Apply import').click()
    await page.locator('#connection').filter({hasText:'1 person'}).waitFor()
    await page.click('nav [data-page=ask]')
    assert.equal(await page.locator('#atlas').isVisible(),false)
    await ctx.setOffline(true)
    await page.click('#talk')
    await page.locator('#talk.recording').waitFor()
    await page.waitForTimeout(3400)
    await page.click('#talk')
    await page.locator('.voiceBubble p').filter({hasText:'Saved here'}).waitFor()
    await page.reload()
    await page.locator('.voiceBubble audio').waitFor()
    await ctx.setOffline(false)
    await page.locator('.voiceBubble p').filter({hasText:/who do i know/i}).waitFor()
    const text=await page.locator('.voiceBubble p').innerText()
    console.log('Synthetic transcript',text)
    await page.locator('#chat article').waitFor()
    assert.match(await page.locator('#chat article').innerText(),/Jo Hall/)
    assert.equal(await page.locator('audio').evaluate(async a=>{await a.play();a.pause();return a.readyState>=2}),true)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
    await page.click('#reset')
    await page.reload()
    await page.locator('#connection').filter({hasText:'Connected'}).waitFor()
    assert.equal(await page.locator('audio').count(),0)
    execFileSync('uv',['run','--locked','python','-c',`
from pathlib import Path
import sys
from network_demon import store,whatsapp
from tests.test_phase16 import Chats
folder=Path(sys.argv[1])
db=store.connect(folder/'test.db')
chat=folder/'test.zip'
chat.write_bytes(Chats().chat())
whatsapp.stage_batch(db,[chat],'Durham')
`,dir])
    async function ask(text){
      await page.fill('#query',text)
      await page.click('#sendQuestion')
    }
    await ask('Who needs matching?')
    await page.getByText('Link to Jo Hall',{exact:true}).click()
    await page.getByText('Chat linked.',{exact:false}).waitFor()
    await ask('What did you learn?')
    await page.locator('.inlineReview').last().getByText('Save',{exact:true}).click()
    await page.getByText('Saved to the profile.',{exact:false}).waitFor()
    await ask('What keeps coming up with Jo?')
    await page.locator('#chat article').last().filter({hasText:'Rugby came up'}).waitFor()
    assert.deepEqual(errors,[])
    console.log('Offline recording, reload, Mac transcription, answer, playback and removal passed')
  }finally{await browser.close()}
}
run().finally(()=>server.kill())
