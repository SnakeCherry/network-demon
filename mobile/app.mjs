import {atlas} from './atlas.mjs'
import {describe} from './profile.mjs'
import {workspace,connectedApp,draw} from './workspace.mjs'
import {Session,memory} from './recall.mjs'
const session=new Session()
const $ = s=>document.querySelector(s)
const create = (tag,text,cls='')=>Object.assign(document.createElement(tag),{textContent:text,className:cls})
let db, snapshot, timer, bridge
function notify(text) {
  clearTimeout(timer)
  $('aside').textContent=text
  $('aside').hidden=false
  timer=setTimeout(()=>$('aside').hidden=true,5000)
}
function transaction(store,action,write=false) {
  return new Promise((resolve,reject)=>{
    const tx=db.transaction(store,write?'readwrite':'readonly',{durability:'strict'})
    tx.onabort=()=>reject(tx.error || Error('Storage failed'))
    const request=action(tx.objectStore(store))
    tx.oncomplete=()=>resolve(request.result)
  })
}
function clearChat() {
  session.clear()
  bridge?.reset()
  $('#query').value=''
  $('#chat').replaceChildren()
  $('#start').hidden=false
  $('#query').placeholder='Ask about someone…'
}
function navigate(page) {
  for(const panel of document.querySelectorAll('section')) panel.hidden=panel.id!==page
  for(const tab of document.querySelectorAll('nav button')) {
    if(tab.dataset.page===page) tab.setAttribute('aria-current','page')
    else tab.removeAttribute('aria-current')
  }
  if(page==='map')draw(snapshot?.people||[],ask)
  if(page==='reviewPage')bridge?.review()
  if(page==='files')bridge?.sync()
  scrollTo(0,0)
}
for(const button of document.querySelectorAll('[data-page]')) button.onclick=()=>navigate(button.dataset.page)
$('#reset').onclick=async()=>{
  if(clips.size&&!confirm('Start a new chat and remove these voice messages and transcripts from this device?'))return
  if(clips.size)await transaction('voices',s=>s.clear(),true)
  for(const id of clips.keys())releaseClip(id)
  clearChat()
  $('#query').focus()
}
function rememberForm(person){
  const box=create('details','','workcheck')
  box.append(create('summary','Add a memory'))
  const form=create('form','')
  const kind=create('select','')
  kind.setAttribute('aria-label','Kind of memory')
  const prompts={
    met:'How you met',discussion:'What you talked about',specialism:'What they do',
    former:'Previous employer',likes:'Something they enjoy',education:'School or university',
    connection:'Someone they know'
  }
  for(const [k,v] of Object.entries(prompts))kind.append(new Option(v,k))
  const value=create('input','')
  value.required=true
  value.maxLength=240
  value.setAttribute('aria-label','Memory')
  const day=create('input','')
  day.type='date'
  day.setAttribute('aria-label','Conversation date')
  const options=create('datalist','')
  options.id='links-'+crypto.randomUUID()
  kind.onchange=()=>{
    value.placeholder=kind.value==='connection'?'Their full name':prompts[kind.value]
    day.hidden=kind.value!=='discussion'
    day.required=!day.hidden
    if(kind.value==='connection'){
      options.replaceChildren(...snapshot.people.filter(p=>p.id!==person.id).map(p=>new Option(p.name,p.name)))
      value.setAttribute('list',options.id)
    }else value.removeAttribute('list')
  }
  kind.onchange()
  const save=create('button','Save memory')
  const status=create('p','')
  status.setAttribute('role','status')
  form.append(kind,value,options,day,save,status)
  form.onsubmit=async e=>{
    e.preventDefault()
    save.disabled=true
    try{
      await bridge.remember({id:person.id,person:person.name,kind:kind.value,value:value.value,day:day.hidden?'':day.value})
      form.reset()
      kind.onchange()
      await ask('Tell me about #'+person.id)
      notify('Saved to '+person.name+'’s profile.')
    }catch(err){status.textContent=err instanceof TypeError?'Reconnect to your Mac to save.':err.message}
    finally{save.disabled=false}
  }
  box.append(form)
  return box
}

