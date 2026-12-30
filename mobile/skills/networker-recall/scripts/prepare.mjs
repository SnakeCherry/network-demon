// Only use entries already selected for this answer. Never expand a filtered query.
const list=new Intl.ListFormat('en-GB')
export function prepare(entries){
  const lead=[], seen=new Set(), topics=new Map()
  const latest=[...entries].sort((a,b)=>(b.date||'').localeCompare(a.date||''))
  for(const e of latest){
    if(e.kind!=='discussion'||!e.value.trim())continue
    const key=e.value.trim().toLowerCase()
    if(seen.has(key))continue
    seen.add(key)
    if(e.ref?.includes('chat:linkedin:')||e.ref?.includes('export:')){
      lead.push(e.value)
      continue
    }
    const channel=e.ref?.includes('import:linkedin:context')?' on LinkedIn':
      e.ref?.includes('import:whatsapp')?' on WhatsApp':''
    if(!topics.has(channel))topics.set(channel,[])
    topics.get(channel).push(e.value)
  }
  for(const [channel,values] of topics){
    for(let i=0;i<Math.min(values.length,6);i+=3){
      lead.push('You discussed '+list.format(values.slice(i,i+3))+channel+'.')
    }
  }
  const substantive=entries.some(e=>!['exchange','invitation','connected_on','email','website','phone'].includes(e.kind))
  if(!substantive){
    if(entries.some(e=>e.kind==='exchange'&&e.value==='LinkedIn'))
      lead.push('You exchanged LinkedIn messages, but I don’t have the topic.')
    else if(entries.some(e=>e.kind==='connected_on'))lead.push('You connected on LinkedIn.')
    else if(entries.some(e=>e.kind==='invitation'))lead.push(entries.find(e=>e.kind==='invitation').value==='Received'?
      'They invited you to connect on LinkedIn.':'You invited them to connect on LinkedIn.')
  }
  return {lead,showActivity:!substantive,showFrequency:entries.every(e=>e.kind==='recurring')}
}
