"""Compare Chrome DevTools network status and the isolated reader on local fixtures."""
import tempfile
from playwright.sync_api import sync_playwright
from browser import EXT, Handler, setup
from desktop_watch import DesktopWatch


def diagnose():
    core = (EXT / 'core.js').read_text('utf8')
    check = (EXT / 'check.js').read_text('utf8')
    reader = check[check.index('function readNotice()'):check.index('async function checkOne')]
    with DesktopWatch(), tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server = setup(tmp)
        browser = pw.chromium.launch(channel='chrome', headless=True, args=[
            '--disable-background-networking', '--no-proxy-server', '--disable-quic',
            '--ignore-certificate-errors', f'--host-resolver-rules=MAP * 127.0.0.1:{server.server_port}'])
        try:
            page = browser.new_page(service_workers='block')
            dev = page.context.new_cdp_session(page)
            print('DevTools', dev.send('Browser.getVersion')['product'])
            responses, exceptions = [], []
            def record(event):
                if event['type']=='Document':
                    responses.append(event['response']['status'])
            dev.on('Network.responseReceived', record)
            dev.on('Runtime.exceptionThrown', lambda event: exceptions.append(event['exceptionDetails']['text']))
            for domain in ('Page','Network','Runtime','Log'):
                dev.send(domain+'.enable')
            dev.send('Network.setCacheDisabled', {'cacheDisabled':True})
            cases = [(200,'LocalTest123','ok',None), (200,'SlowReply1','unknown','challenge'),
                     (403,'LocalTest123','unknown','access'), (429,'LocalTest123','unknown','rate'),
                     (503,'LocalTest123','unknown','server'), (200,'DeadLink12','dead',None)]
            for status, token, state, block in cases:
                responses.clear()
                Handler.ticket_error = status if status!=200 else None
                page.goto('https://claude.ai/referral/'+token, timeout=8000)
                frame = dev.send('Page.getFrameTree')['frameTree']['frame']['id']
                world = dev.send('Page.createIsolatedWorld',{'frameId':frame,'worldName':'local-diagnostic'})
                out = dev.send('Runtime.evaluate',{'contextId':world['executionContextId'],
                    'expression':core+'\n'+reader+'\nreadNotice()', 'returnByValue':True})
                assert 'exceptionDetails' not in out and responses==[status], responses
                verdict = out['result']['value']
                print('Network', responses[0], 'Runtime', verdict['state'], verdict.get('block'),
                      'pause', bool(verdict.get('throttle')))
                assert (verdict['state'], verdict.get('block'))==(state,block)
                assert bool(verdict.get('throttle')) == bool(block)
            assert not exceptions, exceptions
            print('PASS 6 local Chrome DevTools checks, zero runtime exceptions')
        finally:
            Handler.ticket_error=None
            browser.close()
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    diagnose()
