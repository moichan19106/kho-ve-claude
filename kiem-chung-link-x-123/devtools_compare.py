"""Compare two invitation pages using Chrome DevTools Protocol. Started by the user."""
import base64
import datetime as dt
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from urllib.request import ProxyHandler, build_opener
from urllib.parse import urlsplit
from websockets.sync.client import connect

ROOT = pathlib.Path(__file__).resolve().parent


def stamp():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')


def reference():
    db = pathlib.Path(os.environ['LOCALAPPDATA'])/'ClaudeInviteCheck/V3/tickets.sqlite3'
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as conn:
        if conn.execute('SELECT status FROM jobs ORDER BY id DESC LIMIT 1').fetchone() != ('done',):
            raise ValueError('Kho vé đang bận.')
        row = conn.execute("""SELECT t.url FROM tickets t
            JOIN queue a ON a.ticket=t.id AND a.result='ok'
            JOIN queue b ON b.ticket=t.id AND b.result='dead' AND b.job>a.job
            WHERE t.id=769 AND t.archived=0 AND t.state='dead'""").fetchone()
        if not row or not re.fullmatch(r'https://claude\.ai/referral/[A-Za-z0-9_-]{10}', row[0]):
            raise ValueError('Vé đối chứng không còn phù hợp.')
        return row[0]


def label(url):
    path = urlsplit(url).path
    for name in ('referral','ref','login','signup','onboarding','new','upgrade'):
        if path.startswith('/'+name+'/') or path=='/'+name:
            return '/'+name+'/'
    return '/' if path=='/' else '[other]'


class DevTools:
    def __init__(self, ws):
        self.ws, self.seq = ws, 0
        self.record = {}
        self.main = self.send('Page.getFrameTree')['frameTree']['frame']['id']
        for domain in ('Network','Page','DOM','Runtime'):
            self.send(domain+'.enable')

    def event(self, method, e):
        if not self.record or e.get('frameId')!=self.main:
            return
        if method=='Network.requestWillBeSent' and e.get('type')=='Document':
            response = e.get('redirectResponse')
        elif method=='Network.responseReceived':
            response = e['response']
            if e['type'] in ('XHR','Fetch'):
                endpoint = urlsplit(response['url'])
                if endpoint.hostname=='claude.ai' and re.search('referr|guest.pass|invite',endpoint.path,re.I):
                    self.record['inviteHTTP'].append(int(response['status']))
                return
            if e['type']!='Document':
                return
        else:
            return
        if response:
            self.record['documents'].append({'path':label(response['url']), 'status':int(response['status'])})

    def send(self, method, **params):
        self.seq+=1
        self.ws.send(json.dumps(dict(method=method, params=params, id=self.seq)))
        while True:
            m=json.loads(self.ws.recv(timeout=15))
            if m.get('id')==self.seq:
                if 'error' in m:
                    raise RuntimeError(method)
                return m['result']
            self.event(m.get('method'),m.get('params',{}))

    def read(self):
        payload=self.send('Runtime.evaluate',expression="""(()=>{
          const text=document.body?.innerText||"";
          return {path:location.pathname, host:location.hostname,
                  ready:document.readyState, text,
                  human:!!document.querySelector('iframe[src*="challenges.cloudflare.com"]') &&
                        /verification|verify you|captcha|security check/i.test(text)};
        })()""",returnByValue=True)
        return payload.get('result',{}).get('value')


NOTICE=re.compile(r'(?:referral|guest pass|invitation|invite link|all passes|no passes|page not found|'
                  r'not (?:available|valid)|no longer (?:available|valid)|hợp lệ|khả dụng|hết lượt|hết hạn|'
                  r'áp dụng|lời mời|liên kết|vé mời|không tìm thấy trang)',re.I)
VERIFY=re.compile(r'performing security|verify(?:ing)? (?:that )?you|just a moment|captcha|security verification|'
                  r'checking your browser|xác minh (?:bạn|bảo mật)|security check|'
                  r'website verifies you|verification (?:successful|in progress)',re.I)


