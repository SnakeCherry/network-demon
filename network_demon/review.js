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
    if(busy||!confirm(question))return
    busy=true
    try{
      const response=await fetch('decision',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({...request,version:data.version})})
      if(!response.ok)throw Error((await response.json()).error)
      await load()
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
  for(const v of row.education||[])add(left,'div','Education · '+v)
  for(const note of row.notes||[])add(left,'p',note)
  add(right,'small','Existing contacts · Evidence points, not probabilities')
  for(const c of row.candidates){
    const card=add(right,'article')
    describe(card,c)
    add(card,'b',c.score+'/100 · '+c.signals.join(', '))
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
  if(!row.unnamed)button(actions,'Create separate contact',{id:row.id,action:'new'},'Create a separate profile for '+row.name+'?')
  button(actions,'Skip',{id:row.id,action:'skip'},'Skip this record on future imports too?')
}
function render(){
  const main=$('main')
  main.replaceChildren()
  const q=$('#filter').value.trim().toLowerCase()
  for(const tab of document.querySelectorAll('body>nav button'))tab.setAttribute('aria-pressed',tab.id===page)
  const rows=data[page].filter(r=>[r,...(r.candidates||[])].some(c=>(c.name+' #'+c.id).toLowerCase().includes(q)))
  $('#status').textContent=rows.length+' shown · '+data.pending.length+' identities and '+data.claims.length+' facts awaiting review'
  let start=0
  function more(){
    const subset=rows.slice(start,start+25)
    start+=subset.length
    for(const r of subset){
      const box=add(main,'section')
      if(page==='pending')identity(box,r)
      else if(page==='contacts')describe(box,r)
      else {
        add(box,'small',r.source+' · Contact #'+r.contact)
        add(box,'h2',r.name)
        add(box,'p',r.kind+' · '+r.value)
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
