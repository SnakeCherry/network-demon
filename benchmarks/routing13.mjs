import fs from 'node:fs'
import {Session} from '../mobile/recall.mjs'
const {people}=JSON.parse(fs.readFileSync(process.argv[2]))
const prompts=JSON.parse(fs.readFileSync(0))
const session=new Session()
const results=prompts.map(([topic,expected])=>{
  const result=session.answer(people,'Who can help with '+topic+'?')
  return {topic,expected,first:result.rows[0]?.id??null,method:result.method||'deferred'}
})
console.log(JSON.stringify({runtime:'mobile JS',correct:results.filter(r=>r.first===r.expected).length,results}))
