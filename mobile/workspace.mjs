import {newProfile,contactLabels} from './newprofile.mjs'
import {projectPairs,pairKey} from './relations.mjs'
export const connectedApp=/^\/nd-[\w-]+\/$/.test(location.pathname)
const $=s=>document.querySelector(s)
function add(parent,tag,text=''){
  const el=document.createElement(tag)
  el.textContent=text
  parent.append(el)
  return el
}
function button(parent,text,fn){
  const b=add(parent,'button',text)
  b.onclick=fn
  return b
}
export function portrait(node,person){
  if(!person)return
  if(person.selfName) add(node,'small','You · '+person.selfName)
  if(!connectedApp||!person.avatar||!/^[a-f0-9]{64}$/.test(person.avatar))return
  const img=document.createElement('img')
  img.alt=''
  img.className='contactPortrait'
  img.loading='lazy'
  img.onerror=()=>img.remove()
  img.src='image/'+person.avatar
  node.prepend(img)
}
export function identityLine(parent,person){
  const line=add(parent,'div')
  line.className='identityLine'
  add(line,'strong',person.name)
  portrait(line,person)
  if(person.clues?.length){
    const contact=person.clues.filter(v=>v.includes('…@')||v.startsWith('••••'))
    const context=person.clues.filter(v=>!contact.includes(v))
    if(context.length)add(line,'small',context.slice(0,3).join(' · '))
    if(contact.length)add(line,'small',contact.join(' · '))
  }
  return line
}
function normal(s){return s.trim().toLowerCase().replace(/\s+/g,' ')}
export function draw(people,ask,focus,pairEditor,network={},target){
  const input=$('#centre'), list=$('#matches'), root=$('#diagram')
  const groups={affiliation:'Work',former:'Work',employer:'Work',education:'Education',specialism:'Expertise',discussion:'Discussed',met:'Met',likes:'Interest'}
  const pairs=projectPairs(people,network)
  function render(p){
    root.replaceChildren()
    if(!p)return add(root,'p','Load profiles in Files to start exploring.')
    root.dataset.focus=p.id
    const keys=new Map()
    for(const e of p.entries){
      if(groups[e.kind])keys.set(groups[e.kind]+normal(e.value),e.value)
    }
    const links=[]
    for(const other of people){
      if(other.id===p.id)continue
      const reasons=new Set()
      const pair=pairs.get(pairKey(p.id,other.id))
      if(pair?.evidence)reasons.add(pair.evidence)
      for(const e of other.entries){
        const group=groups[e.kind],value=keys.get(group+normal(e.value))
        if(group && value)reasons.add(group+' · '+value)
      }
      if(pair||($('#showContexts').checked&&reasons.size))links.push({other,pair,direct:pair?.direct,
        weight:other.id===target?20:pair?.score||0,reasons:[pair?.title||'Shared context only',...reasons]})
    }
    links.sort((a,b)=>b.weight-a.weight||Number(b.direct)-Number(a.direct)||b.reasons.length-a.reasons.length)
    $('#showContexts').onchange=()=>render(p)
    portrait(add(root,'h2',p.name),p)
    pairEditor?.(root,p)
    add(root,'p',links.length?'Rose shows dating. Green shows personal links. Blue dashes show shared media. Grey dots mark past relationships.':'No direct links recorded yet.')
    if(!links.length){
      button(root,'Open profile',()=>{ $('nav [data-page=ask]').click();ask('Tell me about #'+p.id) })
      return
    }
    const canvas=add(root,'canvas'),ctx=canvas.getContext('2d')
    canvas.width=1000;canvas.height=820
    const nodes=[{x:500,y:410,p},...links.slice(0,8).map(({other,direct,pair},i)=>{
      const a=i*2*Math.PI/Math.min(links.length,8)-Math.PI/2
      return {x:500+334*Math.cos(a),y:410+305*Math.sin(a),p:other,direct,pair}
    })]
    for(const n of nodes.slice(1)){
      ctx.beginPath();ctx.moveTo(500,410);ctx.lineTo(n.x,n.y)
      ctx.setLineDash(n.pair?.dash.map(d=>2*d)||[10,10]);ctx.strokeStyle=n.pair?.color||'#a4b8a2';ctx.lineWidth=(n.pair?.width||1)*2.6;ctx.stroke()
    }
    for(const n of nodes){
      ctx.fillStyle=n.p===p?'#143e38':n.direct?n.pair.color:'#dfedda'
      ctx.beginPath();ctx.roundRect(n.x-148,n.y-45,296,90,36);ctx.fill()
      ctx.fillStyle=n.p===p||n.direct?'white':'#143e38';ctx.font='bold 32px system-ui';ctx.textAlign='center'
      ctx.fillText(n.p.name,n.x,n.y+10,268)
    }
    canvas.onclick=e=>{
      const r=canvas.getBoundingClientRect(),scale=Math.min(r.width/1000,r.height/820)
      const x=(e.clientX-r.left-r.width/2)/scale+500,y=(e.clientY-r.top-r.height/2)/scale+410
      const hit=nodes.find(n=>Math.abs(x-n.x)<148&&Math.abs(y-n.y)<45)
      if(hit)render(hit.p)
    }
    button(root,'Open profile',()=>{ $('nav [data-page=ask]').click();ask('Tell me about #'+p.id) })
    let offset=0
    function more(){
      for(const link of links.slice(offset,offset+30)){
        const el=button(root,link.other.name,()=>{render(link.other);root.scrollIntoView()})
        portrait(el,link.other)
        el.className='result'
        add(el,'small',link.reasons.join(' • '))
      }
      offset+=30
      if(offset<links.length)button(root,'Show more',e=>{e.target.remove();more()})
    }
    more()
  }
  input.oninput=()=>{
    list.replaceChildren()
    const match=people.filter(p=>normal(p.name).includes(normal(input.value)))
    for(const p of match.slice(0,5))portrait(button(list,p.name,()=>render(p)),p)
    if(!match.length)add(list,'p','No matching people.')
  }
  input.value='';input.oninput()
  render(people.find(p=>p.id===focus)||people[0])
}

