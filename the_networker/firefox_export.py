"""Export WhatsApp Web chats through visible Firefox controls, one ZIP at a time."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlsplit
import zipfile

HOME=Path.home()/'Library'/'Application Support'/'Networker WhatsApp Export'
URL='https://web.whatsapp.com/'

# Only inspect rendered sidebar rows. Virtualized rows get recycled while scrolling.
ROWS="""
const pane=document.querySelector('[data-networker-archive]')||document.querySelector('#pane-side')
if(!pane)return null
const box=pane.getBoundingClientRect(), rows=[]
for(const row of pane.querySelectorAll('[role=row], [role=listitem]')){
 const title=row.querySelector('span[title][dir], span[title]')
 const r=row.getBoundingClientRect()
 if(!title||!title.title||r.bottom<=box.top||r.top>=box.bottom||!r.height)continue
 rows.push([title.title,Math.round(r.top-box.top+pane.scrollTop),title])
}
return [rows,pane.scrollTop,pane.clientHeight,pane.scrollHeight]
"""

def wait_for(check,seconds=12):
    from selenium.common.exceptions import StaleElementReferenceException
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            result=check()
            if result:
                return result
        except StaleElementReferenceException:
            pass
        time.sleep(.25)
    raise TimeoutError('Control or download did not appear')


def control(driver,label,scope='document'):
    return driver.execute_script("""
    const root="""+scope+"""
    if(!root)return null
    const matches=[...root.querySelectorAll('button,[role=button],[role=menuitem],[role=radio],label,span,div')]
      .filter(e=>e.getClientRects().length && (e.getAttribute('aria-label')===arguments[0] ||
        e.title===arguments[0] || e.innerText?.trim()===arguments[0]))
    const el=matches.pop()
    return el?.closest('button,[role=button],[role=menuitem],[role=radio],label')||el||null
    """,label)


def downloaded(folder):
    files=list(folder.iterdir())
    if len(files)!=1 or files[0].suffix.lower()!='.zip':
        return None
    try:
        with zipfile.ZipFile(files[0]) as archive:
            if any(i.filename.lower().endswith('.txt') and i.file_size for i in archive.infolist()):
                return files[0]
    except (OSError,zipfile.BadZipFile):
        pass
    return None


class GroupChat(Exception):
    """Expected exclusion, not a failed download."""


class UnsupportedChat(Exception):
    pass


class ExportTimeout(TimeoutError):
    pass


def step(label,check,seconds=15):
    try:
        return wait_for(check,seconds)
    except TimeoutError:
        raise ExportTimeout(label) from None


def chat_open(driver,title):
    return driver.execute_script(r"""
      const clean=s=>(s||'').normalize('NFC').replace(/[\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g,'').replace(/\s+/g,' ').trim()
      const header=document.querySelector('#main header, [data-testid="conversation-header"]')
      if(!header)return false
      const expected=clean(arguments[0])
      return !!expected && [header,...header.querySelectorAll('[title],span,[dir],h1,h2,[role=heading]')]
          .some(e=>e.getClientRects().length &&
            [e.title,e.getAttribute('aria-label'),e.innerText?.split('\n')[0]].some(s=>clean(s)===expected))
    """,title)


def chat_menu(driver):
    return driver.execute_script("""
      const header=document.querySelector('#main header, [data-testid="conversation-header"]')
      if(!header)return null
      const menu=[...header.querySelectorAll('button,[role=button],[data-icon]')].find(e=>
        e.getClientRects().length && [e.title,e.getAttribute('aria-label'),e.dataset.icon,e.innerText?.trim()].some(
          s=>/^(menu|more options|more|more-vertical|dots-vertical|menu-vertical|more-options)$/i.test(s||'')))
      return menu?.closest('button,[role=button]')||menu||null
    """)


def popup(driver,*labels):
    # Limit unlabelled fallbacks to controls outside the conversation and sidebar.
    return driver.execute_script(r"""
      const clean=s=>(s||'').replace(/[\u200e\u200f]/g,'').trim().replace(/…$|\.{3}$/,'').toLowerCase()
      const labels=arguments[0].map(clean)
      const selector='button,[role=button],[role=menuitem],[role=radio],label'
      const scopes='[role=menu],[data-animate-dropdown],[role=dialog],[aria-modal=true],[data-animate-modal-popup],[data-testid=popup-contents]'
      const roots=[...document.querySelectorAll(scopes),document.body]
      for(const root of roots){
        const candidates=root.querySelectorAll(selector+',li,span,div[tabindex]')
        for(const el of candidates){
          if(root===document.body && el.closest('#side,#pane-side,#main,[role=log],[contenteditable=true]'))continue
          if(!el.getClientRects().length||getComputedStyle(el).visibility==='hidden')continue
          if(![el.title,el.getAttribute('aria-label'),el.innerText].some(v=>labels.includes(clean(v))))continue
          const button=el.closest(selector)||el
          if(button.disabled||button.getAttribute('aria-disabled')==='true')continue
          const r=button.getBoundingClientRect()
          if(!r.width||!r.height||button.closest('[hidden],[inert],[aria-hidden=true]'))continue
          const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)
          if(!hit||!button.contains(hit))continue
          return button
        }
      }
      return null
    """,list(labels))


def click_control(driver,label,find,folder=None):
    """Reacquire controls replaced during animations. Don't replay a delivered click."""
    from selenium.common.exceptions import ElementClickInterceptedException,ElementNotInteractableException
    def attempt():
        if folder is not None and any(folder.iterdir()):
            return True
        button=find()
        if button is None:
            return False
        try:
            button.click()
        except (ElementClickInterceptedException,ElementNotInteractableException):
            return False
        return True
    step(label,attempt)


