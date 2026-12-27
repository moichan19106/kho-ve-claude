"""Local Windows UI. Only the Chrome extension can update check results."""
import base64,json,os,re,subprocess,sys
from contextlib import closing
from pathlib import Path
from store import Store,clock,BACKGROUND_GRACE_MS
from host import clean, ROOT

sys.path.insert(0,str(ROOT/'.desktop-libs'))
EXT=ROOT/'extension'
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

def panel_connected(d):
    row=d.execute("SELECT value FROM meta WHERE key='worker_pid'").fetchone()
    if not row or sys.platform!='win32':return False
    import _winapi
    try:
        handle=_winapi.OpenProcess(_winapi.SYNCHRONIZE,False,int(row[0]))
        try:return _winapi.WaitForSingleObject(handle,0)==_winapi.WAIT_TIMEOUT
        finally:_winapi.CloseHandle(handle)
    except (ValueError,OverflowError,OSError):return False

def open_extension_page(page,profile=None,diagnostic=False):
    manifest=json.loads(Path(__file__).with_name('local.claude.invites.json').read_text('utf8'))
    origin=manifest['allowed_origins'][0]
    if not re.fullmatch(r'chrome-extension://[a-p]{32}/',origin):raise ValueError('Chưa đăng ký tiện ích.')
    chrome=next((Path(os.environ[k])/'Google/Chrome/Application/chrome.exe'
        for k in ('ProgramFiles','PROGRAMFILES(X86)','LOCALAPPDATA') if k in os.environ and
        (Path(os.environ[k])/'Google/Chrome/Application/chrome.exe').is_file()),None)
    if not chrome:raise OSError('Chrome')
    args=[str(chrome)]
    if profile is not None:
        if not re.fullmatch(r'Default|Profile [0-9]+',profile) or not (
                Path(os.environ['LOCALAPPDATA'])/'Google/Chrome/User Data'/profile/'Preferences').is_file():
            raise ValueError('Không tìm thấy hồ sơ Chrome.')
        args.append('--profile-directory='+profile)
    startup=None
    if not diagnostic:
        args.extend(['--new-window','--start-minimized'])
        startup=subprocess.STARTUPINFO()
        startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow=7  # SW_SHOWMINNOACTIVE
    subprocess.Popen([*args,origin+page],startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW)

def wake(db,diagnostic=False):
    if not diagnostic:
        with closing(db.connect()) as d:
            r=d.execute("SELECT value FROM meta WHERE key='worker'").fetchone()
            # Chrome may coalesce background timers. Do not open a second
            # panel while the existing worker still has a live native port.
            if r and 0<=clock()-int(r[0])<4500:return
            if r and 0<=clock()-int(r[0])<BACKGROUND_GRACE_MS and panel_connected(d):return
    open_extension_page('network.html' if diagnostic else 'panel.html',diagnostic=diagnostic)

class Api:
    def __init__(self,db):
        self._db=db
    def call(self,msg):
        try:
            cmd=msg.get('cmd')
            if cmd=='network':
                wake(self._db,diagnostic=True)
                return {'data':True}
            if cmd not in UI:return {'error':'Thao tác không hỗ trợ.'}
            if cmd=='import':
                msg={'cmd':cmd,'items':[{'url':x.get('url'),'from':'Nhập tay'} for x in msg['items']]}
            data=self._db.request(msg)
            if (cmd=='start' or (cmd=='control' and msg.get('action')=='resume')) and data.get('status')=='running':
                try:wake(self._db)
                except Exception:
                    self._db.request({'cmd':'control','action':'pause','job':data['id'],'reason':'Không mở được Chrome. Mở tiện ích rồi tiếp tục.'})
                    raise ValueError('Không mở được Chrome. Mở tiện ích rồi tiếp tục.')
            return {'data':data}
        except ValueError as exc:return {'error':str(exc)[:140]}
        except Exception:return {'error':'Không thao tác được với kho. Kiểm tra quyền ghi và kết nối.'}

def window(db):
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('KhoVe.Claude.Desktop')
    import webview
    return webview.create_window("Kho vé Claude · V3",html=html(),js_api=Api(db),
        width=1190,height=810,min_size=(900,640),text_select=True,background_color='#F4F7F9')

if __name__=='__main__':
    try:
        import webview
        window(Store(clean))
        webview.start(gui='edgechromium',private_mode=True,icon=str(ICON))
    except Exception as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0,"Không mở được kho. Kiểm tra cài đặt V3.\n"+str(exc)[:200],"Vé Claude",16)
        raise
