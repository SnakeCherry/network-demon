// Fixed synthetic cases. Require the right person, relevant evidence and no leakage.
import {Session} from '../mobile/recall.mjs'
import {describe} from '../mobile/profile.mjs'
const e=(kind,value,date='2025-04-10')=>({kind,value,date,ref:'note 1'})
const people=[
 {id:1,name:'Jo Hall',entries:[e('discussion','Rugby'),e('discussion','Robotics','2025-05-10'),e('likes','Chess'),e('specialism','Optics'),e('met','River Club'),e('former','Pine'),e('offer','Portfolio review')]},
 {id:2,name:'Sam Lake',entries:[e('discussion','Piano'),e('education','Oak College'),e('affiliation','North')]},
 {id:3,name:'Sam West',entries:[e('likes','Travel')]}
]
const cases=[
 ['Tell me about Jo Hall',1,'Chess'],
 ['What did we last talk about?',1,'Robotics','Rugby'],
 ['What are they into?',1,'Chess','Rugby'],
 ['What could they help me with?',1,'Optics','Pine'],
 ['Where did we meet?',1,'River Club'],
 ['What did they offer?',1,'Portfolio review'],
 ['Remind me about Sam Lake',2,'Piano'],
 ['What do they enjoy?',null,'recorded','Piano'],
 ['What did we discuss?',2,'Piano'],
 ['Who did I talk to about rugby?',1,'Rugby','Chess'],
 ['What are their interests?',1,'Chess','Rugby'],
 ['Tell me about Sam',null,'Which person'],
 ['What did we discuss?',null,'Which person'],
 ['What does Jo Hall like?',1,'Chess','Rugby'],
 ['Where does Jo Hall work now?',null,'verified','Pine'],
 ['Where does Sam Lake currently work?',null,'verified','North']
]
const s=new Session()
let pass=0
for(const [question,id,need,avoid] of cases){
 const res=s.answer(people,question)
 const text=[res.message,...res.rows.flatMap(describe)].join(' ').toLowerCase()
 const correct=(id===null?!res.rows.length:res.rows.length===1&&res.rows[0].id===id)&&text.includes(need.toLowerCase())&&(!avoid||!text.includes(avoid.toLowerCase()))
 if(correct)pass++
 else console.log('miss',question)
}
console.log(pass+'/'+cases.length)
if(pass!==cases.length)process.exitCode=1
