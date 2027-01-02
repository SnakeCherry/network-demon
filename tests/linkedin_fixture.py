"""Opt-in Firefox check against a localhost inbox. No LinkedIn credentials."""
import json
import tempfile
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from the_networker import linkedin_export as export,export_browser


class Inbox(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.end_headers()
        self.wfile.write(b"""<main>
        <div class="msg-conversations-container__conversations-list" style="height:96px;overflow:auto"><div class="rows"></div></div>
        <header><a class="msg-thread__link-to-profile"></a><div class="msg-entity-lockup__entity-subtitle"></div></header>
        <div role="log" style="overflow:auto;height:45px"></div>
        <script>
        const pane=document.querySelector('[role=log]')
        const list=document.querySelector('main>div')
        const box=list.querySelector('.rows')
        list.className='msg-conversations-container'
        box.className='msg-conversations-container__conversations-list'
        let started=false
        list.addEventListener('scroll',()=>{
          if(list.scrollTop+list.clientHeight>=list.scrollHeight-1&&!started){
            started=true
            setTimeout(()=>{add(5);add(6)},6500)
          }
        })
        for(let i=1;i<=4;i++)add(i)
        function add(i){
          const name=i<3?'Lee Bell':'Jo Hall '+i
          const row=document.createElement('div')
          row.className='msg-conversation-listitem'
          row.style.height='65px'
          row.innerHTML='<a href="/messaging/thread/'+i+'/"><h3>'+name+'</h3></a>'
          if(i===2)row.insertAdjacentHTML('beforeend','<i aria-label="Group conversation"></i>')
          box.append(row)
          row.onclick=e=>{
            e.preventDefault()
            history.pushState(null,'','/messaging/thread/'+i+'/')
            const title=document.querySelector('.msg-thread__link-to-profile')
            title.href='https://www.linkedin.com/in/lee'+i
            title.classList.toggle('msg-thread__group-name',i===5)
            title.innerText=name
            title.nextElementSibling.innerText="Student, Club President "+i
            pane.innerHTML='<p data-message-body>First '+i+'</p><p data-message-body>Last '+i+'</p>'
            pane.scrollTop=500
            pane.onscroll=()=>{if(pane.scrollTop===0&&pane.children.length===2)
              pane.insertAdjacentHTML('afterbegin','<p data-message-body>Older '+i+'</p>')}
          }
        }
        </script></main>""")


with tempfile.TemporaryDirectory() as tmp,ThreadingHTTPServer(('127.0.0.1',0),Inbox) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    root=Path(tmp)
    profile=root/'profile'
    profile.mkdir()
    (profile/"user.js").write_text('user_pref("marionette.port", 0);')
    driver,proc=export_browser.start(profile,headless=True)
    try:
        base='http://127.0.0.1:'+str(server.server_port)
        driver.get(base+'/messaging/')
        driver.execute_script("localStorage.setItem('example','retained')")
        export_browser.stop(driver,proc)
        driver,proc=export_browser.start(profile,headless=True)
        driver.get(base+'/messaging/')
        assert driver.execute_script("return localStorage.getItem('example')")=='retained'
        class Local:
            execute_script=driver.execute_script
            @property
            def current_url(self):
                assert driver.current_url.startswith(base+'/')
                return driver.current_url.replace(base,'https://www.linkedin.com')
        paths=[]
        export.collect(Local(),root,paths)
        assert len(set(paths))==len(paths)==4
        for path in paths:
            data=json.loads(path.read_text())
            assert data["headline"]=="Student, Club President "+data["thread"]
            assert data['thread'] not in ('2','5')
            assert data['messages']==[m+' '+data['thread'] for m in ('Older','First','Last')],data
        print('Verified four direct threads and two skipped groups, nested scrolling, delayed inbox rows and lazy-loaded history.')
    finally:
        export_browser.stop(driver,proc)
        server.shutdown()
