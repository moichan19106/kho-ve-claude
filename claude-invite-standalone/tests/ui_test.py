"""Exercise the actual desktop HTML + Python bridge with a disposable inventory."""
import sys,tempfile
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from desktop import Api,html
from workspace import initialize,block
from desktop_watch import DesktopWatch

with tempfile.TemporaryDirectory() as tmp, DesktopWatch(), sync_playwright() as p:
    db=initialize(Path(tmp)/'demo')
    api=Api(db)
    block(db.root,'X','http_403')
    browser=p.chromium.launch(headless=True,args=['--host-resolver-rules=MAP * ~NOTFOUND'])
    page=browser.new_page(viewport={"width":1190,"height":810})
    page.set_default_timeout(4500)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.expose_function('dbCall',api.call)
    page.set_content('<script>window.pywebview={api:{call:m=>window.dbCall(m)}}</script>'+html())
    page.wait_for_selector('#connection.ready')
    assert not errors,errors
    assert '403' in page.inner_text('#holds')
    with patch('desktop.wake') as launch,patch('desktop.login') as login:
        page.click('#find')
        assert page.is_disabled('#network') and page.input_value('#months')=='3'
        page.click('#go')
        page.wait_for_selector('#toast')
        launch.assert_not_called()
        login.assert_not_called()
        assert db.request({'cmd':'status'}) is None
        page.click('#setup .close')
        page.on('dialog',lambda dialog:dialog.accept())
        page.click('#holds button')
        page.wait_for_selector('#holds',state='hidden')
        page.click('#find')
        page.select_option('#duration','15')
        page.click('#go')
        page.wait_for_selector('#session')
        launch.assert_called_once()
        job=db.request({'cmd':'status'})
        assert job['config']['engine']=='standalone' and job['config']['minutes']==15
        page.click('#toggle')
        page.wait_for_selector('#session.paused')
        page.click('#toggle')
        page.wait_for_selector('#session:not(.paused)')
        assert launch.call_count==2
        page.click('#stop')
        page.wait_for_selector('#session',state='hidden')
        page.click('#logs')
        page.wait_for_selector('#history .entry')
        assert db.request({'cmd':'status'})['status']=='done'
        page.click('#home')
        page.click('#find')
        page.select_option('#duration','first')
        page.click('#go')
        page.wait_for_selector('#session')
        goal=db.request({'cmd':'status'})
        assert goal['config']['untilFirst'] and not goal['deadline']
        assert '1 vé mới' in page.inner_text('#time')
        page.click('#stop')
        page.wait_for_selector('#session',state='hidden')
        page.click('#importBtn')
        page.fill('#paste','https://claude.ai/ref/TestCode1')
        page.click('#ingest')
        page.wait_for_selector('#rows .idBtn')
        page.click('#rows .danger')
        page.wait_for_selector('#toast button')
        page.click('#toast button')
        page.wait_for_selector('#rows .idBtn')
        block(db.root,'claude.ai','HTTP 403')
        page.click('#reload')
        page.wait_for_selector('#holds button')
        assert page.is_disabled('#find') and page.is_disabled('#review')
        assert page.is_disabled('#rows .checkBtn')
        block(db.root,'claude.ai','HTTP 403','fetch',ticket=1,evidence=[
            dict(source='claude.ai',status=403,resource='fetch',challenge=True,referral=True)])
        page.click('#reload')
        page.wait_for_function("document.querySelector('#holds button')?.innerText.includes('#1')")
        assert 'kiểm tra mã vé' in page.inner_text('#holds')
        with patch('desktop.confirm_ticket',return_value={'id':1,'state':'dead'}) as manual:
            page.click('#holds button')
            manual.assert_called_once_with(db,1)
        block(db.root,'claude.ai','HTTP 403')
        page.click('#reload')
        page.wait_for_function("!document.querySelector('#holds button')?.innerText.includes('#1')")
        page.click('#holds button')
        page.wait_for_selector('#holds',state='hidden')
        page.click('#review')
        assert page.input_value('#scope')=='live'
        page.select_option('#scope','queued')
        page.click('#go')
        page.wait_for_selector('#session')
        assert db.request({'cmd':'status'})['config']['scope']=='queued'
        page.click('#stop')
        page.wait_for_selector('#session',state='hidden')
        print('PASS UI stops on Claude hold and offers explicit human verification for the affected ticket')
    browser.close()
    assert not errors,errors
    print('PASS standalone UI, hold before start, pause/resume, history, import, archive and undo')