function workplaceForm(person){
  const box=create('details','', 'workcheck')
  box.append(create('summary','Update workplace'))
  const form=create('form','')
  const source=create('select','')
  source.setAttribute('aria-label','How did you check?')
  source.append(new Option('LinkedIn · Experience shows Present','linkedin'),new Option('Confirmed directly','direct'))
  const field=(title,required)=>{
    const input=create('input','')
    input.required=required
    input.maxLength=160
    input.placeholder=title
    input.setAttribute('aria-label',title)
    return input
  }
  const company=field('Employer',true),role=field('Job title (optional)',false)
  const check=create('input','')
  check.type='checkbox'
  check.required=true
  const label=create('label','I checked this is '+person.name+'’s current position.')
  label.prepend(check)
  const save=create('button','Save position')
  const status=create('p','')
  status.setAttribute('role','status')
  form.append(create('p','Check the person and the dates in Experience. A headline alone can be outdated. Save each active role separately.'),source,company,role,label,save,status)
  form.oninput=event=>{if(event.target!==check)check.checked=false}
  form.onsubmit=async event=>{
    event.preventDefault()
    save.disabled=true
    try{
      const result=await bridge.checkWork({id:person.id,person:person.name,source:source.value,
        company:company.value,role:role.value,confirmed:check.checked})
      notify(result.saved?'Position saved.':'Already saved today.')
      form.reset()
      await ask('Tell me about #'+person.id)
    }catch(error){
      status.textContent=error instanceof TypeError?'Reconnect to your Mac to save this position.':error.message
    }finally{save.disabled=false}
  }
  box.append(form)
  return box
}

