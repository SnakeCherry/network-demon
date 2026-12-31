// One undirected entry per pair. Status and the amount of evidence are independent.
export const pairKey=(a,b)=>a<b?a+':'+b:b+':'+a
const normal=s=>s.trim().toLowerCase().replace(/\s+/g,' ')
const levels=['','Acquaintances','Friends','Close friends']
export function projectPairs(people,network={}){
  const pairs=new Map(), ids=new Set(), names=new Map()
  let owner
  for(const p of people){
    const name=normal(p.name)
    names.set(name,names.has(name)?null:p.id)
    ids.add(p.id)
    if(p.primarySelf)owner=p.id
  }
  function pair(a,b){
    if(!ids.has(a)||!ids.has(b)||a===b)return null
    const key=pairKey(a,b)
    if(!pairs.has(key))pairs.set(key,{key,a:Math.min(a,b),b:Math.max(a,b),rank:0})
    return pairs.get(key)
  }
  for(const p of people){
    for(const e of p.entries){
      if(e.kind==='connection'){
        if(e.unresolved||e.unbound)continue
        const link=pair(p.id,e.target||names.get(normal(e.value)))
        if(!link)continue
        if(e.target&&e.weight){
          link.manual=e.weight
          link.confirmed=e.date
        }else link.named=true
      }else if(e.kind==='relationship'&&['acquaintance','acquaintances','friend','close friend'].includes(normal(e.value))){
        const link=pair(p.id,owner)
        if(link)link.personal=Math.max(link.personal||0,({'friend':2,'close friend':3})[normal(e.value)]||1)
      }
    }
    if(!network.media)for(const media of p.photos||[]){
      const link=pair(p.id,media.id)
      if(link)link.media=media
    }
  }
  for(const media of network.media||[]){
    const link=pair(media.left,media.right)
    if(link)link.media=media
  }
  for(const status of network.statuses||[]){
    const link=pair(status.left,status.right)
    if(link)link.status=status
  }
  for(const link of pairs.values()){
    const {status={},media}=link
    const ended=status.friendship==='No longer friends'
    const dating=status.dating==='Dating'
    const rank=ended?0:link.manual||link.personal||0
    const named=link.named&&!ended
    const past=!dating&&(ended||(!rank&&!named&&status.dating==='No longer dating'))
    const reason=levels[rank]||(named?'Named connection':'')
    link.rank=rank
    link.past=past
    link.kind=past?'past':dating?'dating':rank>1?'friend':rank||named?'named':'media'
    link.direct=!!(dating||rank||named)
    link.labels=[status.dating,ended?status.friendship:reason].filter(Boolean)
    if(!link.labels.length)link.labels.push('Seen together')
    link.title=link.labels.join(' · ')
    link.evidence=media?.evidence||''
    const units=media?.units??media?.count??0
    // A new file changes visible weight even when the pair has a manual label.
    link.boost=past?0:Math.log2(1+units)
    link.width=past?1.5:(dating?3.8:rank?1.4+rank*.8:named?2:1.15)+link.boost*.95
    link.score=past?0:(dating?6:rank?rank+1:named?1.5:0)+Math.min(1.4,link.boost*.35)
    link.color=({dating:'#af405c',friend:'#166650',named:'#477962',past:'#8a8883',media:'#34799b'})[link.kind]
    link.dash=past?[2,6]:link.direct?[]:[6,4]
  }
  return pairs
}
