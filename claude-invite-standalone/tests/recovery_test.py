"""Replay a 200 page followed by a challenged fetch, on local pages only."""
import asyncio
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit
from desktop_watch import DesktopWatch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from desktop import Api
from flow_host import incognito_window
from playwright.async_api import BrowserContext, async_playwright
from verifier import verify
from workspace import initialize,holds,block
from recovery import challenge_ticket


async def replay_notice():
    """The short page navigates to a referral. The page and its fetch have different outcomes."""
    async with async_playwright() as pw:
        async with incognito_window(pw,offline=True) as page:
            async def serve(route):
                u=urlsplit(route.request.url)
                if u.hostname=='t.co':
                    body="<script>location.href='https://claude.ai/ref/NoticeExample'</script>"
                elif u.path=='/background':
                    return await route.fulfill(status=403,headers={'cf-mitigated':'challenge'},body='test')
                elif u.path=='/ref/NoticeExample':
                    body="""<main>This link is no longer valid</main><script>fetch('/background');
                    </script>"""
                else:
                    return await route.abort()
                await route.fulfill(content_type='text/html',body=body)
            evidence=[]
            result=await asyncio.wait_for(verify(page,'https://t.co/TestExample',fixture=serve,
                evidence=evidence),8)
            assert [e['status'] for e in evidence]==[200,200,403]
            assert result['state']=='unknown' and result['code']=='HTTP 403'
            print('PASS dedicated Chrome with 200 short page, 200 referral, challenged fetch and invalid notice')
        async with incognito_window(pw,offline=True) as page:
            # Reproduce an extra document request that never commits, keeping the
            # original page in the real browser. The rejected URL must not be sent.
            install=BrowserContext.route
            abort=AsyncMock()
            async def with_extra_request(ctx,pattern,handler):
                async def dispatch(route):
                    if urlsplit(route.request.url).path=='/background':
                        req=SimpleNamespace(url='https://claude.ai/otherpage',method='GET',
                            resource_type='document',frame=route.request.frame)
                        await handler(SimpleNamespace(request=req,abort=abort))
                    await handler(route)
                await install(ctx,pattern,dispatch)
            with patch.object(BrowserContext,'route',with_extra_request):
                result=await asyncio.wait_for(verify(page,'https://claude.ai/ref/NoticeExample',
                                                     fixture=serve),8)
            abort.assert_awaited_once()
            assert result['state']=='unknown' and result['code']=='HTTP 403'
            print('PASS rejected document cannot override the HTTP 403')
        async with incognito_window(pw,offline=True) as page:
            records=[]
            async def challenge(route):
                path=urlsplit(route.request.url).path
                if path=='/ref/InPrivateTest':
                    return await route.fulfill(content_type='text/html',body="""
                        <script>fetch('/fixture').then(()=>{
                          navigator.sendBeacon('/beacon','leaving')
                          setTimeout(()=>location.href='/api/fixture',250)
                        })</script>""")
                if path in ('/fixture','/beacon'):
                    return await route.fulfill(status=403,headers={'cf-mitigated':'challenge'},body='test')
                if path=='/api/fixture':
                    # Playwright routes only the first HTTP redirect hop in offline mode.
                    return await route.fulfill(content_type='text/html',
                        body="<script>location.replace('/verify/fixture')</script>")
                if path=='/verify/fixture':
                    return await route.fulfill(status=403,headers={'cf-mitigated':'challenge'},
                                               content_type='text/html',body='This link is unavailable')
                return await route.abort()
            task=asyncio.create_task(verify(page,'https://claude.ai/ref/InPrivateTest',
                                            fixture=challenge,interactive=True,evidence=records))
            await page.wait_for_url('https://claude.ai/verify/fixture',timeout=5000)
            await asyncio.sleep(1)
            assert any(e['resource']=='ping' and e['status']==403 for e in records),records
            assert not task.done()
            await page.close()
            result=await asyncio.wait_for(task,5)
            assert result['state']=='unknown' and result['code']=='HTTP 403'
            print('PASS manual challenge page can render but never confirms a ticket')
        async with incognito_window(pw,offline=True) as page:
            count=0
            async def interrupted(route):
                nonlocal count
                path=urlsplit(route.request.url).path
                if path=='/ref/Interrupted':
                    return await route.fulfill(content_type='text/html',body="""
                        <main>Claude Pro 7 days Guest pass applied</main>
                        <script>fetch('/api/referral/code/Interrupted').catch(()=>{})</script>""")
                if path=='/api/referral/code/Interrupted':
                    count+=1
                    if count==1:
                        return await route.abort()
                    return await route.fulfill(json={})
                return await route.abort()
            phase=asyncio.Event()
            def update(state):
                if state=='incomplete':
                    phase.set()
            task=asyncio.create_task(verify(page,'https://claude.ai/ref/Interrupted',
                fixture=interrupted,interactive=True,on_status=update))
            await asyncio.wait_for(phase.wait(),5)
            await asyncio.sleep(1)
            assert count==1 and not task.done()
            await page.evaluate("async()=>{await fetch('/api/referral/code/Interrupted')}")
            assert (await asyncio.wait_for(task,5))['state']=='ok' and count==2
            print('PASS aborted referral stays unknown until same request finishes on local page')


