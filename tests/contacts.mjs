import assert from 'node:assert/strict'
import {contactIndex} from '../mobile/contacts.mjs'
const people=['Ana María','Ana','Lee Ana','Jo'].map((name,id)=>({name,id,entries:[]}))
people[3].entries.push({kind:'discussion',value:'Ana and tennis'})
const find=contactIndex(people)
assert.deepEqual(find('ana').map(r=>r.person.id),[1,0,2,3])
assert.equal(find('MARIA')[0].person.id,0)
assert.equal(find('jo tennis')[0].hint.kind,'discussion')
assert.equal(find('').length,4)
assert.equal(find('absent').length,0)