def select_all_messages(driver):
    from selenium.common.exceptions import ElementNotInteractableException
    def attempt():
        label=popup(driver,'All messages','All messages in this chat','All time')
        if not label:
            return False
        def selected():
            return driver.execute_script("""
                const el=arguments[0]
                const input=el.control||el.querySelector('input[type=radio]')
                if(input)return input.checked
                return el.hasAttribute('aria-checked')?el.getAttribute('aria-checked')==='true':null
            """,label)
        if selected():
            return True
        try:
            label.click()
        except ElementNotInteractableException:
            return False
        return selected() is not False
    step('selecting All messages in the export dialog',attempt)


def save_download(result,output,key):
    # A list position is not an identity. Preserve prior versions until imported.
    from .export_import import describe
    raw=result.read_bytes()
    try:
        fingerprint=describe(raw)[1]
    except (ValueError,zipfile.BadZipFile,RuntimeError):
        fingerprint=hashlib.sha256(raw).hexdigest()
    target=output/(key+'-'+fingerprint+'.zip')
    result.replace(target)
    return target


def collective(driver,element=None):
    """Use WhatsApp controls and badges, never the chat name or message preview."""
    return driver.execute_script("""
      const root=arguments[0]?.closest('[role=row],[role=listitem]')||
        (!arguments[0] && document.querySelector('#main header,[data-testid="conversation-header"]'))
      if(!root)return false
      return [root,...root.querySelectorAll('[data-icon],[data-testid],[aria-label],[title]')].some(el=>{
        const badge=[el.dataset.icon,el.dataset.testid].some(value=>
          /^(default-group|community|communities|default-community|announcement|announcements|group-announcement|default-broadcast)(-|$)/i.test(value||''))
        const label=el.getAttribute('aria-label')||''
        return badge||/^(group chat|community|community announcements?|announcements? group|community group|communities)$/i.test(label)||
          [label,el.title].some(v=>/^(click here for |view )?(group|community) info$/i.test(v||''))
      })
    """,element)


def export_one(driver,title,element,folder,timeout,*,progress=lambda stage:None,check_only=False):
    if collective(driver,element):
        raise GroupChat
    progress('opening conversation')
    element.click()
    progress('checking conversation heading')
    step('matching the open conversation heading',lambda:chat_open(driver,title),25)
    if collective(driver):
        raise GroupChat
    progress('opening chat menu')
    click_control(driver,'opening the three-dot chat menu',lambda:chat_menu(driver))
    progress('locating Export chat')
    try:
        group_labels=('Group info','Exit group','Leave group','Report group','Group settings','Delete group',
                      'Community info','View community','Exit community','Leave community',
                      'Community settings','Manage community','View community info')
        step('finding Export chat in the conversation menu',lambda:popup(driver,'Export chat',*group_labels))
        if popup(driver,*group_labels):
            from selenium.webdriver.common.keys import Keys
            driver.switch_to.active_element.send_keys(Keys.ESCAPE)
            step('closing the group menu',lambda:not popup(driver,*group_labels))
            raise GroupChat
    except ExportTimeout:
        if not popup(driver,'Clear chat','Delete chat','Block','Exit group','Report'):
            raise
        from selenium.webdriver.common.keys import Keys
        driver.switch_to.active_element.send_keys(Keys.ESCAPE)
        step('closing the unsupported menu',lambda:not popup(driver,'Clear chat','Delete chat','Block','Exit group','Report'))
        raise UnsupportedChat from None
    progress('opening export dialog')
    click_control(driver,'opening the export dialog',lambda:popup(driver,'Export chat'))
    progress('selecting All messages')
    select_all_messages(driver)
    progress('locating enabled Export button')
    step('finding the enabled Export button',lambda:popup(driver,'Export'))
    if not chat_open(driver,title):
        raise ExportTimeout('rechecking the conversation before download')
    if check_only:
        print('Ready to export. Check complete without downloading or importing.',flush=True)
        return None
    progress('clicking Export')
    def submit():
        if not chat_open(driver,title):
            raise ExportTimeout('rechecking the conversation before download')
        return popup(driver,'Export')
    click_control(driver,'clicking the Export button',submit,folder)
    progress('waiting for a complete ZIP download')
    result=step('waiting for a complete ZIP download',lambda:downloaded(folder),timeout)
    progress('validating downloaded ZIP')
    with zipfile.ZipFile(result) as archive:
        if archive.testzip() is not None:
            raise ValueError('Damaged ZIP')
    from .export_import import group_archive
    if group_archive(result.read_bytes()):
        # Only discard the new temporary download, never a saved user file.
        result.unlink()
        raise GroupChat
    return result


