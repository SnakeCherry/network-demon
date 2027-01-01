import {prepare} from './skills/networker-recall/scripts/prepare.mjs'
// Share the wording between offline snapshots and connected answers.
const join=values=>new Intl.ListFormat('en-GB').format(values)
const unique=values=>[...new Set(values)]
// Render only title/organisation pairs with a common witness. Keep
// unpaired roles visible as separate details instead of inventing a job.
function positions(entries){
  const bound=entries.filter(e=>e.position?.title)
    .sort((a,b)=>(b.date||'').localeCompare(a.date||''))
  const lines=[],seen=new Set()
  for(const e of bound){
    const {name,title,basis}=e.position
    const label=name+' · '+title
    if(seen.has(label))continue
    seen.add(label)
    const source={directory:'Student directory',signature:'Email signature',workcheck:'Checked',receipt:'Contact record'}[basis]
    const when=basis==='receipt'?'':[source,e.date].filter(Boolean).join(' ')
    lines.push(label+(when?' ('+when+')':''))
  }
  return {lines,rest:entries.filter(e=>!bound.includes(e)&&
    !(e.kind==='role'&&bound.some(x=>x.position.title===e.value)))}
}

export function describe(person){
  const {lines,rest}=positions(person.entries)
  if(lines.length)return [...lines,...describe({...person,entries:rest})]
  const first=person.name.split(' ')[0]
  const checks=person.entries.filter(e=>e.ref?.includes('workcheck:'))
  const defaults=person.entries.filter(e=>e.ref?.includes('import:durham-default'))
  const mail=person.entries.filter(e=>e.ref?.includes('import:sent-mail:')&&e.kind==='role')
  const summaries=person.entries.filter(e=>['email_context','email_topic'].includes(e.kind))
    .sort((a,b)=>b.date.localeCompare(a.date)||a.kind.localeCompare(b.kind))
  const entries=person.entries.filter(e=>!summaries.includes(e)&&!checks.includes(e)&&!defaults.includes(e)&&!mail.includes(e))
  const values=kind=>unique(entries.filter(e=>e.kind===kind).map(e=>e.value))
  const {lead,showActivity,showFrequency}=prepare(person.entries)
  const paragraphs=[...lead]
  // A reviewed narrative already includes its subject and verb.
  for(const e of [...entries]){
    if(e.ref?.includes('export:')&&e.kind!=='discussion'&&/[.!?]$/.test(e.value)){
      paragraphs.push(e.value)
      entries.splice(entries.indexOf(e),1)
    }
  }
  for(const e of summaries.slice(0,4))paragraphs.push((e.ref?.includes('sent-mail:auto:')?'Email summary · ':'')+e.value)
  if(summaries.length>4)paragraphs.push('See Sources and dates for '+(summaries.length-4)+' more email summaries.')
  for(const e of mail){
    const source=e.ref.includes(':signature:')?'Email signature':e.ref.includes(':directory:')?'Recipient label':'Email'
    paragraphs.push(source+' ('+e.date+') — '+e.value)
  }
  const seen=new Set()
  for(const job of checks.filter(e=>e.kind==='employer').sort((a,b)=>b.date.localeCompare(a.date))){
    const role=checks.find(r=>r.kind==='role'&&r.ref.split('workcheck:')[1]===job.ref.split('workcheck:')[1])
    const label=(role?role.value+' at ':'')+job.value
    if(seen.has(label))continue
    seen.add(label)
    const day=new Date(job.date+'T00:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'})
    paragraphs.push(job.ref.includes('workcheck:linkedin:')?
      'On '+day+', '+first+' listed '+label+' as current on LinkedIn.':
      'On '+day+', you confirmed '+first+' was working '+(role?'as '+role.value+' at ':'at ')+job.value+'.')
  }
  for(const role of checks.filter(e=>e.kind==='role'&&!checks.some(j=>j.kind==='employer'&&j.ref.split('workcheck:')[1]===e.ref.split('workcheck:')[1]))){
    paragraphs.push('Recorded role — '+role.value+' ('+role.date+')')
  }
  const activeStudies=entries.filter(e=>e.kind==='education'&&e.ref?.includes('current-study:'))
  for(const e of activeStudies)paragraphs.push('You recorded that '+first+' was studying at '+e.value+' on '+e.date+'.')
  const schools=values('education').filter(name=>!activeStudies.some(e=>e.value===name))
  const uni=schools.find(v=>/university/i.test(v))
  const college=schools.find(v=>/college/i.test(v))
  if(uni&&college&&schools.length===2)paragraphs.push(first+' studied at '+college+', '+uni+'.')
  else if(schools.length)paragraphs.push(first+' studied at '+join(schools)+'.')
  const stamp=d=>new Date(d+'T00:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})
  const timeline=entries.filter(e=>['relationship_event','experience','shared_plan'].includes(e.kind))
    .sort((a,b)=>a.date.localeCompare(b.date))
  const events={
    tennis:'played tennis',football:'played football',rugby:'played rugby',cinema:'went to the cinema',
    dinner:'had dinner',lunch:'had lunch',coffee:'had coffee',concert:'went to a concert',
    walk:'went for a walk',project:'worked on a project',presentation:'worked on a presentation',
    trip:'went on a trip',library:'went to the library',party:'went to a party',
    theatre:'went to the theatre',hackathon:'took part in a hackathon',workshop:'attended a workshop',
    café:'went to a café',formal:'went to a formal',climbing:'went climbing','ice skating':'went ice skating',
    'photo shoot':'did a photo shoot',training:'trained','study session':'studied'
  }
  for(const e of timeline){
    const event=e.kind==='relationship_event'?'you '+e.value:
      e.kind==='experience'?'you '+(events[e.value]||'shared '+e.value)+' together':'you discussed plans for '+e.value
    paragraphs.push(event[0].toUpperCase()+event.slice(1)+'.')
  }
  if(values('shared_topic').length)paragraphs.push('You and '+first+' both mentioned '+join(values('shared_topic'))+'.')
  for(const e of entries.filter(e=>e.kind==='recurring')){
    if(!showFrequency)continue
    paragraphs.push(e.value+' came up '+(e.days?'on '+e.days+' days between '+stamp(e.first)+' and '+stamp(e.date):'more than once')+'.')
  }
  const chat=showActivity&&entries.find(e=>e.kind==='exchange'&&e.value==='WhatsApp')
  if(chat?.days>1){
    paragraphs.push(first+' messaged you on '+chat.days+' days between '+stamp(chat.first)+' and '+stamp(chat.date)+'.'+
      (chat.mutual?' You both wrote on '+chat.mutual+' of those days.':''))
    if(chat.gap)paragraphs.push('There’s a '+chat.gap+'-day gap in their WhatsApp messages before '+stamp(chat.resumed)+'.')
  }else if(chat)paragraphs.push(first+' last messaged you on WhatsApp on '+new Date(chat.date+'T00:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'})+' in this export.')
  if(!showFrequency){
    const more=values('recurring').filter(v=>!values('discussion').includes(v))
    if(more.length)paragraphs.push(join(more)+' came up several times.')
  }
  if(values('past_interest').length)paragraphs.push(first+' used to enjoy '+join(values('past_interest'))+'.')
  if(values('dislikes').length)paragraphs.push(first+' doesn’t like '+join(values('dislikes'))+'.')
  const connections=values('relationship').filter(value=>value!=='Friend')
  if(values('relationship').includes('Friend'))paragraphs.push(first+' is your friend.')
  if(connections.length)paragraphs.push('You know '+first+' through '+join(connections)+'.')
  if(values('affiliation').length)paragraphs.push(first+' is listed with '+join(values('affiliation'))+'.')
  const phrases={
    institution:'Institution · role unknown',relationship:'Your connection',met:'How you met',specialism:'Areas of expertise',
    memory:'Shared memories',location:'Location',detail:'Notes',role:'Roles on record',work:'Work',affiliation:'Organisations on file',employer:'Reported employers',
    former:'Previous employers',likes:'Interests',dislikes:'Dislikes',past_interest:'Past interests',
    offer:'Offered help',introduction:'Introductions',connection:'Connections',promise:'You offered'
  }
  if(values('likes').length)paragraphs.push(first+' likes '+join(values('likes'))+'.')
  if(values('specialism').length)paragraphs.push(first+' specialises in '+join(values('specialism'))+'.')
  if(values('met').length)paragraphs.push('You met '+first+' at '+join(values('met').map(value=>value.replace(/^met +at +/i,'')))+'.')
  if(values('offer').length)paragraphs.push(first+' offered to help with '+join(values('offer'))+'.')
  if(values('former').length)paragraphs.push(first+' previously worked at '+join(values('former'))+'.')
  for(const kind of unique(entries.map(e=>e.kind))){
    if(['past_interest','dislikes','relationship','affiliation','relationship_event','experience','shared_topic','shared_plan','recurring','met','offer','former','invitation','exchange','likes','specialism','connected_on','education','discussion','website','phone','email'].includes(kind))continue
    const items=entries.filter(e=>e.kind===kind)
    const labels=unique(items.map(e=>e.value+(['employer','role','work'].includes(kind)&&e.date&&!/import:(?!whatsapp)/.test(e.ref)?' ('+e.date.slice(0,4)+')':'')))
    paragraphs.push((phrases[kind]||kind.replaceAll('_',' '))+' — '+join(labels))
  }
  return paragraphs
}

