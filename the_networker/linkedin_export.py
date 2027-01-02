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
for(let p=list;p && p!==document.body && !p.matches('main');p=p.parentElement){
 if(['scroll','auto','overlay'].includes(getComputedStyle(p).overflowY)){
   scroller=p
   if(p.scrollHeight>p.clientHeight+1)break
 }
}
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
const sidebar=list.closest('.msg-conversations-container')||scroller
const more=[...sidebar.querySelectorAll('button,[role=button]')].find(b=>b.getClientRects().length&&
  /^(show|load|view) (more|older)( conversations| messages)?$/i.test((b.innerText||b.getAttribute('aria-label')||'').trim()))
const loading=[...sidebar.querySelectorAll('[aria-busy=true],[role=progressbar],.artdeco-loader')].some(e=>e.getClientRects().length)
return [scroller,rows,scroller.scrollTop,scroller.clientHeight,scroller.scrollHeight,more||null,loading]
"""

PANE="""
const main=document.querySelector('main')||document
const heading=main.querySelector('.msg-thread__link-to-profile,.msg-thread__name,.msg-thread h2,.msg-entity-lockup__entity-title,.msg-overlay-bubble-header__title')
const pane=main.querySelector('.msg-s-message-list-container,.msg-s-message-list,[role=log]')
if(!heading||!pane)return null
const title=heading.querySelector('h2,.msg-entity-lockup__entity-title')||heading
const name=title.innerText.trim().split('\\n')[0].trim()
const profile=(heading.closest('a[href*="/in/"]')||heading.querySelector('a[href*="/in/"]'))?.href||''
const group=!!heading.closest('.msg-thread__group-conversation,.msg-thread__group-name')||
 !!main.querySelector('.msg-thread__group-conversation,.msg-thread__group-name,.msg-thread__participant-list,[aria-label="Group conversation details"]')||
 new Set([...pane.querySelectorAll('.msg-s-message-group__profile-link[href*="/in/"]')].map(e=>e.pathname)).size>2
if(group||name.includes(','))return [name,profile,null,[],"",true]
const messages=[]
for(const body of pane.querySelectorAll('.msg-s-event-listitem__body,.msg-s-event-listitem__message-bubble p,[data-message-body]')){
 if(body.parentElement.closest('.msg-s-event-listitem__body,[data-message-body]'))continue
 const event=body.closest('.msg-s-message-list__event,li,[data-event-urn]')||body
 const text=body.innerText.trim()
 const sender=event.querySelector('.msg-s-message-group__name,[data-message-sender]')?.innerText?.trim()||''
 if(text)messages.push([event.getAttribute('data-event-urn')||event.id,event.innerText.trim()||text,text,sender])
}
if(!messages.length)return null
let scroller=pane
for(let p=pane;p&&p!==main;p=p.parentElement){
 if(p.scrollHeight>p.clientHeight+1&&['scroll','auto'].includes(getComputedStyle(p).overflowY)){scroller=p;break}
}
const card=pane.querySelector('.msg-s-profile-card,.msg-s-message-list__profile-card')
const owner=card?.querySelector('.msg-s-profile-card__profile-link,.msg-s-profile-card__name,h2,h3')
const same=owner?.innerText.trim().split('\\n')[0].trim()===name
const header=heading.closest('.msg-thread__topcard,.msg-thread__header,.msg-entity-lockup,header')||heading
const subtitle=header.querySelector('.msg-thread__headline,.msg-entity-lockup__entity-subtitle,.artdeco-entity-lockup__subtitle')||
 (same && card.querySelector('.msg-s-profile-card__headline,.artdeco-entity-lockup__subtitle'))
