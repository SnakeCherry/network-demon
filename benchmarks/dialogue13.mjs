import fs from 'node:fs'
import * as recall from '../mobile/recall.mjs'
const {people,turns}=JSON.parse(fs.readFileSync('benchmarks/dialogue13.json'))
const profiles=people.map(([name,affiliation,education,likes,specialism,restricted],index)=>({
  id:index+1,name,restricted,entries:Object.entries({affiliation,education,likes,specialism}).map(([kind,value])=>({kind,value}))
}))
const session=recall.Session && new recall.Session()
let previous=null
const misses=[],wrong=[]
for(const [i,[q,want,detail]] of turns.entries()){
  const result=session?session.answer(profiles,q):recall.answer(profiles,q,previous)
  previous=result.subject
  const ids=result.rows.map(p=>p.id)
  if(JSON.stringify(ids)!==JSON.stringify(want)||!JSON.stringify(result.rows).includes(detail))
    (ids.length?wrong:misses).push(i+1)
}
console.log(JSON.stringify({runtime:'mobile JS',turns:turns.length,misses,wrong,passed:turns.length-misses.length-wrong.length}))
if(session && (misses.length||wrong.length))process.exitCode=1
