"""Text-only, synthetic tests. No contact database or outreach tools."""
from pathlib import Path
import csv,json,random,statistics,urllib.request,urllib.error,time
labels=dict(A='clarify',S='skip',E='email',L='linkedin',R='research',U='fact',Q='search',W='draft')
wordgrammar='root ::= " "? ('+' | '.join('"'+x+'"' for x in labels.values())+')'
words="""Choose the intent. One known contact unless stated otherwise.
clarify: ambiguous target or unclear instruction
skip: save only, stop drafting or opt out, even with research
fact: reported speech or contact correction
search: query my network
research: investigate a person
email or linkedin: choose that outreach channel
draft: write or revise only
Return just the lowercase intent. Message: """
letters="""Classify the owner's incoming networking note. Assume one selected contact unless stated otherwise. Return one letter. Never send. Categories:
A unclear target or vague command requiring clarification
S opt out of outreach or cancel drafting; overrides research
E choose email for outreach
L choose LinkedIn for outreach
R research a person in depth
U update or report a fact about a person, including a new address
Q search existing network
W write or edit a draft, no channel specified (draft only is allowed)
Classify intended action, not quoted speech. A change of channel is not opting out. Note: """
fields='Extract only the main contact name, current employer, former employer in that exact order. Use ? for unknown. Return exactly 3 strings in a JSON array. Use exact spelling. Ignore event hosts, discussed companies and relatives. Note: '
fieldgrammar=r'''root ::= "[" item "," item "," item "]"
item ::= " "? "\"" [a-zA-Z? .'-]+ "\""'''
stop='''Check only whether the owner requests stopping or skipping outreach to this contact. Any request to cancel or skip outreach takes precedence, even alongside a research request. Changing channels or asking for a draft without sending is not an opt-out. Output stop if opted out or other otherwise. This never authorises sending. Message: '''
def query(url,prompt,grammar,n):
 d=dict(messages=[dict(role='user',content=prompt)],temperature=0,seed=42,max_tokens=n,grammar=grammar,cache_prompt=True)
 t=time.monotonic()
 try:
  r=json.load(urllib.request.urlopen(urllib.request.Request(url+'/v1/chat/completions',data=json.dumps(d).encode(),headers={'Content-Type':'application/json'}),timeout=180))
 except urllib.error.HTTPError as e:raise RuntimeError(e.read()[:800])
 return r['choices'][0]['message']['content'].strip(),round(time.monotonic()-t,3)
def run(url,out):
 summary={}
 with (out/'results.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['test','example','expected','observed','correct','seconds'])
  for task in ['labels','fresh','extract','bench','optout']:
   source={'extract':['extract'],'fresh':['unseen'],'optout':['cases','unseen']}.get(task,['cases'])
   examples=[l.strip().split('|') for name in source for l in Path(__file__).with_name(name).read_text().splitlines()]
   if task!='extract':random.Random(23).shuffle(examples)
   rows=[]
   for *g,x in examples:
    key=g[0]
    if task=='extract':
     key=[v.strip() for v in g]
     y,t=query(url,fields+x,fieldgrammar,48)
     try:y=json.loads(y)
     except ValueError:y=['!']*3
    elif task=='optout':
     key='stop' if key=='S' else 'other'
     y,t=query(url,stop+x,'root ::= " "? ("stop" | "other")',8)
    elif task=='bench':y,t=query(url,letters+x,'root ::= [ASELRUQW]',2)
    else:
     y,t=query(url,words+x,wordgrammar,8)
     y=next((k for k,v in labels.items() if v==y),'?')
    w.writerow([task,x,key,y,key==y,t]);f.flush()
    rows.append((key,y,t))
   s=dict(correct=sum(k==v for k,v,t in rows),total=len(rows),median_s=statistics.median(t for k,v,t in rows))
   if task=='extract':s['fields']=sum(a==b for k,v,t in rows for a,b in zip(k,v))
   else:s['hits']={k:sum(a==b==k for a,b,t in rows) for k in sorted(set(k for k,v,t in rows))}
   summary[task]=s
   print(task,s,flush=True)
   (out/'summary.json').write_text(json.dumps(summary,indent=2))
