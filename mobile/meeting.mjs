// A short inline review which also works for a person with no phone or email.
function add(parent,tag,text='',cls=''){
  const node=Object.assign(document.createElement(tag),{textContent:text,className:cls})
  parent.append(node)
  return node
}
export function meeting(box,entry,{bridge,identityLine,open,again,phone,saved}){
  const form=add(box,'form','','meeting')
  add(form,'h3',entry.name?'Check this introduction':'Who did you meet?')
  const fields=add(form,'div','','meetingFields')
  function field(title,key,placeholder,maxLength,wide=false){
    const label=add(fields,'label',title,wide?'wide':'')
    const el=add(label,wide?'textarea':'input')
    el.maxLength=maxLength
    el.placeholder=placeholder
    el.value=entry[key]||''
    el.autocomplete='off'
    if(wide)el.rows=2
    return el
  }
  const name=field('Name','name','Full name, if known',160)
  name.required=true
  const event=field('Event or place','event','Where you met',180)
  const matches=add(fields,'div','','wide meetingMatches')
  const topic=field('What you talked about','topic','A detail worth remembering',500,true)
  const followup=field('Follow up','followup','What you want to ask or send',380,true)
  const status=add(form,'small')
  status.setAttribute('role','status')
  const actions=add(form,'div','','meetingActions')
  const save=add(actions,'button','Save meeting')
  const cancel=add(actions,'button','Cancel','bare')
  cancel.type='button'
  cancel.onclick=()=>box.replaceChildren('Cancelled. Nothing saved.')
  if(phone){
    const button=add(actions,'button','Add by phone','bare')
    button.type='button'
    button.onclick=()=>phone(name.value)
  }
  let selection,reviewed,checkedName='',timer,version=0
  const select=(person,button)=>{
    selection=person
    matches.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b===button)))
    save.disabled=false
    save.textContent=person?'Save to '+person.name:'Create contact'
  }
  async function match(){
    const request=++version
    save.disabled=true
    checkedName=''
    selection=undefined
    matches.replaceChildren()
    const input=name.value.trim()
    if(!input)return
    status.textContent='Checking your contacts…'
    try{
      const {people,total}=await bridge.matchMeeting(input)
      if(request!==version||!box.isConnected)return
      status.textContent=''
      checkedName=input
      reviewed=people.map(({id,name})=>({id,name}))
      if(!total){select(null);return}
      add(matches,'small',total>people.length?'Enter a fuller name to narrow the matches.':'Is this someone you already know?')
      for(const person of people){
        const choice=add(matches,'button','','meetingMatch')
        choice.type='button'
        choice.setAttribute('aria-pressed','false')
        identityLine(choice,person)
        choice.onclick=()=>select(person,choice)
        if(person.id===entry.id&&input===entry.name)select(person,choice)
      }
      if(people.length===total){
        const create=add(matches,'button','Create a separate contact','bare')
        create.type='button'
        create.onclick=()=>select(null,create)
      }
    }catch(e){if(request===version)status.textContent=e.message}
  }
  name.oninput=()=>{
    version++
    clearTimeout(timer)
    save.disabled=true
    status.textContent=''
    matches.replaceChildren()
    timer=setTimeout(match,220)
  }
  form.onsubmit=async e=>{
    e.preventDefault()
    if(save.disabled||selection===undefined||checkedName!==name.value.trim())return
    const data={name:checkedName,event:event.value.trim(),topic:topic.value.trim(),followup:followup.value.trim(),
      target:selection?.id,expected:selection?.name,create:selection===null,reviewed}
    for(const el of form.elements)el.disabled=true
    try{
      const result=await bridge.saveMeeting(data)
      if(!box.isConnected)return
      box.replaceChildren()
      add(box,'strong',(result.created?'Created ':'Saved to ')+result.name)
      for(const text of result.details)add(box,'p',text)
      if(!result.created&&!result.details.length)add(box,'p','Already on file.')
      const visit=add(box,'button','Open profile')
      visit.onclick=()=>open(result.id)
      const next=add(box,'button',data.event?'Another person here':'Log another meeting','bare')
      next.onclick=()=>again({event:data.event})
      saved?.(result,data,box)
    }catch(e){
      for(const el of form.elements)el.disabled=false
      await match()
      status.textContent=e.message
    }
  }
  match()
  if(!entry.name)name.focus({preventScroll:true})
}