def scan(driver,section,save,limit):
    pane="document.querySelector('[data-networker-archive],#pane-side')" if section=='main' else "document.querySelector('[data-networker-archive]')"
    driver.execute_script(pane+".scrollTop=0")
    time.sleep(.6)
    seen=set()
    counts={}
    bottom=0
    while bottom<3:
        rows,top,height,total=wait_for(lambda:driver.execute_script(ROWS))
        if not height or (not rows and not seen):
            raise RuntimeError('No chat rows detected. Check the list and interface language.')
        for title,y,element in rows:
            if (title,y) in seen:
                continue
            seen.add((title,y))
            counts[title]=counts.get(title,0)+1
            key=hashlib.sha256(json.dumps([section,title,counts[title]]).encode()).hexdigest()
            if save(title,element,key):
                limit-=1
                if limit==0:
                    return True
            # Re-read the DOM after each chat because Firefox may replace every row.
            break
        else:
            if top+height>=total-2:
                bottom+=1
            else:
                bottom=0
                before=driver.execute_script("return "+pane+".scrollTop")
                driver.execute_script(pane+".scrollBy(0,arguments[0])",int(height*.7))
                wait_for(lambda:driver.execute_script("return "+pane+".scrollTop")!=before,3)
            time.sleep(.65)
    return False


