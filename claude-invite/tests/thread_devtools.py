"""Exercise the X reader in an isolated Chrome world with local DOM fixtures."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ext=Path(__file__).resolve().parents[1]/'extension'
script='\n'.join((ext/name).read_text('utf8') for name in ('core.js','scan.js'))
fixture="""<!doctype html><main>
<div data-testid="primaryColumn"><section style="height:210px;overflow-y:auto" id="feed">
<article><a href="/a/status/10"><time datetime="2025-01-01"></time></a>Ancestor</article>
<article style="height:490px"><a href="/b/status/11"><time datetime="2025-01-02"></time></a>Parent</article>
<button aria-label="Show replies" style="width:50px;height:30px"
 onclick="setTimeout(()=>this.outerHTML=document.querySelector('template').innerHTML,1200)"></button>
</section></div>
<aside data-testid="sidebarColumn"><div role="progressbar">Loading</div></aside>
</main><template><article><a href="/c/status/12"><time datetime="2025-03-01"></time></a>
<a href="https://claude.ai/ref/FixtureReply">Claude guest pass</a></article></template>"""
setup="""let connect,options;
globalThis.messages=[];
globalThis.chrome={runtime:{id:'test',onConnect:{addListener:f=>connect=f}}};
"""
watch="""connect({name:'invite-watch',sender:{id:'test'},postMessage:m=>messages.push(m),
 onMessage:{addListener:f=>options=f},onDisconnect:{addListener:()=>{}}});
options({kind:'X',child:true,expected:1,scroll:true,position:0,threads:true,more:true,discovery:true});
"""
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,
        args=['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND'])
    try:
        ctx=browser.new_context(service_workers='block')
        ctx.route('**/*',lambda route:route.fulfill(content_type='text/html',body=fixture))
        tab=ctx.new_page()
        dev=ctx.new_cdp_session(tab)
        errors=[]
        dev.on('Runtime.exceptionThrown',lambda e:errors.append(e['exceptionDetails']['text']))
        dev.send('Runtime.enable')
        tab.goto('https://x.com/b/status/11')
        frame=dev.send('Page.getFrameTree')['frameTree']['frame']['id']
        world=dev.send('Page.createIsolatedWorld',{'frameId':frame,'worldName':'thread-test'})['executionContextId']
        def evaluate(js):
            result=dev.send('Runtime.evaluate',{'contextId':world,'expression':js,'returnByValue':True})
            assert 'exceptionDetails' not in result, result.get('exceptionDetails')
            return result['result'].get('value')
        evaluate(setup+script+'\n'+watch)
        for _ in range(100):
            tab.wait_for_timeout(250)
            if evaluate("messages.some(m=>m.done||m.error)"):break
        assert not errors,errors
        assert evaluate("document.querySelector('#feed').scrollTop>0 && window.scrollY===0")
        assert evaluate("messages.some(m=>m.list?.some(v=>v.url.endsWith('/FixtureReply')&&v.date==='2025-03-01'))")
        assert evaluate("messages.at(-1).done&&messages.at(-1).replies===1")
        print('PASS Chrome DevTools, nested scrolling, delayed reply, separate timestamp, ancestor and sidebar excluded')

        fixture="""<main><article id="row"><time datetime="2024-01-01"></time>
          <a href="https://claude.ai/ref/MissingId">undated post</a></article></main>"""
        response=tab.goto('https://x.com/search?q=demo')
        assert response.status==200
        frame=dev.send('Page.getFrameTree')['frameTree']['frame']['id']
        world=dev.send('Page.createIsolatedWorld',{'frameId':frame,'worldName':'recycled-test'})['executionContextId']
        evaluate(setup+script+'\n'+watch.split('options({')[0]+
            "options({kind:'X',threads:false,discovery:true,wide:true});")
        assert not evaluate("messages.length")
        for pid,date in [(20,'2026-12-25'),(21,'2025-04-01')]:
            tab.locator('#row').evaluate("""(row,[id,day])=>row.innerHTML=
                '<a href="/u/status/'+id+'"><time datetime="'+day+'"></time></a>'+
                '<span role="link" hidden aria-label="https://claude.ai/ref/HiddenDemo"></span>'+
                '<a href="https://t.co/opaque">here</a>'""",[pid,date])
            tab.wait_for_timeout(180)
        assert evaluate("messages.reduce((n,m)=>n+m.read,0)") == 2
        assert evaluate("messages.flatMap(m=>m.list).map(v=>[v.id,v.date,v.evidence])")==[
            [str(pid),date,kind] for pid,date in [(20,'2026-12-25'),(21,'2025-04-01')] for kind in ('metadata','href')]
        assert not errors,errors
        print('PASS HTTP 200 without a post ID, recycled article, hidden card, date per post')
    finally:
        browser.close()
