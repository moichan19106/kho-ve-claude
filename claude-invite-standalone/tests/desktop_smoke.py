"""Load the .pyw entry point with real WebView2 on a test-only Windows desktop."""
import sys,os,tempfile,uuid,runpy,subprocess,time
from contextlib import ExitStack
from pathlib import Path

app=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(app/'native'))

def child(root):
    os.environ['LOCALAPPDATA']=str(root)
    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']='--disable-background-networking --host-resolver-rules="MAP * ~NOTFOUND"'
    os.environ['WEBVIEW2_USER_DATA_FOLDER']=str(root/'web')
    isolated=root/'ClaudeInviteCheck'/'Experiment'
    isolated.mkdir(parents=True)
    (isolated/'attention.json').write_text('{"reason":"http_403"}',encoding='utf8')
    import desktop, webview
    original_start=webview.start
    def probe():
        window=webview.windows[0]
        try:
            for i in range(100):
                if window.evaluate_js("""!!document.querySelector('#connection.ready') &&
                         document.getElementById('holds').innerText.includes('403')"""):
                    (root/'ready').touch()
                    return
                time.sleep(.1)
        finally:
            window.destroy()
    def start(**kw):
        original_start(probe,**kw)
    webview.start=start
    runpy.run_path(str(app/'Kho-ve-rieng.pyw'),run_name='__main__')

def test():
    from flow_host import create_desktop,checked,close_desktop,spawn_owned,input_name,wait
    from desktop_watch import DesktopWatch
    # Keep the probe in the same interpreter as the .pyw launcher.
    py=app/'.venv'/'Scripts'/'pythonw.exe'
    if not py.is_file():
        py=Path(sys.executable).with_name('pythonw.exe')
    assert py.exists()
    with tempfile.TemporaryDirectory() as temp,DesktopWatch(),ExitStack() as stack:
        root=Path(temp)
        name='KhoVeSmoke-'+uuid.uuid4().hex
        desk=checked(create_desktop(name,None,None,0,0x01ff,None))
        stack.callback(close_desktop,desk)
        assert input_name()!=name
        args=[str(py),'-B',str(Path(__file__).resolve()),temp]
        proc=spawn_owned(stack,py,subprocess.list2cmdline(args),name)
        assert wait(proc.process,26000)==0, 'WebView2 timeout'
        if (root/'error').is_file():
            raise AssertionError((root/'error').read_text('utf8'))
        assert (root/'ready').is_file(), 'No UI response'
        assert not (root/'ClaudeInviteCheck'/'Standalone'/'Chrome-X').exists()
        print('PASS .pyw on an isolated desktop, WebView2, native bridge, blocked X, no browser job')

if __name__=='__main__':
    if len(sys.argv)>1:
        import traceback
        try:
            child(Path(sys.argv[1]))
        except BaseException:
            (Path(sys.argv[1])/'error').write_text(traceback.format_exc(),encoding='utf8')
    else:
        test()
