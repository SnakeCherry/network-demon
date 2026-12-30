import {contactLabels} from './newprofile.mjs'

function add(parent,tag,text=''){
  const el=document.createElement(tag)
  el.textContent=text
  parent.append(el)
  return el
}

export function renderExport(box,preview,people,post,sync){
  const labels=contactLabels(people)
  const {token,findings}=preview
  add(box,'h3',preview.sources.join(', '))
  if(!findings.length){
    add(box,'p','No supported details found. Nothing saved.')
    return
  }
  add(box,'p','Check the names and evidence. Only selected items will be saved.')
  const rows=findings.map((item,index)=>{
    const section=add(box,'section')
    const header=add(section,'label')
    const checked=add(header,'input')
    checked.type='checkbox'
    header.append((item.date?' '+item.date+' · ':' ')+item.kind+' · '+item.names.join(', '))
    const selectors=item.options.map((options,i)=>{
      const select=add(section,'select')
      select.setAttribute('aria-label','Match '+item.names[i])
      if(options.length!==1)select.append(new Option('Choose a contact',''))
      for(const p of options)select.append(new Option(labels.get(p.id)||p.name,p.id))
      if(!options.length){
        checked.disabled=select.disabled=true
        add(section,'small','No match for '+item.names[i]+'. Add this contact in Chat and try again.')
      }
      return select
    })
    const field=add(section,'textarea')
    field.setAttribute('aria-label','Proposed '+item.kind)
    field.rows=3
    field.maxLength=1000
    field.value=item.value
    if(item.duplicate)add(section,'small','Already saved. Select to attach this source.')
    if(item.names.length>1)add(section,'small',item.linked?.length?'Some participants already have a saved connection.':'Possible connection through this memory. No friendship will be added.')
    if(item.followup)add(section,'p',item.followup)
    const source=add(section,'details')
    add(source,'summary',item.source+' · records '+item.rows.join(', '))
    add(source,'p',item.excerpt)
    const conflict=add(section,'label')
    const keep=add(conflict,'input')
    keep.type='checkbox'
    function compare(){
      const person=people.find(p=>p.id===Number(selectors[0].value))
      const known=item.compare?.[selectors[0].value]||item.previous||person?.entries.filter(e=>e.kind===item.kind).map(e=>e.value)||[]
      keep.checked=false
      conflict.hidden=!known.length||!['role','location','education','relationship','employer'].includes(item.kind)
      conflict.replaceChildren(keep,' Keep both on record. Existing details: '+known.join(', '))
    }
    compare()
    selectors[0].onchange=compare
    return ()=>checked.checked?{index,ids:selectors.map(s=>Number(s.value)),value:field.value.trim().replace(/\s+/g,' '),keepBoth:keep.checked}:null
  })
  const status=add(box,'p')
  status.setAttribute('role','status')
  const save=add(box,'button','Save selected')
  const cancel=add(box,'button','Discard')
  cancel.className='bare'
  cancel.onclick=async()=>{
    await post({action:'cancel-export',token})
    box.textContent='Discarded. Nothing saved.'
  }
  save.onclick=async()=>{
    const selected=rows.map(read=>read()).filter(Boolean)
    if(!selected.length||selected.some(r=>r.ids.includes(0)))return status.textContent='Select details and match each person first.'
    save.disabled=cancel.disabled=true
    try{
      const result=await post({action:'save-export',token,selected})
      box.textContent=result.saved+' saved · '+result.repeated+' already on file'
      await sync(true)
    }catch(e){status.textContent=e.message;save.disabled=cancel.disabled=false}
  }
}
