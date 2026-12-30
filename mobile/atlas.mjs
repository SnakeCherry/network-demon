// The overview partitions people once. In a lens a person can belong to
// several contexts. A spoke connects a person to evidence, never two strangers.
export const lenses=['Overview','Work','Education','Conversations','People','LinkedIn']
export function groupPeople(people,lens){
  const groups=new Map()
  for(const p of people){
    const has=(...kinds)=>p.entries.some(e=>kinds.includes(e.kind))
    const values=(...kinds)=>p.entries.filter(e=>kinds.includes(e.kind)).map(e=>e.value)
    let labels=[]
    if(lens==='Overview'){
      labels=[has('met','relationship','connection')?'Personal links':
        has('exchange','discussion')?'Conversations':has('employer','affiliation','former','work')?'Work':
        has('education')?'Education':has('connected_on')?'LinkedIn only':'No context yet']
    }else if(lens==='People'){
      labels=values('met','relationship','likes')
      if(has('connection'))labels.push('Named links')
    }else if(lens==='Work'){
      labels=p.entries.filter(e=>['employer','former','affiliation'].includes(e.kind)).map(e=>e.position?.name||e.value)
    }else if(lens==='Education'){
      labels=p.entries.filter(e=>e.kind==='education').map(e=>e.position?.name||e.value)
    }else if(lens==='Conversations'){
      labels=values('discussion')
      if(!labels.length&&has('exchange'))labels=['No topic yet']
    }else{
      labels=values('connected_on').map(v=>v.match(/\b(?:19|20)\d{2}\b/)?.[0]||'Unknown date')
    }
    for(const label of labels){
      const key=label.trim().toLowerCase()
      if(!groups.has(key))groups.set(key,{label,members:new Map()})
      groups.get(key).members.set(p.id,p)
    }
  }
  return Array.from(groups.values(),g=>({label:g.label,people:[...g.members.values()]}))
    .sort((a,b)=>lens==='LinkedIn'?b.label.localeCompare(a.label):b.people.length-a.people.length||a.label.localeCompare(b.label))
}

export function atlas(people,show,open){
  const root=document.querySelector('#atlas')
  root.replaceChildren()
  root.hidden=!people?.length
  if(root.hidden)return
  const make=(parent,tag,text,cls='')=>{
    const el=document.createElement(tag)
    el.textContent=text
    el.className=cls
    parent.append(el)
    return el
  }
  const tabs=make(root,'div','','lenses')
  const panel=make(root,'div','','networkPlot')
  const note=make(root,'small','','legend')
  const results=make(root,'div','','contexts')
  const hints={
    Overview:'Each person appears once, grouped by what you know about them.',
    Work:'Organisations with work evidence, including past positions. Open a profile to check dates.',
    Education:'Shared schools and colleges. A shared school alone doesn’t establish a friendship.',
    Conversations:'Topics you’ve discussed. A mention alone doesn’t establish expertise or a preference.',
    People:'Shared experiences, interests and named connections.',
    LinkedIn:'When you connected on LinkedIn. You may have met earlier.'
  }
  let lens='Overview',selected=null
  let offset=0
  function draw(){
    const all=groupPeople(people,lens)
    const count=new Set(all.flatMap(g=>g.people.map(p=>p.id))).size
    const groups=selected?selected.people.slice(offset,offset+6).map(p=>({label:p.name,person:p,people:[p]})):all.slice(0,6)
    panel.replaceChildren()
    results.replaceChildren()
    for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.textContent===lens))
    note.textContent=selected?selected.label+' · Select a person to open their profile.':hints[lens]
    if(!count)make(panel,'p','No recorded matches yet. Add a note from Capture.')
    else{
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
      svg.setAttribute('viewBox','0 0 400 284')
      svg.setAttribute('aria-hidden','true')
      panel.append(svg)
      const mark=(tag,attrs)=>{
        const el=document.createElementNS(svg.namespaceURI,tag)
        for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v)
        svg.append(el)
      }
      const hub=make(panel,'button',String(selected?.people.length??count),'hub')
      make(hub,'small',selected?'← Back':lens==='Overview'?'people':'in view')
      hub.onclick=()=>pick(null)
      const slots=[[85,57],[315,227],[315,57],[85,227],[63,142],[337,142]]
      groups.forEach((g,i)=>{
        const [x,y]=slots[i]
        const colour=['#215c50','#a45637','#536fa4','#88669d','#90802f','#447979'][i]
        mark('path',{d:'M200 142 Q'+x+' 142 '+x+' '+y,stroke:colour,'stroke-width':1+Math.log2(g.people.length)*.32,fill:'none',opacity:.44})
        for(let j=0;j<g.people.length;j++){
          const angle=j*2.39996,r=1.03+.32*(j+1)/g.people.length
          mark('circle',{cx:x+Math.cos(angle)*46*r,cy:y+Math.sin(angle)*26*r,r:1.35,fill:colour,opacity:.7})
        }
        const b=make(panel,'button',g.label,'cluster')
        b.style.left=x/4+'%';b.style.top=y/2.84+'%'
        b.style.setProperty('--tone',colour)
        if(!g.person)make(b,'strong',String(g.people.length))
        b.setAttribute('aria-pressed',String(selected?.label===g.label))
        b.onclick=()=>g.person?open(g.person):pick(g)
      })
    }
    function pick(g){
      offset=0
      selected=g
      show(g?.people??(lens==='Overview'?people:[...new Map(all.flatMap(a=>a.people.map(p=>[p.id,p]))).values()]),g?.label||lens)
      draw()
    }
    if(selected&&selected.people.length>6){
      if(offset>0)make(results,'button','Previous').onclick=()=>{offset-=6;draw()}
      if(offset+6<selected.people.length)make(results,'button','Next people →').onclick=()=>{offset+=6;draw()}
    }
    if(!selected&&all.length>6){
      const more=make(results,'details','')
      make(more,'summary','All '+all.length+' groups')
      for(const g of all)make(more,'button',g.label+' · '+g.people.length).onclick=()=>pick(g)
    }
    if(selected)make(results,'button','Clear '+selected.label+' ×','clearGroup').onclick=()=>pick(null)
  }
  for(const label of lenses)make(tabs,'button',label).onclick=()=>{
    lens=label;selected=null;draw()
    const set=groupPeople(people,lens)
    show([...new Map(set.flatMap(g=>g.people.map(p=>[p.id,p]))).values()],label)
  }
  draw()
}