// Keep the full profile separate from answers to narrower questions.
export function profileSections(person){
  const sections=[]
  const add=(title,lines)=>{
    if(lines.length)sections.push({title,lines:unique(lines)})
  }
  const {lines,rest}=positions(person.entries)
  add('',lines)
  let remaining=rest
  function take(kinds){
    const picked=remaining.filter(e=>kinds.includes(e.kind))
    remaining=remaining.filter(e=>!picked.includes(e))
    return picked
  }
  const prose=entries=>describe({...person,entries})
  const jobs=remaining.filter(e=>['education','role','employer','affiliation'].includes(e.kind))
  if(!lines.length&&jobs.length&&jobs.length<=2&&unique(jobs.map(e=>e.kind)).length===jobs.length&&
      (jobs.length===1||jobs.every(e=>e.ref&&e.ref===jobs[0].ref))&&
      jobs.every(e=>!/(workcheck:|import:durham-default|sent-mail:|current-study:|export:)/.test(e.ref))){
    remaining=remaining.filter(e=>!jobs.includes(e))
    add('',[unique(jobs.sort((a,b)=>Number(a.kind==='role')-Number(b.kind==='role')).map(e=>e.value)).join(' · ')])
  }
  const statuses=take(['pair_status'])
  const followups=take(['followup'])
  add('Relationships',statuses.filter(e=>e.status==='Dating').map(e=>e.value))
  add('Past relationships',statuses.filter(e=>e.status!=='Dating').map(e=>e.value))
  add('How you know '+person.name.split(' ')[0],prose(take(['relationship','met'])))
  const discussed=take(['discussion','email_context','email_topic','offer','shared_topic','recurring','promise'])
  add('What you’ve discussed',prose(discussed))
  add('Shared memories',prose(take(['memory','experience','relationship_event','shared_plan'])))
  if(sections.length)take(['exchange','invitation','connected_on'])
  add('Other details',prose(remaining))
  const question=person.entries.find(e=>e.followup)?.followup
  const offer=discussed.find(e=>e.kind==='offer')
  add('Something to follow up on',[...followups.map(e=>e.value),question|| (offer?'What came of the offer to help with '+offer.value+'?':'')].filter(Boolean))
  return sections
}
