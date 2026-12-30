const jobs = ['employer', 'former', 'affiliation']
const skills = ['specialism', 'role', 'work']
const help = [...skills, 'offer', 'introduction', ...jobs]
const normalize = s => s.trim().toLowerCase().replace(/[?.!]+$/, '').replace(/\s+/g, ' ')
const same = (a,b) => normalize(a) === normalize(b)
const fields = [
  [/^what (?:did we|did i) (?:discuss|talk about) with (.+)$/, ['discussion']],
  [/^what (?:does|do|did) (.+) (?:like|enjoy)$/, ['likes']],
  [/^what (?:is|are) (.+) interested in$/, ['likes']],
  [/^where (?:does|did|do) (.+) work$/, jobs],
  [/^where did (.+) study$/, ['education']],
  [/^what (?:does|do) (.+) speciali[sz]e in$/, skills],
  [/^what can (.+) help me with$/, help],
  [/^how (?:did i meet|do i know) (.+)$/, ['met','relationship']],
  [/^(?:tell me about|who is|what do i know about) (.+)$/, []]
]
const topics = [
  [/^who (?:attended|went to|studied at) (.+)$/, ['education']],
  [/^(?:who do i know (?:who )?|do i know anyone (?:who )?|who )?(?:(?:works?|worked) (?:at|for)|at) (.+)$/, jobs],
  [/^who (?:can|could|might) help(?: me)? with (.+)$/, help],
  [/^who (?:likes|enjoys|is interested in) (.+)$/, ['likes']],
  [/^who speciali[sz]es in (.+)$/, skills]
]
function latestChecks(person){
  const checks=person.entries.filter(e=>e.kind==='employer'&&e.ref.includes('workcheck:'))
  const latest=checks.map(e=>e.date).sort().at(-1)
  return checks.filter(e=>e.date===latest)
}
function links(people, a, b) {
  const pair=a.entries.find(e=>e.target===b.id&&e.weight)
  const evidence = pair?[{...pair,kind:'Relationship',value:pair.label}]:[]
  for (const [p,q] of [[a,b],[b,a]]) {
    for (const e of p.entries) {
      if (!e.target && ['connection','introduction'].includes(e.kind) && same(e.value,q.name)
          && people.filter(r=>same(r.name,q.name)).length===1)
        evidence.push({...e, kind:p.name+' · '+e.kind})
    }
  }
  for (const x of a.entries) {
    const group = jobs.includes(x.kind) ? jobs : x.kind==='education' ? ['education'] : []
    for (const y of b.entries) {
      if (group.includes(y.kind) && same(x.value,y.value))
        evidence.push({kind:'Shared organisation', value:x.value, date:x.date+' / '+y.date, ref:x.ref+' + '+y.ref})
    }
  }
  return evidence
}

