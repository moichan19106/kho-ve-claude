"""V3 browser, real DOM and SQLite, synthetic HTTPS and host bridge."""
import sys,shutil,tempfile,json
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import EXT,setup,visits,Handler
sys.path.insert(0,str(EXT.parent/"native"))
from store import Store
from host import clean
from unittest.mock import patch

def redirect(url,clean):
    return {"abcdef":"https://claude.ai/referral/ShortFound","CardDemo":"https://claude.ai/referral/CardURLDemo",
            "outsideTicket":"outside"}[url.split('/')[-1]]

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,sync_playwright() as p,patch('dedicated.resolve',side_effect=redirect):
    db=Store(clean,Path(tmp)/'db',Path(tmp))
    local=setup(tmp)
    ext=Path(tmp)/'extension'
    shutil.copytree(EXT,ext)
    panel=ext/'panel.html'
    panel.write_text(panel.read_text('utf8').replace('<script src="app.js">','<script src="mock.js"></script><script src="app.js">'),'utf8')
    (ext/'mock.js').write_text("""
    chrome.runtime.connectNative=()=>{let emit;return {
      onDisconnect:{addListener:()=>{}},onMessage:{addListener:fn=>emit=fn},
      postMessage:async({request,seq})=>emit({...await dbCall(request),seq})
    }};
    chrome.runtime.sendNativeMessage=async(host,msg)=>{
      if(msg.claim&&(await dbCall({...msg,cmd:'launch'})).data!==true)throw Error('Invalid dispatch');
      if(msg.url.includes('t.co'))throw Error('Unresolved link');
      if(msg.url.endsWith('/CardURLDemo'))return {state:'dead',reason:'Demo',dest:msg.url};
      if(msg.url.includes('VerifyMe'))return {state:'unknown',reason:'Cần xác minh trình duyệt',throttle:true};
      return {state:msg.url.includes('DeadLink')?'dead':'ok',reason:msg.url.includes('DeadLink')?'Demo':'Claude báo đã áp dụng',dest:msg.url};
    };
    """,'utf8')
    ctx=p.chromium.launch_persistent_context(str(Path(tmp)/"test-profile"),channel="chromium",headless=True,
        args=[f"--disable-extensions-except={ext}",f"--load-extension={ext}","--ignore-certificate-errors",
        "--disable-background-networking","--no-proxy-server","--disable-quic",
        f"--host-resolver-rules=MAP * 127.0.0.1:{local.server_port}"],viewport={"width":1180,"height":800})
    try:
        worker=(ctx.service_workers or [ctx.wait_for_event("serviceworker",timeout=8000)])[0]
        eid=worker.url.split("/")[2]
        page=ctx.pages[0]
        errors=[]
        def bridge(request):
            # This isolated profile mocks the dedicated checker, with no incognito grant.
            if request.get("cmd")=="start":request["engine"]="dedicated"
            try:return {'data':db.request(request)}
            except Exception as ex:
                errors.append(str(ex))
                return {'error':str(ex)}
        page.expose_function("dbCall",bridge)
        page.on("pageerror",lambda error:errors.append(str(error)))
        def until(expr):
            for _ in range(45):
                if page.evaluate(expr):return
                page.wait_for_timeout(200)
            raise RuntimeError(ascii([expr,db.request({'cmd':'status'}),errors]))
        page.goto("chrome-extension://"+eid+"/panel.html")
        page.set_default_timeout(7000)
        page.locator("#connection.ready").wait_for()
        assert page.input_value("#engine")=="private"
        page.click("#find")
        assert page.locator('[name=sources]:checked').count()==1
        with ctx.expect_page() as pending:
            page.click("#network")
        diagnostic=pending.value
        diagnostic.wait_for_selector("#status",state="visible",timeout=12000)
        diagnostic.wait_for_selector("#retry:enabled",timeout=15000)
        assert diagnostic.locator("td",has_text="Đọc được").count()==3,ascii(diagnostic.locator("tbody").inner_text())
        assert db.request({'cmd':'status'}) is None
        diagnostic.close()
        page.bring_to_front()
        visits.clear()
        page.evaluate("""() => {
            window.readerWindows = [];
            window.readerFocus = [];
            chrome.windows.onCreated.addListener(w=>readerWindows.push(w.id));
            chrome.tabs.onActivated.addListener(t=>readerFocus.push(t.tabId));
        }""")
        page.check('[value=Facebook][name]')
        page.check('[value=Reddit][name]')
        # The synthetic Facebook posts have no dates. X always requires dates.
        page.locator("#setup details").evaluate("(el)=>el.open=true")
        assert page.is_checked("#wideX") and not page.is_checked("#wide")
        page.uncheck("#wideX")
        page.check("#unknownDates")
        page.click("#go")
        until("document.querySelectorAll('#rows tr').length>=4")
        assert page.evaluate("readerWindows.length===0 && readerFocus.length===0")
        page.click("#toggle")
        page.wait_for_timeout(1900)
        assert db.request({'cmd':'status'})['status']=='paused'
        page.reload()
        until("document.querySelector('#toggle').textContent.includes('Tiếp')")
        page.click('#toggle')
        for _ in range(55):
            page.wait_for_timeout(500)
            data=db.request({'cmd':'list'})
            urls=[v['url'].split('/')[-1] for v in data['items']]
            if "ModalReply12" in urls and "ChildFound" in urls and data['counts'].get('ok',0)>=6 and any('type=comments' in path for host,path in visits):break
        assert any('type=comments' in path for host,path in visits)
        print(ascii(urls),ascii(data['job']['progress']),ascii(errors))
        assert {'RedReply12','VALID_Test','DeadLink12','NewReply12','ModalReply12','ChildFound','ShortFound','CardURLDemo'}==set(urls)
        assert data['job']['progress']['sources']['X']['cards']>=1
        assert not any(path=='/human/status/333' for _,path in visits)
        assert data['job']['progress']['sources']['X']['ignored']>=3
        assert data['job']['config']['includeTrial'] is False
        assert not db.request({'cmd':'list','query':'notpass'})['total']
        assert not db.request({'cmd':'list','query':'noise'})['total']
        stats=data['job']['keywords']
        assert stats and stats[0]['term']=='url' and stats[0]['added']>=2,stats
        until("document.querySelector('#feed').innerText.includes('URL /referral/')")
        page.click("#stop")
        page.wait_for_timeout(1600)
        assert db.request({'cmd':'status'})['status']=='done'
        for _ in range(15):
            if len(ctx.pages)==1:break
            page.wait_for_timeout(200)
        assert len(ctx.pages)==1,ascii([t.url for t in ctx.pages])
        page.click("#cards .ok")
        until("document.querySelectorAll('#rows tr').length===6")
        page.click('#rows .danger')
        page.wait_for_selector('#toast button')
        page.click('#toast button')
        page.click('#home')
        until("document.querySelectorAll('#rows tr').length===8")
        page.evaluate("document.querySelector('#toast').hidden=true")
        page.wait_for_timeout(300)
        page.screenshot(path=str(Path(tmp)/'preview.png'))
        page.click('#theme')
        until("document.documentElement.dataset.theme==='dark'")
        assert db.request({'cmd':'list'})['theme']=='dark'
        page.click("#rows .idBtn")
        assert page.locator("#detail").is_visible()
        page.click("#detail .close")
        page.keyboard.press("Control+k")
        assert page.locator('#query').evaluate('(el)=>el===document.activeElement')
        page.fill('#query','NoSuchTicket')
        page.wait_for_selector('#empty')
        page.click('#clearFilters')
        until("document.querySelectorAll('#rows tr').length===8")
        page.click('#theme')
        until("document.documentElement.dataset.theme==='light'")
        page.click('#reload')
        page.click("#logs")
        page.wait_for_selector('#history .entry')
        old=db.request({'cmd':'status'})
        page.locator("#history .runSettings button").first.click()
        assert page.locator('#setup').is_visible()
        assert page.locator('#months').input_value()==str(old['config']['months'])
        assert page.locator('#threads').is_checked()==old['config']['threads']
        assert db.request({'cmd':'status'})['id']==old['id']
        page.locator('#setup .close').first.click()
        page.click('#home')
        page.click("#importBtn")
        page.fill("#paste","https://claude.ai/ref/NewLink99")
        page.click("#ingest")
        page.click("#review")
        page.select_option("#scope","pending")
        page.click("#go")
        page.wait_for_timeout(3900)
        assert db.request({'cmd':'list'})['counts']['ok']==7
        Handler.deny_reddit=Handler.facebook_login=True
        page.click("#find")
        page.check('[value=Facebook][name]')
        page.check('[value=Reddit][name]')
        # The synthetic Facebook posts have no dates. X always requires dates.
        page.locator("#setup details").evaluate("(el)=>el.open=true")
        page.check("#unknownDates")
        page.click("#go")
        for _ in range(25):
            page.wait_for_timeout(400)
            report=db.request({'cmd':'status'})
            sources=report['progress'].get('sources',{})
            if sources.get('Reddit',{}).get('blocked') and 'đăng nhập' in sources.get('Facebook',{}).get('status','') and sources.get('X',{}).get('blocks',0)>0:break
        else:raise RuntimeError(ascii(sources))
        assert report['status']=='running'
        page.click('#stop')
        print("PASS Reddit 403, Facebook login and X running independently")
        page.wait_for_timeout(1850)
        visits.clear()
        Handler.slow_x=True
        Handler.search_failures=1
        db.request({'cmd':'start','engine':'dedicated','mode':'find','minutes':2,'sources':['X'],'threads':True})
        for _ in range(66):
            page.wait_for_timeout(450)
            report=db.request({'cmd':'status'})
            assert report['status']=='running',ascii(report)
            if db.request({'cmd':'list','query':'AfterSkip','state':'ok'})['total']:break
        else:raise AssertionError(ascii([report,visits]))
        assert db.request({'cmd':'list','query':'outsideTicket'})['total']==0
        assert report['progress']['inventory']['X']['outside']==1
        assert not any(path=='/heavy.jpg' for _,path in visits)
        assert any(path=='/human/status/1111' for _,path in visits)
        assert sum(path.startswith('/search') for _,path in visits)>=2
        db.request({'cmd':'control','job':report['id'],'action':'stop'})
        page.wait_for_timeout(2200)
        assert not page.evaluate("chrome.declarativeNetRequest.getSessionRules()")
        for _ in range(15):
            if len(ctx.pages)==1:break
            page.wait_for_timeout(200)
        assert len(ctx.pages)==1,ascii([t.url for t in ctx.pages])
        print("PASS slow feed retry, failed reply isolation, unknown skipped, next ticket checked, media rule cleanup")
        visits.clear()
        Handler.x_access=True
        for message in ('xác minh người thật','đang mở trang xác minh'):
            db.request({'cmd':'start','engine':'dedicated','mode':'find','minutes':1,'sources':['X']})
            for _ in range(35):
                page.wait_for_timeout(300)
                report=db.request({'cmd':'status'})
                if report['status']=='done':break
            assert report['status']=='done' and message in report['reason'], ascii(report)
            assert report['progress']['sources']['X']['blocked']
            assert sum(path.startswith('/search') for _,path in visits)==1, ascii(visits)
            assert not page.evaluate("chrome.declarativeNetRequest.getSessionRules()")
            assert len(ctx.pages)==2 and ctx.pages[1].url=='https://x.com/account/access'
        ctx.pages[1].close()
        print("PASS X verification redirect preserved, next search stopped before opening a tab")
        db.request({'cmd':'import','items':[{'url':'https://claude.ai/ref/VerifyMe'}]})
        tid=db.request({'cmd':'list','query':'VerifyMe'})['items'][0]['id']
        db.request({'cmd':'start','engine':'dedicated','mode':'single','id':tid})
        page.wait_for_timeout(2300)
        assert db.request({'cmd':'status'})['status']=='paused'
        print("PASS explicit verification still pauses")
        assert not errors,ascii(errors)
        print("PASS 3 sources, review, import, filters, modal comments, pause, reload, resume, stop, undo")
    finally:
        ctx.close()
        local.shutdown()
