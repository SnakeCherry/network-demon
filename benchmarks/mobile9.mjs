import assert from 'node:assert/strict'
import {answer} from '../mobile/recall.mjs'
const people = [
  ['Mae Lee','Pine','chess','ceramics'],
  ['Ben May','Pine','climbing','ecology'],
  ['Ben Ray','Oak','swimming','biology']
].map(([name,employer,likes,specialism],i)=>({id:i+1,name,
  entries:Object.entries({employer,likes,specialism}).map(([kind,value])=>({kind,value,date:'2026',ref:'note '+(i+1)}))}))
const turns = [
  ['Tell me about Mae Lee','1'],['What does she like?', '1:likes'],['And their expertise?', '1:specialism'],
  ['Where does Ben May work?', '2:employer'],['What does he enjoy?', '2:likes'],
  ['What does Ben like?', ''],['Where does he work?', ''],
  ['Who do I know at Pine?', '1:employer,2:employer'],['And their interests?', ''],
  ['Who is #3?', '3'],['Where do they work?', '3:employer'],['And interests?', '3:likes'],
  ['Who can help with ecology?', '2:specialism'],['What does she like?', ''],
  ['How do Mae Lee and Ben May know each other?', '2:Shared organisation'],
  ['How are Mae Lee and Ben Ray connected?', ''],['What does Ben Ray specialise in?', '3:specialism'],
  ['Where does he work?', '3:employer'],['Who is Unknown?', ''],['And interests?', '']
]
for (const context of [false,true]) {
  let previous=null, correct=0, wrong=0, missed=0, deferred=0
  for (const [q, expected] of turns) {
    const result=answer(people,q,context ? previous : null)
    previous=result.subject
    const actual=result.rows.map(p=>p.id+(p.entries.length===1 ? ':'+p.entries[0].kind : '')).join(',')
    if (context) assert.equal(actual,expected,q)
    if (actual===expected) expected ? correct++ : deferred++
    else actual ? wrong++ : missed++
  }
  console.log(JSON.stringify({context,correct,wrong,missed,deferred}))
}
people[1].restricted=true
assert.equal(answer(people,'Who can help with ecology?').rows.length,0)
