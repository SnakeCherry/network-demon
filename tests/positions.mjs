import assert from 'node:assert/strict'
import {groupPeople} from '../mobile/atlas.mjs'
import {memory} from '../mobile/recall.mjs'
import {profileSections} from '../mobile/profile.mjs'

const check=(name,title,date,id)=>[
  {kind:'employer',value:name,position:{name,title,basis:'workcheck'},ref:'claim '+id+' · workcheck:direct:'+id,date},
  {kind:'role',value:title,ref:'claim '+(id+1)+' · workcheck:direct:'+id,date}
]
const prof={id:1,name:'Pat Lee',entries:[
  ...check('Durham University','Assistant Prof','2026-04-12',1),
  ...check('York University','Lecturer','2023-02-10',3)
]}
const student={id:2,name:'Jo Lake',entries:[
  {kind:'education',value:'Durham University',date:'2026-02-10',ref:'claim 5 · import:sent-mail:directory:a',
    position:{title:'Student',name:'Durham University',basis:'directory',inferred:true}},
  {kind:'role',value:'Student',date:'2026-02-10',ref:'claim 5 · import:sent-mail:directory:a'}
]}
const people=[prof,student]
assert.deepEqual(groupPeople(people,'Work').map(g=>g.label),['Durham University','York University'])
assert.deepEqual(groupPeople(people,'Education')[0].people,[student])
assert.equal(memory(people,'Who currently works at York University?').rows.length,0)
assert.equal(memory(people,'Who currently works at Durham University?').rows.length,1)
assert.match(profileSections(prof)[0].lines[0],/Durham University · Assistant Prof/)
assert.match(profileSections(student)[0].lines[0],/Durham University · Student/)
assert.doesNotMatch(JSON.stringify(profileSections(student)),/employer|workplace/i)
