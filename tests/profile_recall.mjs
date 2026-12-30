import assert from 'node:assert/strict'
import {describe} from '../mobile/profile.mjs'
const entry=(kind,value,ref='import:linkedin:context')=>({kind,value,ref,date:'2026-01-03'})
const exchange=entry('exchange','LinkedIn')
const profile=entries=>describe({name:'Jo Lake',entries})
const entries=[exchange,entry('connected_on','2026-01-03'),entry('discussion','AI tools'),
  entry('discussion','AI tools'),entry('discussion','Photography'),entry('discussion','Music','note 2')]
const summary=profile(entries)
assert.match(summary[0],/AI tools and Photography on LinkedIn/)
assert.doesNotMatch(summary.join(' '),/2026|January|Music on LinkedIn/)
assert.equal(entries.length,6)
assert.match(profile([exchange])[0],/don’t have the topic/)
const recap='Jo offered to review your portfolio. You spoke by phone.'
assert.equal(profile([...entries,entry('discussion',recap,'claim 7 · chat:linkedin:abc')])[0],recap)

import {profileSections} from '../mobile/profile.mjs'
const grouped=profileSections({name:'Jo Lake',entries:[
  entry('role','Student'),entry('education','Elm University'),entry('relationship','Elm University'),
  {...entry('discussion',recap,'claim 1 · export:abc'),followup:'What came out of the call?'},exchange
]})
assert.equal(grouped[0].lines[0],'Elm University · Student')
assert.equal(grouped[2].lines[0],recap)
assert.equal(grouped[3].lines[0],'What came out of the call?')
assert.equal(grouped.length,4)