return [name,profile,scroller,messages,pane.innerText,false,subtitle?.innerText?.trim()||'']
"""


def conversation(driver,expected,thread):
    def read():
        result=driver.execute_script(PANE)
        if result and ' '.join(result[0].casefold().split())==' '.join(expected.casefold().split()):
            if result[5]:
                raise GroupChat
            return result
    name,profile,scroller,rows,text,group,headline=wait_for(read,20)
    last_text=text
    stable=0
    for _ in range(500):
        driver.execute_script('arguments[0].scrollTop=0',scroller)
        time.sleep(.8)
        current=wait_for(read)
        if current[1]!=profile:
            raise ThreadError('Conversation changed while scrolling.')
        headline=current[6] or headline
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
            raise ThreadError('Could not verify message continuity. No profile updated for this thread.')
        rows=new[:-overlap]+rows
        last_text=current[4]
    else:
        raise ThreadError('Thread still loading. No partial profile update.')
    return dict(thread=thread,name=name,profile=profile,group=group or ',' in name,
                messages=[r[2] for r in rows],events=[r[1] for r in rows],senders=[r[3] for r in rows],
                pane=last_text,headline=headline)


class GroupChat(Exception):
    pass


class ThreadError(RuntimeError):
    """A single thread could not be verified. Never import its partial content."""


def capture(driver,check,key,name,link):
    if ',' in name or driver.execute_script("""
      const row=arguments[0].closest('.msg-conversation-listitem,li')
      return !!row?.querySelector('.msg-conversation-listitem__group-photo,.msg-conversation-listitem__group-avatar,[aria-label="Group conversation"]')
    """,link):
        raise GroupChat
    old=check()
    href=link.get_attribute('href') or ''
    link.click()
    time.sleep(.7)
    def selected():
        path=check()
        if '/thread/' not in path:
            return None
        thread=path.split('/thread/')[1].strip('/')
        if '/thread/' in href:
            return thread if thread==key else None
        return thread if old!=path or driver.execute_script(
            "return !!arguments[0].closest('.msg-conversation-listitem--active,[aria-selected=true],.msg-conversations-container__convo-item--active')",link) else None
    thread=wait_for(selected)
    data=conversation(driver,name,thread)
    if check().split('/thread/')[-1].strip('/')!=thread:
        raise ThreadError('Thread changed before saving.')
    return data


def collect(driver,output,paths,limit=0,*,report=print,job=None):
    from selenium.common.exceptions import (StaleElementReferenceException,
        ElementNotInteractableException,ElementClickInterceptedException)
    transient=(StaleElementReferenceException,ElementNotInteractableException,ElementClickInterceptedException)
    def check():
        url=urlsplit(driver.current_url)
        if url.scheme!='https' or url.hostname!='www.linkedin.com' or not url.path.startswith('/messaging/'):
            raise RuntimeError('Firefox left LinkedIn messaging. Please sign in again.')
        return url.path
    def listing():
        check()
        return driver.execute_script(LIST)
    def reset():
        state=listing()
        if state:
            driver.execute_script('arguments[0].scrollTop=0',state[0])
            return True
    wait_for(reset,30)
    time.sleep(.8)
    seen=set()
    failed={}
    skipped=groups=0
    bottom_since=None
    signature=None
    stalls=0
    advances=0
    while True:
        scroller,rows,top,height,total,more,loading=wait_for(listing,30)
        current=(total,tuple(row[0] for row in rows))
        if current!=signature:
            signature=current
            bottom_since=None
            stalls=0
        pending=next((row for row in rows if row[0] not in seen),None)
        if pending:
            bottom_since=None
            key,name,link=pending
            checkpoint=hashlib.sha256(str(key).encode()).hexdigest()
            if job and checkpoint in job.done:
                seen.add(key)
                continue
            try:
                data=capture(driver,check,key,name,link)
            except GroupChat:
                seen.add(key)
                groups+=1
                if job: job.update("Exporting",groups=groups)
                report(f'Skipped group conversation · {groups} so far.')
                continue
            except transient+(TimeoutError,ThreadError) as exc:
                check()
                failed[key]=failed.get(key,0)+1
                if failed[key]<2:
                    report(f'Retrying one conversation ({type(exc).__name__}).')
                    time.sleep(1)
                    continue
                seen.add(key)
                skipped+=1
                if job: job.update("Exporting",failed=skipped)
                report(f'Skipped {skipped} unverified conversations so far ({type(exc).__name__}). Continuing.')
                continue
            seen.add(key)
            path=output/(hashlib.sha256(data['thread'].encode()).hexdigest()+'.json')
            if path in paths:
                continue
            if path.exists():
                previous=json.loads(path.read_text())
                if (len(previous['messages'])>len(data['messages']) or
                        previous.get('profile') and previous['profile'].split('?')[0]!=data['profile'].split('?')[0]):
                    skipped+=1
                    report('Kept an earlier copy because the profile changed or fewer messages loaded.')
                    continue
            with tempfile.NamedTemporaryFile(mode='w',dir=output,delete=False) as tmp:
                json.dump(data,tmp,ensure_ascii=False)
            os.replace(tmp.name,path)
            paths.append(path)
            if job: job.saved(checkpoint,path)
            report(f'Saved {len(paths)} conversations.')
            if limit and len(paths)>=limit:
                report('Reached the requested limit.')
                return
            continue
        if not height:
            raise RuntimeError('The conversation list is hidden. Maximize Firefox and retry.')
        try:
            if top+height<total-2:
                bottom_since=None
                amount=max(1,int(height*.75))
                report(f'Scrolling down the conversation list · {int(top+height)} of {int(total)} px loaded.')
                driver.execute_script('arguments[0].scrollBy(0,arguments[1])',scroller,amount)
                time.sleep(.7)
                after=wait_for(listing)
                if after[2]<=top and current==(after[4],tuple(row[0] for row in after[1])):
                    stalls+=1
                    if stalls>=4:
                        raise RuntimeError('Conversation list stopped moving before the bottom. Check Firefox.')
                    from selenium.webdriver.common.action_chains import ActionChains
                    from selenium.webdriver.common.actions.wheel_input import ScrollOrigin
                    ActionChains(driver).scroll_from_origin(ScrollOrigin.from_element(after[0]),0,amount).perform()
                else:
                    stalls=0
                time.sleep(.4)
                continue
            if bottom_since is None:
                bottom_since=time.monotonic()
                advances=0
                report('At the bottom of the loaded list. Checking for older conversations…')
            elapsed=time.monotonic()-bottom_since
            if more and not loading and advances<3:
                more.click()
                advances+=1
            elif elapsed>=15 and not loading and not more and rows:
                break
            elif elapsed>=45:
                raise RuntimeError('The inbox is still loading or no rows are readable. Completion could not be verified.')
            else:
                driver.execute_script('arguments[0].scrollTop=arguments[0].scrollHeight',scroller)
            time.sleep(1)
        except transient:
            time.sleep(.5)
    report(f'End of loaded inbox · {len(paths)} saved, {groups} groups excluded, {skipped} unverified.')
    if skipped:
        raise RuntimeError('Finished scrolling with skipped chats. Completed conversations were saved.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path.home()/'Downloads'/'LinkedIn Conversations')
    parser.add_argument('--limit',type=int,default=0)
    parser.add_argument('--import-only',action='store_true')
    parser.add_argument('--fresh',action='store_true',help='Discard this interrupted checkpoint and refresh all chats')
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
    from .export_progress import Run
    profile=export_browser.choose(HOME)
    job=Run('LinkedIn',output,profile,fresh=args.fresh)
    paths=job.paths
    complete=False
    log=HOME/'last-run.log'
    def report(message):
        print(message,flush=True)
        with log.open('a') as out:
            print(time.strftime('%H:%M:%S'),message,file=out)
    log.write_text('')
    report('LinkedIn exporter v3 · direct chats only · progress log '+str(log))
    driver,proc=export_browser.start(profile)
    try:
        driver.get(URL)
        input('Sign in and select the inbox in Firefox. Opening chats may mark them read. Press Return here to start. ')
        collect(driver,output,paths,args.limit,report=report,job=job)
        complete=True
    except BaseException as exc:
        report(f'Stopped after {len(paths)} saved conversations ({type(exc).__name__}).')
        raise
    finally:
        try:
            export_browser.stop(driver,proc)
        finally:
            print('Local JSON transcripts:',output)
            job.update('Importing')
            try:
                counts=linkedin_messages.run(paths)
            except BaseException:
                job.finish(False,dict(failed=1))
                raise
            job.finish(complete,counts)


if __name__=='__main__':
    try:
        main()
    except (KeyboardInterrupt,RuntimeError,TimeoutError) as exc:
        raise SystemExit(str(exc) or 'Stopped.')
