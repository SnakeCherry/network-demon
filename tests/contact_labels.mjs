import assert from 'node:assert/strict'
import {contactLabels} from '../mobile/newprofile.mjs'
globalThis.location={pathname:'/'}
globalThis.document={createElement:()=>({append(){}})}
const {identityLine}=await import('../mobile/workspace.mjs')
const children=[]
identityLine({append(line){line.append=child=>children.push(child.textContent)}},{name:'Sam',id:932,clues:['Oak']})
assert.deepEqual(children,['Sam','Oak'])
const labels=contactLabels([{name:'Sam',id:932,clues:['Oak']},{name:'Sam',id:713,clues:['Elm']},
  {name:'Jo',id:28},{name:'Jo',id:32},{name:'May',id:57}])
assert.equal(labels.get(932),'Sam · Oak')
assert.equal(labels.get(713),'Sam · Elm')
assert.equal(labels.get(57),'May')
assert.equal(new Set(labels.values()).size,5)
for(const label of labels.values())assert.doesNotMatch(label,/#\d+/)
