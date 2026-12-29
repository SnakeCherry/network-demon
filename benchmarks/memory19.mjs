import assert from 'node:assert/strict'
import {Session} from '../mobile/recall.mjs'
import {describe} from '../mobile/profile.mjs'
const item=(kind,value,date='2025-01-05',extra={})=>({kind,value,date,ref:'claim 1 · import:whatsapp',...extra})
const people=[{id:1,name:'Jo Lake',entries:[
  item('relationship_event','reconnected','2025-04-02'),
  item('relationship_event','became friends'),item('experience','tennis'),
  item('shared_plan','dinner'),item('shared_topic','library'),item('past_interest','hiking'),
  item('recurring','Photography','2025-03-01',{first:'2025-01-01',days:3}),
  item('exchange','WhatsApp','2025-03-01',{days:6,first:'2025-01-01',gap:33,resumed:'2025-02-03',mutual:4})]},
  {id:2,name:'Sam Hall',entries:[item('shared_plan','cinema')]}]
const session=new Session()
function ask(q){
  const result=session.answer(people,q)
  return result.rows.length?result.rows.flatMap(describe).join(' '):result.message
}
const history=ask('How has my relationship with Jo changed?')
assert.match(history,/became friends.*played tennis together.*reconnected/)
assert.doesNotMatch(history,/dinner/)
assert.match(ask('What did we do together?'),/played tennis together/)
assert.match(ask('What did we plan?'),/dinner/)
assert.match(ask('What did we both mention?'),/library/)
assert.match(ask('What keeps coming up?'),/Photography came up on 3 days/)
assert.match(ask('How often do we talk?'),/33-day gap/)
assert.match(ask('What did she use to like?'),/hiking/)
assert.match(ask('What have I done with Sam?'),/haven’t recorded/)
assert.match(ask('How often do I talk to Jo?'),/both wrote on 4/)
console.log('9 timeline and follow-up checks passed')
const spoken=new Session()
const sample=[{id:2,name:'Rae Shaw',entries:[item('role','architect'),item('likes','chess'),item('discussion','Music'),item('discussion','Art','2025-02-01'),item('met','college')]}]
for(const [question,expected] of [
 ['What do you know about Rae?',5],['What does she do?', 'architect'],
 ['What are her hobbies?', 'chess'],['What is her job?', 'architect'],
 ['What did we speak about last?', 'Art'],['What was our last conversation about?', 'Art'],
 ['Where did I first meet Rae?', 'college'],['What does Rae do for fun?', 'chess']]){
 const result=spoken.answer(sample,question)
 const entries=result.rows[0]?.entries||[]
 assert.equal(typeof expected==='number'?entries.length:entries[0]?.value,expected,question)
}
console.log('8 spoken question variants passed')
