from pathlib import Path
import sys, tempfile, time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
import browser,host
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,sync_playwright() as p:
    server=browser.setup(tmp)
    t=time.monotonic()
    b=p.chromium.launch(headless=True,args=host.FLAGS+['--ignore-certificate-errors','--no-proxy-server','--disable-quic',f"--host-resolver-rules=MAP * 127.0.0.1:{server.server_port}"],chromium_sandbox=True)
    print('startup',time.monotonic()-t)
    dev=b.new_browser_cdp_session()
    def cpu():return sum(i["cpuTime"] for i in dev.send("SystemInfo.getProcessInfo")["processInfo"] if i["type"]=="browser")
    t1=time.monotonic()
    c=cpu()
    base="https://claude.ai/referral/"
    for url,expected in [('https://t.co/abcdef','ok'),(base+'VALID_Test','ok'),(base+'DeadLink12','dead')]:
        s=dict(blocked=0)
        res=host.check(b,url,s)
        print(ascii(res),s)
        assert res['state']==expected
    print('checks elapsed',time.monotonic()-t1,'browser-cpu',cpu()-c, 'cookies',browser.cookies)
    assert browser.cookies==[None]*3
    for key,signal in [('Guest','guestValid'),('Dead','guestInvalid'),('Null','noRecord'),('Wrong','conflict'),('Contest','contest'),('Limit',None)]:
        result=host.check(b,base+key+'Fixture')
        assert result.get('signal')==signal and bool(result.get('throttle'))==(key=='Limit'),(key,result)
    start=len(browser.visits)
    known=base+'ShortFound'
    skipped=host.check(b,'https://t.co/abcdef',known={known})
    assert skipped.get('dest')==known and skipped['state']=='unknown',skipped
    assert ('t.co','/abcdef') in browser.visits[start:]
    assert not any(h=='claude.ai' for h,_ in browser.visits[start:])
    assert host.check(b,'https://t.co/badsite')['state']=='unknown'
    assert not any(h=="example.org" for h,_ in browser.visits)
    assert host.check(b,base+'LoginOnly1',s)['state']=='login'
    assert host.check(b,'https://t.co/loginOnly')['state']=='login'
    assert s['blocked']>0 and not any(path=='/asset.png' for _,path in browser.visits)
    assert host.check(b,base+'LateNotice')['state']=='ok'
    assert host.check(b,base+'SlowReply1')['throttle']
    assert host.check(b,base+'Throttled1')['throttle']
    for status in (403,429,503):
        browser.Handler.ticket_error=status
        failure=host.check(b,base+'LocalTest123')
        assert failure['throttle'] and str(status) in failure['reason']
    browser.Handler.ticket_error=None
    broken=host.check(b,'https://t.co/emptyRef')
    assert broken['state']=='broken' and 'Thiếu mã' in broken['reason']
    assert not host.clean('https://claude.ai@evil.org/referral/FAKEtest')
    print("PASS headless, blocked assets, redirects, late notice, login, challenge, rate limit")
    b.close()
    server.shutdown()
