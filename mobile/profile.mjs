// Share the wording between offline snapshots and connected answers.
const join=values=>new Intl.ListFormat('en-GB').format(values)
const unique=values=>[...new Set(values)]
export function describe(person){
  const first=person.name.split(' ')[0]
  const entries=person.entries
  const values=kind=>unique(entries.filter(e=>e.kind===kind).map(e=>e.value))
  const paragraphs=[]
  const schools=values('education')
  const uni=schools.find(v=>/university/i.test(v))
  const college=schools.find(v=>/college/i.test(v))
  if(uni&&college&&schools.length===2)paragraphs.push(first+' studied at '+college+', '+uni+'.')
  else if(schools.length)paragraphs.push(first+' studied at '+join(schools)+'.')
  const date=values('connected_on')[0]
  if(date)paragraphs.push('You connected on LinkedIn on '+date.replace(/^0/,'')+'.')
  const phrases={
    relationship:'Your connection',met:'How you met',specialism:'Areas of expertise',
    role:'Roles on record',work:'Work',affiliation:'Organisations on file',employer:'Reported employers',
    former:'Previous employers',likes:'Interests',dislikes:'Dislikes',past_interest:'Past interests',
    offer:'Offered help',introduction:'Introductions',connection:'Connections',promise:'You offered'
  }
  if(values('likes').length)paragraphs.push(first+' likes '+join(values('likes'))+'.')
  if(values('specialism').length)paragraphs.push(first+' specialises in '+join(values('specialism'))+'.')
  for(const kind of unique(entries.map(e=>e.kind))){
    if(['likes','specialism','connected_on','education','discussion','website','phone','email'].includes(kind))continue
    const items=entries.filter(e=>e.kind===kind)
    const labels=unique(items.map(e=>e.value+(['employer','role','work'].includes(kind)&&e.date&&!/import:(?!whatsapp)/.test(e.ref)?' ('+e.date.slice(0,4)+')':'')))
    paragraphs.push((phrases[kind]||kind.replaceAll('_',' '))+' — '+join(labels))
  }
  const history=entries.filter(e=>e.kind==='discussion').sort((a,b)=>b.date.localeCompare(a.date))
  const topics=unique(history.map(e=>e.value))
  if(topics.length){
    const names=topics.map(t=>/^[A-Z][a-z]+$/.test(t)?t.toLowerCase():t)
    const latest=history[0].date
    const when=new Date(latest+'T00:00:00')
    const recent=Math.min(4,new Set(history.filter(e=>e.date===latest).map(e=>e.value)).size)
    const lead=Number.isFinite(+when)?'On '+when.toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'})+', you talked about ':'You’ve talked about '
    paragraphs.push(lead+join(names.slice(0,recent))+'.')
    if(names.length>recent)paragraphs.push('You’ve also discussed '+join(names.slice(recent))+'.')
  }
  return paragraphs
}
