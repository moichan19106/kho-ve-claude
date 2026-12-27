"""Isolated verification with a synthetic HTTPS server and no external network."""
import asyncio
from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
from playwright.async_api import async_playwright
import browser
from verifier import verify as verify_page
from host import FLAGS
from desktop_watch import DesktopWatch

async def verify(browser, url, **kwargs):
    ctx=await browser.new_context(service_workers='block',accept_downloads=False)
    try:
        return await verify_page(await ctx.new_page(),url,**kwargs)
    finally:
        await ctx.close()

async def main():
    with tempfile.TemporaryDirectory() as folder:
        server=browser.setup(folder)
        async with async_playwright() as pw:
            b=await pw.chromium.launch(headless=True,chromium_sandbox=True,args=FLAGS+[
                '--ignore-certificate-errors','--no-proxy-server','--disable-quic',
                f'--host-resolver-rules=MAP * 127.0.0.1:{server.server_port}'])
            try:
                for path,expected in [('t.co/abcdef','ok'),('claude.ai/referral/DeadLink12','dead'),
                      ('claude.ai/referral/LoginOnly1','login'),('claude.ai/referral/SlowReply1','unknown'),
                      ('claude.ai/referral/Throttled1','unknown'),('t.co/emptyRef','broken')]:
                    out=await verify(b,"https://"+path)
                    assert out['state']==expected,out
                    if expected=='unknown':assert out['hold']=='claude.ai'
                    assert not b.contexts
                assert len(browser.cookies)==5 and all(c is None for c in browser.cookies)
                assert ('claude.ai','/asset.png') in browser.visits
                out=await verify(b,"https://claude.ai/referral/LateNotice")
                assert out['state']=='unknown' and '7 ngày' in out['reason'],out
                before=len(browser.visits)
                out=await verify(b,"https://t.co/abcdef",known=lambda _:True)
                assert out['merged'] and len(browser.visits)==before+1
                before=len(browser.visits)
                out=await verify(b,"https://t.co/refused")
                assert [h for h,_ in browser.visits[before:]]==['t.co','claude.ai']
                assert out['state']=='unknown' and out['hold']=='claude.ai' and out['code']=='HTTP 403'
                assert out['resource']=='document'
                evidence=[]
                out=await verify(b,"https://claude.ai/referral/VisibleExpired",evidence=evidence)
                assert out['state']=='unknown' and out['code']=='HTTP 403' and out['hold']=='claude.ai',out
                assert [e['status'] for e in evidence]==[200,403] and evidence[1]['challenge']
                evidence=[]
                out=await verify(b,"https://claude.ai/referral/SlowDenied",evidence=evidence)
                assert out['state']=='unknown' and out['code']=='HTTP 403' and evidence[-1]['referral'],out
                assert 'SlowDenied' not in str(evidence)
                print('PASS 403 including a late refusal wins over both expired and applied notices')
                evidence=[]
                out=await verify(b,"https://claude.ai/referral/LoadAssets",evidence=evidence)
                assert out['state']=='dead' and evidence[-1]['referral'] and evidence[-1]['status']==200,out
                assert all(('claude.ai',path) in browser.visits for path in ('/test-image','/test-frame'))
                print('PASS image and subframe loaded, verdict belongs to the main document')
                out=await verify(b,"https://claude.ai/referral/FetchMockDenied")
                assert out['hold']=='claude.ai' and out['resource']=='fetch' and out['code']=='HTTP 403'
                assert not b.contexts
                print("PASS redirect to Claude HTTP 403, correct service, no invalid verdict")
                print("PASS notices, redirects, known destination skipped, login, errors and clean contexts")
            finally:
                await b.close()
                server.shutdown()

if __name__=="__main__":
    with DesktopWatch():
        asyncio.run(main())
