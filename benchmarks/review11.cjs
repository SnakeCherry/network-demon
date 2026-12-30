const {chromium}=require('../runs/mobile-test/node_modules/playwright-core')
const {spawn}=require('node:child_process')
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

const start=()=>spawn('uv',['run','--locked','python',...cmd,'import-contacts','--apple',file,'--trial'],{stdio:['ignore','pipe','inherit']})
let server=start()
function address(server){
  return new Promise((resolve,reject)=>{
    let output=''
    server.stdout.on('data',chunk=>{
      output+=chunk
      const url=output.match(/http:\/\/127[.]0[.]0[.]1:\d+\/[-_a-zA-Z0-9]+\//)
      if(url)resolve(url[0])
    })
    server.once('exit',()=>reject(Error('Review server stopped')))
  })
}
async function run(){
  const url=await address(server)
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'})
  try{
    const page=await browser.newPage({viewport:{width:1100,height:800}})
    page.setDefaultTimeout(5000)
    page.on('dialog',dialog=>dialog.accept())
    await page.goto(url)
    await page.locator('#trial').waitFor()
    assert.equal(fs.existsSync(dir+'/test.db'),false)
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
    await page.click('#insights')
    await page.getByLabel('What do they specialise in?').fill('solar power')
    await page.getByText('Save detail',{exact:true}).first().waitFor()
    await page.locator('article').filter({hasText:'specialise'}).getByText('Save detail').click()
    await page.getByLabel('What do they specialise in?').waitFor({state:'detached'})
    await page.getByText('Dismiss this check').first().click()
    await page.locator('article.gap').first().waitFor({state:'detached'})
    await page.click('#contacts')
    await page.locator('summary').click()
    await page.getByText(/specialism · solar power/).waitFor()
    assert.equal((await fetch(url+'decision',{method:'POST'})).status,403)
    const exited=new Promise(resolve=>server.once('exit',resolve))
    server.kill()
    await exited
    server=start()
    await page.goto(await address(server))
    await page.getByText(/0 identities and 0 facts/).waitFor()
    await page.click('#contacts')
    await page.waitForFunction(()=>document.querySelector('img')?.naturalWidth===512)
    assert.equal(await page.locator('section').count(),1)
    assert.equal(fs.existsSync(dir+'/test.db'),false)
    assert.equal(fs.existsSync(dir+'/test.db.review.sqlite3'),true)
    await page.locator('summary').click()
    await page.getByText(/specialism · solar power/).waitFor()
    await page.click('#insights')
    await page.getByText(/0 shown/).waitFor()
    console.log('Photo, link, claim, reload, restart, reread and foreign request checks passed')
  }finally{await browser.close()}
}
run().finally(()=>server.kill())
