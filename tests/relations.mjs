import assert from 'node:assert/strict'
import {projectPairs,pairKey} from '../mobile/relations.mjs'

const jo={id:4,name:'Jo Lake',entries:[]},sam={id:2,name:'Sam West',entries:[]}
const people=[jo,sam]
const pair={left:2,right:4}
const view=(status={},count=0)=>projectPairs(people,{
  statuses:Object.keys(status).length?[{...pair,...status}]:[],
  media:count?[{...pair,count,units:count}]:[]
}).get(pairKey(4,2))
assert.equal(view(),undefined)
assert.equal(view({dating:'Dating'}).title,'Dating')
assert.equal(view({dating:'Dating'}).kind,'dating')
assert.equal(view({},4).kind,'media')
assert.equal(view({},4).direct,false)
jo.entries.push({kind:'connection',weight:2,target:sam.id,value:sam.name})
assert.equal(view().title,'Friends')
assert.ok(view({},3).width>view({},2).width)
assert.equal(view({dating:'Dating'}).title,'Dating · Friends')
assert.equal(view({dating:'No longer dating'}).kind,'friend')
const history={friendship:'No longer friends'}
assert.equal(view(history,99).width,view(history,1).width)
assert.equal(view(history,99).score,0)
assert.equal(view(history,99).title,'No longer friends')
assert.equal(view(history,99).direct,false)
jo.entries=[]
assert.equal(view({dating:'No longer dating'},10).kind,'past')
sam.primarySelf=true
jo.entries=[{kind:'relationship',value:'Close friend'}]
assert.equal(view().rank,3)
assert.equal(view(history,1).rank,0)
jo.entries=[{kind:'connection',value:'Sam West'}]
assert.equal(view().kind,'named')
assert.equal(projectPairs([...people,{...sam,id:5}]).size,0)
assert.equal(projectPairs([sam],{statuses:[{...pair,dating:'Dating'}]}).size,0)
jo.entries=[{kind:'relationship',value:'Acquaintance'}]
assert.equal(view().rank,1)
assert.equal(view().kind,'named')
assert.equal(view(history).rank,0)
jo.entries=[{kind:'connection',value:'Sam West',unresolved:77}]
assert.equal(view(),undefined)
jo.entries=[{kind:'connection',target:2,value:'Sam West'}]
assert.equal(projectPairs([...people,{...sam,id:6}]).get('2:4').kind,'named')
