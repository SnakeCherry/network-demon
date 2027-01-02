import {contactIndex} from './contacts.mjs'
import {contactLabels} from './newprofile.mjs'
import {meeting} from './meeting.mjs'
import {renderBrief} from './brief.mjs'
import {atlas} from './atlas.mjs'
import {describe,profileSections} from './profile.mjs'
import {workspace,connectedApp,draw,portrait,identityLine} from './workspace.mjs'
import {Session,memory} from './recall.mjs'
const session=new Session()
const $ = s=>document.querySelector(s)
const create = (tag,text,cls='')=>Object.assign(document.createElement(tag),{textContent:text,className:cls})
let db, snapshot, timer, bridge
let findContacts
const contactRef=({id,name,avatar})=>({id,name,avatar})
function contactTools(root,person){
  if(!bridge?.desktop())return
  const tools=create('div','','contactTools')
  const photo=create('button',person.avatar?'Change photo':'Add photo')
  const combine=create('button','Combine contacts','bare')
  tools.append(photo,combine)
  root.append(tools)
  function editor(title){
    const dialog=create('dialog','','newProfile contactEditor')
    const cancel=create('button','Cancel','bare')
    cancel.onclick=()=>dialog.close()
    dialog.onclose=()=>dialog.remove()
    dialog.append(create('h2',title),cancel)
    document.body.append(dialog)
    dialog.showModal()
    return dialog
  }
  async function save(dialog,button,change,keep){
    button.disabled=true
    try{
      await bridge.contactChange(change)
      dialog.close()
      const current=snapshot.people.find(p=>p.id===keep.id)
      if(!current)return notify('Saved. Refresh to see the updated profile.')
      if(!$('#contactSearch').hidden){
        $('#contactQuery').value=current.name
        searchContacts()
        const row=$('#contactResults details[data-id="'+current.id+'"]')
        if(row)row.open=true
      }else if(root.isConnected){
        await ask('Tell me about #'+current.id,null,root)
      }
      notify('Updated '+current.name)
    }catch(e){
      button.disabled=false
      dialog.append(create('small',e.message,'factError'))
    }
  }
  photo.onclick=()=>{
    const file=create('input','')
    file.type='file'
    file.accept='image/jpeg,image/png,image/webp'
    file.onchange=async()=>{
      if(!file.files.length)return
      try{
        const image=await createImageBitmap(file.files[0])
        const canvas=create('canvas','')
        canvas.width=canvas.height=180
        const side=Math.min(image.width,image.height)
        canvas.getContext('2d').drawImage(image,(image.width-side)/2,(image.height-side)/2,side,side,0,0,180,180)
        image.close()
        const dialog=editor(photo.textContent+' · '+person.name)
        const button=create('button','Save photo')
        button.onclick=()=>save(dialog,button,{action:'set-icon',person:contactRef(person),jpeg:canvas.toDataURL('image/jpeg',.84).split(',')[1]},person)
        dialog.lastChild.before(canvas,button)
      }catch{notify('Could not open that image. Try a JPEG or PNG.')}
    }
    file.click()
  }
  combine.onclick=()=>{
    const dialog=editor('Combine contacts')
    const field=create('input','')
    field.type='search'
    field.setAttribute('aria-label','Find the other contact')
    field.value=person.name.split(' ')[0]
    const list=create('div','','combineList')
    const detail=create('div','')
    const find=contactIndex(snapshot.people.filter(p=>p.id!==person.id))
    function preview(p){
      const box=create('article','')
      portrait(box,p)
      box.append(create('strong',p.name+' · #'+p.id))
      for(const line of describe(p).slice(0,4))box.append(create('small',line))
      return box
    }
    dialog.lastChild.before(preview(person),field,list,detail)
    field.oninput=()=>{
      detail.replaceChildren()
      list.replaceChildren()
      const matches=find(field.value)
      if(!matches.length)list.append(create('small','No matching contacts.'))
      for(const {person:other} of matches.slice(0,30)){
        const choose=create('button','','result')
        choose.append(preview(other))
        choose.onclick=()=>{
          list.replaceChildren()
          const keep=create('select','')
          keep.setAttribute('aria-label','Profile to keep')
          for(const p of [person,other])keep.append(new Option('Keep '+p.name+' · #'+p.id,p.id))
          const submit=create('button','Combine permanently')
          submit.onclick=()=>{
            const [a,b]=Number(keep.value)===person.id?[person,other]:[other,person]
            save(dialog,submit,{action:'combine-contacts',keep:contactRef(a),duplicate:contactRef(b)},a)
          }
          detail.replaceChildren(preview(other),keep,create('p','Keep the selected name and photo, using the other photo if missing. Notes, imports and connections move together. Pending suggestions expire. This cannot be undone.'),submit)
        }
        list.append(choose)
      }
    }
    field.oninput()
    field.focus()
    field.select()
  }
}
function searchContacts(){
  const people=snapshot?.people||[]
  findContacts??=contactIndex(people)
  const results=findContacts($('#contactQuery').value)
  const root=$('#contactResults')
  root.replaceChildren()
  $('#contactCount').textContent=!people.length?'Import profiles in Files to start searching.':
    results.length?results.length+' of '+people.length+' contacts':'No matching contacts. Try another name or topic.'
  let offset=0
  const more=create('button','Show more contacts','bare')
  function next(){
    more.remove()
    for(const {person,hint} of results.slice(offset,offset+40)){
      const card=create('details','')
      card.dataset.id=person.id
      const summary=create('summary','')
      portrait(summary,person)
      summary.append(create('strong',person.name))
      const preview=hint||person.entries.find(e=>['role','employer','education','specialism','discussion'].includes(e.kind))
      if(preview)summary.append(create('small',preview.value))
      card.append(summary)
      card.ontoggle=()=>{
        if(!card.open||card.childElementCount>1)return
        const info=create('div','')
        const lines=describe(person)
        for(const line of lines)info.append(create('p',line))
        if(!lines.length)info.append(create('p','No summary in this copy.'))
        const open=create('button','Open profile in Chat')
        open.onclick=()=>{navigate('ask');ask('Tell me about #'+person.id)}
        info.append(open)
        contactTools(info,person)
        card.append(info)
      }
      root.append(card)
    }
    offset+=40
    if(offset<results.length)root.append(more)
  }
  more.onclick=next
  next()
}
$('#contactQuery').oninput=searchContacts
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
let pasted=false, chatVersion=0
function clearChat() {
  chatVersion++
  pasted=false
  $('#query').rows=1
  for(const box of document.querySelectorAll('.photoReview[data-token]')){
    bridge?.cancelPhoto(box.dataset.token).catch(()=>{})
  }
  session.clear()
  bridge?.reset()
  $('#query').value=''
  $('#chatTools').append($('#map'),$('#directory'))
  $('#chat').replaceChildren()
  $('#start').hidden=false
  $('#query').placeholder=bridge?.desktop()?'Ask or add a detail, e.g. Jo likes tennis':'Ask about someone…'
}
function navigate(page) {
  for(const panel of document.querySelectorAll('main > section')) panel.hidden=panel.id!==page
  for(const tab of document.querySelectorAll('nav button')) {
    if(tab.dataset.page===page) tab.setAttribute('aria-current','page')
    else tab.removeAttribute('aria-current')
  }

  if(page==='contactSearch'){searchContacts();$('#contactQuery').focus()}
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
  const labels=contactLabels(snapshot.people)
  kind.onchange=()=>{
    value.placeholder=kind.value==='connection'?'Their full name':prompts[kind.value]
    day.hidden=kind.value!=='discussion'
    day.required=!day.hidden
    if(kind.value==='connection'){
      options.replaceChildren(...snapshot.people.filter(p=>p.id!==person.id).map(p=>new Option(labels.get(p.id),labels.get(p.id))))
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
      const target=kind.value==='connection'&&snapshot.people.find(p=>labels.get(p.id)===value.value)
      if(kind.value==='connection'&&!target)throw Error('Choose a person from the list.')
      await bridge.remember({id:person.id,person:person.name,kind:kind.value,value:target?.name||value.value,
        ...(target?{target:target.id}:{}),day:day.hidden?'':day.value})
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

function renderNetwork(frame,result){
  function source(parent,hit){
    const day=new Date(hit.day+'T00:00:00')
    const stamp=Number.isFinite(+day)?day.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):hit.day
    parent.append(create('small',[stamp,hit.ref].filter(Boolean).join(' · ')))
  }
  function open(parent,p){
    const button=create('button',p.name,'result')
    portrait(button,snapshot.people.find(person=>person.id===p.id))
    button.dataset.person=p.id
    button.onclick=()=>ask('Tell me about #'+p.id)
    if(p.restricted)button.append(create('small','Outreach restricted'))
    parent.append(button)
  }
  if(result.groups.length){
    let category
    for(const group of result.groups){
      if(category!==group.category){
        category=group.category
        if(category)frame.append(create('h3',category))
      }
      const section=create('details','','networkHit')
      section.append(create('summary',group.title+' · '+group.members.length+' people'))
      if(group.category==='')section.open=group===result.groups[0]&&group.title.startsWith('Student evidence')
      for(const member of group.members){
        open(section,member)
        if(member.text)section.append(create('small',member.text))
        source(section,member)
      }
      frame.append(section)
    }
    return
  }
  const more=create('details')
  more.append(create('summary','Show '+(result.rows.length-5)+' more people'))
  for(const [i,p] of result.rows.entries()){
    const section=create('section','','networkHit')
    open(section,p)
    const extra=create('details')
    extra.append(create('summary','More from '+p.name))
    p.hits.forEach((hit,j)=>{
      const parent=j?extra:section
      if(hit.question)parent.append(create('strong',hit.question))
      if(hit.original)parent.append(create('strong',hit.attribution||hit.speaker+' wrote'))
      parent.append(create('p',hit.original?'“'+hit.text+'”':hit.text))
      source(parent,hit)
    })
    if(p.hits.length>1)section.append(extra)
    ;(i<5?frame:more).append(section)
  }
  if(result.rows.length>5)frame.append(more)
}

function detailEditor(person,entry,refresh){
  const row=create('div','','factRow')
  const link=!!entry.other
  const kind=link?'friendship':entry.kind
  const old=link?entry.level:entry.value
  const label=link?'Friendship':entry.label||entry.kind
  const source=entry.source||entry.ref.match(/(?:import|workcheck):([^: ]+)/)?.[1]||
    (entry.ref.includes('correction:')?'Edited by you':entry.ref.startsWith('note ')?'Saved note':'You')
  const info=create('div','','factInfo')
  const value=create('div',entry.value)
  const meta=create('small',[label,source,...(entry.sources||[]),entry.date].filter(Boolean).join(' · '))
  info.append(meta,value)
  if(entry.unresolved){
    const labels=contactLabels(snapshot.people)
    const choices=snapshot.people.filter(p=>p.id!==person.id)
    const select=create('select','')
    select.setAttribute('aria-label','Confirm who this connection refers to')
    select.add(new Option('Choose the person…',''))
    for(const p of choices)select.add(new Option(labels.get(p.id),p.id))
    const confirm=create('button','Confirm connection')
    const preview=create('div','')
    const error=create('small','','factError')
    confirm.disabled=true
    select.onchange=()=>{
      preview.replaceChildren()
      const other=choices.find(p=>p.id===Number(select.value))
      confirm.disabled=!other
      if(other)identityLine(preview,other)
    }
    confirm.onclick=async()=>{
      const target=choices.find(p=>p.id===Number(select.value))
      if(!target)return
      confirm.disabled=true
      try{
        await bridge.confirmLink(person.id,entry.unresolved,target)
        await refresh(row)
      }catch(e){error.textContent=e.message;confirm.disabled=false}
    }
    info.append(create('small','The original name needs confirmation before this link appears on the graph.'),select,preview,confirm,error)
  }
  if(entry.fromMemory){
    info.append(create('small','From “'+entry.fromMemory+'”. Edit the shared memory to correct it.'))
    row.append(info)
    return row
  }
  if(entry.statusTarget){
    row.append(info)
    bridge.pairEditor(row,snapshot.people.find(p=>p.id===person.id)||person,entry.statusTarget,()=>refresh(row))
    return row
  }
  if(entry.position?.inferred){
    info.append(create('small','Inferred from the '+(entry.position.basis==='directory'?'directory label':'signature')+' and the matching address. Edit the role or email to correct the source.'))
    row.append(info)
    return row
  }
  const buttons=create('div','','factActions')
  const edit=create('button','Edit','bare')
  const remove=create('button','Delete','bare danger')
  buttons.append(edit,remove)
  const error=create('small','','factError')
  error.setAttribute('role','alert')
  row.append(info,buttons,error)
  async function save(replacement){
    if(kind==='memory'&&!confirm('This change applies to everyone in the shared memory. Continue?'))return
    if(kind!=='memory'&&replacement===null&&!confirm('Delete this '+label.toLowerCase()+' from '+person.name+'’s profile?\n\n'+entry.value+'\n\nOriginal messages and imports will stay unchanged.'))return
    const controls=row.querySelectorAll('button,input,textarea,select')
    for(const b of controls)b.disabled=true
    try{
      await bridge.changeDetail({id:person.id,person:person.name,kind,ref:link?entry.stamp:entry.ref,other:entry.other,old,replacement})
      await refresh(row)
      notify(replacement===null?'Detail deleted':'Detail updated')
    }catch(e){
      error.textContent=e.message
      for(const b of controls)b.disabled=false
    }
  }
  remove.onclick=()=>save(null)
  edit.onclick=()=>{
    error.textContent=''
    const field=create(link?'select':old.length>75?'textarea':'input','')
    if(link)for(const level of ['Acquaintances','Friends','Close friends'])field.add(new Option(level,level))
    field.value=old
    field.maxLength=1000
    field.setAttribute('aria-label','Edit '+label.toLowerCase())
    const submit=create('button','Save changes')
    const cancel=create('button','Cancel','bare')
    const close=()=>{
      field.replaceWith(value)
      buttons.replaceChildren(edit,remove)
      error.textContent=''
      edit.focus()
    }
    cancel.onclick=close
    submit.onclick=()=>save(field.value)
    field.onkeydown=e=>{
      if(e.key==='Escape')close()
      if(e.key==='Enter'&&field.tagName==='INPUT'&&!e.isComposing){e.preventDefault();submit.click()}
    }
    value.replaceWith(field)
    buttons.replaceChildren(submit,cancel)
    field.focus()
    field.select?.()
  }
  return row
}

function showOnGraph(focus,target){
  const panel=$('#map')
  if(!panel.closest('#chat')){
    const frame=create('article','')
    const box=create('div','')
    frame.append(box)
    box.append(panel)
    $('#chat').append(frame)
  }
  draw(snapshot?.people||[],ask,focus,bridge?.pairEditor,bridge?.network(),target)
  panel.scrollIntoView({block:'start'})
}

function newMeeting(entry={}){
  const frame=create('article','')
  const box=create('div','','inlineReview')
  frame.append(box)
  $('#chat').append(frame)
  $('#start').hidden=true
  reviewMeeting(box,entry)
  frame.scrollIntoView({block:'start'})
}
function reviewMeeting(box,entry){
  meeting(box,entry,{bridge,identityLine,open:id=>ask('Tell me about #'+id),again:newMeeting,
    saved:(person,data,box)=>{
      session.focus=person.id
      quickBrief(box,person.id)
    },
    phone:async name=>{
      box.replaceChildren()
      const action=await chatAction({tool:'new_contact',byPhone:true})
      action.render(box)
      $('#phoneName').value=name
      $('#phoneNumber').focus()
    }})
}
$('#atEvent').onclick=()=>newMeeting()

function quickBrief(parent,id){
  const button=create('button','Quick brief','bare')
  button.onclick=()=>openBrief({id})
  parent.append(button)
}
function openBrief(target){
  const frame=create('article','')
  $('#chat').append(frame)
  session.focus=target.id||null
  loadBrief(frame,target)
  frame.scrollIntoView({block:'start'})
}
async function loadBrief(box,target){
  box.textContent='Looking through your saved interactions…'
  try{
    const data=await bridge.brief(target)
    if(!box.isConnected)return
    box.replaceChildren()
    renderBrief(box,data,{profile:id=>ask('Tell me about #'+id),portrait,brief:openBrief,graph:showOnGraph,
                          log:newMeeting,question:bridge.talkingPoint})
  }catch(e){box.textContent=e.message}
}
async function chatAction({tool,term,entry,byPhone,id,event},text){
  if(tool==='brief'&&bridge?.desktop())
    return {rows:[],subject:id,render:box=>loadBrief(box,event?{event}:{id})}
  if(bridge?.desktop()&&(tool==='encounter'||tool==='new_contact'&&!byPhone))
    return {rows:[],render:box=>reviewMeeting(box,entry||{})}
  if(tool==='queue'){
    try{
      await capture('text',text)
      return {rows:[],message:'Note queued for review on your Mac.'}
    }catch{return {rows:[],message:'Couldn’t save the note. Check device storage.'}}
  }
  const browse=tool==='directory',phone=tool==='new_contact'
  if(phone&&!bridge?.desktop())return {rows:[],message:'Open Chat on your Mac to add a contact by phone.'}
  if(!phone&&!snapshot?.people.length)return {rows:[],message:'Import contacts in Files first.'}
  let focus=session.focus
  if(tool==='photos'&&!term)focus=null
  if(tool==='map'&&!term&&!focus)focus=snapshot.people.find(p=>p.primarySelf)?.id
  if(term){
    const name=term.toLowerCase()
    const hits=snapshot.people.filter(p=>[p.name.toLowerCase(),p.name.split(' ')[0].toLowerCase(),'#'+p.id].includes(name))
    if(hits.length!==1)return {rows:[],message:'Include a unique full name so I can find the right person.'}
    focus=hits[0].id
  }
  if(tool==='photos'){
    if(!bridge.desktop())return {rows:[],message:'Open Chat on your Mac to explore photos.'}
    const people=new Map(snapshot.people.map(p=>[p.id,p]))
    const pairs=snapshot.people.flatMap(p=>(p.photos||[]).filter(e=>focus?p.id===focus:p.id<e.id)
      .map(e=>({left:p,right:people.get(e.id),count:e.count,evidence:e.evidence,strength:e.strength}))).filter(pair=>pair.right).sort((a,b)=>b.strength-a.strength||b.count-a.count)
    return {rows:[],message:pairs.length?'People in the same photos or videos':'No shared photos or videos found. Attach one to identify people.',render:box=>{
      for(const {left,right,count,evidence} of pairs){
        const row=create('div','','photoPair')
        for(const person of [left,right]){
          const open=create('button',person.name,'bare')
          open.onclick=()=>ask('Tell me about #'+person.id)
          portrait(open,person)
          row.append(open)
        }
        row.append(create('small',evidence||count+(count===1?' photo':' photos')))
        box.append(row)
      }
    }}
  }
  return {rows:[],render:box=>{
    const panel=$(browse?'#directory':'#map')
    if(panel.closest('#chat'))panel.parentElement.replaceChildren('Moved to the latest request.')
    box.append(panel)
    if(browse){
      $('#filterPeople').value=''
      $('#filterPeople').oninput()
    }else{
      $('#newPhone').open=phone
      draw(snapshot?.people||[],ask,focus,bridge?.pairEditor,bridge?.network())
    }
  }}
}

async function ask(q,voiceFrame=null,replaceFrame=null,interpret=false,choices={},focus=session.focus) {
  const version=chatVersion
  const original=q.trim()
  q=original.replace(/[\u200B\u200E\u200F\u2060\uFEFF]/g,'').replace(/\s+/g,' ').trim()
    .replace(/^(?:hey|hi|okay|ok|um|uh)[, ]+(?=(?:who|what|why|where|how|do|can|could|would|tell|show|remind|find)\b)/i,'')
    .replace(/^(?:(?:can|could|would) you (?:please )?|please )(?=(?:tell|show|remind|find|give)\b)/i,'')
    .replace(/,? please[.?!]?$/i,'')
  q=q.replace(/^do i know (?:someone|anybody) (at|who) /i,'Do I know anyone $1 ')
    .replace(/^(?:do i know anyone|who do i know) who (?:can|could) help (?:me )?with /i,'Who can help with ')
  if(!q)return
  let result
  if(!snapshot)return notify('Import a profile file in Files first.')
  if(bridge){
    $('#sendQuestion').disabled=true
    const waiting=setTimeout(()=>{ $('#sendQuestion').textContent='Thinking…' },450)
    try {
      if(focus)q=q.replace(/^what (?:did we|have we) (?:discuss(?:ed)?|talk(?:ed)? about)[?.!]*$/i,'What did I discuss with #'+focus)
      const named=focus&&!/of (them|those|these)/i.test(q)?q.replace(/\b(he|she|they|him|her|them)\b/i,'#'+focus):q
      result=await bridge.ask(named,(interpret||voiceFrame)?original:null,focus,choices)
      if(version!==chatVersion)return
      if(result?.tool)result={...await chatAction(result,original),identities:result.identities}
      if(result&&!result.network&&!result.rows.length&&/^(No matching|Which person)/.test(result.message||'')){
        const local=memory(snapshot.people,q,session.focus)
        if(local?.rows.length)result=local
      }
      // Retry only an empty keyword search for an explicit profile request.
      // Keep ambiguity, restrictions and missing-field responses intact.
      if(result && !result.rows.length && result.message==='No matching evidence in accepted notes.' &&
         /^(?:tell me about|who is|what do i know about) /i.test(named)){
        const local=session.answer(snapshot.people,named)
        if(local.rows.length===1 && local.subject===local.rows[0].id){
          result={...local,message:'Showing your last synced profile.'}
        }
      }
      if(result){
        session.source=snapshot.people
        session.focus=result.subject||null
        session.ids=result.rows.map(p=>p.id)
      }
    }
    finally {clearTimeout(waiting);$('#sendQuestion').textContent='Send';$('#sendQuestion').disabled=false}
  }
  if(version!==chatVersion)return
  result??=session.answer(snapshot.people,q)
  $('#start').hidden=true
  const frame=create('article','')
  const title=/Options for the message from /i.test(original)?'LinkedIn conversation':original.replace(/#(\d+)/g,(token,id)=>snapshot.people.find(p=>p.id===Number(id))?.name||token)
  if(!voiceFrame)frame.append(create('h2',title))
  if(result.method&&!/^(Local field match|Unique initials|Related wording)/.test(result.method))frame.append(create('small',result.method))
  if(result.message){
    const reply=/^No matching evidence in (?:accepted notes|this copy)\.$/.test(result.message)?
      'I couldn’t find that in your saved conversations or profiles.':result.message
    frame.append(create('p',reply))
  }
  const identified=new Map((result.identities||[]).map(p=>[p.id,p]))
  for(const person of identified.values()){
    if(result.network||!result.rows.some(p=>p.id===person.id))identityLine(frame,person)
  }
  for(const id of result.related||[]){
    const person=snapshot.people.find(p=>p.id===id)
    if(!person)continue
    const open=create('button',person.name,'bare')
    portrait(open,person)
    open.onclick=()=>ask('Tell me about #'+id)
    frame.append(open)
  }
  if(result.network)renderNetwork(frame,result)
  else if(bridge?.desktop()&&result.rows.length>1&&result.rows.every(p=>p.entries.some(e=>e.kind==='met'))){
    const events=new Set(result.rows.flatMap(p=>p.entries.filter(e=>e.kind==='met').map(e=>e.value)))
    if(events.size===1){
      const all=create('button','Brief me on everyone here')
      all.onclick=()=>openBrief({event:[...events][0]})
      frame.append(all)
    }
  }
  if(!result.network)for(const [i,person] of result.rows.entries()){
    const card=create('button',(result.rows.length>1?(i+1)+'. ':'')+person.name,'result')
    card.dataset.person=person.id
    card.onclick=()=>ask('Tell me about #'+person.id)
    if(person.restricted)card.append(create('small','Outreach restricted'))
    const saved=snapshot.people.find(p=>p.id===person.id)
    portrait(card,saved)
    const identity=identified.get(person.id)
    if(result.rows.length>1&&identity?.clues?.length)card.append(create('small',identity.clues.join(' · ')))
    const full=/^(?:tell me about|remind me about|what do i know about|who is|catch me up on) /i.test(q)||q.toLowerCase()===person.name.toLowerCase()
    const enriched={...person,entries:person.entries.map(e=>(e.kind==='exchange'&&e.value==='WhatsApp'||e.kind==='recurring')?
      saved?.entries.find(s=>s.kind===e.kind&&s.value===e.value&&s.date===e.date)??e:e)}
    const sections=full&&result.rows.length===1?profileSections(enriched):[{lines:describe(enriched)}]
    for(const {title,lines} of sections){
      if(title)card.append(create('strong',title,'recallHeading'))
      for(const text of lines)card.append(create('span',text))
    }
    frame.append(card)
    if(saved&&result.rows.length===1&&full)contactTools(frame,saved)
    if(bridge?.desktop()&&!saved?.primarySelf&&(full||person.entries.some(e=>e.kind==='met')))quickBrief(frame,person.id)
    const recap=create('section','','recap')
    frame.append(recap)
    if(full&&result.rows.length===1&&bridge?.desktop())bridge.highlights(frame,person)
    if(!person.entries.length)frame.append(create('p','You’ve saved this contact. Add a note about how you met.'))
    const sources=create('details','')
    let editing=false
    sources.append(create('summary','Sources and dates'))
    for(const e of person.entries){
      if(['phone','website','email'].includes(e.kind)){
        const link=create('a',e.kind==='website'&&/^https:\/\/(www\.)?linkedin\.com\//i.test(e.value)?'LinkedIn profile':e.value)
        if(e.kind==='phone'&&/^\+?[0-9 ]+$/.test(e.value))link.href='tel:'+e.value
        if(e.kind==='email'&&/^[^?\s]+@[^?\s]+$/.test(e.value))link.href='mailto:'+e.value
        if(e.kind==='website'&&/^https:\/\//i.test(e.value)){link.href=e.value;link.target='_blank';link.rel='noopener noreferrer'}
        frame.append(link)
      }
      const source=e.ref.includes('chat:linkedin:')?'LinkedIn recap':e.ref==='Confirmed by you'?e.ref:e.ref.match(/(?:import|workcheck):([^: ]+)/)?.[1]||'Saved note'
      sources.append(create('div',[e.fromMemory||e.value,e.fromMemory?'Shared memory':source,...(e.sources||[]),e.date].filter(Boolean).join(' · ')))
    }
    if(bridge&&full&&result.rows.length===1&&result.subject===person.id){
      if(bridge.desktop()){
        editing=true
        const panel=create('details','','factPanel')
        panel.append(create('summary','Edit details ('+person.entries.length+') · Sources and dates'))
        const reload=async row=>{
          const index=[...panel.querySelectorAll('.factRow')].indexOf(row)
          const updated=await ask('Tell me about #'+person.id,null,frame)
          if(!updated)return
          const next=updated.querySelector('.factPanel')
          if(next&&index>=0){
            next.open=true
            const entries=next.querySelectorAll('.factRow')
            const button=entries[Math.min(index,entries.length-1)]?.querySelector('button')
            ;(button||next.querySelector('summary')).focus()
          }
        }
        for(const e of person.entries)panel.append(detailEditor(person,e,reload))
        const edit=create('button','Edit contact','bare')
        edit.onclick=()=>bridge.manage(person,frame)
        const form=create('form','','quickDetail')
        const field=create('input','')
        field.placeholder='Add a detail about '+person.name
        field.setAttribute('aria-label',field.placeholder)
        field.required=true
        field.maxLength=240
        const save=create('button','Save')
        save.disabled=true
        field.oninput=()=>{save.disabled=!field.value.trim()}
        form.append(field,save)
        form.onsubmit=e=>{e.preventDefault();saveDetail(person,field.value,field)}
        const remove=create('button','Delete contact','bare danger')
        remove.type='button'
        remove.onclick=()=>bridge.deleteContact(person,frame,remove)
        frame.append(form)
        if(person.entries.length)frame.append(panel)
        const timeline=create('button','View timeline','bare')
        timeline.onclick=()=>ask('Show timeline for #'+person.id)
        frame.append(edit,timeline,remove)
        bridge.recap(recap,person,(item,day)=>detailEditor(person,{
          kind:'recap',label:'WhatsApp summary',ref:String(item.id),date:day,
          source:'Chat '+item.archive+' · Line '+item.line,value:item.summary
        },reload))
      }
      if(!editing)bridge.recap(recap,person)
      const matches=create('div','','inlineReview')
      frame.append(matches,rememberForm(person),workplaceForm(person))
      bridge.profileMatches(matches,person,()=>ask('Tell me about #'+person.id))
    }
    if(!editing&&person.entries.length)frame.append(sources)
  }

  if(result.subject) {
    if(!result.rows.length&&bridge){
      const person=snapshot.people.find(p=>p.id===result.subject)
      if(person&&/workplace/i.test(result.message))frame.append(rememberForm(person),workplaceForm(person))
    }
  }
  if(replaceFrame){
    if(!result.subject||!result.rows.length)throw Error('Reopen the profile to refresh its details.')
    const draft=replaceFrame.querySelector('.quickDetail input')?.value
    const field=frame.querySelector('.quickDetail input')
    if(field&&draft){field.value=draft;field.oninput()}
    replaceFrame.replaceWith(frame)
    return frame
  }
  if(voiceFrame&&!voiceFrame.isConnected)return
  if(voiceFrame)voiceFrame.after(frame)
  else $('#chat').append(frame)
  if(result.render){
    const controls=create('div','','inlineReview')
    frame.append(controls)
    result.render(controls)
  }
  $('#query').placeholder=bridge?.desktop()?'Ask or add a detail…':'Ask a follow-up…'
  if(!voiceFrame&&$('#query').value.trim()===original)$('#query').value=''
  frame.scrollIntoView({block:'start'})
  if(!voiceFrame&&matchMedia('(pointer:fine)').matches)$('#query').focus({preventScroll:true})
}
async function saveDetail(person,value,field){
  if(field.disabled)return
  field.disabled=true
  try{
    await bridge.detail({id:person.id,person:person.name,value})
    const profile=field.closest('.quickDetail')?.closest('article')
    field.value=''
    if(profile)field.oninput()
    await ask('Tell me about #'+person.id,null,profile)
    notify('Saved to '+person.name)
  }catch(error){notify(error.message)}
  finally{field.disabled=false}
}
$('#query').addEventListener('paste',()=>{pasted=true})
$('#query').addEventListener('input',e=>{
  if(!e.target.value)pasted=false
  e.target.rows=Math.min(5,e.target.value.split('\n').length)
})
$('#query').addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
    e.preventDefault()
    $('#search').requestSubmit()
  }
})
$('#search').onsubmit=async e=>{
  e.preventDefault()
  const version=chatVersion
  const field=$('#query'),text=field.value.trim()
  const send=$('#sendQuestion')
  if(send.disabled||!text)return
  if(bridge?.desktop()&&(pasted||text.includes('\n')||text.length>2000)){
    const frame=create('article','')
    const box=create('section','Checking speakers locally…','exportReview')
    frame.append(create('h2','Pasted conversation'),box)
    $('#chat').append(frame)
    frame.scrollIntoView()
    send.disabled=field.disabled=true
    try{
      const reviewing=await bridge.reviewPaste(text,box)
      if(version!==chatVersion)return
      if(reviewing){
        field.value=''
        field.rows=1
        pasted=false
        $('#start').hidden=true
        return
      }
      frame.remove()
    }catch(error){
      frame.remove()
      return notify(error.message)
    }finally{send.disabled=field.disabled=false;field.focus({preventScroll:true})}
  }
  await ask(text,null,null,true)
  if(!field.value){pasted=false;field.rows=1}
}
function profiles(data,keepChat=false) {
  if(!keepChat)clearChat()
  // Older offline copies can still contain the discontinued employer default.
  for(const person of data?.people||[])person.entries=person.entries.filter(e=>!e.ref?.includes('import:durham-default'))
  snapshot=data
  findContacts=null; if(!$('#contactSearch').hidden)searchContacts()
  if($('#map').closest('#chat'))draw(data?.people||[],ask,Number($('#diagram').dataset.focus),bridge?.pairEditor,bridge?.network())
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
    portrait(btn,p)
    const preview=['specialism','role','employer','education','discussion']
      .map(kind=>p.entries.filter(e=>e.kind===kind).sort((a,b)=>b.date.localeCompare(a.date))[0]?.value)
      .filter(Boolean).slice(0,2)
    btn.append(create('small',preview.join(' · ') || 'View profile'))
    btn.onclick=()=>ask('Tell me about #'+p.id)
    const row=create('div','','personRow')
    row.append(btn)
    if(bridge?.desktop()){
      const edit=create('button','Edit','bare')
      edit.setAttribute('aria-label','Edit '+p.name)
      edit.onclick=()=>bridge.manage(p)
      row.append(edit)
    }
    $('#people').append(row)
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
  if(blob.size-items.reduce((n,item)=>n+(item.kind==='text'?0:item.data.length),0)>32000000 || items.length>500) return notify('Large outbox. Export items individually.')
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
      if(kind==='text')size+=data.length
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
async function media(kind,file) {
  if(!file.size)throw Error('Choose a nonempty file.')
  const bytes=new Uint8Array(await file.arrayBuffer())
  const head=String.fromCharCode(...bytes.slice(0,12))
  if(!(kind==='image' ? /^(\x89PNG\r\n\x1a\n|\xff\xd8\xff|[\s\S]{4}ftyp(?:heic|heix|hevc|hevx|mif1|msf1))/.test(head) :
    /^(OggS|\x1aE\xdf\xa3|RIFF|ID3|\xff\xfb|[\s\S]{4}ftyp)/.test(head))) throw Error('Unsupported file format.')
  let raw=''
  for(let i=0;i<bytes.length;i+=16384) raw+=String.fromCharCode(...bytes.subarray(i,i+16384))
  await capture(kind,btoa(raw))
}
$('#attach').onclick=()=>$('#attachment').click()
const isExport=file=>/\.(vcf|vcard|csv|json|jsonl|zip|txt|md|ics|mbox)$/i.test(file.name)||file.name==='mbox'
async function attachExport(file){
  if(!bridge?.desktop())throw Error('Open Chat on your Mac to review an export.')
  const frame=create('article','')
  const panel=create('section','Reading this export locally…','exportReview')
  frame.append(create('h2',file.name),panel)
  $('#start').hidden=true
  $('#chat').append(frame)
  frame.scrollIntoView()
  try{await bridge.previewExport(file,panel)}
  catch(e){panel.textContent='Nothing saved. '+e.message}
}
const isVideo=file=>file.type.startsWith('video/')||/\.(mp4|mov|m4v|webm|avi|mkv)$/i.test(file.name)
async function attachPhoto(file){
  const video=isVideo(file)
  if(video&&!bridge?.desktop())throw Error('Open Chat on your Mac to analyse a video.')
  if(!file.size)throw Error('Choose a nonempty file.')
  const frame=create('article','')
  const panel=create('div','','photoReview')
  frame.append(create('h2',file.name),panel)
  $('#start').hidden=true
  $('#chat').append(frame)
  frame.scrollIntoView()
  const queue=async()=>{
    await media('image',file)
    panel.replaceChildren(bridge?'Queued for image review on your Mac.':'Saved to the local outbox.')
  }
  if(!bridge?.desktop())return queue()
  panel.textContent=video?'Checking video frames on this Mac…':'Looking for faces on this Mac…'
  let draft
  const cancel=async()=>{
    if(draft?.token)await bridge.cancelPhoto(draft.token).catch(()=>{})
    panel.replaceChildren(video?'Video discarded.':'Photo discarded.')
  }
  const documentButton=create('button','Review as a card or document','bare')
  documentButton.hidden=video
  documentButton.onclick=async()=>{
    documentButton.disabled=true
    try{
      if(draft?.token)await bridge.cancelPhoto(draft.token)
      await queue()
    }catch(e){notify(e.message);documentButton.disabled=false}
  }
  const discard=create('button','Discard','bare')
  discard.onclick=cancel
  if(!bridge.faces()){
    panel.replaceChildren('Face matching is off in this build. ',documentButton,discard)
    return
  }
  try{
    draft=await bridge.photo(file,video)
    if(!frame.isConnected)return cancel()
    if(draft.token)panel.dataset.token=draft.token
    if(!draft.faces.length){
      panel.replaceChildren(video?'No faces found in '+draft.sampled+' sampled frames. ':'No faces detected. ',documentButton,discard)
      return
    }
  }catch(e){
    panel.replaceChildren(e.message+' ',documentButton,discard)
    return
  }
  const people=snapshot.people
  const options=create('datalist','')
  options.id='people-'+draft.token
  const labels=contactLabels(people)
  const contacts=new Map(people.map(p=>[labels.get(p.id),p]))
  for(const name of contacts.keys())options.append(new Option(name,name))
  panel.replaceChildren(create('strong',video?'Check the people in '+draft.sampled+' sampled frames':'Check each face'),create('p',draft.references+' contacts have local face references. Clear any incorrect suggestions. Leave unknown people blank.'),options)
  const fields=draft.faces.map((face,i)=>{
    const line=create('label','','faceTag')
    const image=create('img','')
    image.alt='Face '+(i+1)
    image.src='data:image/jpeg;base64,'+face.jpeg
    const who=people.find(p=>p.id===face.contact)
    const info=create('span',who?'Suggested match':'Unknown face')
    if(video)info.append(create('small',' · '+face.appearances+(face.appearances===1?' frame':' frames')))
    const input=create('input','')
    input.setAttribute('list',options.id)
    input.placeholder='Search contacts'
    input.autocomplete='off'
    if(who)input.value=labels.get(who.id)
    info.append(input)
    line.append(image,info)
    panel.append(line)
    return input
  })
  const remember=create('input','')
  remember.type='checkbox'
  const choice=create('label','','captureChoice')
  choice.append(remember,'Remember confirmed faces on this Mac for future matches')
  const error=create('small','','factError')
  const save=create('button','Confirm people')
  save.onclick=async()=>{
    const controls=panel.querySelectorAll('input,button')
    try{
      const tags=fields.map(input=>{
        const name=input.value.trim()
        if(!name)return null
        const hits=people.filter(p=>p.name.toLowerCase()===name.toLowerCase())
        const self=people.find(p=>p.primarySelf)
        const mine=self&&(['me','myself','i'].includes(name.toLowerCase())||hits.some(p=>p.selfName))
        const person=contacts.get(name)||(mine?self:hits.length===1&&hits[0])
        if(!person)throw Error('Choose a saved contact from the list or leave the field blank.')
        return {id:person.id,name:person.name}
      })
      for(const control of controls)control.disabled=true
      const result=await bridge.savePhoto(draft.token,tags,remember.checked)
      const unique=[...new Map(tags.filter(Boolean).map(t=>[t.id,t])).values()]
      const names=unique.map(t=>t.name)
      if(video){
        const pairs=result.pairs===1?'1 possible connection.':result.pairs+' possible connections.'
        panel.replaceChildren(create('p',names.join(', ')+' appeared in this video. '+(result.count>1?pairs:'')))
      }else panel.replaceChildren(create('p',names.join(', ')+(result.count>1?' appeared together. This photo strengthens their connection on the map.':' identified in this photo.')))
      for(const tag of unique){
        const open=create('button',tag.name,'bare')
        open.onclick=()=>ask('Tell me about #'+tag.id)
        portrait(open,snapshot.people.find(p=>p.id===tag.id))
        panel.append(open)
      }
    }catch(e){
      error.textContent=e.message
      for(const control of controls)control.disabled=false
    }
  }
  panel.append(choice,create('small',video?'Everyone you confirm in this video gets a possible link. Sharing a frame adds more weight. The video is discarded.':'Confirmed faces fill missing profile photos. Existing photos stay unchanged. Shared photos suggest a closer connection. Friendship labels stay as you set them.'),error,save,discard,documentButton)
}
$('#attachment').onchange=async e=>{
  const files=Array.from(e.target.files)
  e.target.value=''
  await attachFiles(files)
}
const dropHint=$('#photoDrop')
const draggingFiles=e=>!$('#ask').hidden&&Array.from(e.dataTransfer?.types||[]).includes('Files')
function clearDropHint(){dropHint.hidden=true}
for(const event of ['dragenter','dragover']){
  window.addEventListener(event,e=>{
    if(!draggingFiles(e))return
    e.preventDefault()
    e.dataTransfer.dropEffect='copy'
    dropHint.hidden=false
  })
}
window.addEventListener('dragleave',e=>{if(!e.relatedTarget)clearDropHint()})
window.addEventListener('dragend',clearDropHint)
window.addEventListener('blur',clearDropHint)
window.addEventListener('drop',e=>{
  clearDropHint()
  if(!draggingFiles(e))return
  e.preventDefault()
  const files=Array.from(e.dataTransfer.files)
  if(!files.length||files.some(file=>!isExport(file)&&!isVideo(file)&&!/^image\/(jpeg|png|heic|heif)$/i.test(file.type)&&!(/\.(jpe?g|png|heic|heif)$/i.test(file.name)))){
    return notify('Drop JPEG, PNG, HEIC or HEIF photos, or an MP4, MOV, M4V, WebM, MKV or AVI video. You can also drop a supported export.')
  }
  attachFiles(files)
})
async function attachFiles(files){
  if(files.length>12)return notify('Choose up to 12 attachments at a time.')
  for(const file of files){
    try{
      if(isExport(file))await attachExport(file)
      else if(file.type.startsWith('audio/'))await voiceMessage(file)
      else await attachPhoto(file)
    }catch(err){notify('Not saved. '+err.message)}
  }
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
        if(snapshot&&transcript.length<=2000){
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
  if(!blob.size)throw Error('The recording is empty.')
  if(!connectedApp)return media('voice',blob)
  const item={id:crypto.randomUUID(),sent:Date.now(),blob}
  await transaction('voices',s=>s.add(item),true)
  displayClip(item)
  clips.get(item.id).el.scrollIntoView({block:'center'})
  navigator.storage?.persist?.().catch(()=>{})
  await resumeVoice()
}
let recorder
async function record(){
  if(recorder?.state==='recording')return recorder.stop()
  talk.disabled=true
  let stream
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true})
    const parts=[]
    const r=recorder=new MediaRecorder(stream)
    r.ondataavailable=e=>parts.push(e.data)
    r.onstop=async()=>{
      clearInterval(ticker)
      stream.getTracks().forEach(t=>t.stop())
      talk.classList.remove('recording')
      talk.querySelector('span').hidden=true
      talk.setAttribute('aria-label','Record voice message')
      talk.disabled=false
      const blob=new Blob(parts,{type:r.mimeType})
      try{await voiceMessage(blob)}
      catch(err){notify('Recording not saved. '+err.message)}
    }
    r.start(1000)
    const began=Date.now()
    const ticker=setInterval(()=>{
      const seconds=Math.floor((Date.now()-began)/1000)
      talk.querySelector('span').textContent='Stop '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
    },1000)
    talk.classList.add('recording')
    talk.querySelector('span').textContent='Stop 0:00'
    talk.querySelector('span').hidden=false
    talk.setAttribute('aria-label','Stop voice message')
  }catch{
    stream?.getTracks().forEach(t=>t.stop())
    notify('Microphone unavailable. Check your browser permissions.')
  }finally{talk.disabled=false}
}
talk.onclick=record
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
    bridge=workspace({ask,notify,replace,refresh,transaction,profiles:()=>snapshot,resumeVoice,showOnGraph})
    for(const clip of (await transaction('voices',s=>s.getAll())).sort((a,b)=>a.sent-b.sent))displayClip(clip)
    bridge.sync()
  }
  await navigator.serviceWorker.register('./sw.js')
  await navigator.serviceWorker.ready
  $('#ready').textContent='Offline ready'
} catch {$('#ready').textContent=db?'Offline unavailable':'Storage unavailable'}