async def local(db,url,evidence,*,cancel):
    async with async_playwright() as pw:
        async with incognito_window(pw,offline=True) as page:
            count=0
            async def serve(route):
                nonlocal count
                if urlsplit(route.request.url).path=='/fixture':
                    count+=1
                    if count==1:
                        return await route.fulfill(status=403,headers={'cf-mitigated':'challenge'},body='test')
                    return await route.fulfill(status=200,body='test')
                if route.request.resource_type!='document':
                    return await route.abort()
                await route.fulfill(content_type='text/html',body="""
                    <main>Loading</main>
                    <script>fetch('/fixture');</script>""")
            task=asyncio.create_task(verify(page,url,root=db.root,fixture=serve,
                                             interactive=True,evidence=evidence))
            async with asyncio.timeout(5):
                while not count:
                    await asyncio.sleep(.05)
            await asyncio.sleep(1)
            assert not task.done() and count==1
            assert page.url==url
            if cancel:
                await page.close()
            else:
                # Only our own fixture simulates completion of the pending fetch.
                await page.evaluate("""async()=>{await fetch('/fixture');
                    document.querySelector('main').innerText='This link is unavailable'}""")
            result=await asyncio.wait_for(task,5)
            if cancel:
                assert result.get('hold')=='claude.ai' and result.get('code')=='HTTP 403'
            return result


def run(root,paused):
    db=initialize(root)
    api=Api(db)
    db.request(dict(cmd='import',items=[{'url':'https://claude.ai/ref/LocalExample'}]))
    j=db.request(dict(cmd='start',mode='single',id=1))
    db.request(dict(cmd='control',action='pause' if paused else 'stop',job=j['id']))
    block(root,'claude.ai','HTTP 403','fetch',ticket=1,evidence=[
        dict(source='claude.ai',status=403,challenge=True,resource='fetch')])
    assert challenge_ticket(db)==1
    with patch('recovery.visible_check') as launch:
        assert 'error' in api.call(dict(cmd='confirm_ticket',id=1))
        assert 'error' in api.call(dict(cmd='confirm_ticket',id=2,confirmed=True))
        launch.assert_not_called()
    async def opened(*args):
        return await local(*args,cancel=not paused)
    with patch('recovery.visible_check',side_effect=opened):
        result=api.call(dict(cmd='confirm_ticket',id=1,confirmed=True))
    row=db.request(dict(cmd='list'))['items'][0]
    if not paused:
        assert 'error' in result and holds(root) and row['state']=='pending'
        with patch('recovery.visible_check',side_effect=successful):
            result=api.call(dict(cmd='confirm_ticket',id=1,confirmed=True))
    assert result.get('data',{}).get('state')=='dead',result
    assert not holds(root)
    assert db.request(dict(cmd='list'))['items'][0]['state']=='dead'
    assert db.request(dict(cmd='status'))['status']==('paused' if paused else 'done')
    print('PASS challenged fetch, closed window preserves queue, confirmed verdict, no automatic X restart')


def confirm_goal(root):
    db=initialize(root)
    url='https://claude.ai/ref/FirstManualSuccess'
    j=db.request(dict(cmd='start',mode='find',untilFirst=True))
    db.request(dict(cmd='discover',job=j['id'],origin='reader',term='url',items=[{'url':url,'from':'X'}]))
    db.request(dict(cmd='control',action='pause',job=j['id']))
    block(root,'claude.ai','HTTP 403','fetch',ticket=1,evidence=[
        dict(source='claude.ai',status=403,challenge=True,resource='fetch',referral=True)])
    async def complete(db,target,evidence):
        assert target==url
        evidence.extend([dict(source='claude.ai',status=200,resource='document'),
                         dict(source='claude.ai',status=200,resource='fetch',referral=True)])
        return dict(dest=target,state='ok',reason='Claude Pro 7 ngày')
    with patch('recovery.visible_check',side_effect=complete):
        result=Api(db).call(dict(cmd='confirm_ticket',id=1,confirmed=True))
    assert result['data']['state']=='ok' and not holds(root)
    saved=db.request(dict(cmd='status'))
    assert saved['id']==j['id'] and saved['status']=='done' and '#1' in saved['reason']
    assert saved['counts']==[dict(source='X',fresh=1,state='ok',n=1)]
    print('PASS explicit manual confirmation finishes original job at its first fresh Pro pass')


async def successful(*args):
    return await local(*args,cancel=False)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root,DesktopWatch():
        confirm_goal(Path(root)/'goal')
        asyncio.run(replay_notice())
        for paused in (False,True):
            run(Path(root)/str(paused),paused)
