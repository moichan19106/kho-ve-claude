"""Desktop/CLI actions for the independent browser worker."""
import base64,os,re,subprocess,sys
from pathlib import Path
from store import BASE
from workspace import initialize,holds,resolved,hold_details
from lane import claim, Stopped
from host import ROOT
from recovery import challenge_ticket, confirm_ticket

if sys.prefix==sys.base_prefix:
    sys.path.append(str(ROOT/'.desktop-libs'))
EXT=ROOT/'ui'
ICON=ROOT/'native'/'claude-pass.ico'
UI={'start','control','list','history','import','archive','export','status','theme'}

def html():
    source=(EXT/'panel.html').read_text('utf8')
    def embed_icon(match):
        return 'data:image/png;base64,'+base64.b64encode((EXT/match[0]).read_bytes()).decode('ascii')
    source=re.sub(r'icons/ticket-\d+\.png',embed_icon,source)
    source=source.replace('<link rel="stylesheet" href="app.css">','<style>'+(EXT/'app.css').read_text('utf8')+'</style>')
    def embed(m):
        if m[1] not in ('core','icons','app'):return ''
        return '<script>'+(EXT/(m[1]+'.js')).read_text('utf8')+'</script>'
    return re.sub(r'<script src="(\w+)\.js"></script>',embed,source)

def wake(db, job):
    if db.root.resolve()!=BASE.resolve():
        raise ValueError("Tiến trình phải chạy đúng thư mục kho.")
    subprocess.Popen([sys.executable,"-B",str(ROOT/'native'/'worker.py'),str(job['id']),
                      str(job['progress'].get('generation',0))],cwd=ROOT,
                     creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def login(db):
    try:
        with claim(db.root/'owner'):
            return open_login(db)
    except Stopped:
        raise ValueError('Hồ sơ riêng đang bận. Đóng cửa sổ đăng nhập hoặc chờ trình đọc dừng.') from None


def open_login(db):
    from flow_host import require_free_profile
    if (db.request({'cmd':'status'}) or {}).get('status')=='running':
        raise ValueError('Tạm dừng trước khi mở hồ sơ.')
    if holds(db.root).get('X') not in (None,'login','http_401','verification'):
        raise ValueError('X đang giới hạn truy cập. Không mở lại tự động.')
    path=db.root/'Chrome-X'
    if path.is_symlink() or path.is_junction():
        raise ValueError("Hồ sơ không hợp lệ.")
    require_free_profile(path)
    chrome=Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
    subprocess.Popen([str(chrome),'--user-data-dir='+str(path),'--no-first-run','--no-default-browser-check',
                      '--disable-extensions','--disable-sync','https://x.com/'],creationflags=subprocess.CREATE_NO_WINDOW)
    return True


class Api:
    def __init__(self,db):
        self._db=db

    def call(self,msg):
        try:
            cmd=msg.get('cmd')
            if cmd=='profile':
                return {'data':login(self._db)}
            if cmd=='confirm_ticket' and msg.get('confirmed') is True:
                return {'data':confirm_ticket(self._db,msg.get('id'))}
            if cmd=='resolved' and msg.get('confirmed') is True:
                if msg.get('source')=='claude.ai' and challenge_ticket(self._db):
                    raise ValueError('Hãy xác minh vé đang chờ trong Chrome riêng.')
                return {'data':resolved(self._db,msg['source'])}
            if cmd not in UI:return {'error':'Thao tác không hỗ trợ.'}
            launching=cmd=='start' or (cmd=='control' and msg.get('action')=='resume')
            if launching:
                old=self._db.request({'cmd':'status'}) or {}
                mode=msg.get('mode') if cmd=='start' else old.get('mode')
                guard=holds(self._db.root)
                for source in (('claude.ai','X') if mode=='find' else ('claude.ai',)):
                    if source in guard:
                        raise ValueError(f"{source} · {guard[source]} · Nguồn đang dừng, chưa mở Chrome.")
                if cmd=='control' and (old.get('status')!='paused' or old['id']!=msg['job']):
                    raise ValueError('Phiên đã thay đổi.')
            if cmd=='control' and msg.get('action') not in ('pause','resume','stop'):
                raise ValueError('Thao tác không hợp lệ.')
            if cmd=='import':
                msg={'cmd':cmd,'items':[{'url':x.get('url'),'from':'Nhập tay'} for x in msg['items']]}
            data=self._db.request(msg)
            if cmd=='list':
                data['holds']=holds(self._db.root)
                data['holdDetails']=hold_details(self._db.root)
                if 'claude.ai' in data['holds']:
                    data['challengeTicket']=challenge_ticket(self._db)
            if launching and data.get('status')=='running':
                try:wake(self._db,data)
                except Exception:
                    reason='Không mở được tiến trình riêng. Kiểm tra cài đặt.'
                    self._db.request({'cmd':'control','action':'pause','job':data['id'],'reason':reason})
                    raise ValueError(reason)
            return {'data':data}
        except ValueError as exc:return {'error':str(exc)[:180]}
        except Exception:return {'error':'Không thao tác được với kho hoặc Chrome riêng.'}


def window(db):
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('KhoVe.Claude.Standalone')
    import webview
    return webview.create_window("Kho vé Claude · Trình duyệt riêng",html=html(),js_api=Api(db),
        width=1190,height=810,min_size=(900,640),text_select=True,background_color='#F4F7F9')

if __name__=='__main__':
    try:
        import webview
        window(initialize())
        webview.start(gui='edgechromium',private_mode=True,icon=str(ICON))
    except Exception as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0,"Không mở được kho. Kiểm tra cài đặt bản riêng.\n"+str(exc)[:200],"Vé Claude",16)
        raise
