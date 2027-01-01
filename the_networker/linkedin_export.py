"""Visible Firefox UI only. Read each open message pane and retain a local JSON copy."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlsplit

from . import linkedin_messages
from .firefox_export import wait_for

HOME=Path.home()/'Library'/'Application Support'/'Networker LinkedIn Export'
URL='https://www.linkedin.com/messaging/'

LIST=r"""
const list=document.querySelector('.msg-conversations-container__conversations-list,ul.msg-conversations-container__conversations-list,[aria-label="Conversation list"]')
if(!list)return null
let scroller=list
while(scroller.parentElement&&scroller.scrollHeight<=scroller.clientHeight+1&&scroller.parentElement.closest('main'))scroller=scroller.parentElement
if(scroller.scrollHeight<=scroller.clientHeight+1)scroller=list
const rows=[],box=scroller.getBoundingClientRect()
for(const row of list.querySelectorAll('.msg-conversation-listitem,li.msg-conversations-container__convo-item')){
 const link=row.querySelector('a[href*="/messaging/thread/"],.msg-conversation-listitem__link,[role=button]')
 const name=row.querySelector('.msg-conversation-listitem__participant-names,h3')?.innerText?.trim()
 if(!link||!name)continue
 const r=link.getBoundingClientRect()
 if(!r.height||r.bottom<=box.top||r.top>=box.bottom)continue
 const id=link.href?.match(/\/messaging\/thread\/([^/?#]+)/)?.[1]||row.getAttribute('data-conversation-urn')||Math.round(r.top-box.top+scroller.scrollTop)+':'+name
 rows.push([id,name,link])
}
return [scroller,rows,scroller.scrollTop,scroller.clientHeight,scroller.scrollHeight]
"""

PANE="""
const main=document.querySelector('main')||document
const heading=main.querySelector('.msg-thread__link-to-profile,.msg-thread__name,.msg-thread h2,.msg-entity-lockup__entity-title,.msg-overlay-bubble-header__title')
const pane=main.querySelector('.msg-s-message-list-container,.msg-s-message-list,[role=log]')
if(!heading||!pane)return null
const title=heading.querySelector('h2,.msg-entity-lockup__entity-title')||heading
const name=title.innerText.trim().split('\\n')[0].trim()
const profile=(heading.closest('a[href*="/in/"]')||heading.querySelector('a[href*="/in/"]'))?.href||''
const messages=[]
for(const body of pane.querySelectorAll('.msg-s-event-listitem__body,.msg-s-event-listitem__message-bubble p,[data-message-body]')){
 if(body.parentElement.closest('.msg-s-event-listitem__body,[data-message-body]'))continue
 const event=body.closest('.msg-s-message-list__event,li,[data-event-urn]')||body
 const text=body.innerText.trim()
 if(text)messages.push([event.getAttribute('data-event-urn')||event.id,event.innerText.trim()||text,text])
}
if(!messages.length)return null
let scroller=pane
for(let p=pane;p&&p!==main;p=p.parentElement){
 if(p.scrollHeight>p.clientHeight+1&&['scroll','auto'].includes(getComputedStyle(p).overflowY)){scroller=p;break}
}
return [name,profile,scroller,messages,pane.innerText,!!main.querySelector('.msg-thread__group-conversation,.msg-thread__group-name')]
"""


def conversation(driver,expected,thread):
    def read():
        result=driver.execute_script(PANE)
        if result and ' '.join(result[0].casefold().split())==' '.join(expected.casefold().split()):
            return result
    name,profile,scroller,rows,text,group=wait_for(read,20)
    last_text=text
    stable=0
    for _ in range(500):
        driver.execute_script('arguments[0].scrollTop=0',scroller)
        time.sleep(.8)
        current=wait_for(read)
        if current[1]!=profile:
            raise RuntimeError('Conversation changed while scrolling.')
        scroller,new=current[2:4]
        if new==rows or new==rows[:len(new)]:
            stable+=1
            if stable>=3:
                break
            continue
        stable=0
        # LinkedIn can unload the bottom of a long thread as earlier rows appear.
        overlap=next((n for n in range(min(len(new),len(rows)),0,-1) if new[-n:]==rows[:n]),0)
        if not overlap:
            raise RuntimeError('Could not verify message continuity. No profile updated for this thread.')
        rows=new[:-overlap]+rows
        last_text=current[4]
    else:
        raise RuntimeError('Thread still loading. No partial profile update.')
    return dict(thread=thread,name=name,profile=profile,group=group or ',' in name,
                messages=[body for _,_,body in rows],events=[event for _,event,_ in rows],
                pane=last_text)


def collect(driver,output,paths,limit=0):
    def check():
        url=urlsplit(driver.current_url)
        if url.scheme!='https' or url.hostname!='www.linkedin.com' or not url.path.startswith('/messaging/'):
            raise RuntimeError('Firefox left LinkedIn messaging. Please sign in again.')
        return url.path
    check()
    scroller=wait_for(lambda:driver.execute_script(LIST),25)[0]
    driver.execute_script('arguments[0].scrollTop=0',scroller)
    time.sleep(.8)
    seen=set()
    skipped=0
    bottom=0
    while bottom<4:
        check()
        scroller,rows,top,height,total=wait_for(lambda:driver.execute_script(LIST))
        if not rows and not seen:
            raise RuntimeError('No conversations found. Check the selected inbox.')
        for key,name,link in rows:
            if key in seen:
                continue
            seen.add(key)
            old=check()
            href=link.get_attribute('href') or ''
            link.click()
            time.sleep(1)
            def selected():
                path=check()
                if '/thread/' not in path:
                    return None
                thread=path.split('/thread/')[1].strip('/')
                if '/thread/' in href:
                    return thread if thread==key else None
                return thread if old!=path or driver.execute_script(
                    "return !!arguments[0].closest('.msg-conversation-listitem--active,[aria-selected=true],.msg-conversations-container__convo-item--active')",link) else None
            try:
                thread=wait_for(selected)
                data=conversation(driver,name,thread)
            except TimeoutError:
                check()
                skipped+=1
                print(f'Skipped {skipped} threads without a verified heading or message list.',flush=True)
                if skipped>=3 and not paths:
                    raise RuntimeError('No readable conversations. Check the messaging layout and inbox.')
                break
            if check().split('/thread/')[-1].strip('/')!=thread:
                raise RuntimeError('Thread changed before saving.')
            filename=hashlib.sha256(thread.encode()).hexdigest()+'.json'
            path=output/filename
            if path.exists():
                previous=json.loads(path.read_text())
                if (len(previous['messages'])>len(data['messages']) or
                        previous.get('profile') and previous['profile'].split('?')[0]!=data['profile'].split('?')[0]):
                    skipped+=1
                    print('Kept earlier copy because the profile changed or fewer messages loaded.')
                    break
            with tempfile.NamedTemporaryFile(mode='w',dir=output,delete=False) as tmp:
                json.dump(data,tmp,ensure_ascii=False)
            os.replace(tmp.name,path)
            paths.append(path)
            print(f'Saved {len(paths)} conversations.',flush=True)
            if limit and len(paths)>=limit:
                return
            break
        else:
            if top+height>=total-2:
                bottom+=1
            else:
                bottom=0
                driver.execute_script('arguments[0].scrollBy(0,arguments[1])',scroller,int(height*.7))
                wait_for(lambda:driver.execute_script('return arguments[0].scrollTop',scroller)!=top,4)
            time.sleep(1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path.home()/'Downloads'/'LinkedIn Conversations')
    parser.add_argument('--limit',type=int,default=0)
    parser.add_argument('--import-only',action='store_true')
    args=parser.parse_args()
    if args.limit<0:
        parser.error('Use a nonnegative limit.')
    os.umask(0o077)
    from . import export_browser
    HOME.mkdir(parents=True,exist_ok=True)
    lock=(HOME/'export.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    output=args.output.expanduser().resolve()
    output.mkdir(parents=True,exist_ok=True)
    if args.import_only:
        linkedin_messages.run(sorted(output.glob('*.json')))
        return
    paths=[]
    driver,proc=export_browser.start(export_browser.choose(HOME))
    try:
        driver.get(URL)
        input('Sign in and select the inbox in Firefox. Opening chats may mark them read. Press Return here to start. ')
        collect(driver,output,paths,args.limit)
    finally:
        export_browser.stop(driver,proc)
        print('Local JSON transcripts:',output)
        linkedin_messages.run(paths)


if __name__=='__main__':
    try:
        main()
    except (KeyboardInterrupt,RuntimeError,TimeoutError) as exc:
        raise SystemExit(str(exc) or 'Stopped.')
