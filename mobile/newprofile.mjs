// Use the same editor in the standalone review page and inline Chat matches.
export function newProfile(row,version,onSaved){
  const dialog=document.createElement('dialog')
  dialog.className='newProfile'
  dialog.setAttribute('aria-label','Create separate profile')
  const form=document.createElement('form')
  dialog.append(form)
  function field(tag,text){
    const el=document.createElement(tag)
    el.textContent=text
    form.append(el)
    return el
  }
  field('h2','Create separate profile')
  field('p','Import '+row.name+' from '+row.source+' into a new profile.')
  const name=field('input','')
  name.setAttribute('aria-label','Name')
  name.placeholder='Name'
  name.value=row.unnamed||/^\+?[\d ()-]+$/.test(row.name)?'':row.name
  name.required=true
  name.maxLength=160
  const note=field('textarea','')
  note.setAttribute('aria-label','About this person')
  note.placeholder='How you met, their role, things to remember…'
  note.rows=4
  note.maxLength=500
  const error=field('small','')
  error.setAttribute('role','alert')
  const save=field('button','Save profile')
  save.className='primary'
  const cancel=field('button','Cancel')
  cancel.type='button'
  cancel.onclick=()=>dialog.close()
  dialog.oncancel=e=>{if(save.disabled)e.preventDefault()}
  dialog.onclose=()=>dialog.remove()
  form.onsubmit=async e=>{
    e.preventDefault()
    if(save.disabled)return
    save.disabled=cancel.disabled=true
    let result
    try{
      const response=await fetch('decision',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({action:'new',id:row.id,version,profile:{name:name.value,note:note.value}})})
      result=await response.json()
      if(!response.ok)throw Error(result.error||'Could not save this profile.')
    }catch(err){
      error.textContent=err.message
      save.disabled=cancel.disabled=false
      return
    }
    dialog.close()
    await onSaved(result.contact)
  }
  document.body.append(dialog)
  dialog.showModal()
  name.focus()
  name.select()
}

export function contactLabels(people){
  const counts=new Map(), labels=new Map(), used=new Set()
  for(const p of people)counts.set(p.name,(counts.get(p.name)||0)+1)
  for(const p of people){
    const clue=counts.get(p.name)>1 && (p.clues?.[0]||p.entries?.find(e=>['employer','education','email','phone'].includes(e.kind))?.value)
    const base=clue?p.name+' · '+clue:p.name
    let label=base, i=1
    if((!clue&&counts.get(p.name)>1)||used.has(label)||(label!==p.name&&counts.has(label))){
      do {label=base+' · Profile '+i++} while(used.has(label)||counts.has(label))
    }
    labels.set(p.id,label)
    used.add(label)
  }
  return labels
}
