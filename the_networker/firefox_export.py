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

def browser(profile,folder,headless=False):
    from selenium import webdriver
    options=webdriver.FirefoxOptions()
    if headless:
        options.add_argument('-headless')
    options.add_argument('-profile')
    options.add_argument(str(profile))
    for key,value in {
        'browser.download.folderList':2,'browser.download.dir':str(folder),
        'browser.download.useDownloadDir':True,'browser.download.alwaysOpenPanel':False,
        'browser.helperApps.neverAsk.saveToDisk':'application/zip,application/x-zip-compressed,application/octet-stream',
        'dom.webnotifications.enabled':False,
    }.items():
        options.set_preference(key,value)
    return webdriver.Firefox(options=options)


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


class UnsupportedChat(Exception):
    pass


def export_one(driver,title,element,folder,timeout):
    element.click()
    header="document.querySelector('#main header')"
    wait_for(lambda:driver.execute_script("""
      return [...document.querySelectorAll('#main header span[title]')].some(e=>e.title===arguments[0])
      """,title))
    menu=wait_for(lambda:control(driver,'Menu',header) or driver.execute_script("""
      return document.querySelector('#main header [data-icon="menu"]')?.closest('button,[role=button]')
    """))
    menu.click()
    menu_scope="document.querySelector('[role=application] [role=menu], [role=menu], [data-animate-dropdown]')"
    wait_for(lambda:driver.execute_script('return !!'+menu_scope))
    try:
        export=wait_for(lambda:control(driver,'Export chat',menu_scope),3)
    except TimeoutError:
        from selenium.webdriver.common.keys import Keys
        driver.switch_to.active_element.send_keys(Keys.ESCAPE)
        wait_for(lambda:driver.execute_script('return !'+menu_scope))
        raise UnsupportedChat from None
    export.click()
    dialog="document.querySelector('[role=dialog], [data-animate-modal-popup]')"
    all_messages=wait_for(lambda:control(driver,'All messages',dialog))
    if all_messages.get_attribute('aria-checked')!='true':
        all_messages.click()
    wait_for(lambda:control(driver,'Export',dialog)).click()
    result=wait_for(lambda:downloaded(folder),timeout)
    with zipfile.ZipFile(result) as archive:
        if archive.testzip() is not None:
            raise ValueError('Damaged ZIP')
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
    profile=HOME/'Firefox'
    profile.mkdir(parents=True,exist_ok=True)
    lock=(HOME/'export.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    output=args.output.expanduser().resolve()
    output.mkdir(parents=True,exist_ok=True)
    from . import export_import
    if args.import_only:
        export_import.run(sorted(output.glob('*.zip')))
        return
    completed=[]
    folder=Path(tempfile.mkdtemp(prefix='.incoming-',dir=output))
    driver=browser(profile,folder)
    saved=skipped=failed=0
    try:
        driver.get(URL)
        print('Link Firefox with your phone if needed. Use English, clear filters and let chats sync.')
        print('Opening chats can mark messages read. Keep the list stable. Ctrl-C stops the run.')
        input('Press Return when the All chat list is ready. ')
        def check():
            if urlsplit(driver.current_url)[:2]!=('https','web.whatsapp.com'):
                raise RuntimeError('Firefox left WhatsApp Web. Stopping.')
        check()
        def save(title,element,key):
            nonlocal saved,skipped,failed
            check()
            target=output/(key+'.zip')
            if target.exists() and zipfile.is_zipfile(target):
                completed.append(target)
                skipped+=1
                return False
            try:
                result=export_one(driver,title,element,folder,args.timeout)
            except UnsupportedChat:
                failed+=1
                print(f'Export unavailable for {key[:10]}. Skipping.',flush=True)
                return False
            except (TimeoutError,WebDriverException,ValueError) as exc:
                failed+=1
                print(f'Could not verify chat {key[:10]} ({type(exc).__name__}).',flush=True)
                # A late download must never be attributed to the next chat.
                raise RuntimeError('Stopped safely. Check Firefox and retry with the same output folder.') from None
            result.rename(target)
            completed.append(target)
            saved+=1
            print(f'Saved {saved} · {key[:10]}',flush=True)
            time.sleep(1)
            return True
        wait_for(lambda:driver.execute_script(ROWS),60)
        stopped=scan(driver,'main',save,args.limit)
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
    finally:
        print(f'{saved} saved, {skipped} previously saved, {failed} failed. Output: {output}')
        driver.quit()
        if not any(folder.iterdir()):
            folder.rmdir()
        if completed and not args.export_only:
            export_import.run(completed)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path.home()/'Downloads'/'WhatsApp Exports')
    parser.add_argument('--limit',type=int,default=0,help='Stop after this many new exports (default unlimited)')
    parser.add_argument('--timeout',type=int,default=300,help='Seconds to wait for each ZIP')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--import-only',action='store_true',help='Import all completed ZIPs in the output folder without Firefox')
    mode.add_argument('--export-only',action='store_true',help='Download without updating Live contacts')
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
