"""Opt-in integration test with a real Firefox and entirely fictional local data."""
from pathlib import Path
import base64
import tempfile
import zipfile
from the_networker.firefox_export import scan,export_one,GroupChat
from the_networker import export_browser

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    profile=root/'profile'
    folder=root/'incoming'
    profile.mkdir()
    (profile/"user.js").write_text('user_pref("marionette.port", 0);')
    folder.mkdir()
    with zipfile.ZipFile(root/'test.zip','w') as z:
        z.writestr('chat.txt','Fictional message')
    data=base64.b64encode((root/'test.zip').read_bytes()).decode()
    page=root/'index.html'
    page.write_text('''<div id="pane-side" style="height:110px;overflow:auto"></div>
<div id="main"><header><span title=""></span><button onclick="menu.hidden=false">Menu</button></header></div>
<div id="menu" role="menu" hidden><button onclick="menu.hidden=true;modal.hidden=false;send.style.pointerEvents='none';setTimeout(()=>send.style.pointerEvents='auto',400)">Export chat</button></div>
<div id="modal" role="dialog" hidden><label><input type=radio>All messages</label>
<button style="width:0;height:0;padding:0;border:0;overflow:hidden">Export</button><button id="send" onclick="modal.hidden=true;file.click()">Export</button></div>
<a id="file" download="chat.zip" href="data:application/zip;base64,'''+data+'''"></a>
<script>for(const name of ['A','B','B','C','D','E']){
 const row=document.createElement('div')
 row.setAttribute('role','row')
 row.style.height='48px'
 row.innerHTML='<span dir="auto" title="'+name+'">'+name+'</span>'
 row.onclick=()=>document.querySelector('header span').title=name
 document.querySelector('#pane-side').append(row)
}</script>''')
    driver,proc=export_browser.start(profile,folder,True)
    assert export_browser.busy(profile)
    try:
        driver.get(page.as_uri())
        keys=set()
        def save(title,el,key):
            assert key not in keys
            export_one(driver,title,el,folder,10).rename(root/(key+'.zip'))
            keys.add(key)
            return True
        assert not scan(driver,'main',save,0)
        assert len(keys)==6
        driver.execute_script("""
          document.querySelector('header').innerHTML='<h2 dir="auto">B</h2><div role="button" aria-label="More options" onclick="menu.hidden=false"></div>'
          document.querySelector('header div').textContent='…'
          menu.removeAttribute('role')
          menu.querySelector('button').textContent='Export chat…'
          modal.removeAttribute('role')
          modal.setAttribute('aria-modal','true')
          document.querySelectorAll('[role=row]')[1].onclick=()=>{}
        """)
        row=driver.execute_script('return document.querySelectorAll("[role=row]")[1]')
        export_one(driver,'B',row,folder,10).rename(root/'alternate.zip')
        driver.execute_script("const r=modal.querySelector('input');r.checked=true;r.parentElement.onclick=()=>{window.reclicked=true}")
        stages=[]
        assert export_one(driver,'B',row,folder,10,check_only=True,progress=stages.append) is None
        assert not list(folder.iterdir()) and stages[-1]=='locating enabled Export button'
        assert not driver.execute_script('return window.reclicked')
        driver.execute_script("""
          modal.hidden=true
          menu.insertAdjacentHTML('afterbegin','<button>Exit group</button>')
          document.onkeydown=e=>{if(e.key==='Escape')menu.hidden=true}
        """)
        try:
            export_one(driver,'B',row,folder,10)
        except GroupChat:
            assert not list(folder.iterdir())
            assert driver.execute_script('return modal.hidden && menu.hidden')
        else:
            raise AssertionError('Group was not skipped')
        driver.execute_script("rowMarker=arguments[0];rowMarker.dataset.icon='default-community';rowMarker.onclick=()=>window.openedGroup=true",row)
        try:
            export_one(driver,'B',row,folder,10)
        except GroupChat:
            assert not driver.execute_script('return window.openedGroup')
        else:
            raise AssertionError('Community row opened')
        print('Verified visible heading, unlabelled popup and More options variant.')
        print('Six Firefox downloads verified, including duplicate titles and scrolling.')
    finally:
        export_browser.stop(driver,proc)