def observe(cdp, out, name, url, codes, existing=None):
    if existing is None:
        print('Đang mở',name,flush=True)
        rec=cdp.record={'sample':name,'start':stamp(),'documents':[], 'inviteHTTP':[], 'observations':[]}
        target=cdp.send('Page.navigate',url=url)
        if target.get('errorText'):
            rec['outcome']='network error'
            return False
    else:
        rec=cdp.record=existing
        rec['observations'].append(dict(at=stamp(),event='continued observation, no navigation'))
    previous=None
    waiting=False
    while True:
        time.sleep(.45)
        try:
            current=cdp.read()
        except RuntimeError:
            continue
        if not current:
            continue
        doc=rec['documents'][-1] if rec['documents'] else {}
        text=current['text'].strip()
        if current['host'] not in ('claude.ai','www.claude.ai',''):
            rec['outcome']='left site'
            return False
        limited=doc.get('status')==429 or 429 in rec['inviteHTTP'] or 'too many requests' in text.lower()
        verify=bool(VERIFY.search(text) or current['human'])
        if verify and not waiting:
            waiting=True
            print('Đang chờ bạn xác minh trong cửa sổ Chrome. Đóng cửa sổ để dừng.',flush=True)
            rec['observations'].append(dict(at=stamp(),event='verification'))
            rec['outcome']='verification pending'
            (out/(name+'-progress.json')).write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf-8')
        if current!=previous:
            previous=current
            stable=time.monotonic()
        if not limited and (verify or current['ready']!='complete' or not text or time.monotonic()-stable<3):
            continue
        denied=doc.get('status') in (401,403) or bool(re.search(r'access denied|forbidden', text, re.I))
        if current['path'].startswith(('/referral/','/ref/')) and current['path'].rstrip('/').split('/')[-1]!=url.split('/')[-1]:
            rec['outcome']='different destination'
            return False
        lines=[s.strip() for s in text.splitlines() if NOTICE.search(s) and len(s)<350 and
               not re.search(r'@|https?://|Ray ID',s,re.I) and all(code not in s for code in codes)]
        if not limited and not lines and not denied and time.monotonic()-stable<9:
            continue
        outcome='rate limit' if limited else 'access denied' if denied else 'notification' if lines else 'no notification'
        if limited or denied or not lines:
            lines=[s.strip() for s in text.splitlines() if s.strip() and len(s)<350 and
                   not re.search(r'@|https?://|Ray ID|[a-zA-Z0-9_-]{24,}',s,re.I)
                   and all(code not in s for code in codes)][:12]
        rec.update(read=stamp(),path=label(current['path']),messages=lines,
                   outcome=outcome)
        if lines and all(code not in text for code in codes) and not re.search(r'@|https?://',text,re.I):
            image=cdp.send('Page.captureScreenshot',format='png',fromSurface=True)
            if current==cdp.read():
                rec['screenshot']=name+'.png'
                (out/rec['screenshot']).write_bytes(base64.b64decode(image['data']))
        print(name,rec['messages'] or 'Không thấy thông báo vé.',flush=True)
        return outcome=='notification'


def run():
    real=reference()
    samples=[('ticket-769',real),('dummy','https://claude.ai/referral/NotARealID')]
    codes=[url.rsplit('/',1)[-1] for name,url in samples]
    if codes[0]==codes[1]:
        raise ValueError('Hai mẫu phải khác nhau.')
    out=ROOT/('devtools-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S'))
    out.mkdir()
    print('Lưu bằng chứng tại',out.name,flush=True)
    reports=[]
    print('Chỉ xác minh khi Chrome yêu cầu. Không đăng nhập, không nhận ưu đãi.',flush=True)
    with tempfile.TemporaryDirectory(prefix='KhoVe-compare-',ignore_cleanup_errors=True) as profile:
        chrome=pathlib.Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
        proc=subprocess.Popen([str(chrome),'--user-data-dir='+profile,'--no-first-run',
             '--no-default-browser-check','--incognito','--new-window','--remote-debugging-port=0',
             '--remote-debugging-address=127.0.0.1','--window-size=1150,855','about:blank'],
             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            info=pathlib.Path(profile)/'DevToolsActivePort'
            start=time.monotonic()
            while not info.exists() and proc.poll() is None and time.monotonic()-start<15:
                time.sleep(.1)
            port=info.read_text().splitlines()[0]
            loopback='127.0.0.1:'+port
            opener=build_opener(ProxyHandler({}))
            tabs=[]
            while not tabs and time.monotonic()-start<15:
                with opener.open('http://'+loopback+'/json/list',timeout=3) as resp:
                    tabs=[t for t in json.load(resp) if t.get('type')=='page' and t.get('url')=='about:blank']
                if not tabs:time.sleep(.15)
            if len(tabs)!=1:
                raise ValueError('Không thấy cửa sổ kiểm tra riêng.')
            endpoint=tabs[0]['webSocketDebuggerUrl']
            if urlsplit(endpoint).netloc!=loopback:
                raise ValueError('Địa chỉ DevTools không hợp lệ.')
            with connect(endpoint,proxy=None,max_size=12000000,close_timeout=1,open_timeout=5) as ws:
                cdp=DevTools(ws)
                try:
                    for name,url in samples:
                        if reference()!=real:
                            break
                        cdp.record={}
                        try:
                            ok=observe(cdp,out,name,url,codes)
                        finally:
                            if cdp.record:
                                reports.append(cdp.record)
                                (out/'network-dom.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False),encoding='utf-8')
                        if not ok:
                            print('Dừng:',cdp.record.get('outcome','interrupted'),flush=True)
                            break
                    if len(reports)==2 and all(r.get('outcome')=='notification' for r in reports):
                        print('Hai thông báo giống hệt nhau.' if reports[0]['messages']==reports[1]['messages']
                              else 'Nội dung hai thông báo khác nhau.',flush=True)
                finally:
                    print('Đã ngừng đọc. Giữ cửa sổ Chrome cho bạn xem. Hãy đóng khi xem xong.',flush=True)
        finally:
            proc.wait()


if __name__=='__main__':
    try:
        run()
    except (Exception,KeyboardInterrupt) as error:
        print('Đã ngừng phép thử.',type(error).__name__,flush=True)
        sys.exit(1)