def run(args):
    from selenium.common.exceptions import WebDriverException
    import fcntl
    os.umask(0o077)
    from . import export_browser
    HOME.mkdir(parents=True,exist_ok=True)
    lock=(HOME/'export.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    output=args.output.expanduser().resolve()
    output.mkdir(parents=True,exist_ok=True)
    from . import export_import
    if args.check_storage:
        export_import.check_storage(sorted(output.glob('*.zip')))
        return
    if args.import_only:
        export_import.run(sorted(output.glob('*.zip')))
        return
    from .export_progress import Run
    profile=export_browser.choose(HOME)
    job=None if args.check else Run('WhatsApp',output,profile,fresh=args.fresh)
    completed=job.paths if job else []
    complete=False
    folder=Path(tempfile.mkdtemp(prefix='.incoming-',dir=output))
    driver,proc=export_browser.start(profile,folder)
    saved=failed=groups=0
    try:
        driver.get(URL)
        print('Check the signed-in account. Use English, clear filters and let chats sync.')
        print('Opening chats can mark messages read. Keep the list stable. Ctrl-C stops the run.')
        input('Press Return when the All chat list is ready. ')
        def check():
            if urlsplit(driver.current_url)[:2]!=('https','web.whatsapp.com'):
                raise RuntimeError('Firefox left WhatsApp Web. Stopping.')
        check()
        def save(title,element,key):
            nonlocal saved,failed,groups
            check()
            if job and key in job.done:
                return False
            stage='starting'
            def progress(label):
                nonlocal stage
                stage=label
                if not saved or args.verbose:
                    print(f'Chat {key[:10]} · {label}',flush=True)
            try:
                while True:
                    try:
                        result=export_one(driver,title,element,folder,args.timeout,
                                          progress=progress,check_only=args.check)
                        if args.check:
                            return True
                        break
                    except ExportTimeout as exc:
                        print(f'Chat {key[:10]} timed out while {exc}.',flush=True)
                        if 'ZIP' in str(exc):
                            print('Check Firefox downloads. A late ZIP cannot safely be assigned to another chat.')
                            raise
                        print('Check the conversation and dismiss any open dialog or menu. Do not start a manual download.')
                        if input('Press Return to retry this chat, or type q to stop: ').strip():
                            raise
                        check()
                        matches=[el for label,pos,el in driver.execute_script(ROWS)[0] if label==title]
                        if len(matches)!=1 or any(folder.iterdir()):
                            raise RuntimeError('Cannot safely retry. Restart with the same output folder.')
                        element=matches[0]
            except GroupChat:
                groups+=1
                if job: job.update("Exporting",groups=groups)
                print(f'Skipped group or community · {groups} so far.',flush=True)
                return False
            except UnsupportedChat:
                if args.check:
                    raise RuntimeError('The first conversation has no Export chat option.')
                failed+=1
                print(f'Export unavailable for {key[:10]}. Skipping.',flush=True)
                return False
            except (TimeoutError,WebDriverException,ValueError) as exc:
                failed+=1
                print(f'Chat {key[:10]} stopped while {stage} ({type(exc).__name__}).',flush=True)
                # A late download must never be attributed to the next chat.
                raise RuntimeError('Stopped safely. Check Firefox and retry with the same output folder.') from None
            target=save_download(result,output,key)
            completed.append(target)
            job.saved(key,target)
            saved+=1
            print(f'Saved {saved} · {key[:10]}',flush=True)
            time.sleep(1)
            return True
        wait_for(lambda:driver.execute_script(ROWS),60)
        stopped=scan(driver,'main',save,1 if args.check else args.limit)
        if not stopped:
            check()
            driver.execute_script("document.querySelector('#pane-side').scrollTop=0")
            time.sleep(1)
            archived=driver.execute_script("""
              return document.querySelector('#side [data-icon=archived],#side [data-icon=archive]')?.closest('[role=button],button')
            """) or control(driver,'Archived',"document.querySelector('#side')")
            if archived:
                archived.click()
                # Require a visible archive heading and use its own scrolling list.
                wait_for(lambda:driver.execute_script("""
                  const heading=[...document.querySelectorAll('header *,h1,h2')]
                    .find(e=>e.getClientRects().length && e.innerText?.trim()==='Archived')
                  if(!heading)return false
                  for(let parent=heading.parentElement;parent;parent=parent.parentElement){
                    const row=[...parent.querySelectorAll('[role=row] span[title],[role=listitem] span[title]')]
                      .find(e=>e.getClientRects().length && document.elementFromPoint(...center(e))?.closest('[role=row],[role=listitem]')===e.closest('[role=row],[role=listitem]'))
                    if(!row)continue
                    for(let p=row.parentElement;p&&p!==parent;p=p.parentElement){
                      if(p.id==='pane-side'||['scroll','auto'].includes(getComputedStyle(p).overflowY)){
                        p.dataset.networkerArchive='true'
                        return true
                      }
                    }
                  }
                  function center(e){const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}
                  return false
                """))
                time.sleep(1)
                print('Checking archived chats…')
                scan(driver,'archive',save,args.limit-saved)
            else:
                print('No Archived control detected. Archived chats were not checked.')
        if failed:
            raise RuntimeError('Some chats could not be exported. See counts below.')
        complete=True
    finally:
        print(f'{saved} downloaded, {groups} groups or communities skipped, {failed} failed. Output: {output}')
        export_browser.stop(driver,proc)
        if not any(folder.iterdir()):
            folder.rmdir()
        if job:
            counts={}
            try:
                if completed and not args.export_only:
                    job.update('Importing')
                    counts=export_import.run(completed) or {}
            except BaseException:
                job.finish(False,dict(failed=1))
                raise
            job.finish(complete,dict(counts,failed=failed+counts.get('failed',0)))


def main():
    print('WhatsApp exporter v7 · direct chats only',flush=True)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path.home()/'Downloads'/'WhatsApp Exports')
    parser.add_argument('--limit',type=int,default=0,help='Stop after this many new exports (default unlimited)')
    parser.add_argument('--timeout',type=int,default=300,help='Seconds to wait for each ZIP')
    parser.add_argument('--verbose',action='store_true',help='Print each stage for every chat')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--check-storage',action='store_true',help='Check which ZIPs have verified copies in The Networker')
    mode.add_argument('--check',action='store_true',help='Check the first export dialog without downloading or importing')
    mode.add_argument('--import-only',action='store_true',help='Import all completed ZIPs in the output folder without Firefox')
    mode.add_argument('--export-only',action='store_true',help='Download without updating Live contacts')
    parser.add_argument('--fresh',action='store_true',help='Discard this interrupted checkpoint and refresh all chats')
    args=parser.parse_args()
    if args.limit<0 or args.timeout<=0:
        parser.error('Use a nonnegative limit and positive timeout.')
    try:
        run(args)
    except KeyboardInterrupt:
        raise SystemExit('Stopped.')
    except (RuntimeError,TimeoutError,BlockingIOError) as exc:
        raise SystemExit(str(exc))


if __name__=='__main__':
    main()
