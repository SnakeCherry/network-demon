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
    const dataTransfer=await page.evaluateHandle(()=>{
      const data=new DataTransfer()
      const messages=[{sender:'Sam West',text:'I can help with your website. I work at Pine Studio.'},
        {sender:'Sam West',text:'We met at the student hackathon last week and shared our web designs.'}]
      data.items.add(new File([JSON.stringify(messages)],'conversation.json',{type:'application/json'}))
      return data
    })
    await page.dispatchEvent('#query','drop',{dataTransfer})
    const box=page.locator('.exportReview').last()
    await box.getByText('Save selected').waitFor()
    await box.locator('section label input').first().check()
    await box.getByText('Save selected').click()
    await box.getByText('1 saved',{exact:false}).waitFor()
    await page.fill('#query','Tell me about Sam West')
    await page.click('#sendQuestion')
    await page.locator('.factPanel').filter({hasText:'conversation.json'}).waitFor({state:'attached'})
    assert.deepEqual(errors,[])
    console.log('Native and local model import, review and source recall passed.')
  }catch(e){for(const page of browser.contexts()[0].pages())console.error((await page.innerText('body')).slice(-750));throw e}
  finally{await browser.close()}
}
run().finally(()=>server.kill())
