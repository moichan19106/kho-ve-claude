import tempfile,sys,json,sqlite3
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import store
from host import clean
from unittest.mock import patch

with tempfile.TemporaryDirectory() as tmp,patch.object(store,'clock',return_value=1800000000000) as clock:
    folder=Path(tmp)
    old=folder/'Claude-X-2026-10-25.txt'
    code='https://claude.ai/referral/ExamplePass'
    short='https://t.co/link99'
    old.write_text(code+'\n','utf8')
    db=store.Store(clean,tmp,folder)
    def ask(cmd,**kw):return db.request(dict(cmd=cmd,**kw))
    assert ask('bootstrap',items=[{'url':code,'state':'ok','aliases':['https://t.co/link22']}])['count']==1
    assert ask('bootstrap',items=[])['count']==1
    assert ask('archive',ids=[1],value=True)['ids']==[1]
    assert ask('import',items=[{'url':code},{'url':'https://t.co/link22'}])['added']==0
    assert ask('export')['count']==0
    job=ask('start',mode='find',sources=['X'],minutes=15)['id']
    ask('discover',job=job,items=[{'url':u,'from':'X','date':'2025-01-10'} for u in (code,short,'not-a-url')])
    with patch('dedicated.resolve',return_value=code):
        assert ask('next',job=job)=={}
    assert ask('status')['progress']['inventory']['X']=={'archived':1,'invalid':1,'mergedArchived':1}
    assert ask('list')['total']==0
    assert ask('list',archive=True)['total']==1
    assert ask('next',job=job)=={}
    clock.return_value+=23000
    ask('pulse',job=job,progress={'cursor':{'X':{'index':4,'y':143,'seen':['https://x.com/demo/status/999']}}})
    a=ask('control',action='pause',job=job)
    assert a['elapsed']==23000 and a['remaining']==877000
    clock.return_value+=100000
    db=store.Store(clean,tmp,folder)
    assert ask('status')['elapsed']==23000
    ask('control',action='resume',job=job)
    assert ask('pulse')['progress']['cursor']['X']['index']==4
    clock.return_value+=3000
    ask('pulse')
    clock.return_value+=62000
    a=ask('status')
    assert a['status']=='paused' and a['elapsed']==26000
    ask('control',action='stop',job=job)
    assert 'claude.ai' not in (folder/'latest.json').read_text('utf8')
    ask('archive',ids=[1],value=False)
    assert ask('export')['count']==1
    job=ask('start',mode='review',scope='live')['id']
    assert ask('status')['config']['engine']=='private'
    old_check=ask('list')['items'][0]
    ask('result',job=job,id=1,state='unknown',throttle=True)
    assert ask('status')['status']=='paused'
    assert ask('list')['items'][0]==old_check
    ask('control',action='resume',job=job)
    assert ask('next',job=job)['id']==1
    ask('result',job=job,id=1,state='login')
    ask('pulse')
    assert ask('status')['status']=='done'
    assert ask('list',state='todo')['total']==1
    assert old.read_text('utf8')==code+'\n'
    job=ask('start',mode='find',sources=['Reddit'],minutes=1)['id']
    clock.return_value+=55000
    ask('pulse')
    clock.return_value+=6500
    assert ask('status')['elapsed']==60000
    assert ask('status')['status']=='done'
    job=ask('start',mode='single',id=1)['id']
    ask('result',job=job,id=1,state='broken',reason='Thiếu mã')
    ask('pulse')
    assert ask('list',state='broken')['total']==1 and ask('list',state='todo')['total']==0
    job=ask('start',mode='find',sources=['X'],minutes=1)['id']
    assert ask('pulse')['previousX']==['999']
    assert 'previousX' not in ask('status') and ask('status')['config']['includeTrial'] is False
    link={'from':'X','url':'https://claude.ai/referral/KeywordDemo','date':'2025-01-10'}
    assert ask('discover',job=job,term='url',items=[link])['added']==1
    assert ask('discover',job=job,term='trial',items=[link])['added']==0
    ask('result',job=job,id=ask('next',job=job)['id'],state='ok',dest=link['url'],reason='Claude báo đã áp dụng')
    ask('discover',job=job,term='pass',items=[{'from':'X','url':'https://t.co/aliasDemo','date':'2025-01-10'}])
    with patch('dedicated.resolve',return_value=link['url']):
        assert ask('next',job=job)=={}
    assert ask('status')['keywords']==[{'term':'url','added':1,'ok':1}]
    ask('control',action='fail',job=job,sources={'X':{'status':'done','candidates':3}})
    assert ask('history')['jobs'][0]['progress']['sources']['X']['candidates']==3
    assert ask('history')['jobs'][0]['keywords']==[{'term':'url','added':1,'ok':1}]
    assert ask('history')['jobs'][0]['progress']['inventory']['X']=={'known':1,'merged':1}
    old_check=ask('list',state='ok')['items'][0]
    job=ask('start',mode='single',engine='headless',id=old_check['id'])['id']
    for reason in ('Cần xác minh trình duyệt','Trang giới hạn yêu cầu'):
        clock.return_value+=10000
        ask('result',job=job,id=old_check['id'],state='unknown',throttle=True,reason=reason)
        assert ask('status')['status']=='paused' and ask('status')['reason']==reason
        assert ask('list',state='ok')['items'][0]==old_check
        assert ask('status')['counts'][0]['state']=='pending'
        assert ask('control',job=job,action='resume',engine='private')['config']['engine']=='private'
    ask('result',job=job,id=old_check['id'],state='dead')
    ask('pulse')
    assert ask('status')['status']=='done' and ask('list',state='ok')['total']==0
    print("PASS keyword counts after duplicates, alias merge and history")
    print("PASS migration, dedup, aliases, archive, incomplete work, pause, resume, timeout, broken, no overwrites")