export function workspace({ask,notify,replace,refresh,transaction,profiles,resumeVoice,showOnGraph}){
  const banner=$('#connection'), frame=$('#reviewFrame'),queue=$('#queue')
  let network={}
  let faces=false, online=false, syncing=null, session=crypto.randomUUID(), pending=false
  for(const sel of ['#connection','#reviewTab','#bridge'])$(sel).hidden=false
  $('#forget').closest('article').hidden=true
  $('#transfer').textContent='Each capture stays here until your Mac confirms receipt. You can also export a private backup.'
  $('#welcome h2').textContent='Start with your contacts'
  $('#welcome button').textContent='Preview an import'
  const setup=add($('#welcome'),'small','To connect your phone, open Files → Enable phone on the Mac.')
  setup.style.marginTop='16px'
  $('#welcome p').textContent='Preview a contact export from Apple, Google, Samsung or LinkedIn before adding it to your Mac.'
  function state(text,offline=false){
    banner.className=offline?'offline':''
    banner.textContent=text
    $('#syncState').textContent=text
  }
  async function request(path,options={}){
    const response=await fetch(path,{cache:'no-store',...options})
    if(!response.ok)throw Error((await response.json().catch(()=>({}))).error||'Mac unavailable')
    return response.json()
  }
  let cleanupVersion=''
  function highlights(parent,person){
    const panel=add(parent,'details')
    panel.className='conversationEvidence'
    add(panel,'summary','Conversation highlights')
    const content=add(panel,'div')
    let loaded=false
    panel.ontoggle=async()=>{
      if(!panel.open||loaded)return
      loaded=true
      content.textContent='Checking saved conversations…'
      try{
        const result=await request('insights/'+person.id)
        content.replaceChildren()
        if(result.name!==person.name)throw Error('Profile changed. Reopen this contact.')
        if(result.missing)add(content,'small',result.missing+' original files unavailable or changed.')
        if(!result.archives){
          add(content,'p','No verified conversations available. Check Files and Review.')
          return
        }
        if(result.topics.length)add(content,'strong','Topics · '+result.topics.join(' · '))
        add(content,'small','Summarise locally and queue new profile details for review.')
        const analyse=add(content,'button','Summarise linked chats')
        const brief=add(content,'div')
        analyse.onclick=async()=>{
          analyse.disabled=true
          brief.textContent='Reading verified messages locally. Long conversations can take several minutes.'
          try{
            const data=await post({action:'context-brief',id:person.id,name:person.name})
            brief.replaceChildren()
            add(brief,'small',data.count+' attributed messages · AI suggestions only. Check the quotes before acting.')
            if(data.proposed)add(brief,'strong',data.proposed+' new profile suggestions in Review.')
            if(!data.items.length)add(brief,'p','No supported summary found.')
            for(const item of data.items){
              const card=add(brief,'article')
              add(card,'strong',item.kind)
              add(card,'p',item.text)
              const sources=add(card,'details')
              add(sources,'summary','Check evidence ('+item.evidence.length+')')
              for(const e of item.evidence){
                add(sources,'small',[e.speaker==='You'?'You':person.name,e.day,e.source+' #'+e.receipt,
                  (e.source==='LinkedIn'?'Message ':'Line ')+e.line].filter(Boolean).join(' · '))
                add(sources,'p',e.quote)
              }
            }
          }catch(e){brief.textContent=e.message}
          finally{analyse.disabled=false}
        }
        add(content,'small','Excerpts from linked chats. A promise may already be complete. Check the source before following up.')
        if(!result.items.length){
          add(content,'p','No clear statements with a verified speaker found.')
          return
        }
        const filter=add(content,'select')
        filter.setAttribute('aria-label','Filter conversation highlights')
        filter.add(new Option('All highlights',''))
        for(const [kind,count] of Object.entries(result.counts))filter.add(new Option(kind+' · '+count,kind))
        const list=add(content,'div')
        filter.onchange=()=>{
          list.replaceChildren()
          for(const item of result.items){
            if(filter.value&&item.kind!==filter.value)continue
            const entry=add(list,'article')
            add(entry,'strong',item.kind+' · '+(item.speaker==='You'?'You':person.name))
            add(entry,'p',item.quote)
            add(entry,'small',[item.day,item.source+' #'+item.receipt,
              (item.source==='LinkedIn'?'Message ':'Line ')+item.line].filter(Boolean).join(' · '))
          }
        }
        filter.onchange()
      }catch(e){loaded=false;content.textContent=e.message}
    }
  }
  async function importProgress(){
    const box=$('#importProgress')
    if(!online||setup.hidden||!$('#reviewPage').hidden||$('#files').hidden)return
    try{
      const runs=await request('import-progress')
      box.replaceChildren()
      box.hidden=!Object.keys(runs).length
      add(box,'h2','Live contact imports')
      for(const [service,r] of Object.entries(runs)){
        const row=add(box,'article')
        add(row,'strong',service+' · '+r.state)
        add(row,'small','Updated '+new Date(r.updated*1000).toLocaleString())
        add(row,'p',Object.entries({Saved:r.saved,Resumed:r.resumed,Linked:r.linked,Review:r.pending,
          Duplicates:r.duplicates,Groups:r.groups,Failed:r.failed,Archived:r.archived})
          .map(([label,count])=>label+' '+(count||0)).join(' · '))
        if(r.state==='Interrupted')add(row,'small','Run the exporter again to resume verified files.')
      }
    }catch{box.hidden=true}
  }
  setInterval(()=>{if(!document.hidden)importProgress()},3000)
  function renderCleanup(rows){
    const box=$('#cleanup')
    box.hidden=!rows
    if(!rows)return
    const version=rows.map(r=>r.stamp).join(',')+'!'
    if(cleanupVersion===version)return
    cleanupVersion=version
    box.replaceChildren()
    add(box,'summary','Possible non-person contacts · '+rows.length)
    if(!rows.length){add(box,'p','No more suggestions. New imports are checked automatically.');return}
    add(box,'p','Check the reasons before deleting. Keep dismisses a suggestion until its details change.')
    const selected=new Map()
    const controls=add(box,'div')
    controls.className='cleanupActions'
    const list=add(box,'div')
    const checks=[]
    const toggle=button(controls,'Select all',()=>{
      const checked=selected.size!==rows.length
      for(const check of checks){check.checked=checked;check.onchange()}
    })
    const keep=button(controls,'Keep selected',()=>decide('cleanup-keep'))
    const remove=button(controls,'Delete selected',()=>decide('cleanup-delete'))
    remove.className='removeSelected'
    const progress=add(controls,'small')
    function update(){
      toggle.textContent=selected.size===rows.length?'Clear selection':'Select all'
      keep.disabled=remove.disabled=!selected.size
      progress.textContent=selected.size+' selected'
    }
    let caution=false
    for(const row of rows){
      if(!caution&&row.context.length){
        add(list,'h3','Check these carefully')
        caution=true
      }
      const label=add(list,'label')
      const check=add(label,'input')
      check.type='checkbox'
      check.setAttribute('aria-label',row.name)
      checks.push(check)
      check.onchange=()=>{
        if(check.checked)selected.set(row.id,row)
        else selected.delete(row.id)
        update()
      }
      const info=add(label,'span')
      add(info,'strong',row.name)
      add(info,'small',row.reasons.join(' · '))
      if(row.context.length)add(info,'em',row.context.join(' · '))
      add(info,'small',[...row.sources,...row.details].join(' · '))
    }
    update()
    async function decide(action){
      const choice=[...selected.values()]
      if(!choice.length)return
      if(action==='cleanup-delete'){
        const names=choice.slice(0,12).map(r=>'• '+r.name).join('\n')
        const rest=choice.length>12?'\n… and '+(choice.length-12)+' more':''
        if(!confirm('Move '+choice.length+' to Deleted contacts?\n\n'+names+rest+'\n\nRestore them from Files. Your original address book stays unchanged.'))return
      }
      for(const el of box.querySelectorAll('button,input'))el.disabled=true
      try{
        const result=await post({action,selected:choice.map(({id,stamp})=>({id,stamp}))})
        await sync(true)
        if(bin.open)refreshBin()
        if(!frame.hidden)frame.src='review'
        notify(result.count+(action==='cleanup-delete'?' moved to Deleted contacts':' kept'))
      }catch(error){
        for(const el of box.querySelectorAll('button,input'))el.disabled=false
        update()
        notify(error.message)
      }
    }
  }
  const bin=$('#deletedContacts')
  async function refreshBin(){
    const list=$('#deletedList')
    list.replaceChildren()
    try{
      const removed=await post({action:'deleted-contacts'})
      if(!removed.length)add(list,'p','No deleted contacts.')
      for(const p of removed){
        const row=add(list,'div')
        add(row,'span',p.name+' · '+p.deleted_at.slice(0,10))
        button(row,'Restore',async e=>{
          e.target.disabled=true
          try{
            await post({action:'restore-contact',id:p.id,expected:p.name})
            await sync(true)
            await refreshBin()
            notify('Restored '+p.name)
          }catch(error){notify(error.message);e.target.disabled=false}
        })
      }
    }catch(error){add(list,'p',error.message)}
  }
  bin.ontoggle=()=>{if(bin.open)refreshBin()}
  async function deleteContact(person,frame,trigger,menu){
    if(!confirm('Move '+person.name+' to Deleted contacts? Their history and links will be kept for restoration in Files.'))return
    trigger.disabled=true
    try{
      await post({action:'delete-contact',id:person.id,expected:person.name})
      menu?.close()
      if(frame){frame.replaceChildren();add(frame,'p','Contact moved to Files → Deleted contacts.')}
      await sync(true)
      if(bin.open)refreshBin()
      notify('Moved to Deleted contacts')
    }catch(error){
      trigger.disabled=false
      if(menu?.open)menu.querySelector('[role=alert]').textContent=error.message
      else notify(error.message)
    }
  }
  function manage(person,frame){
    const menu=document.createElement('dialog')
    menu.className='managePerson'
    const form=add(menu,'form')
    add(form,'h2','Edit contact')
    const label=add(form,'label','Name')
    const name=add(label,'input')
    name.value=person.name
    name.maxLength=160
    name.required=true
    const status=add(form,'p')
    status.setAttribute('role','alert')
    const save=add(form,'button','Save name')
    const cancel=button(form,'Cancel',()=>menu.close())
    cancel.type='button'
    cancel.className='bare'
    const remove=button(form,'Delete contact',()=>deleteContact(person,frame,remove,menu))
    remove.type='button'
    remove.className='bare danger'
    async function apply(action){
      for(const b of form.querySelectorAll('button'))b.disabled=true
      try{
        await post({action,id:person.id,expected:person.name,newName:name.value})
        await sync(true)
        menu.close()
        if(bin.open)refreshBin()
        notify('Name saved')
        if(frame){frame.remove();await ask('Tell me about #'+person.id)}
      }catch(error){
        status.textContent=error.message
        for(const b of form.querySelectorAll('button'))b.disabled=false
      }
    }
    form.onsubmit=e=>{e.preventDefault();apply('rename-contact')}
    menu.onclose=()=>menu.remove()
    document.body.append(menu)
    menu.showModal()
    name.select()
  }
  function pairEditor(root,p,target,updated){
    if(!online||setup.hidden)return
    const reviewed=network
    const box=add(root,'details')
    add(box,'summary','Edit relationship')
    const form=add(box,'form')
    const other=add(form,'input')
    other.placeholder='Find another person'
    other.setAttribute('aria-label','Find another person')
    const options=add(form,'datalist')
    options.id='pair-'+crypto.randomUUID()
    other.setAttribute('list',options.id)
    const labels=contactLabels(profiles().people)
    const choices=new Map()
    const level=add(form,'select')
    level.setAttribute('aria-label','How do they know each other?')
    const action=add(form,'button','Save relationship')
    const status=add(form,'small')
    for(const q of profiles().people){
      if(q.id===p.id)continue
      const label=labels.get(q.id)
      choices.set(label,q.id)
      options.append(new Option(label,label))
    }
    function change(){
      const id=choices.get(other.value)
      const link=p.entries.find(e=>e.target===id&&e.weight)
      level.replaceChildren(new Option('How do they know each other?',''))
      const pair=reviewed.statuses?.find(s=>s.left===Math.min(id,p.id)&&s.right===Math.max(id,p.id))
      for(const name of ['Acquaintances','Friends','Close friends','Dating','No longer dating','No longer friends',
        ...(link?['Remove link']:[]),...(pair?.dating?['Clear dating status']:[]),...(pair?.friendship?['Clear friendship history marker']:[])])
        level.append(new Option(name,name))
      level.value=link?.label||pair?.friendship||pair?.dating||''
      status.textContent=[link?.label,pair?.dating,pair?.friendship].filter(Boolean).join(' · ')
    }
    for(const link of p.entries.filter(e=>!target&&e.weight&&e.target)){
      const edit=button(box,'Edit '+link.value+' · '+link.label,()=>{
        other.value=labels.get(link.target)||''
        change()
        level.focus()
      })
      edit.className='bare'
    }
    other.oninput=change
    if(target){
      other.value=labels.get(target)||''
      other.readOnly=true
    }
    change()
    level.required=true
    form.onsubmit=async e=>{
      e.preventDefault()
      const right=choices.get(other.value)
      if(!right){status.textContent='Select a person from the list.';return}
      action.disabled=true
      try{
        if(!confirm(p.name+' and '+other.value+' · '+level.value+'?'))return
        await post({action:'pair',left:p.id,right,label:level.value,revision:reviewed.revisions?.[pairKey(p.id,right)]||''})
        await sync(true)
        if(updated)await updated()
        notify(level.value==='Remove link'?'Link removed':'Relationship saved')
      }catch(error){status.textContent=error.message}
      finally{action.disabled=false}
    }
  }
  const phoneBox=$('#newPhone'),phoneForm=$('#phoneForm'),number=$('#phoneNumber'),pick=$('#phonePick')
  phoneBox.ontoggle=async()=>{
    if(!phoneBox.open)return
    try{
      const choices=await post({action:'unlinked-phones'})
      pick.replaceChildren(new Option('Or select an unlinked WhatsApp number',''))
      for(const c of choices)pick.append(new Option(c.number,c.receipt))
      pick.hidden=!choices.length
      number.readOnly=false
    }catch(error){notify(error.message)}
  }
  pick.onchange=()=>{
    number.readOnly=!!pick.value
    number.value=pick.value?pick.selectedOptions[0].textContent:''
    $('#phoneName').focus()
  }
  phoneForm.onsubmit=async e=>{
    e.preventDefault()
    const submit=phoneForm.querySelector('button')
    submit.disabled=true
    try{
      const saved=await post({action:'add-phone',name:$('#phoneName').value,number:number.value,receipt:Number(pick.value)||null})
      await sync(true)
      phoneForm.reset()
      phoneBox.open=false
      $('#phoneError').textContent=''
      draw(profiles().people,ask,saved.id,pairEditor,network)
      notify('Contact saved')
    }catch(error){$('#phoneError').textContent=error.message}
    finally{submit.disabled=false}
  }
  const post=data=>request('action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  const upload=(body,source,confirmation='')=>request('upload',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Source':source,'X-Preview':confirmation},body})
  async function perform(data,question){
    if(question&&!confirm(question))return
    if(pending)return
    pending=true
    state('Processing on Mac…')
    try{
      await post(data)
      await sync()
      if(online)frame.src='review'
    }catch(e){notify(e.message);state('Action incomplete · '+e.message,true)}
    finally{pending=false}
  }
  function renderQueue(info){
    queue.replaceChildren()
    if(network.archives?.length){
      const archives=add(queue,'details')
      add(archives,'summary','WhatsApp · group and unassigned chats ('+network.archives.length+')')
      add(archives,'p','Saved separately because the speakers could not be assigned to one contact.')
      for(const row of network.archives){
        const link=add(add(archives,'p'),'a',row.title+' · '+row.created.slice(0,10))
        link.href='archive/'+row.digest
        link.download=row.digest+'.zip'
      }
    }
    const {waiting,notes,pictures}=info
    add(queue,'h2','Inbox · '+(waiting.length+notes.length+pictures.length))
    if(waiting.length){
      add(queue,'p',waiting.length+' waiting · Text model '+(info.text?'available':'missing')+' · Speech '+(info.speech?'available':'missing'))
      button(queue,'Process inbox',()=>perform({action:'process'}))
      for(const w of waiting.filter(w=>w.state==='failed')){
        const card=add(queue,'article')
        add(card,'p',w.kind+' #'+w.id+' · '+w.error)
        button(card,'Retry',async()=>{await perform({action:'retry',id:w.id});await perform({action:'process'})})
      }
    }
    function select(card,placeholder){
      const s=add(card,'select')
      add(s,'option',placeholder).value=''
      const labels=contactLabels(profiles().people)
      for(const p of profiles().people)add(s,'option',labels.get(p.id)).value=p.id
      return s
    }
    for(const task of info.tasks){
      const card=add(queue,'article')
      add(card,'h2',(task.kind==='remind'?'Reminder':'Local task')+' · '+task.name)
      add(card,'small',[task.kind,task.state,task.due].filter(Boolean).join(' · '))
      add(card,'p',task.body)
      if(task.kind==='remind')button(card,'Mark done',()=>perform({action:'finish-reminder',id:task.id},'Complete this reminder?'))
      if(task.kind==='draft')add(card,'small','Local only · Automatic delivery is disabled')
    }
    for(const row of notes){
      const card=add(queue,'article'),d=row.data
      add(card,'h2',d.name||'Review note')
      add(card,'p',row.body)
      add(card,'small','Proposed actions · '+d.actions.join(', '))
      const detail=add(card,'details')
      add(detail,'summary','Inspect proposed facts')
      add(detail,'p',JSON.stringify(d,null,2))
      if(d.clarify)add(card,'p',(d.questions||[]).join(' ')+' Record a clearer note to continue.')
      else{
        if(d.candidates?.length)add(card,'p','Possible matches · '+d.candidates.map(p=>p.name).join(', '))
        const target=!row.contact&&d.actions.length===1&&d.actions[0]==='save'&&!d.stop?select(card,'Choose a contact or create new'):null
        button(card,'Approve',()=>perform({action:'accept',id:row.id,contact:Number(target?.value)||null,new:!!target&&!target.value},
          target&&!target.value?'Create a new contact for '+d.name+'?':'Approve these local actions for '+(target?.selectedOptions[0]?.textContent||d.name)+'?'))
      }
      button(card,'Reject',()=>perform({action:'reject',id:row.id},'Reject this proposal?'))
    }
    for(const row of pictures){
      const card=add(queue,'article')
      add(card,'h2','Image #'+row.id)
      add(card,'p',row.text)
      const choice=select(card,'Verify a name in the image')
      button(card,'Attach',()=>choice.value?perform({action:'attach',id:row.id,contact:Number(choice.value)},'Attach to '+choice.selectedOptions[0].textContent+'?'):notify('Select a person first.'))
      button(card,'Reject',()=>perform({action:'reject-image',id:row.id},'Reject image?'))
    }
  }
  async function exchange(announce){
    state('Checking Mac…')
    try{
      let info=await request('state',{signal:AbortSignal.timeout(10000)})
      online=true
      faces=!!info.faces
      const ids=await transaction('items',s=>s.getAllKeys())
      for(const id of ids){
        const item=await transaction('items',s=>s.get(id))
        if(!item)continue
        const receipt=await upload(JSON.stringify({format:'nd-outbox-1',items:[item]}),'outbox')
        if(receipt.queued+receipt.repeated!==1)throw Error('Missing receipt')
        await transaction('items',s=>s.delete(id),true)
      }
      if(ids.length)info=await request('state')
      const changed=JSON.stringify(profiles()?.people)!==JSON.stringify(info.profiles.people)||
        JSON.stringify(network)!==JSON.stringify(info.network)
      // Desktop-only decisions stay out of IndexedDB, exported files and phone snapshots.
      network=info.network||{}
      const firstDesktop=setup.hidden!==!info.desktop
      setup.hidden=!info.desktop
      importProgress()
      $('#chatActions').hidden=!info.desktop
      bin.hidden=!info.desktop
      renderCleanup(info.cleanup)
      if(changed||firstDesktop)await replace(info.profiles,true)
      else $('#filterPeople').oninput?.()
      resumeVoice()
      phoneBox.hidden=!info.desktop
      $('#source option[value="sent-mail"]').hidden=!info.desktop
      $('#source option[value="whatsapp"]').hidden=!info.desktop
      $('#source option[value="linkedin-context"]').hidden=!info.desktop
      $('#source option[value="whatsapp-batch"]').hidden=!info.desktop
      const gaps=$('#gaps')
      gaps.hidden=!info.gaps?.length
      if(!gaps.hidden && (changed || !gaps.childElementCount)){
        gaps.replaceChildren()
        add(gaps,'h2','Profile gaps')
        add(gaps,'p','Evidence may be historical. Multiple values can reflect changes over time.')
        for(const label of ['Employer','Role','Expertise']){
          const detail=add(gaps,'details')
          const rows=info.gaps
          add(detail,'summary',label+' · '+rows.filter(r=>r[label]==='missing').length+' missing')
          add(detail,'p',rows.map(r=>r.name+' — '+r[label]).join('\n')).style.whiteSpace='pre-line'
        }
      }
      $('#ledger').textContent=info.trial?'Saved review · Mac':'Live contacts · Mac'
      renderQueue(info.queue)
      const n=info.queue.waiting.length
      state((info.trial?'Saved review':'Connected')+' · '+info.profiles.people.length+(info.profiles.people.length===1?' person':' people')+(n?' · '+n+' awaiting processing':''))
      if(announce&&ids.length&&n)notify('Received by Mac. Open Review to process.')
      if(info.desktop && $('#pairing').hidden)pairing(post)
    }catch(e){
      online=false
      frame.hidden=true
      state('Sync paused · '+e.message+' · Unsent items stay on device.',true)
    }finally{await refresh()}
  }
  async function sync(announce=false){
    if(syncing){
      await syncing
      if(!announce)return
    }
    syncing=exchange(announce)
    try{await syncing}finally{syncing=null}
  }
  async function review(){
    await sync()
    frame.hidden=!online
    if(online)frame.src='review'
    else queue.textContent='Open the Mac app to review saved changes.'
  }
  $('#reloadReview').onclick=review
  $('#syncNow').onclick=()=>sync()
  $('#snapshot').onclick=()=>{
    if(!profiles())return notify('Sync profiles first.')
    const url=URL.createObjectURL(new Blob([JSON.stringify(profiles())],{type:'application/json'}))
    Object.assign(document.createElement('a'),{href:url,download:'nd-profiles-'+Date.now()+'.json'}).click()
    setTimeout(()=>URL.revokeObjectURL(url),60000)
  }
  $('#source').onchange=()=>{
    const batch=$('#source').value==='whatsapp-batch'
    $('#batchContext').hidden=!batch
    $('#modelOption').hidden=!batch
    const mail=$('#source').value==='sent-mail'
    $('#mailHelp').hidden=!mail
    $('#mailFolder').value=''
    $('#importFile').accept=mail?'':'.vcf,.csv,.zip,.json'
    $('#importFile').multiple=batch
    $('#importFile').value=''
    $('#preview').textContent=batch?'Stage for review':$('#source').value==='outbox'?'Import outbox':'Preview import'
    $('#report').replaceChildren()
  }
  $('#importFile').onchange=()=>{$('#mailFolder').value='';$('#report').replaceChildren()}
  $('#mailFolder').onchange=()=>{$('#importFile').value='';$('#report').replaceChildren()}
  function recapReport(counts){
    return [counts.archive_failed&&"Original ZIP unavailable. Reimport to retry message search.",counts.memories&&counts.memories+' conversation summaries saved.',
      counts.recap_existing&&counts.recap_existing+' existing recaps preserved.',
      counts.recap_empty&&counts.recap_empty+' chats without supported details.',
      counts.recap_skipped&&counts.recap_skipped+' skipped.',
      counts.recap_failed&&counts.recap_failed+' chats saved without summaries. Check the local Mistral installation and reimport to retry.'
    ].filter(Boolean).join(' ')
  }
  $('#preview').onclick=()=>previewImport($('#source').value,$('#report'),$('#importFile').files[0])
  async function previewImport(source,report,file,chat=false){
    if(!chat&&source==='sent-mail'&&$('#mailFolder').files.length){
      const boxes=[...$('#mailFolder').files].filter(f=>f.name==='mbox'||/\.mbox$/i.test(f.name))
      if(boxes.length!==1||/\.partial/i.test(boxes[0].webkitRelativePath))return notify('Choose one finished Sent Items export folder.')
      file=boxes[0]
    }
    if(!file)return notify('Choose an export first.')
    report.textContent='Reading file…'
    try{
      if(source==='whatsapp-batch'){
        const files=[...$('#importFile').files]
        const context=$('#batchContext').value.trim()
        if(!confirm('Stage '+files.length+' chat archives for identity review'+(context?' with context “'+context+'”':'')+'? Original ZIPs are kept locally for message search.')){report.textContent='';return}
        const model=$('#chatModel').value
        let current=0
        const counts={linked:0,pending:0,repeated:0,sparse:0,deep_suggestions:0,memories:0,archive_failed:0,recap_existing:0,recap_empty:0,recap_failed:0,recap_skipped:0},failed=[]
        for(const item of files){
          report.textContent='Reading chat '+(++current)+' of '+files.length+(model==='mistral'?' with Mistral 12B…':model==='off'?'…':' · summarising locally…')
          try{
            const result=await request('upload',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Source':source,'X-Chat-Model':model,'X-Context':encodeURIComponent(context)},body:item})
            for(const key in counts)counts[key]+=result[key]||0
            if(result.recap_failed)failed.push(item.name+' · retry summary')
          }catch(e){failed.push(item.name+' · '+e.message)}
        }
        report.textContent=counts.linked+' linked · '+counts.pending+' to review · '+counts.repeated+' already seen · '+counts.sparse+' without two-way text.'+(model==='mistral'?' '+counts.deep_suggestions+' deep suggestions.':'')+' '+recapReport(counts)+' Open Review → Identities and search WhatsApp.'+'\n'+failed.join('\n')
        return
      }
      const data=await upload(file,source)
      if(source==='whatsapp'){
        report.replaceChildren()
        add(report,'p',data.author+' · '+data.messages+' messages. Verify this is the other person. Dates use month/day/year.')
        const select=add(report,'select')
        select.setAttribute('aria-label','Match chat to profile')
        add(select,'option','Choose profile').value=''
        const labels=contactLabels(profiles().people)
        for(const p of [...profiles().people].sort((a,b)=>a.name.localeCompare(b.name))){
          add(select,'option',labels.get(p.id)).value=p.id
        }
        const detail=add(report,'div')
        select.onchange=async()=>{
          detail.replaceChildren()
          if(!select.value)return
          const key='whatsapp-'+select.value
          const name=select.selectedOptions[0].textContent
          try{
            const preview=await upload(file,key)
            if(key!=='whatsapp-'+select.value)return
            for(const row of preview.summary)add(detail,'p',row)
            add(detail,'p',Object.entries(preview.counts).map(([k,v])=>k+' '+v).join(' · ')||'No supported facts found')
            button(detail,'Apply to '+name,async e=>{
              if(!confirm('Confirm '+data.author+' is '+name+'? The original ZIP is kept locally for message search.'))return
              e.target.disabled=true
              try{
                e.target.textContent='Summarising locally…'
                const saved=await upload(file,key,preview.confirmation)
                report.textContent='Saved. '+recapReport(saved)+' Check Review for suggested interests.'
                await sync()
              }catch(err){report.textContent=err.message}
            })
          }catch(err){detail.textContent=err.message}
        }
        if(chat){
          const matches=profiles().people.filter(p=>normal(p.name)===normal(data.author))
          if(matches.length===1){select.value=matches[0].id;await select.onchange()}
        }
        return
      }
      if(source==='outbox'){
        report.textContent=data.queued+' queued · '+data.repeated+' repeated'
        await sync();return
      }
      report.replaceChildren()
      add(report,'p',file.name+'\n'+Object.entries(data.counts).map(([k,v])=>k.replaceAll('_',' ')+' · '+v).join('\n'))
      add(report,'small',source==='linkedin-context'?'Match exact profile links. Save invitation direction, two-way exchange dates and topic labels only.':data.awaiting_review+' identities would await review. No changes saved yet.')
      button(report,'Apply import',async e=>{
        if(!confirm('Import the previewed contacts into this Mac workspace?'))return
        e.target.disabled=true
        try{
          if(source==='sent-mail')report.textContent='Importing and checking email summaries with local Mistral. Keep this window open. Large batches can take several minutes.'
          const saved=await upload(file,source,data.confirmation)
          if(source==='sent-mail'){
            const c=saved.counts
            report.textContent=(c.create||0)+' new contacts · '+(c.match||0)+' linked · '+(c.updated||0)+' updated · '+c.summarised_messages+(c.summarised_messages===1?' message':' messages')+' summarised · '+c.originals_saved+' new emails indexed. Unresolved identities stay in Review.'+
              (c.analysis_failed?' '+c.analysis_failed+' could not be analysed. Check local Mistral and import this file again to retry.':'')
          }else report.textContent='Imported. Use Review for unresolved records.'
          await sync()
        }catch(err){report.textContent=err.message}
      })
    }catch(e){report.textContent=e.message}
  }
  window.addEventListener('online',()=>sync())
  setInterval(()=>{if(!document.hidden&&!pending&&!syncing&&$('#reviewPage').hidden&&!online)sync()},30000)
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!pending&&$('#reviewPage').hidden)sync()})
  window.addEventListener('message',e=>{if(e.source===frame.contentWindow&&e.origin===location.origin&&e.data==='saved')sync()})
  async function recap(container,person,editor){
    if(!online||setup.hidden)return
    let items
    try{items=await request('recap/'+person.id)}catch{return}
    if(!items.length)return
    add(container,'h3','From your WhatsApp conversations')
    add(container,'small','AI summaries · Check the original chat for exact wording.')
    const more=document.createElement('details')
    add(more,'summary','Earlier conversations')
    for(const [i,item] of items.entries()){
      const parent=i<7?container:more
      const day=new Date(item.day+'T00:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})
      if(editor)parent.append(editor(item,day))
      else add(add(parent,'p',item.summary),'small',day+' · Chat '+item.archive+' · Line '+item.line)
    }
    if(items.length>7)container.append(more)
    const questions=items.map(m=>m.question).filter(Boolean).slice(0,2)
    if(questions.length){
      add(container,'h3','Things you could ask')
      for(const q of questions)add(container,'p',q)
    }
  }
  function separate(container,row,version){
    button(container,'Create separate profile',()=>newProfile(row,version,async key=>{
      container.textContent='Profile saved.'
      await sync()
      await ask('Tell me about #'+key)
    }))
  }
  async function profileMatches(container,person,refreshProfile){
    if(!online||setup.hidden)return
    let data
    try{data=await request('data')}catch{return}
    const rows=data.pending.filter(r=>r.candidates.some(c=>c.id===person.id))
      .sort((a,b)=>Number(b.source==='whatsapp')-Number(a.source==='whatsapp'))
    if(!rows.length)return
    add(container,'strong',rows.length===1?'Possible match':rows.length+' possible matches')
    for(const row of rows){
      const block=add(container,'div')
      const source=({whatsapp:'WhatsApp',linkedin:'LinkedIn',samsung:'Samsung',apple:'Apple',google:'Google'})[row.source]||row.source
      const candidate=row.candidates.find(c=>c.id===person.id)
      add(block,'p','Is “'+row.name+'” from '+source+' the same person as '+person.name+'?')
      const facts=row.facts.filter(([k])=>['phone','email','website','connected_on'].includes(k)).map(([k,v])=>k==='connected_on'?'Connected '+v:v)
      if(row.activity)facts.push('Last message '+row.activity.last)
      if(row.source==='whatsapp'&&!row.activity)facts.push('No conversation details extracted')
      if(row.candidates.length>1)facts.push(row.candidates.length+' possible people')
      facts.push(...candidate.signals.filter(s=>s.startsWith('different ')))
      if(facts.length)add(block,'small',facts.join(' · '))
      button(block,'Link to '+person.name,async()=>{
        for(const b of container.querySelectorAll('button'))b.disabled=true
        try{
          await request('decision',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({action:'link',contact:person.id,id:row.id,version:data.version})})
        }catch(e){container.textContent=e.message+' Reopen this profile to check the latest matches.';return}
        container.textContent='Linked '+source+' record.'
        await sync()
        await refreshProfile()
      })
      separate(block,row,data.version)
      button(block,'Not now',()=>{block.remove();if(!container.querySelector('button'))container.replaceChildren()
        else container.firstChild.textContent='Possible matches'})
    }
  }
  async function chatReview(matches){
    if(!online||setup.hidden)return {rows:[],message:'Open this conversation on your Mac to check WhatsApp suggestions.'}
    const data=await request('data')
    const rows=matches?data.pending.filter(r=>r.source==='whatsapp'):
      data.claims.filter(c=>c.sources.some(s=>s.source==='import:whatsapp'))
    const choices=matches?rows.filter(r=>r.candidates.length).sort((a,b)=>Number(!a.chat_clues?.length)-Number(!b.chat_clues?.length)):rows
    const summary=matches?rows.length+(rows.length===1?' WhatsApp chat still needs a name. ':' WhatsApp chats still need a name. ')+choices.length+(choices.length===1?' has a possible match.':' have possible matches.'):
      rows.length?'I found '+rows.length+' WhatsApp suggestions for people you’ve identified.':'There are no WhatsApp suggestions waiting for identified people.'
    if(!choices.length)return {rows:[],message:summary}
    function show(container,i=0){
      container.replaceChildren()
      if(!choices[i])return
      const r=choices[i]
      const controls=add(container,'div')
      function option(label,action,contact){
        button(controls,label,async()=>{
          for(const b of controls.querySelectorAll('button'))b.disabled=true
          try{
            await request('decision',{method:'POST',headers:{'Content-Type':'application/json'},
              body:JSON.stringify({action,contact,id:r.id,version:data.version,confirm:!!r.differences?.length})})
            container.textContent=action==='link'?'Chat linked.':action==='accept'?'Saved to the profile.':'Suggestion dismissed.'
            await sync()
            button(container,'Next',async()=>{try{const next=await chatReview(matches);if(next.render)next.render(container);else container.textContent=next.message}catch{container.textContent='Ask again after reconnecting.'}})
          }catch(e){container.textContent=e.message+' Ask again for the latest suggestions.'}
        })
      }
      if(matches){
        const hint=r.chat_clues?.[0]
        const label=r.name.startsWith('+')?'the number ending in '+r.name.slice(-4):r.name
        add(container,'p',hint?(hint[0]==='self_name'?'They introduced themselves as ':'You addressed them as ')+'“'+hint[1]+'” on '+hint[2]+'.':'Check the name before linking.')
        add(container,'p','Who is '+label+'?')
        separate(controls,r,data.version)
        for(const c of r.candidates)option('Link to '+c.name+(c.signals.includes('different phone')?' (different number)':''),'link',c.id)
      }else{
        const verbs={likes:'enjoys',past_interest:'used to enjoy',employer:'worked at',former:'previously worked at',specialism:'specialises in',role:'had the role of',discussion:'mentioned',recurring:'repeatedly mentioned',shared_plan:'discussed plans with you for',experience:'joined you for'}
        add(container,'p','Did I get this right? '+r.name+' '+(verbs[r.kind]||r.kind.replaceAll('_',' ')+' —')+' '+r.value+'.')
        add(container,'small','WhatsApp · '+r.created.slice(0,10)+(r.differences.length?' · Also on record: '+r.differences.join(', '):''))
        option('Save','accept',r.contact)
        option('Dismiss','reject',r.contact)
      }
      if(i+1<choices.length)button(controls,'Next',()=>show(container,i+1))
      container.append(controls)
    }
    return {rows:[],message:summary,render:show}
  }
  function identityReview(draft,request){
    const people=draft.rename||draft.choices
    const title=people.length>1?'Which person do you mean?':'Check this contact before renaming'
    return {rows:[],message:title,render:box=>{
      const error=add(box,'small')
      error.setAttribute('role','alert')
      for(const person of people){
        const card=add(box,'section')
        card.className='identityChoice'
        identityLine(card,person)
        if(!person.clues.length)add(card,'small','No other identifying details saved.')
        if(person.duplicate)add(card,'small','Another contact already has this name. The profiles will stay separate.')
        let name
        if(draft.rename){
          name=add(card,'input')
          name.setAttribute('aria-label','New full name')
          name.value=person.replacement
          name.maxLength=160
        }
        const label=draft.rename?'Save name':draft.read?'Show details':'Use this contact'
        button(card,label,async()=>{
          for(const b of box.querySelectorAll('button'))b.disabled=true
          try{
            if(draft.rename){
              const newName=name.value.trim()
              await post({action:'rename-contact',id:person.id,expected:person.name,newName})
              box.replaceChildren('Renamed '+person.name+' to '+newName+'.')
              await sync(true)
              await ask('Tell me about #'+person.id)
            }else if(draft.read){
              box.replaceChildren('Selected '+person.name)
              await ask(person.question)
            }else{
              const choices={...request.choices,[draft.ambiguous]:{id:person.id,name:person.name}}
              box.replaceChildren('Selected '+person.name)
              await ask(request.text,null,null,true,choices,request.focus)
            }
          }catch(e){
            error.textContent=e.message
            for(const b of box.querySelectorAll('button'))b.disabled=false
          }
        })
        if(!draft.read)button(card,'View profile',()=>ask('Tell me about #'+person.id))
      }
      button(box,'Cancel',()=>box.replaceChildren('Cancelled. Nothing saved.'))
    }}
  }
  function captureReview(draft){
    const current=session
    return {rows:[],message:draft.linkedin?'Check your LinkedIn recap':'Review before saving',render:box=>{
      let recap
      const levels={}
      const checks=draft.changes.map((change,index)=>{
        const line=add(box,'label')
        line.className='captureChoice'
        const input=add(line,'input')
        input.type='checkbox'
        input.checked=!change.inferred
        const info=add(line,'span')
        add(info,'strong',change.label+(change.inferred?' · Suggested':''))
        if(change.before)add(info,'small','Previously · '+change.before.people.join(', ')+' — '+change.before.value)
        if(change.context)add(info,'small',(change.context.kind==='met'?'Where you met':'Shared school')+' · '+change.context.place)
        if(draft.linkedin){
          recap=add(info,'textarea')
          recap.setAttribute('aria-label','LinkedIn recap')
          recap.maxLength=1000
          recap.rows=5
          recap.value=change.value
          recap.oninput=()=>{input.checked=true}
          add(info,'small','Edit the summary if needed. Only the selected recap will be saved.')
        }else if(change.levels){
          add(info,'div',change.people.join(', '))
          if(change.replaces)add(info,'small','Replaces the earlier profile note “'+change.replaces+'”.')
          const select=add(info,'select')
          select.setAttribute('aria-label','Relationship status')
          if(change.value==='No longer friends')add(info,'small','Keep shared memories. Stop suggesting this friendship, including from future photos.')
          if(change.value==='No longer dating')add(info,'small','Any friendship stays on file.')
          for(const level of change.levels)select.add(new Option(level,level))
          select.value=change.value
          select.onchange=()=>{levels[index]=select.value;input.checked=true}
        }else add(info,'div',change.people.join(', ')+' — '+change.value)
        return input
      })
      const error=add(box,'small')
      const actions=add(box,'div')
      const save=button(actions,'Save selected',async()=>{
        const selected=checks.flatMap((c,i)=>c.checked?[i]:[])
        if(!selected.length){error.textContent='Select at least one change.';return}
        for(const control of box.querySelectorAll('button,input,select'))control.disabled=true
        try{
          const result=await post({action:'save-capture',session:current,token:draft.token,selected,levels,recap:recap?.value.replace(/\s+/g,' ').trim()})
          const frame=box.closest('article')
          frame?.querySelectorAll('.identityLine small').forEach(clue=>clue.remove())
          const heading=frame?.querySelector(':scope > p')
          if(heading)heading.textContent='Saved'
          box.replaceChildren()
          for(const i of selected){
            const change=draft.changes[i]
            if(change.levels)continue
            const value=recap?.value.trim()||change.value
            add(box,'p',change.label+' · '+value)
          }
          await sync(true)
          const shown=new Set()
          for(const {left,right,label} of result.links||[]){
            const names=[left,right].map(id=>profiles().people.find(p=>p.id===id)?.name)
            if(!names.every(Boolean))continue
            add(box,'p',names.join(' and ')+' · '+label)
            const key=pairKey(left,right)
            if(!shown.has(key))button(box,'Show on graph',()=>showOnGraph(left,right))
            shown.add(key)
          }
        }catch(e){
          error.textContent=e.message
          for(const control of box.querySelectorAll('button,input,select'))control.disabled=false
        }
      })
      button(actions,'Cancel',()=>{
        post({action:'cancel-capture',session:current,token:draft.token}).catch(()=>{})
        box.replaceChildren('Cancelled')
      })
    }}
  }
  async function previewExport(file,box){
    const preview=await request('upload',{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream',
      'X-Source':'inspect-export','X-Filename':encodeURIComponent(file.name)}})
    if(!box.isConnected)return
    box.replaceChildren()
    if(preview.native){
      for(const [source,label] of preview.native){
        add(box,'h3',label)
        const report=add(box,'div')
        await previewImport(source,report,file,true)
      }
      return
    }
    const {renderExport}=await import('./export.mjs')
    renderExport(box,preview,profiles().people,post,sync)
  }
  async function reviewPaste(text,box){
    const result=await post({action:'attribute-paste',text})
    if(result.ordinary)return false
    const {renderConversation}=await import('./export.mjs')
    box.replaceChildren()
    await renderConversation(box,result,profiles().people,post,sync,text)
    return true
  }
  return {highlights,network:()=>network,reviewPaste,previewExport,manage,deleteContact,pairEditor,faces:()=>faces,desktop:()=>online&&!setup.hidden,sync,review,recap,profileMatches,transcribe:blob=>upload(blob,'chat-voice'),
  matchMeeting:name=>post({action:'encounter-matches',name}),
  brief:target=>post({action:'brief',...target}),
  talkingPoint:id=>post({action:'talking-point',id}),
  async saveMeeting(entry){
    const result=await post({...entry,action:'save-encounter'})
    await sync(true)
    return result
  },async changeDetail(data){
    await post({...data,action:'change-detail'})
    await sync()
  },async detail(data){
    await post({...data,action:'detail'})
    await sync()
  },async remember(data){
    const result=await post({...data,action:'remember'})
    await sync()
    return result
  },async confirmLink(id,claim,target){
    await post({action:'confirm-link',id,claim,target:target.id,expected:target.name})
    await sync(true)
  },async checkWork(data){
    const result=await post({...data,action:'check-work'})
    await sync()
    return result
  },photo:(file,video)=>upload(file,video?'video-faces':'photo-faces'),
  cancelPhoto:token=>post({action:'cancel-photo',token}),
  async contactChange(change){await post(change);await sync(true)},
  async savePhoto(token,tags,remember){
    const saved=await post({action:'save-photo',token,tags,remember,useIcons:true})
    await sync(true)
    return saved
  },reset(){
    const previous=session
    session=crypto.randomUUID()
    if(online&&!setup.hidden)post({action:'cancel-capture',session:previous}).catch(()=>{})
  },async ask(q,text,focus,choices){
    let unavailable=false,identities=[]
    const request={action:'interpret',session,text,focus,choices}
    if(text&&online){
      try{
        const draft=await post(request)
        if(request.session!==session){
          if(draft.token)post({action:'cancel-capture',session:request.session,token:draft.token}).catch(()=>{})
          return null
        }
        if(draft.rename||draft.choices)return identityReview(draft,request)
        identities=draft.identities||[]
        if(draft.rows)return draft
        if(draft.token)return {...captureReview(draft),identities:identities.map(p=>({...p,clues:p.clues?.filter(c=>c.includes('…@')||c.startsWith('••••'))}))}
        if(draft.tool==='review'||draft.tool==='unmatched')return await chatReview(draft.tool==='unmatched')
        if(draft.tool)return draft
        if(draft.question)q=draft.question
        if(draft.message)return {rows:[],message:draft.message,identities}
        unavailable=draft.unavailable
      }catch(e){return {rows:[],message:'Nothing saved. '+e.message}}
    }
    if(!online)return null
    q=q.replace(/#(\d+)\b/g,'$1')
    try{
      const result=await post({action:'ask',session,question:q,choices})
      if(result.choices)return identityReview(result,request)
      if(!identities.length)identities=result.identities||[]
      const method=unavailable?'Local interpretation unavailable · searched only, nothing saved':result.trace.planner==='unavailable'?'Local model unavailable · using saved evidence':
        result.trace.rewritten?'Local model · matched to saved evidence':result.trace.models.includes('MiniLM')?'Possible matches based on related wording.':''
      if(result.trace.route==='network search')return {...result,identities,network:true,method,message:result.answer}
      return {rows:result.rows||[],identities,related:result.related,subject:result.subject,
        method,message:result.rows?.length?'':result.answer}
    }catch(e){
      if(e instanceof TypeError){online=false;state('Offline · using saved profiles',true);return null}
      return {rows:[],message:e.message}
    }
  }}
}

