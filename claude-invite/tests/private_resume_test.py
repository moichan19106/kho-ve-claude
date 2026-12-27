"""Verify review, interrupted check and manual resume with an isolated Chromium profile."""
import tempfile, shutil, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import EXT,setup,cookies,Handler
from desktop_watch import isolated_test
sys.path.insert(0,str(EXT.parent/"native"))
from store import Store
from host import clean

if sys.platform!='win32':raise SystemExit('Windows only')
isolated_test()
sys.stdout=sys.stderr=open(sys.argv[2],'w',encoding='utf8')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,sync_playwright() as p:
    root=Path(tmp)
    db=Store(clean,root/'db',root)
    local=setup(tmp)
    ext=root/'ext'
    shutil.copytree(EXT,ext)
    panel=ext/'panel.html'
    panel.write_text(panel.read_text('utf8').replace('<script src="app.js">','<script src="bridge.js"></script><script src="app.js">'),'utf8')
    (ext/'bridge.js').write_text("""
    chrome.runtime.connectNative=()=>{let emit;return {
      onDisconnect:{addListener:()=>{}},onMessage:{addListener:fn=>emit=fn},disconnect(){},
      postMessage:async msg=>{
        if(msg.op==="store")emit({data:await requestDB(msg.request),seq:msg.seq});
        else if(msg.op==="check")emit({state:"unknown",throttle:true,reason:"Cần xác minh trình duyệt"});
      }
    }};
    window.checkWindows=[];window.navWindows=[];
    const getWindow=chrome.windows.get.bind(chrome.windows);
    window.observedStates=[];
    chrome.windows.get=async id=>{
      const w=await getWindow(id);
      if(w.incognito&&window.testMinimizeFailure)return {...w,state:"normal"};
      if(w.incognito)observedStates.push([w.state,w.focused,w.type]);
      return w;
    };
    const update=chrome.tabs.update.bind(chrome.tabs);
    chrome.tabs.update=async (id,opts)=>{
      const tab=await chrome.tabs.get(id);
      const win=await chrome.windows.get(tab.windowId);
      if(win.incognito)navWindows.push([win.state,win.focused]);
      return update(id,opts);
    };
    chrome.windows.onCreated.addListener(w=>{if(w.incognito)checkWindows.push([w.state,w.focused])});
    """,'utf8')
    ctx=p.chromium.launch_persistent_context(str(root/'profile'),channel='chromium',headless=False,
        args=[f"--disable-extensions-except={ext}",f"--load-extension={ext}",'--disable-background-networking',
        '--no-proxy-server','--ignore-certificate-errors','--disable-quic',f'--host-resolver-rules=MAP * 127.0.0.1:{local.server_port}'])
    try:
        eid=(ctx.service_workers or [ctx.wait_for_event('serviceworker',timeout=8000)])[0].url.split('/')[2]
        page=ctx.pages[0]
        page.set_default_timeout(9000)
        page.goto('chrome://extensions/?id='+eid)
        switch=page.locator('extensions-toolbar #devMode')
        if switch.get_attribute("aria-pressed")!="true" and switch.get_attribute("aria-checked")!="true":switch.click()
        page.locator('#allow-incognito cr-toggle').click()
        page.wait_for_timeout(1500)
        page=ctx.new_page()
        page.set_default_timeout(9000)
        page.expose_function("requestDB",db.request)
        errors=[]
        cdp=ctx.new_cdp_session(page)
        sources={}
        cdp.on('Runtime.exceptionThrown',lambda event:errors.append(event['exceptionDetails']['text']))
        cdp.on('Debugger.scriptParsed',lambda event:sources.update({event['url'].split('/')[-1]:event['scriptId']}))
        for domain in ('Runtime','Log','Network','Debugger'):cdp.send(domain+'.enable')
        page.on("pageerror",lambda e:errors.append(str(e)))
        db.request(dict(cmd="import",items=[dict(url="https://claude.ai/referral/LocalTest123")]))
        page.goto('chrome-extension://'+eid+'/panel.html')
        page.locator('#connection.ready').wait_for()
        for script in ('core.js','app.js','check.js','runner.js'):
            loaded=cdp.send('Debugger.getScriptSource',{'scriptId':sources[script]})['scriptSource']
            assert loaded.replace('\r\n','\n')==(EXT/script).read_text('utf8'),script
        print('DevTools',cdp.send('Browser.getVersion')['product'],'verified 4 scripts')
        cdp.send('Debugger.disable')
        assert page.evaluate("new Promise(r=>chrome.extension.isAllowedIncognitoAccess(r))")
        def until(status):
            for i in range(80):
                page.wait_for_timeout(200)
                job=db.request(dict(cmd='status'))
                if job and job['status']==status:return job
                if status=='done' and job and job['status']=='paused' and i>6:break
            raise AssertionError((job and (job['status'],job['reason']),errors,page.evaluate('observedStates')))
        page.click('#review')
        assert page.input_value('#engine')=='private'
        page.click('#go')
        assert until('done')['counts'][0]['state']=='ok'
        ticket=db.request(dict(cmd='list'))['items'][0]
        assert ticket['checked']>0
        page.locator('#review:enabled').wait_for()
        page.locator('.checkBtn').first.click()
        page.locator('#setup details').evaluate('(el)=>el.open=true')
        page.select_option('#engine','headless')
        page.click('#go')
        paused=until('paused')
        assert paused['mode']=='single' and paused['counts'][0]['state']=='pending'
        assert db.request(dict(cmd='list'))['items'][0]==ticket
        page.locator('#resumeEngine').wait_for()
        assert page.input_value('#resumeEngine')=='headless'
        page.select_option('#resumeEngine','private')
        page.wait_for_timeout(2600)
        assert page.input_value('#resumeEngine')=='private'
        assert db.request(dict(cmd='status'))['status']=='paused'
        page.click('#toggle')
        finished=until('done')
        assert finished['id']==paused['id'] and finished['config']['engine']=='private'
        assert finished['counts'][0]['state']=='ok' and db.request(dict(cmd='list'))['items'][0]['checked']>ticket['checked']
        print('private windows',page.evaluate('checkWindows'),page.evaluate('navWindows'))
        assert page.evaluate('navWindows')==[['minimized',False]]*2
        assert len(page.evaluate('checkWindows'))==2 and cookies==[None,None]
        assert page.evaluate("chrome.windows.getAll().then(ws=>!ws.some(w=>w.incognito))")
        saved=db.request(dict(cmd='list'))['items'][0]
        for status in (429,503,403):
            Handler.ticket_error=status
            db.request(dict(cmd='start',mode='single',id=ticket['id']))
            paused=until('paused')
            assert str(status) in paused['reason'] and paused['counts'][0]['state']=='pending',paused['reason']
            assert db.request(dict(cmd='list'))['items'][0]==saved
            print('HTTP',status,'paused, previous result and timestamp unchanged')
            db.request(dict(cmd='control',job=paused['id'],action='stop'))
        Handler.ticket_error=None
        assert page.evaluate('navWindows')==[['minimized',False]]*5
        page.evaluate('window.testMinimizeFailure=true')
        db.request(dict(cmd='start',mode='single',id=ticket['id']))
        failed=until('paused')
        assert 'không thu nhỏ' in failed['reason'] and failed['counts'][0]['state']=='pending'
        assert db.request(dict(cmd='list'))['items'][0]==saved
        assert len(page.evaluate('navWindows'))==5 and cookies==[None,None]
        page.evaluate('window.testMinimizeFailure=false')
        for key,signal in [('Guest','guestValid'),('Dead','guestInvalid'),('Null','noRecord'),('Wrong','conflict'),('Contest','contest'),('Limit',None)]:
            r=page.evaluate("key=>checkOne('https://claude.ai/referral/'+key+'Fixture',()=>false,()=>{})",key)
            assert r.get('signal')==signal and bool(r.get('throttle'))==(key=='Limit'),(key,r)
            if key=='Dead':assert r['state']=='dead'
            print(key,signal)
        assert page.evaluate('navWindows')==[['minimized',False]]*11
        assert page.evaluate("chrome.windows.getAll().then(ws=>!ws.some(w=>w.incognito))")
        assert not errors,errors
        print('PASS private review, interrupted single preserves timestamp, explicit resume checks same ticket')
    finally:
        ctx.close()
        local.shutdown()
