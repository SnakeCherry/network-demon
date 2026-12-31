// Everything here is transient. Always ask the Mac for the current evidence by ID.
function add(parent,tag,text='',cls=''){
  const el=Object.assign(document.createElement(tag),{className:cls,textContent:text})
  parent.append(el)
  return el
}
function action(parent,label,go,cls=''){
  const b=add(parent,'button',label,cls)
  b.type='button'
  b.onclick=go
  return b
}
const shared={likes:'Interest',education:'Education',employer:'Work'}
const labels={promise:'You offered',offer:'They offered',shared_plan:'Plan',recurring:'Recurring topic'}
function showPerson(box,p,{profile,portrait,brief,graph,log,find,question},single){
  const card=add(box,'section','','briefCard')
  const header=add(card,'div','','briefHead')
  const title=action(header,p.name,()=>profile(p.id),'briefName')
  portrait(title,p)
  const sources=new Map()
  function cite(item){
    const text=[item.source,item.day].filter(Boolean).join(' · ')
    sources.set(text+' '+item.evidence,[text,item.evidence,item.url])
  }
  if(p.background){
    add(header,'span',p.background.text)
    cite(p.background)
  }
  if(p.relationship)add(header,'small',p.relationship)
  const met=p.met.filter(m=>!p.relationship?.includes(m.text))
  if(met.length){
    add(card,'h4','How you met')
    for(const row of met){add(card,'p',row.text);cite(row)}
  }else for(const row of p.met)cite(row)
  if(p.interactions.length){
    add(card,'h4','Where you left off')
    for(const row of p.interactions){
      const text=labels[row.kind]?labels[row.kind]+' · '+row.text:row.text
      add(card,'p',text)
      cite(row)
    }
  }else if(!p.met.length&&!p.background)add(card,'p','No conversations or meeting notes saved yet.')
  if(p.restricted)add(card,'small','Follow-up suggestions are paused for this relationship.')
  if(p.topics.length||p.interactions.length&&!p.restricted){
    const topics=add(card,'div','','briefTopics')
    add(topics,'h4','Pick up the conversation')
    for(const row of p.topics){
      add(topics,'p',row.text,row.fallback?'fallback':'')
      cite(row)
    }
    if(question&&p.interactions.length&&!p.restricted){
      async function generate(){
        generateButton.disabled=true
        generateButton.textContent='Preparing a question…'
        try{
          const next=await question(p.id)
          if(!next.question||!p.interactions.some(row=>row.text===next.source)){
            generateButton.remove()
            return
          }
          for(const row of topics.querySelectorAll('.fallback'))row.remove()
          add(topics,'p',next.question)
          generateButton.remove()
        }catch{generateButton.remove()}
      }
      const generateButton=action(topics,'Suggest a question',generate,'bare')
      if(single)generate()
    }
  }
  function people(group,rows){
    if(!rows.length)return
    add(card,'h4',group)
    const list=add(card,'div','','briefPeers')
    let offset=0
    function more(){
      const page=rows.slice(offset,offset+4)
      for(const other of page){
        const button=action(list,other.name,()=>brief({id:other.id}),'briefPeer')
        portrait(button,other)
        add(button,'small',other.mine?'You · '+other.mine+' / '+p.name+' · '+other.reason:other.reason)
      }
      offset+=page.length
      if(offset<rows.length){
        const next=action(list,'More connections',()=>{next.remove();more()},'bare')
      }
    }
    more()
  }
  people('You both know',p.mutual)
  if(!p.mutual.length&&!p.restricted)add(card,'small','No mutual contacts confirmed yet.')
  people('Also connected to',p.others)
  if(p.common.length){
    add(card,'h4','In common')
    for(const item of p.common)add(card,'p',shared[item.kind]+' · '+item.name)
  }
  if(sources.size){
    const evidence=add(card,'details')
    add(evidence,'summary','Sources and dates')
    for(const [label,value,url] of sources.values()){
      add(evidence,'strong',label)
      add(evidence,'p',value)
      if(url)Object.assign(add(evidence,'a','View source'),{href:url,target:'_blank',rel:'noopener noreferrer'})
    }
  }
  const actions=add(card,'div','','briefActions')
  action(actions,'Open profile',()=>profile(p.id))
  action(actions,'Show on graph',()=>graph(p.id),'bare')
  action(actions,'Log a meeting',()=>log({name:p.name,id:p.id}),'bare')
  if(find)action(actions,'Look up online',()=>find(p.id),'bare')
}
export function renderBrief(box,data,actions){
  box.classList.add('briefs')
  if(data.event)add(box,'h3',data.event)
  if(!data.people.length)add(box,'p','I couldn’t find anyone you met there. Check the event name or log a meeting.')
  for(const person of data.people)showPerson(box,person,actions,data.people.length===1)
}
