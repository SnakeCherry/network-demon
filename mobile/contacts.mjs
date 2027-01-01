const fold=value=>value.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()

export function contactIndex(people){
  const rows=people.map(person=>{
    const name=fold(person.name)
    const fields=person.entries.map(entry=>({entry,text:fold(entry.value)}))
    return {person,name,fields}
  }).sort((a,b)=>a.name.localeCompare(b.name))
  return query=>{
    const term=fold(query), words=term.split(' ')
    const matches=[]
    for(const {person,name,fields} of rows){
      let hint
      if(!words.every(word=>{
        if(name.includes(word))return true
        const field=fields.find(f=>f.text.includes(word))
        hint??=field?.entry
        return !!field
      }))continue
      const rank=name===term?0:name.startsWith(term)?1:hint?3:2
      matches.push({person,hint,rank})
    }
    return matches.sort((a,b)=>a.rank-b.rank)
  }
}