async function pairing(post){
  const pane=$('#pairing')
  pane.hidden=false
  async function control(action){
    if(action==='phone-usb'&&!confirm('Open your private network on the authorised USB phone? Chrome will keep an offline copy.'))return
    if(action==='phone-on'&&!confirm('Allow access over your private Tailscale network? Anyone on it with the private link can read and change this workspace until access stops.'))return
    pane.textContent='Checking phone access…'
    let info={}
    try{info=await post({action});pane.replaceChildren()}
    catch(e){pane.textContent=e.message}
    add(pane,'h2','Connect your phone')
    if(info.usb){
      add(pane,'p','Opened in Android Chrome. Wait for Offline ready. After unplugging, reconnect by USB here to sync. Wireless and USB copies are separate.')
      button(pane,'Reconnect USB',()=>control('phone-usb'))
      button(pane,'Stop phone access',()=>control('phone-off'))
    }else if(info.url){
      add(pane,'p','Scan on your phone while connected to Tailscale. Add the page to your Home Screen and wait for Offline ready. Keep this link private.')
      const qr=add(pane,'img')
      qr.alt='Private phone link'
      qr.src='qr'
      add(pane,'p',info.url)
      button(pane,'Stop phone access',()=>control('phone-off'))
    }else{
      add(pane,'p','Connect both devices to Tailscale. Access stops when you quit the Mac app. Re-enable it after relaunching.')
      button(pane,'Open Tailscale',()=>control('open-tailscale'))
      button(pane,'Enable phone',()=>control('phone-on'))
      button(pane,'Connect Android by USB',()=>control('phone-usb'))
    }
  }
  await control('phone-status')
}
