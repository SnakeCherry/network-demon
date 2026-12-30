const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {spawn}=require('node:child_process')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const dir=fs.mkdtempSync('runs/import-chat-')
const server=spawn('uv',['run','--locked','python','-m','the_networker.workspace','--port','0','--db',dir+'/test.db'],{stdio:['ignore','pipe','inherit']})
async function run(){
  const url=await new Promise((resolve,reject)=>{
    server.stdout.once('data',buf=>resolve(buf.toString().trim()))
    server.once('exit',()=>reject(Error('Startup failed')))
  })
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'})
  try{
    const ctx=await browser.newContext({viewport:{width:1200,height:880}})
    const page=await ctx.newPage(),errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    page.on('dialog',d=>d.accept())
    page.setDefaultTimeout(90000)
    await page.goto(url)
    await page.getByText('Offline ready').waitFor()
    await page.locator('#connection').filter({hasText:'Connected'}).waitFor()
    await page.setInputFiles('#attachment',{name:'people.vcf',mimeType:'text/vcard',buffer:Buffer.from('BEGIN:VCARD\nVERSION:3.0\nFN:Sam West\nTEL:+447700900042\nEND:VCARD')})
    await page.getByText('Apply import').click()
    await page.getByText('Imported.',{exact:false}).first().waitFor()
    const text='Hello Sam, could you review my portfolio before the interview?\nThanks, Karrison\n\nSam West 11:41 AM\nYes, I can review it tomorrow.'
    await page.fill('#query',text)
    await page.press('#query','Enter')
    const box=page.locator('.exportReview').last()
    await box.getByText('Save selected').waitFor()
    assert.equal(await page.inputValue('[aria-label="Speaker 1"]'),'You')
    assert.equal(await page.inputValue('[aria-label="Speaker 2"]'),'Sam West')
    assert.match(await box.locator('[aria-label="Proposed discussion"]').inputValue(),/portfolio/i)
    await box.locator('section label input').first().check()
    await box.getByText('Save selected').click()
    await box.getByText('1 saved',{exact:false}).waitFor()
    await page.fill('#query','Tell me about Sam West')
    await page.press('#query','Enter')
    await page.locator('.factPanel').filter({hasText:'Pasted chat'}).waitFor({state:'attached'})
    assert.deepEqual(errors,[])
    console.log('Pasted Chat inference, attribution, approval and source recall passed.')
  }catch(e){for(const page of browser.contexts()[0].pages())console.error((await page.innerText('body')).slice(-750));throw e}
  finally{await browser.close()}
}
run().finally(()=>server.kill())
