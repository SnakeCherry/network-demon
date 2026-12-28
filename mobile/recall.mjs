const jobs = ['employer', 'former', 'affiliation']
const skills = ['specialism', 'role', 'work']
const help = [...skills, 'offer', 'introduction', ...jobs]
const normalize = s => s.trim().toLowerCase().replace(/[?.!]+$/, '').replace(/\s+/g, ' ')
const same = (a,b) => normalize(a) === normalize(b)
const fields = [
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
  [/^(?:who do i know (?:who )?|do i know anyone (?:who )?|who )?(?:(?:works?|worked) (?:at|for)|at) (.+)$/, jobs],
  [/^who (?:can|could|might) help(?: me)? with (.+)$/, help],
  [/^who (?:likes|enjoys|is interested in) (.+)$/, ['likes']],
  [/^who speciali[sz]es in (.+)$/, skills]
]
function links(people, a, b) {
  const evidence = []
  for (const [p,q] of [[a,b],[b,a]]) {
    for (const e of p.entries) {
      if (['connection','introduction'].includes(e.kind) && same(e.value,q.name)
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

export function answer(people, question, previous=null) {
  const empty = (message='No matching evidence in this copy.') => ({message, rows:[], subject:null})
  const resolve = name => {
    if (/^(he|she|they|him|her|them)$/.test(name)) return people.filter(p=>p.id===previous)
    const exact = people.filter(p=>same(p.name,name) || '#'+p.id===name)
    return exact.length ? exact : people.filter(p=>normalize(p.name).split(' ')[0]===name)
  }
  const clarify = list => empty(list.length ? 'Which person? Try '+list.map(p=>p.name+' #'+p.id).join(', ') : 'Which person? Use a name or #ID.')
  const q = normalize(question).replace(/^and /,'')
  if (!q) return empty('Ask a question or search for a name.')
  const pair = q.match(/^how (?:do|did) (.+?) and (.+) know each other$|^how are (.+?) and (.+) (?:linked|connected)$/)
  const linked = q.match(/^(?:do i know anyone (?:linked|connected) to|who is (?:linked|connected) to|who knows) (.+)$/)
  if (pair || linked) {
    const a = resolve(linked?.[1] || pair[1] || pair[3])
    if (a.length!==1) return clarify(a)
    const others = pair ? resolve(pair[2] || pair[4]) : people
    if (pair && others.length!==1) return clarify(others)
    const rows = others.filter(b=>b!==a[0]).map(b=>({...b, entries:links(people,a[0],b)})).filter(b=>b.entries.length)
    return rows.length ? {rows, subject:null, message:'Links to '+a[0].name+'. Shared organisations alone don’t establish that people met.'} : empty()
  }
  for (const [pattern,kinds] of topics) {
    const match = q.match(pattern)
    if (!match) continue
    const rows = people.filter(p=>!(p.restricted && kinds===help)).map(p=>({...p,
      entries:p.entries.filter(e=>kinds.includes(e.kind) && (kinds===jobs ? same(e.value,match[1]) :
        normalize(e.value).includes(match[1])))})).filter(p=>p.entries.length)
    return rows.length ? {rows, subject:null} : empty()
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
