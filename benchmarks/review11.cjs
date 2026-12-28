const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {spawn,execFileSync}=require('node:child_process')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const dir=fs.mkdtempSync('runs/review11-')
const file=dir+'/fake.vcf'
const png=fs.readFileSync('mobile/icon.png').toString('base64')
fs.writeFileSync(file,`BEGIN:VCARD
FN:Jo Hall
NOTE:Likes: chess
PHOTO;ENCODING=b:${png}
END:VCARD
BEGIN:VCARD
FN:Jo Hall
ORG:Oak
END:VCARD
`)
const cmd=['-m','network_demon','--db',dir+'/test.db']
execFileSync('python3',[...cmd,'import-contacts','--apple',file,'--apply'])
const server=spawn('python3',[...cmd,'review-contacts'],{stdio:['ignore','pipe','inherit']})
async function run(){
  const url=await new Promise((resolve,reject)=>{
    server.stdout.once('data',chunk=>resolve(chunk.toString().trim()))
    server.once('exit',()=>reject(Error('Review server stopped')))
  })
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'})
  try{
    const page=await browser.newPage({viewport:{width:1100,height:800}})
    page.setDefaultTimeout(5000)
    page.on('dialog',dialog=>dialog.accept())
    await page.goto(url)
    await page.waitForFunction(()=>document.querySelector('img')?.naturalWidth===512)
    await page.getByText('Link to #1').click()
    await page.getByText(/0 identities/).waitFor()
    await page.click('#claims')
    await page.getByText('Accept',{exact:true}).click()
    await page.getByText(/0 identities and 0 facts/).waitFor()
    await page.reload()
    await page.click('#contacts')
    await page.waitForFunction(()=>document.querySelector('img')?.naturalWidth===512)
    assert.equal(await page.locator('section').count(),1)
    assert.equal((await fetch(url+'decision',{method:'POST'})).status,403)
    console.log('Photo, link, claim, reload and foreign request checks passed')
  }finally{await browser.close()}
}
run().finally(()=>server.kill())
