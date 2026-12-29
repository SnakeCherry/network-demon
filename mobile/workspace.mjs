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
function normal(s){return s.trim().toLowerCase().replace(/\s+/g,' ')}
export function draw(people,ask,focus){
  const input=$('#centre'), list=$('#matches'), root=$('#diagram')
  const groups={affiliation:'Work',former:'Work',employer:'Work',education:'Education',specialism:'Expertise',discussion:'Discussed',met:'Met',likes:'Interest'}
  const byName=new Map()
  for(const p of people){
    const n=normal(p.name)
    byName.set(n,byName.has(n)?null:p.id)
  }
  function render(p){
    root.replaceChildren()
    if(!p)return add(root,'p','Load profiles in Files to start exploring.')
    const keys=new Map(), names=new Set()
    for(const e of p.entries){
      if(groups[e.kind])keys.set(groups[e.kind]+normal(e.value),e.value)
      if(e.kind==='connection')names.add(byName.get(normal(e.value)))
    }
    const links=[]
    for(const other of people){
      if(other.id===p.id)continue
      const reasons=new Set()
      let direct=names.has(other.id)
      for(const e of other.entries){
        if(e.kind==='connection' && byName.get(normal(e.value))===p.id)direct=true
        const group=groups[e.kind],value=keys.get(group+normal(e.value))
        if(group && value)reasons.add(group+' · '+value)
      }
      if(direct||reasons.size)links.push({other,direct,reasons:[...(direct?['Named connection']:[]),...reasons]})
    }
    links.sort((a,b)=>Number(b.direct)-Number(a.direct)||b.reasons.length-a.reasons.length)
    add(root,'h2',p.name+' · '+links.length+' links')
    add(root,'p','Shared contexts alone do not establish acquaintance. Select a person to move through the network.')
    const canvas=add(root,'canvas'),ctx=canvas.getContext('2d')
    canvas.width=1000;canvas.height=820
    const nodes=[{x:500,y:410,p},...links.slice(0,8).map(({other,direct},i)=>{
      const a=i*2*Math.PI/Math.min(links.length,8)-Math.PI/2
      return {x:500+334*Math.cos(a),y:410+305*Math.sin(a),p:other,direct}
    })]
    for(const n of nodes.slice(1)){
      ctx.beginPath();ctx.moveTo(500,410);ctx.lineTo(n.x,n.y)
      ctx.setLineDash(n.direct?[]:[10,10]);ctx.strokeStyle=n.direct?'#256a59':'#a4b8a2';ctx.lineWidth=5;ctx.stroke()
    }
    for(const n of nodes){
      ctx.fillStyle=n.p===p?'#143e38':n.direct?'#337460':'#dfedda'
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
    const match=people.filter(p=>normal(p.name+' #'+p.id).includes(normal(input.value)))
    for(const p of match.slice(0,5))button(list,p.name,()=>render(p))
    if(!match.length)add(list,'p','No matching people.')
  }
  input.value='';input.oninput()
  render(people.find(p=>p.id===focus)||people[0])
}

export function workspace({notify,navigate,replace,refresh,transaction,profiles,resumeVoice}){
  const banner=$('#connection'), frame=$('#reviewFrame'),queue=$('#queue')
  let online=false, syncing=null, session=crypto.randomUUID(), pending=false
  for(const sel of ['#connection','#reviewTab','#bridge'])$(sel).hidden=false
  $('#forget').closest('article').hidden=true
  $('#transfer').textContent='Each capture stays here until your Mac confirms receipt. You can also export a private backup.'
  $('#welcome h2').textContent='Start with your contacts'
  $('#welcome button').textContent='Preview an import'
  const quick=button($('#welcome'),'Capture a meeting',()=>navigate('capture'))
  quick.className='bare'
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
      for(const p of profiles().people)add(s,'option',p.name+' #'+p.id).value=p.id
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
        if(d.candidates?.length)add(card,'p','Possible matches · '+d.candidates.map(p=>p.name+' #'+p.id).join(', '))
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
      const ids=await transaction('items',s=>s.getAllKeys())
      for(const id of ids){
        const item=await transaction('items',s=>s.get(id))
        if(!item)continue
        const receipt=await upload(JSON.stringify({format:'nd-outbox-1',items:[item]}),'outbox')
        if(receipt.queued+receipt.repeated!==1)throw Error('Missing receipt')
        await transaction('items',s=>s.delete(id),true)
      }
      if(ids.length)info=await request('state')
      const changed=JSON.stringify(profiles()?.people)!==JSON.stringify(info.profiles.people)
      if(changed)await replace(info.profiles,true)
      resumeVoice()
      setup.hidden=!info.desktop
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
      if(announce)notify('Received by Mac. Open Review to process.')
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
    $('#importFile').multiple=batch
    $('#importFile').value=''
    $('#preview').textContent=batch?'Stage for review':$('#source').value==='outbox'?'Import outbox':'Preview import'
    $('#report').replaceChildren()
  }
  $('#importFile').onchange=()=>$('#report').replaceChildren()
  $('#preview').onclick=async()=>{
    const file=$('#importFile').files[0],source=$('#source').value,report=$('#report')
    if(!file)return notify('Choose an export first.')
    report.textContent='Reading file…'
    try{
      if(source==='whatsapp-batch'){
        const files=[...$('#importFile').files]
        const context=$('#batchContext').value.trim()
        if(!confirm('Stage '+files.length+' chat archives for identity review'+(context?' with context “'+context+'”':'')+'?')){report.textContent='';return}
        const model=$('#chatModel').value
        let current=0
        const counts={linked:0,pending:0,repeated:0,sparse:0,deep_suggestions:0},failed=[]
        for(const item of files){
          report.textContent='Reading chat '+(++current)+' of '+files.length+(model==='mistral'?' with Mistral 12B…':model==='gemma'?' with Gemma…':'…')
          try{
            const result=await request('upload',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Source':source,'X-Chat-Model':model,'X-Context':encodeURIComponent(context)},body:item})
            for(const key in counts)counts[key]+=result[key]||0
          }catch(e){failed.push(item.name+' · '+e.message)}
        }
        report.textContent=counts.linked+' linked · '+counts.pending+' to review · '+counts.repeated+' already seen · '+counts.sparse+' without two-way text.'+(model==='mistral'?' '+counts.deep_suggestions+' deep suggestions.':'')+' Open Review → Identities and search WhatsApp.'+'\n'+failed.join('\n')
        return
      }
      const data=await upload(file,source)
      if(source==='whatsapp'){
        report.replaceChildren()
        add(report,'p',data.author+' · '+data.messages+' messages. Verify this is the other person. Dates use month/day/year.')
        const select=add(report,'select')
        select.setAttribute('aria-label','Match chat to profile')
        add(select,'option','Choose profile').value=''
        for(const p of [...profiles().people].sort((a,b)=>a.name.localeCompare(b.name))){
          add(select,'option',p.name+' · #'+p.id).value=p.id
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
              if(!confirm('Confirm '+data.author+' is '+name+'?'))return
              e.target.disabled=true
              try{
                await upload(file,key,preview.confirmation)
                report.textContent='Saved. Check Review for suggested interests.'
                await sync()
              }catch(err){report.textContent=err.message}
            })
          }catch(err){detail.textContent=err.message}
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
          await upload(file,source,data.confirmation)
          report.textContent='Imported. Use Review for unresolved records.'
          await sync()
        }catch(err){report.textContent=err.message}
      })
    }catch(e){report.textContent=e.message}
  }
  window.addEventListener('online',()=>sync())
  setInterval(()=>{if(!document.hidden&&!pending&&!syncing&&$('#reviewPage').hidden&&!online)sync()},30000)
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!pending&&$('#reviewPage').hidden)sync()})
  window.addEventListener('message',e=>{if(e.source===frame.contentWindow&&e.origin===location.origin&&e.data==='saved')sync()})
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
  return {sync,review,transcribe:blob=>upload(blob,'chat-voice'),async remember(data){
    const result=await post({...data,action:'remember'})
    await sync()
    return result
  },async checkWork(data){
    const result=await post({...data,action:'check-work'})
    await sync()
    return result
  },reset(){session=crypto.randomUUID()},async ask(q){
    const review=q.trim().toLowerCase().replace(/[?.!]+$/,'')
    const matches=/^(who needs matching|which chats need matching|who needs identifying|show unmatched chats)$/.test(review)
    if(matches||/^(what did you learn|what have you learned|what needs review|show suggestions)( from whatsapp)?$/.test(review)){
      try{return await chatReview(matches)}catch{return {rows:[],message:'Reconnect to your Mac to review suggestions.'}}
    }
    if(!online)return null
    q=q.replace(/#(\d+)\b/g,'$1')
    try{
      const result=await post({action:'ask',session,question:q})
      return {rows:result.rows||[],subject:result.subject,
        method:result.trace.models.length?'Possible matches based on related wording.':'',message:result.rows?.length?'':result.answer}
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