async function ask(q,voiceFrame=null) {
  const original=q.trim()
  q=original.replace(/^(?:hey|hi|okay|ok|um|uh)[, ]+(?=(?:who|what|why|where|how|do|can|could|would|tell|show|remind|find)\b)/i,'')
    .replace(/^(?:(?:can|could|would) you (?:please )?|please )(?=(?:tell|show|remind|find|give)\b)/i,'')
    .replace(/,? please[.?!]?$/i,'')
  q=q.replace(/^do i know (?:someone|anybody) (at|who) /i,'Do I know anyone $1 ')
    .replace(/^(?:do i know anyone|who do i know) who (?:can|could) help (?:me )?with /i,'Who can help with ')
  if(!q)return
  if(!snapshot) return notify('Import a profile file in Files first.')
  let result
  if(bridge&&(memory(snapshot.people,q,session.focus)||(/^(which|who) (of |among )?(them|those|these) /i.test(q)&&session.ids.length))){
    result=session.answer(snapshot.people,q)
    bridge.reset()
  }else if(bridge){
    $('#search button').disabled=true
    try {
      const named=session.focus&&!/of (them|those|these)/i.test(q)?q.replace(/\b(he|she|they|him|her|them)\b/i,'#'+session.focus):q
      result=await bridge.ask(named)
      if(result){
        session.source=snapshot.people
        session.focus=result.subject||null
        session.ids=result.rows.map(p=>p.id)
      }
    }
    finally {$('#search button').disabled=false}
  }
  result??=session.answer(snapshot.people,q)
  $('#start').hidden=true
  const frame=create('article','')
  const title=original.replace(/#(\d+)/g,(token,id)=>snapshot.people.find(p=>p.id===Number(id))?.name||token)
  if(!voiceFrame)frame.append(create('h2',title))
  if(result.method&&!/^(Local field match|Unique initials|Related wording)/.test(result.method))frame.append(create('small',result.method))
  if(result.message){
    const reply=/^No matching evidence in (?:accepted notes|this copy)\.$/.test(result.message)?
      'I couldn’t find that in your saved conversations or profiles.':result.message
    frame.append(create('p',reply))
  }
  if(result.render){
    const controls=create('div','','inlineReview')
    frame.append(controls)
    result.render(controls)
  }
  for(const [i,person] of result.rows.entries()){
    const card=create('button',(result.rows.length>1?(i+1)+'. ':'')+person.name,'result')
    card.dataset.person=person.id
    card.onclick=()=>ask('Tell me about #'+person.id)
    if(person.restricted)card.append(create('small','Outreach restricted'))
    const saved=snapshot.people.find(p=>p.id===person.id)
    const paragraphs=describe({...person,entries:person.entries.map(e=>(e.kind==='exchange'&&e.value==='WhatsApp'||e.kind==='recurring')?
      saved?.entries.find(s=>s.kind===e.kind&&s.value===e.value&&s.date===e.date)??e:e)})
    for(const text of paragraphs)card.append(create('span',text))
    frame.append(card)
    if(!person.entries.length)frame.append(create('p','You’ve saved this contact. Add a note about how you met.'))
    const sources=create('details','')
    sources.append(create('summary','Sources and dates'))
    for(const e of person.entries){
      if(['phone','website','email'].includes(e.kind)){
        const link=create('a',e.kind==='website'&&/^https:\/\/(www\.)?linkedin\.com\//i.test(e.value)?'LinkedIn profile':e.value)
        if(e.kind==='phone'&&/^\+?[0-9 ]+$/.test(e.value))link.href='tel:'+e.value
        if(e.kind==='email'&&/^[^?\s]+@[^?\s]+$/.test(e.value))link.href='mailto:'+e.value
        if(e.kind==='website'&&/^https:\/\//i.test(e.value)){link.href=e.value;link.target='_blank';link.rel='noopener noreferrer'}
        frame.append(link)
      }
      const source=e.ref.match(/(?:import|workcheck):([^: ]+)/)?.[1]||'Saved note'
      sources.append(create('div',[e.value,source,e.date].filter(Boolean).join(' · ')))
    }
    const full=/^(?:tell me about|remind me about|what do i know about|who is|catch me up on) /i.test(q)||q.toLowerCase()===person.name.toLowerCase()
    if(bridge&&full&&result.rows.length===1&&result.subject===person.id)frame.append(rememberForm(person),workplaceForm(person))
    if(person.entries.length)frame.append(sources)
  }

  if(result.subject) {
    if(!result.rows.length&&bridge){
      const person=snapshot.people.find(p=>p.id===result.subject)
      if(person&&/workplace/i.test(result.message))frame.append(rememberForm(person),workplaceForm(person))
    }
  }
  if(voiceFrame&&!voiceFrame.isConnected)return
  if(voiceFrame)voiceFrame.after(frame)
  else $('#chat').append(frame)
  $('#query').placeholder='Ask a follow-up…'
  if(!voiceFrame&&$('#query').value.trim()===original)$('#query').value=''
  frame.scrollIntoView({block:'start'})
  if(!voiceFrame&&matchMedia('(pointer:fine)').matches)$('#query').focus({preventScroll:true})
}
$('#search').onsubmit=e=>{e.preventDefault();ask($('#query').value)}
function profiles(data,keepChat=false) {
  if(!keepChat)clearChat()
  snapshot=data
  const label=data ? data.people.length+' people · Copy from '+new Date(data.created).toLocaleString() : 'No profiles loaded'
  $('#stamp').textContent=$('#summary').textContent=label
  $('#welcome').hidden=!!data?.people.length
  $('#forget').hidden=!data
  $('#directory').hidden=!data?.people.length
  $('#peopleTitle').hidden=!data?.people.length
  const filter=$('#filterPeople')
  filter.hidden=!data?.people.length
  let pool=data?.people||[]
  $('#peopleTitle').textContent='People'
  atlas(pool,(members,title)=>{
    pool=members
    filter.value=''
    $('#peopleTitle').textContent=(title==='Overview'?'People':title)+' · '+members.length
    filter.oninput()
  },person=>ask('Tell me about #'+person.id))
  filter.oninput=()=>renderPeople({people:pool},filter.value.trim().toLowerCase())
  filter.oninput()
}
function renderPeople(data,query) {
  const rows=(data?.people||[]).filter(p=>p.name.toLowerCase().includes(query))
  $('#people').replaceChildren()
  if(query&&!rows.length)$('#people').append(create('small','No matching people.'))
  if(rows.length>100)$('#people').append(create('small','Showing the first 100. Search by name or use Map for everyone.'))
  for(const p of rows.slice(0,100)) {
    const btn=create('button',p.name)
    const preview=['specialism','role','employer','education','discussion']
      .map(kind=>p.entries.filter(e=>e.kind===kind).sort((a,b)=>b.date.localeCompare(a.date))[0]?.value)
      .filter(Boolean).slice(0,2)
    btn.append(create('small',preview.join(' · ') || 'View profile'))
    btn.onclick=()=>ask('Tell me about #'+p.id)
    $('#people').append(btn)
  }
}
async function replace(data,keepChat=false) {
  await transaction('profiles',s=>data?s.put(data,1):s.delete(1),true)
  profiles(data,keepChat)
}
$('#forget').onclick=async()=>{
  if(confirm('Remove this profile copy and chat? Captures will stay.')) await replace(null)
}
$('#load').onchange=async e=>{
  try {
    const data=JSON.parse(await e.target.files[0].text())
    const ids=new Set()
    if(data.format!=='nd-profiles-1' || !Number.isFinite(Date.parse(data.created)) ||
      !Array.isArray(data.people) || !data.people.every(p=>{
        if(!Number.isSafeInteger(p.id)||ids.has(p.id)||typeof p.name!=='string'||typeof p.restricted!=='boolean') return false
        ids.add(p.id)
        return Array.isArray(p.entries) && p.entries.every(x=>['kind','value','date','ref'].every(k=>typeof x[k]==='string'))
      })) throw Error()
    if(snapshot && !confirm('Replace the current profile copy and clear chat?')) return
    await replace(data)
    navigate('ask')
  } catch {notify('Import failed. Check the profile file and free storage.')}
  finally {e.target.value=''}
}
function download(items) {
  const blob=new Blob([JSON.stringify({format:'nd-outbox-1',items})],{type:'application/json'})
  if(blob.size>32000000 || items.length>500) return notify('Large outbox. Export items individually.')
  const url=URL.createObjectURL(blob)
  const link=Object.assign(document.createElement('a'),{href:url,download:'nd-'+Date.now()+'.json'})
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),60000)
}
const outbox=()=>transaction('items',s=>s.getAll())
async function refresh() {
  // List metadata one record at a time. A backlog of media may exceed phone RAM.
  const items=[]
  let size=0
  await transaction('items',s=>{
    const request=s.openCursor()
    request.onsuccess=()=>{
      const cursor=request.result
      if(!cursor) return
      const {id,kind,sent,data}=cursor.value
      size+=data.length
      items.push({id,kind,sent,data:kind==='text'?data:''})
      cursor.continue()
    }
    return request
  })
  $('#send').onclick=async()=>{
    if(size>32000000 || items.length>500) return notify('Large outbox. Export items individually.')
    download(await outbox())
  }
  $('#count').hidden=!items.length
  $('#count').textContent=items.length
  $('#send').disabled=!items.length
  $('#items').replaceChildren()
  for(const item of items.sort((a,b)=>b.sent-a.sent)) {
    const card=create('article','')
    card.append(create('small',item.kind+' · '+new Date(item.sent*1000).toLocaleString()+' · '+item.id.slice(0,8)))
    card.append(create('p',item.kind==='text'?item.data:'Saved on this device'))
    const save=create('button','Export')
    save.onclick=async()=>{
      const stored=await transaction('items',s=>s.get(item.id))
      if(stored) download([stored])
      else await refresh()
    }
    const remove=create('button','Delete','bare')
    remove.onclick=async()=>{
      if(!confirm('Delete local capture? Check your Mac received it first.')) return
      await transaction('items',s=>s.delete(item.id),true)
      await refresh()
    }
    card.append(save,remove)
    $('#items').append(card)
  }
}
async function capture(kind,data) {
  const item={kind,data,id:crypto.randomUUID(),sent:Math.floor(Date.now()/1000)}
  await transaction('items',s=>s.add(item),true)
  notify(bridge?'Saved on device. Syncing with Mac…':'Saved on this device. Export from Files.')
  navigator.storage?.persist?.().catch(()=>{})
  refresh()
  if(bridge)await bridge.sync(true)
}
$('#note').onsubmit=async e=>{
  e.preventDefault()
  const box=$('textarea'), value=box.value.trim()
  if(!value) return notify('Write a note first.')
  $('#note button').disabled=true
  try {await capture('text',value); if(box.value.trim()===value) box.value=''}
  catch {notify('Not saved. Check device storage and retry.')}
  finally {$('#note button').disabled=false}
}
async function media(kind,file) {
  if(!file.size || file.size>15000000) throw Error('Choose a nonempty file under 15 MB.')
  const bytes=new Uint8Array(await file.arrayBuffer())
  const head=String.fromCharCode(...bytes.slice(0,12))
  if(!(kind==='image' ? /^(\x89PNG\r\n\x1a\n|\xff\xd8\xff)/.test(head) :
    /^(OggS|\x1aE\xdf\xa3|RIFF|ID3|\xff\xfb|[\s\S]{4}ftyp)/.test(head))) throw Error('Unsupported file format.')
  let raw=''
  for(let i=0;i<bytes.length;i+=16384) raw+=String.fromCharCode(...bytes.subarray(i,i+16384))
  await capture(kind,btoa(raw))
}
for(const kind of ['image','voice']) $('#'+kind).onchange=async e=>{
  try {await media(kind,e.target.files[0])}
  catch(err){notify('Not saved. '+err.message)}
  finally {e.target.value=''}
}
const talk=$('#talk')
const clips=new Map()
let voiceBusy=false
function releaseClip(id){
  const clip=clips.get(id)
  if(!clip)return
  clip.el.remove()
  URL.revokeObjectURL(clip.url)
  clips.delete(id)
}
function displayClip(item){
  const el=create('div','','voiceBubble')
  el.setAttribute('aria-label','Voice message')
  const audio=create('audio','')
  const url=URL.createObjectURL(item.blob)
  audio.controls=true
  audio.src=url
  audio.preload='metadata'
  const status=create('p',item.transcript||'Waiting for your Mac…')
  const retry=create('button','Retry','bare')
  retry.hidden=true
  retry.onclick=()=>resumeVoice()
  const remove=create('button','Delete','bare')
  remove.onclick=async()=>{
    if(!confirm('Delete this recording and transcript from this device?'))return
    await transaction('voices',s=>s.delete(item.id),true)
    releaseClip(item.id)
    if(!$('#chat').childElementCount)$('#start').hidden=false
  }
  const save=create('button','Save as note','bare')
  save.hidden=!item.transcript||item.saved
  save.onclick=async()=>{
    save.disabled=true
    try{
      await capture('text',item.transcript)
      item.saved=true
      await transaction('voices',s=>s.put(item),true)
      save.hidden=true
    }catch{notify('Could not save the note.');save.disabled=false}
  }
  el.append(audio,status,save,retry,remove)
  $('#start').hidden=true
  $('#chat').append(el)
  clips.set(item.id,{item,el,status,retry,url,save})
  if(!connectedApp&&!item.transcript)status.textContent='Connect through the Mac app for transcription.'
}
async function resumeVoice(){
  if(!bridge||voiceBusy)return
  voiceBusy=true
  try{
    for(const [id,clip] of clips){
      const {item,el,status,retry,save}=clip
      if(item.transcript)continue
      status.textContent='Transcribing on your Mac…'
      retry.hidden=true
      try{
        const {transcript}=await bridge.transcribe(item.blob)
        if(!el.isConnected)continue
        item.transcript=transcript
        await transaction('voices',s=>s.put(item),true)
        status.textContent=transcript
        save.hidden=false
        if(snapshot&&transcript.length<=2000&&(/\?$/.test(transcript)||/^(?:(?:hey|hi|um|uh|okay|ok)[, ]+)?(who|where|when|why|what|which|how|can you|could you|would you|do i|did i|tell me|remind me|show me|find)\b/i.test(transcript))){
          await ask(transcript,el)
        }
      }catch(err){
        status.textContent=item.transcript||(err instanceof TypeError?'Saved here. I’ll transcribe when your Mac reconnects.':'Transcription unavailable. Your recording is saved here.')
        retry.hidden=!!item.transcript
      }
    }
  }finally{voiceBusy=false}
}
async function voiceMessage(blob){
  if(!blob.size||blob.size>15000000)throw Error('Use a recording under 15 MB.')
  if(!connectedApp)return media('voice',blob)
  const item={id:crypto.randomUUID(),sent:Date.now(),blob}
  await transaction('voices',s=>s.add(item),true)
  displayClip(item)
  clips.get(item.id).el.scrollIntoView({block:'center'})
  navigator.storage?.persist?.().catch(()=>{})
  await resumeVoice()
}
const mic=$('#mic')
let recorder
async function record(button){
  if(recorder?.state==='recording')return recorder.stop()
  button.disabled=true
  let stream
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true})
    const parts=[]
    const r=recorder=new MediaRecorder(stream)
    r.ondataavailable=e=>parts.push(e.data)
    r.onstop=async()=>{
      clearTimeout(limit)
      clearInterval(ticker)
      stream.getTracks().forEach(t=>t.stop())
      mic.textContent='Start recording'
      talk.classList.remove('recording')
      talk.querySelector('span').hidden=true
      talk.setAttribute('aria-label','Record voice message')
      mic.disabled=talk.disabled=false
      const blob=new Blob(parts,{type:r.mimeType})
      try{if(button===talk)await voiceMessage(blob);else await media('voice',blob)}
      catch(err){notify('Recording not saved. '+err.message)}
    }
    r.start()
    const began=Date.now()
    const ticker=setInterval(()=>{
      const seconds=Math.floor((Date.now()-began)/1000)
      talk.querySelector('span').textContent='Stop '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
    },1000)
    const limit=setTimeout(()=>{if(r.state==='recording')r.stop()},180000)
    if(button===talk){
      mic.disabled=true
      talk.classList.add('recording')
      talk.querySelector('span').textContent='Stop 0:00'
      talk.querySelector('span').hidden=false
      talk.setAttribute('aria-label','Stop voice message')
    }else{
      talk.disabled=true
      mic.textContent='Stop & save · 3 min max'
    }
  }catch{
    stream?.getTracks().forEach(t=>t.stop())
    notify('Microphone unavailable. Check your browser permissions.')
  }finally{button.disabled=false}
}
mic.onclick=()=>record(mic)
talk.onclick=()=>record(talk)
try {
  db=await new Promise((resolve,reject)=>{
    const req=indexedDB.open(connectedApp?'nd-phone-'+location.pathname:'nd-phone',2)
    req.onupgradeneeded=()=>{
      req.result.createObjectStore('voices',{keyPath:'id'})
      if(req.result.objectStoreNames.contains('profiles'))return
      req.result.createObjectStore('profiles')
      req.result.createObjectStore('items',{keyPath:'id'})
    }
    req.onsuccess=()=>resolve(req.result)
    req.onerror=()=>reject(req.error)
  })
  profiles(await transaction('profiles',s=>s.get(1)))
  await refresh()
  if(connectedApp){
    bridge=workspace({notify,navigate,replace,refresh,transaction,profiles:()=>snapshot,resumeVoice})
    for(const clip of (await transaction('voices',s=>s.getAll())).sort((a,b)=>a.sent-b.sent))displayClip(clip)
    bridge.sync()
  }
  await navigator.serviceWorker.register('./sw.js')
  await navigator.serviceWorker.ready
  $('#ready').textContent='Offline ready'
} catch {$('#ready').textContent=db?'Offline unavailable':'Storage unavailable'}
