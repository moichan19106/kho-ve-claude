"""State, migration, archive and stale worker protections. Only synthetic data."""
import tempfile,sys,json,sqlite3
import re
from datetime import date,timedelta
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from collection import priority,plan
from host import clean
from store import Store
from workspace import initialize
from manage import brief

with tempfile.TemporaryDirectory() as tmp,patch('store.clock',return_value=1800000000000) as clock:
    base=Path(tmp)
    old=Store(clean,base/'V3',base)
    code="https://claude.ai/ref/ExamplePass"
    short="https://t.co/AliasExample"
    old.request(dict(cmd="import",items=[dict(url=code)]))
    old.request(dict(cmd="archive",ids=[1],value=True))
    db=initialize(base/'Standalone')
    assert brief(db.path)['stock']==brief(old.path)['stock']=={'archive':1}
    def ask(cmd,**kw):
        return db.request(dict(cmd=cmd,**kw))
    j=ask('start',mode='find',minutes=3)
    orders=plan(db,j)
    assert len(orders)==108 and len({o[0] for o in orders})==108
    assert not any(t=='trial' for _,t,_ in orders)
    enabled=plan(db,dict(j,config=dict(j['config'],includeTrial=True)))
    assert len(enabled)==162 and enabled[:108]==orders
    for term in ('url','pass','trial'):
        for replies in (False,True):
            queries=[q for q,t,r in enabled if t==term and r==replies]
            assert len(queries)==27 and all('https://' not in q for q in queries)
            for index,q in enumerate(queries):
                assert q.endswith(' filter:replies' if replies else ' -filter:replies')
                end=date.fromisoformat(re.search(r'until:([0-9-]+)',q)[1])
                if index:
                    assert end==previous
                if index<26:
                    previous=date.fromisoformat(re.search(r'since:([0-9-]+)',q)[1])
                    assert end-previous==timedelta(days=14)
                else:
                    assert 'since:' not in q
    row={'id':'444','date':'2025-03-02','items':[code,short],'count':1,'complete':True}
    batch=dict(job=j['id'],generation=0,query=orders[0][0],term='url',rows=[row],finish='read')
    assert ask('batch',**batch)['added']==1
    assert ask('batch',**batch)['duplicate']
    partial=dict(batch,query=orders[1][0],rows=[],finish='partial')
    assert ask('batch',**partial)['saved']
    assert orders[1] in plan(db,j)
    assert priority(db,j,row) is None
    first=ask('next',job=j['id'])
    assert first['url']==short
    for limit in [dict(throttle=True),dict(hold='claude.ai',code='HTTP 403')]:
        result=ask('result',job=j['id'],id=first['id'],state='dead',reason='HTTP 403',**limit)
        assert result=={'saved':False,'deferred':True}
        assert ask('status')['status']=='running' and ask('next',job=j['id'])==first
        with closing(db.connect()) as c:
            assert tuple(c.execute('SELECT state,checked FROM tickets WHERE id=?',(first['id'],)).fetchone())==('pending',0)
            assert c.execute('SELECT count(*) FROM job_checks WHERE job=?',(j['id'],)).fetchone()[0]==0
    ask('result',job=j['id'],id=first['id'],dest=code,merged=True)
    assert ask('next',job=j['id'])=={}
    assert ask('list')['total']==0
    assert ask('list',archive=True)['total']==1
    assert brief(db.path)['recentX'][0]['gap']==0
    clock.return_value+=7000
    paused=ask('control',action='pause',job=j['id'])
    assert paused['elapsed']==7000 and paused['remaining']==173000
    clock.return_value+=30000
    db=initialize(base/'Standalone')
    assert priority(db,j,row) is None and priority(db,j,dict(row,count=3)) is not None
    resumed=ask('control',action='resume',job=j['id'])
    assert ask('batch',**batch)['inactive']
    assert not ask('heartbeat',job=j['id'],generation=0)
    assert ask('heartbeat',job=j['id'],generation=1)
    assert len(plan(db,resumed))==107
    assert ask('batch',**dict(partial,generation=1,finish='read'))['saved']
    assert orders[1] not in plan(db,resumed)
    assert ask('batch',**dict(batch,generation=1))['duplicate']
    ask('control',action='stop',job=j['id'])
    assert ask('batch',**dict(batch,generation=1))['inactive']
    assert 'claude.ai' not in (db.root/'latest.json').read_text('utf8')
    assert ask('archive',ids=[1],value=False)['ids']==[1]
    assert ask('list')['total']==1 and old.request({'cmd':'list'})['total']==0
    nxt=ask('start',mode='find',minutes=1)
    assert plan(db,nxt)[0]!=orders[0]
    alias='https://t.co/OlderAlias'
    ask('import',items=[dict(url=alias)])
    lot=dict(job=nxt['id'],term='url',origin='agent',items=[{'from':'X','url':alias}])
    assert ask('discover',**lot)['added']==0
    assert ask('discover',**lot)['duplicate']
    pending=ask('next',job=nxt['id'])
    assert pending['url']==alias
    ask('result',job=nxt['id'],id=pending['id'],dest=code,merged=True)
    report=brief(db.path)['recentX'][0]
    assert report['inputs']=={'agent':1} and report['inventory']=={'known':1}
    clock.return_value+=55000
    assert ask('heartbeat',job=nxt['id'],generation=0)
    clock.return_value+=6000
    assert ask('status')['elapsed']==60000 and ask('status')['status']=='done'
    for verdict in ('dead','unknown','login'):
        job=ask('start',mode='single',id=1)
        ask('result',job=job['id'],id=1,state=verdict,reason=verdict)
        assert ask('control',job=job['id'],action='finish')['counts'][0]['state']==verdict
        ticket=ask('list')['items'][0]
        assert ticket['state']=='dead' and ticket['reason']=='dead'
    orphan=ask('start',mode='find',minutes=30)
    clock.return_value+=61000
    assert ask('status')['status']=='paused'
    print('PASS migration, idempotent batches, alias merge, archived tickets, stale workers, resume, deadlines')
