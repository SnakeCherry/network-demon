import {newProfile} from './new-profile.mjs'
const $=s=>document.querySelector(s)
let data, page='pending', busy=false
function add(parent,tag,text='',cls=''){
  const element=document.createElement(tag)
  element.className=cls
  element.textContent=text
  parent.append(element)
  return element
}
function describe(box,p){
  add(box,'h2',p.name+' · #'+p.id)
  for(const hash of p.photos||[]){
    const img=add(box,'img')
    img.loading='lazy'
    img.alt='Contact photo'
    img.src='image/'+hash
  }
}
function button(box,label,request,question,primary=false){
  const element=add(box,'button',label,primary?'primary':'')
  element.onclick=async()=>{
    if(busy)return
    if(question && !confirm(typeof question==='function'?question():question))return
    busy=true
    try{
      const response=await fetch('decision',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({...request,version:data.version})})
      if(!response.ok)throw Error((await response.json()).error)
      await load()
      if(window.parent!==window)window.parent.postMessage('saved',location.origin)
      $('#status').textContent='Decision saved · '+$('#status').textContent
    }catch(err){$('#status').textContent=err.message+' Reload to check the latest state.'}
    finally{busy=false}
  }
}
function identity(box,row){
  const pair=add(box,'div','','pair'),left=add(pair,'div'),right=add(pair,'div')
  add(left,'small',row.source.toUpperCase()+' · Import record')
  describe(left,row)
  if(row.original_name)add(left,'p','Original · '+row.original_name)
  for(const [kind,value] of row.facts)add(left,'div',kind+' · '+value)
  if(row.context_conflict)add(left,'p','The names in this chat disagree. Check the identity manually.')
  for(const [kind,name,day,model] of row.chat_clues||[]){
    add(left,'p',(kind==='self_name'?'They introduced themselves as ':'You addressed them as ')+
      '“'+name+'” on '+day+'.'+(model?' Mistral also identified this name.':''))
  }
  if(row.observations){
    if(row.activity)add(left,'p',`Messages on ${row.activity.days} distinct days · ${row.activity.first} – ${row.activity.last}`)
    if(!row.observations.length)add(left,'p','No two-way text available. Check the identity before linking.')
    for(const [kind,value,day,,state] of row.observations){
      add(left,'div',day+' · '+chatLabel(kind,value)+(state==='pending'?' (suggestion)':''))
    }
  }
  for(const v of row.education||[])add(left,'div','Education · '+v)
  for(const note of row.notes||[])add(left,'p',note)
  add(right,'small','Existing contacts · Evidence points, not probabilities')
  for(const c of row.candidates){
    const card=add(right,'article')
    describe(card,c)
    if(row.reason==='context'){
      add(card,'b',row.candidates.length===1?'Possible match from chat context':'One of '+row.candidates.length+' possible matches')
      if(c.signals.includes('different phone'))add(card,'p','This profile has a different saved number.')
    }else add(card,'b',c.score+'/100 · '+c.signals.join(', '))
    for(const [k,v] of Object.entries(c.fields))add(card,'div',k+' · '+v.join(', '))
    button(card,'Link to #'+c.id,{id:row.id,action:'link',contact:c.id},
      'Attach '+row.name+' to '+c.name+' (#'+c.id+')? Review differing values in Facts.',true)
  }
  const alt=add(right,'input')
  alt.setAttribute('list','choices')
  alt.placeholder='Find another contact by name or #ID'
  alt.setAttribute('aria-label','Other existing contact')
  const other=add(right,'div')
  alt.oninput=()=>{
    other.replaceChildren()
    const c=data.contacts.find(p=>p.name+' #'+p.id===alt.value || '#'+p.id===alt.value)
    if(c)button(other,'Link to #'+c.id,{id:row.id,action:'link',contact:c.id},'Confirm '+row.name+' belongs to '+c.name+' #'+c.id+'?')
  }
  const actions=add(left,'nav')
  add(actions,'button','Create separate profile').onclick=()=>newProfile(row,data.version,async key=>{
    await load()
    if(window.parent!==window)window.parent.postMessage('saved',location.origin)
    $('#status').textContent='Profile #'+key+' saved · '+$('#status').textContent
  })
  button(actions,'Skip',{id:row.id,action:'skip'},'Skip this record on future imports too?')
}
function profile(box,row){
  const details=add(box,'details')
  add(details,'summary','Evidence, history & possible connections')
  details.ontoggle=async()=>{
    if(!details.open||details.dataset.ready)return
    const response=await fetch('profile/'+row.id)
    if(!response.ok)return add(details,'p','Profile changed. Reload the page.')
    const p=await response.json()
    details.dataset.ready='yes'
    add(details,'b','Recorded facts')
    for(const fact of p.facts){
      const item=add(details,'article')
      add(item,'p',fact.kind+' · '+fact.value+' · '+fact.recorded+' · '+fact.source)
      const request={action:'edit-evidence',id:p.id,reference:fact}
      if(fact.source.startsWith('claim ')){
        button(item,'Revoke fact',request,'Withdraw this fact from '+p.name+'? Its source history remains.')
      }else if(!['introduction','interest'].includes(fact.kind)){
        const change={...request,replacement:fact.value}
        const input=add(item,'input')
        input.value=fact.value
        input.maxLength=240
        input.setAttribute('aria-label','Correct '+fact.kind)
        input.oninput=()=>{change.replacement=input.value.trim()}
        button(item,'Correct',change,()=> 'Update this fact for '+p.name+' to '+change.replacement+'?')
        button(item,'Remove',request,'Remove this observation for '+p.name+'?')
      }
    }
    if(p.history.length)add(details,'b','Changes by note date')
    for(const event of p.history){
      add(details,'p',event.day+' · Note '+event.note+' · '+event.facts.map(([kind,value])=>kind+' — '+value).join(', '))
    }
    if(p.connections.length){
      add(details,'b','Possible connections')
      add(details,'small','Shared evidence alone cannot establish acquaintance.')
    }
    for(const c of p.connections){
      add(details,'p',c.name+' #'+c.id)
      for(const s of c.shared)add(details,'small',s.group+' · '+s.value+
        (s.timing?' · dates '+s.timing:'')+' · '+s.sources.join(', '))
    }
  }
}
function checks(box,row){
  add(box,'h2',row.name+' · #'+row.id)
  const labels={gap:'Missing detail',age:'Check freshness',check:'Check history',conflict:'Conflicting evidence'}
  for(const s of row.suggestions){
    const card=add(box,'article','',s.reason)
    add(card,'small',labels[s.reason]+' · '+s.field)
    add(card,'b',s.question)
    for(const e of s.evidence)add(card,'p',e.kind+' · '+e.value+' · '+e.recorded+' · '+e.source)
    const req={id:row.id,fingerprint:s.fingerprint}
    const actions=add(card,'nav')
    if(s.reason==='gap'){
      const input=add(actions,'input')
      input.placeholder='Verified detail for '+row.name
      input.setAttribute('aria-label',s.question)
      input.maxLength=240
      const save={...req,action:'fill',value:''}
      input.oninput=()=>{save.value=input.value.trim()}
      button(actions,'Save detail',save,()=> 'Save “'+save.value+'” for '+row.name+'?',true)
    }
    button(actions,'Dismiss this check',{...req,action:'dismiss'},null)
  }
  profile(box,row)
}
function chatLabel(kind,value){
  const labels={
    shared_plan:'Did you make plans involving '+value+'? This won’t record that you went.',
    experience:'Did you do this together? '+value,
    shared_topic:'You both mentioned '+value,
    recurring:'Did '+value+' come up repeatedly? This won’t count as a personal interest.',
    relationship_event:'Does this describe your relationship? You '+value+'.'
  }
  return labels[kind]||kind+' · '+value
}
function chatOverview(main,rows){
  const named=rows.filter(r=>r.suggested)
  if(named.length){
    const box=add(main,'section')
    add(box,'h2','Check matching names together')
    add(box,'p','Select only the pairs you recognise. A shared name is a clue, not proof.')
    const request={action:'confirm-names',id:0,pairs:[]}
    for(const row of named){
      const person=row.candidates.find(c=>c.id===row.suggested)
      const label=add(box,'label')
      const input=add(label,'input')
      input.type='checkbox'
      input.onchange=()=>{
        request.pairs=request.pairs.filter(([id])=>id!==row.id)
        if(input.checked)request.pairs.push([row.id,person.id])
        apply.disabled=!request.pairs.length
      }
      add(label,'span',row.name+' → '+person.name+' (#'+person.id+')')
    }
    button(box,'Link selected names',request,()=> 'Link these '+request.pairs.length+' chats to the selected profiles?',true)
    const apply=box.lastElementChild
    apply.disabled=true
  }
  const unassigned=rows.filter(r=>r.unmatched_phone)
  if(unassigned.length){
    const box=add(main,'details')
    add(box,'summary','Unmatched numbers · '+unassigned.length+' · Link when recognised')
    for(const row of unassigned){
      const item=add(box,'details')
      const topics=row.observations.filter(o=>o[0]==='discussion').map(o=>o[1])
      add(item,'summary','WhatsApp •••• '+row.name.slice(-4)+' · '+(topics.join(', ')||'No topics yet'))
      item.ontoggle=()=>{
        if(item.open&&!item.querySelector('section'))identity(add(item,'section'),row)
      }
    }
  }
}
function render(){
  const main=$('main')
  main.replaceChildren()
  const q=$('#filter').value.trim().toLowerCase()
  for(const tab of document.querySelectorAll('body>nav button'))tab.setAttribute('aria-pressed',tab.id===page)
  let rows=data[page].filter(r=>[r,...(r.candidates||[])].some(c=>(c.name+' #'+c.id+' '+(r.source||'')).toLowerCase().includes(q)))
  if(page==='pending'){
    chatOverview(main,rows)
    rows=rows.filter(r=>!r.unmatched_phone)
  }
  $('#status').textContent=rows.length+' shown · '+data.pending.filter(r=>!r.unmatched_phone).length+' identities and '+data.claims.length+' facts awaiting review'
  let start=0
  function more(){
    const subset=rows.slice(start,start+25)
    start+=subset.length
    for(const r of subset){
      const box=add(main,'section')
      if(page==='pending')identity(box,r)
      else if(page==='insights')checks(box,r)
      else if(page==='contacts'){describe(box,r);profile(box,r)}
      else {
        add(box,'small',r.sources.length+' source(s) · Contact #'+r.contact)
        for(const ref of r.sources)add(box,'small',ref.source+' · '+ref.quote)
        add(box,'h2',r.name)
        add(box,'p',chatLabel(r.kind,r.value))
        if(r.differences.length)add(box,'p','Existing values · '+r.differences.join(', '))
        const actions=add(box,'nav')
        for(const action of ['accept','reject'])button(actions,action==='accept'?'Accept':'Reject',
          {action,id:r.id,contact:r.contact,confirm:r.differences.length>0},
          action+' this fact for '+r.name+'? '+(r.differences.length?'Existing values will remain.':''),action==='accept')
      }
    }
    if(start<rows.length){
      const next=add(main,'button','Show more')
      next.onclick=()=>{next.remove();more()}
    }
  }
  more()
}
async function load(){
  data=await (await fetch('data')).json()
  $('#trial').hidden=!data.trial
  $('#insights').textContent='Profile checks ('+data.insights.length+')'
  $('#choices').replaceChildren()
  for(const p of data.contacts)add($('#choices'),'option',p.name+' #'+p.id)
  render()
}
for(const tab of document.querySelectorAll('body>nav button'))tab.onclick=()=>{
  page=tab.id
  $('#filter').value=''
  if(data)render()
}
$('#filter').oninput=()=>{if(data)render()}
load().catch(()=>$('#status').textContent='Unable to read local records. Check that the review server is running.')
