import tempfile,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
import desktop,webview
from host import clean
from store import Store
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    store=Store(clean,tmp,Path(tmp))
    store.request({'cmd':'import','items':[{'url':'https://claude.ai/ref/Example999'}]})
    w=desktop.window(store)
    passed=[]
    def test():
        try:
            for _ in range(30):
                time.sleep(.3)
                if w.evaluate_js("document.querySelectorAll('#rows tr').length")==1:break
            assert w.evaluate_js("document.querySelectorAll('#rows tr').length")==1, w.evaluate_js("JSON.stringify([document.title,typeof window.pywebview,document.getElementById('connection')?.className,document.querySelector('#toast')?.innerText])")
            assert w.evaluate_js("document.querySelector('.brand img').naturalWidth")==128
            assert w.evaluate_js("document.querySelectorAll('#cards svg').length")==5
            w.evaluate_js("document.querySelector('#theme').click()")
            time.sleep(.45)
            assert store.request({'cmd':'list'})['theme']=='dark'
            w.evaluate_js("document.querySelector('#rows .idBtn').click()")
            assert w.evaluate_js("document.querySelector('#detail').open")
            assert 'Example999' not in w.evaluate_js("document.querySelector('#detail').innerText")
            w.evaluate_js("document.querySelector('#detail .close').click()")
            w.evaluate_js("document.querySelector('#rows .danger').click()")
            time.sleep(.6)
            assert store.request({'cmd':'list'})['counts']['archive']==1
            w.evaluate_js("document.querySelector('#toast button').click()")
            time.sleep(.6)
            assert store.request({'cmd':'list'})['total']==1
            passed.append(True)
        except Exception as exc:print(ascii(str(exc)))
        finally:w.destroy()
    webview.start(test,gui='edgechromium',private_mode=True,icon=str(desktop.ICON))
    assert passed
    print("PASS WebView2 desktop, SQLite, archive, undo")