// Resolve a turn only against the current approved snapshot. A discussion
// is evidence of a shared topic, never a preference or qualification.
export function memory(people,question,focus){
  const q=normalize(question).replace(/^(and |so )/,'')
  const empty=(message,subject=null)=>({message,subject,rows:[]})
  const topic=q.match(/^who (?:did i|have i) (?:talk(?:ed)? to about|chat(?:ted)? with about) (.+)$/)
  if(topic){
    const rows=people.map(p=>({...p,entries:p.entries.filter(e=>e.kind==='discussion'&&same(e.value,topic[1]))})).filter(p=>p.entries.length)
    return rows.length?{rows,subject:rows.length===1?rows[0].id:null}:empty('I don’t have a conversation recorded on that topic.')
  }
  const workplace=q.match(/^who (?:currently works|works now|is currently) (?:at|for) (.+)$/)
  if(workplace){
    const rows=people.map(p=>({...p,entries:latestChecks(p).filter(e=>same(e.value,workplace[1])||same(e.position?.name||e.value,workplace[1]))})).filter(p=>p.entries.length)
    return rows.length?{rows,subject:rows.length===1?rows[0].id:null,message:'These are dated checks. Their roles may have changed.'}:empty('No verified workplace matches in your saved profiles.')
  }
  const rules=[
    [/^(?:what (?:does|do) (.+?) do(?: for (?:work|a living))?|what(?: is|['’]s) (his|her|their) job|what(?: is|['’]s) (.+?)['’]s (?:role|job)|what (?:is|are) (.+) good at)$/,['role','work','specialism'],'a role or specialism'],
    [/^(?:what (?:do you know|can you tell me) about (.+)|who['’]s (.+)|tell me (?:more|a bit) about (.+))$/,[],'a detail'],
    [/^(?:what (?:are|were) (.+?)['’]s (?:interests|hobbies)|what (?:are|is) (.+?) keen on|what (?:does|do) (.+?) (?:do for fun|like doing))$/,['likes'],'an interest'],
    [/^(?:where (?:did|have) (.+) and i (?:first )?(?:meet|met)|where did i (?:first )?meet (.+)|how (?:did|do) (.+) and i know each other)$/,['met','relationship'],'how you met'],
    [/^(?:what did we (?:talk|speak|chat) about last|what were we (?:talking|chatting) about|what was our last (?:conversation|chat) about|what did (.+?) and i (?:last )?(?:discuss|talk about|speak about)|what (?:was|did we discuss) in (?:my|our) last (?:conversation|chat) with (.+))$/,['discussion'],'a conversation topic'],
    [/^(?:what (?:did|have) (?:we (?:do|done) together|i (?:do|done) with (.+?)(?: together)?)|what (?:did|have) (.+) and i (?:do|done) together|shared experiences(?: with (.+))?)$/,['experience'],'a confirmed shared experience'],
    [/^(?:what (?:did we plan|plans did we make|did i plan with (.+))|plans with (.+))$/,['shared_plan'],'a shared plan'],
    [/^what did we both mention(?: with (.+))?$/,['shared_topic'],'a topic you both mentioned'],
    [/^(?:what (?:do we keep talking about|keeps coming up)(?: with (.+))?|recurring topics(?: with (.+))?)$/,['recurring'],'a recurring topic'],
    [/^how often (?:do we|do i) (?:talk|chat|message)(?: (?:to|with) (.+))?$/,['exchange'],'a messaging history'],
    [/^(?:how (?:has|did) (?:our relationship|my relationship with (.+?)) (?:change|changed|evolve|evolved)|our history|relationship history(?: with (.+))?)$/,['relationship_event','experience','exchange','met','shared_topic','recurring'],'a relationship history'],
    [/^(?:what did (.+) use to (?:like|enjoy)|past interests)$/,['past_interest'],'a past interest'],
    [/^(?:what did we|what have we) (?:last |recently )?(?:discuss|talk(?:ed)? about|chat(?:ted)? about)(?: with (.+))?$/,['discussion'],'a conversation topic'],
    [/^(?:what (?:is|are) (.+) into|what (?:does|do) (.+) (?:like|enjoy)|what are (his|her|their) (?:interests|hobbies)|(?:his |her |their )?(?:interests|likes))$/,['likes'],'an interest'],
    [/^what (?:can|could|might) (.+) help me with$/,['offer','introduction','specialism','role','work'],'an offer or area of expertise'],
    [/^(?:where did we meet|how did we meet|how (?:do i know|did i meet) (.+))$/,['met','relationship'],'how you met'],
    [/^what (?:did|have|has) (.+) (?:offer|offered)(?: to do)?$/,['offer','introduction'],'an offer'],
    [/^(?:where (?:does|do) (.+?) (?:currently )?work(?: now| these days| at the moment)?|what is (.+?)['’]s current workplace|(?:their |his |her )?current (?:job|workplace))$/,['current'],'a verified workplace'],
    [/^(?:remind me about|give me a rundown on|catch me up on) (.+)$/,[], 'a detail']
  ]
  for(const [pattern,kinds,missing] of rules){
    const match=q.match(pattern)
    if(!match)continue
    const name=match.slice(1).find(Boolean)
    const pronoun=!name||/^(they|him|her|his|their|them|he|she)$/.test(name)
    let list=people.filter(p=>pronoun?p.id===focus:same(p.name,name)||'#'+p.id===name)
    if(!list.length&&!pronoun)list=people.filter(p=>same(p.name.split(' ')[0],name))
    if(list.length!==1)return empty(list.length?'Which person? '+list.map(p=>p.name).join(' or '):'Which person do you mean?')
    const p=list[0]
    if(p.restricted&&kinds.includes('offer'))return empty('Outreach is on hold.')
    let entries=p.entries.filter(e=>!kinds.length||kinds.includes(e.kind))
    if(kinds[0]==='current'){
      entries=latestChecks(p)
      if(!entries.length&&!/\b(now|currently|current|these days|at the moment)\b/.test(q)){
        const history=p.entries.filter(e=>jobs.includes(e.kind))
        if(history.length)return {rows:[{...p,entries:history}],subject:p.id,message:'I can’t confirm their current workplace. Here’s what you’ve recorded.'}
      }
      if(entries.length){
        const refs=new Set(entries.map(e=>e.ref.split('workcheck:')[1]))
        entries=entries.concat(p.entries.filter(e=>e.kind==='role'&&refs.has(e.ref.split('workcheck:')[1])))
      }
    }
    if(kinds[0]==='current'&&entries.length){
      const newest=entries.map(e=>e.date).sort().at(-1)
      return {rows:[{...p,entries:entries.filter(e=>e.date===newest)}],subject:p.id,
        message:'This is the latest check I have. Their role may have changed.'}
    }
    if(kinds[0]==='discussion'&&/\b(last|recently|were we)\b/.test(q)){
      const latest=entries.map(e=>e.date).sort().at(-1)
      entries=entries.filter(e=>e.date===latest)
    }
    if(!entries.length&&kinds.length)return empty('I haven’t recorded '+missing+' for '+p.name+'.',p.id)
    return {rows:[{...p,entries}],subject:p.id}
  }
  return null
}

export function answer(people, question, previous=null, original=question) {
  const empty = (message='No matching evidence in this copy.') => ({message, rows:[], subject:null})
  const resolve = name => {
    if (/^(he|she|they|him|her|them)$/.test(name)) return people.filter(p=>p.id===previous)
    const exact = people.filter(p=>same(p.name,name) || '#'+p.id===name)
    return exact.length ? exact : people.filter(p=>normalize(p.name).split(' ')[0]===name)
  }
  const clarify = list => empty(list.length ? 'Which person? Try '+list.map(p=>p.name).join(', ') : 'Which person? Use a full name.')
  const q = normalize(question).replace(/^and /,'')
  if (!q) return empty('Ask a question or search for a name.')
  const pair = q.match(/^how (?:do|did) (.+?) and (.+) know each other$|^how are (.+?) and (.+) (?:linked|connected)$/)
  const linked = q.match(/^(?:do i know anyone (?:linked|connected) to|who is (?:linked|connected) to|who knows) (.+)$/)
  if (pair || linked) {
    const a = resolve(linked?.[1] || pair[1] || pair[3])
    if (a.length!==1) return clarify(a)
    const others = pair ? resolve(pair[2] || pair[4]) : people
    if (pair && others.length!==1) return clarify(others)
    const rows = others.filter(b=>b!==a[0]).map(b=>({...b, entries:links(people,a[0],b)})).filter(b=>b.entries.length&&(!q.startsWith('who knows ')||b.entries.some(e=>e.kind==='Relationship'||e.kind.endsWith(' · connection'))))
    return rows.length ? {rows, subject:null, message:'Links to '+a[0].name+'. Shared organisations alone don’t establish that people met.'} : empty()
  }
  for (const [pattern,kinds] of topics) {
    const match = q.match(pattern)
    if (!match) continue
    const topic=match[1]
    const expertise=kinds===help || kinds.includes('specialism')
    const topicTokens=s=>normalize(s).match(/[\p{L}\p{N}_+#]+/gu)||[]
    if(expertise && /\b(not|without|except|excluding|never)\b/.test(topic))
      return empty('Please ask for one positive area of expertise.')
    const candidates=people.filter(p=>!(p.restricted && kinds===help))
    const collect=test=>candidates.map(p=>({...p,entries:p.entries.filter(e=>kinds.includes(e.kind)&&test(e,p))}))
      .filter(p=>p.entries.length)
    const words=topicTokens(topic)
    let rows=collect(e=>kinds===jobs ? same(e.value,topic) :
      words.length && words.every(word=>topicTokens(e.value).includes(word)))
    if(rows.length)return {rows,subject:null,method:'Local field match'}
    if(!expertise)return empty()
    const eligible=(e,p)=>!p.restricted && ['offer','specialism','work','role'].includes(e.kind)
    if(/\b[A-Z]{2,5}[?.!]*$/.test(original.trim()) && /^[a-z]{2,5}$/.test(topic)){
      rows=collect((e,p)=>eligible(e,p)&&topicTokens(e.value).map(w=>w[0]).join('')===topic)
      const meanings=new Set(rows.flatMap(p=>p.entries.map(e=>normalize(e.value))))
      if(meanings.size>1)return empty('More than one expansion. Spell out the topic.')
      if(rows.length)return {rows,subject:null,method:'Unique initials'}
    }
    rows=collect((e,p)=>eligible(e,p)&&Object.hasOwn(e.related||{},topic)&&Number.isFinite(e.related[topic]))
    if(rows.length){
      const best=p=>Math.max(...p.entries.map(e=>e.related[topic]))
      rows.sort((a,b)=>best(b)-best(a))
      return {rows,subject:null,method:'Related wording · MiniLM prepared on Mac',message:'Possible match. Check the recorded wording.'}
    }
    return empty('No matching evidence in this copy. Try another term or check related expertise on your Mac.')
  }
  const follow = q.match(/^(?:(?:his|her|their) )?(interests|work|expertise|likes)$/)
  const patterns = follow ? [[/^.*$/, {interests:['likes'], likes:['likes'], work:jobs, expertise:skills}[follow[1]]]] : fields
  for (const [pattern,kinds] of patterns) {
    const match = q.match(pattern)
    if (!match) continue
    const list = resolve(match[1] || 'they')
    if (list.length!==1) return clarify(list)
    const p = list[0]
    if (p.restricted && kinds===help) return empty('Outreach is on hold.')
    const entries = p.entries.filter(e=>!kinds.length || kinds.includes(e.kind))
    if (kinds.length && !entries.length) return empty()
    return {rows:[{...p,entries}],subject:p.id}
  }
  const exact = resolve(q)
  const rows = exact.length ? exact : people.filter(p=>normalize(p.name).includes(q) ||
    p.entries.some(e=>normalize(e.value).includes(q)))
  return rows.length ? {rows,subject:rows.length===1 ? rows[0].id : null} : empty()
}

const ordinals='first second third fourth fifth sixth seventh eighth ninth tenth'.split(' ')
const ordinal=/^(?:(tell me about|what about|what does|what can|where does|where did|who is|how do i know) )?(?:the )?(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|\d+(?:st|nd|rd|th))(?: person| one| result)?( like| enjoy| study| work| speciali[sz]e in| help me with)?$/

export class Session {
  constructor(){this.clear()}
  clear(){this.ids=[];this.focus=null;this.source=null}
  answer(people,question){
    if(this.source!==people)this.clear()
    this.source=people
    let q=normalize(question).replace(/^and /,'')
    let pool=people
    let preserve=/\b(he|she|him|her|they|them|their|his)\b/.test(q)||/^(interests|likes|work|expertise)$/.test(q)
    const fail=message=>{this.clear();return {message,rows:[],subject:null}}
    const subset=q.match(/^(?:which|who) (?:of |among )?(?:those|these|them)(?: people)? (.+)$/)
    const position=q.match(ordinal)
    if(subset){
      if(!this.ids.length)return fail('Ask for a list of people first.')
      const byId=new Map(people.map(p=>[p.id,p]))
      pool=this.ids.map(id=>byId.get(id)).filter(Boolean)
      let predicate=subset[1].replace(/^(went to|attend|attended) /,'studied at ')
        .replace(/^like /,'likes ').replace(/^enjoy /,'enjoys ').replace(/^speciali[sz]e in /,'specialises in ')
      if(!/^(studied at|works? (at|for)|worked (at|for)|likes|enjoys|speciali[sz]es in|can help( me)? with) .+/.test(predicate))
        return fail('Filter by education, employer, interests or expertise.')
      q='who '+predicate
      preserve=false
    }else if(position){
      const token=position[2]
      const n=token==='last'?this.ids.length:ordinals.includes(token)?ordinals.indexOf(token)+1:parseInt(token,10)
      if(n<1||n>this.ids.length)return fail('Choose a position in the last displayed list.')
      const prefix=(!position[1]||position[1]==='what about')?'tell me about':position[1]
      q=prefix+' #'+this.ids[n-1]+(position[3]||'')
      preserve=true
    }
    const result=memory(pool,q,this.focus)??answer(pool,q,this.focus,question)
    if(!result.rows.length){this.clear();this.source=people;this.focus=result.subject;return result}
    if(!preserve||!this.ids.includes(result.subject))this.ids=result.rows.map(p=>p.id)
    this.focus=result.subject
    if(subset && result.rows.length===1)this.focus=result.subject=result.rows[0].id
    return result
  }
}
