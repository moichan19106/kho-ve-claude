"""Check real Store transactions in a temporary inventory with a fixed calendar."""
import sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from manage import Store,brief,clean
from store import x_cutoff

with tempfile.TemporaryDirectory() as tmp,patch('store.clock',return_value=1800000000000) as clock:
    root=Path(tmp)
    db=Store(clean,root,root)
    def ask(cmd,**kw):return db.request(dict(cmd=cmd,**kw))
    def item(name,**kw):return dict(url='https://claude.ai/referral/Demo'+name,**{'from':'X'},**kw)
    alias='https://t.co/alias98'
    ask('bootstrap',items=[item('Old',state='dead',aliases=[alias]),item('Gone',state='dead',archived=True),
        item('Ok',state='ok'),item('Invalid',state='broken'),item('Unclear',state='unknown'),
        item('Login',state='login'),dict(url='https://t.co/oldlink',state='unknown')])
    j=ask('start',mode='find',sources=['X'],recheckX=True)
    jid=j['id']
    day=x_cutoff(j['started'],3)
    def feed(*items):
        return ask('discover',term='url',job=jid,origin='agent',items=[{'date':day}|v for v in items])
    assert feed(item('Old'),dict(item('Old'),url=alias),item('Gone'),item('Ok'),item('Invalid'),
                item('Unclear'),item('Login'),item('New'),item('Recent',date='2099-01-01'),
                item('NoDate',date=''))=={'added':1,'filtered':2}
    assert ask('discover',job=jid,items=[item('NoDate'),item('Recent',date='2099-01-01')],
               xStats={'candidates':2})['added']==0
    assert ask('list')['total']==7
    assert ask('next',job=jid)['id']==8
    ask('result',job=jid,id=8,state='dead')
    ask('result',job=jid,id=1,state='ok')
    ask('control',action='pause',job=jid)
    assert feed(item('Old'))['inactive']
    ask('control',action='resume',job=jid)
    feed(item('Old'),item('Unclear'),dict(item('Old'),url='https://t.co/oldlink'))
    ask('result',job=jid,id=7,state='dead',dest=item('Gone')['url'])
    info=brief(db.path)['recentX'][0]
    assert info['freshX']=={'dead':1} and info['reviewedX']=={'ok':1,'pending':2}
    assert info['gap']==0 and info['inventory']['ineligible']==2
    assert ask('list',archive=True)['total']==1 and ask('list',state='ok')['total']==2
    ask('control',action='stop',job=jid)
    clock.return_value+=60000
    jid=ask('start',mode='find',sources=['X'],recheckX=False)['id']
    feed(item('New'),item('Login'))
    assert ask('next',job=jid)=={}
    one='https://x.com/demo/status/123'
    two='https://x.com/demo/status/456'
    spans={str(i):dict(term='url',replies=None,until='2026-0'+str(i+1)+'-01',result=s)
           for i,s in enumerate(('read','partial','markup','empty','access'))}
    ask('pulse',job=jid,progress={'cursor':{'X':{'seen':[one,two],'readPosts':[one]}},
                                  'sources':{'X':{'ranges':spans}}})
    ask('control',action='stop',job=jid)
    clock.return_value+=60000
    jid=ask('start',mode='find',sources=['X'],recheckX=True)['id']
    assert ask('pulse')['previousX']==['123']
    assert ask('pulse')['previousXMonths']==['2026-01-01','2026-04-01']
    feed(item('New'))
    tid=ask('next',job=jid)['id']
    ask('result',job=jid,id=tid,state='ok')
    feed(dict(item('New'),url='https://t.co/aliasNew'))
    with patch('dedicated.resolve',return_value=item('New')['url']):
        assert ask('next',job=jid)=={}
    assert brief(db.path)['recentX'][0]['reviewedX']=={'ok':1}
    assert ask('next',job=jid)=={}
    print('PASS old X posts, fresh queue priority, revision counts, aliases, pause and archive')
    ask('control',job=jid,action='stop')
    ask('import',items=[item('Pending')])
    j=ask('start',mode='find',sources=['X'])
    jid=j['id']
    assert not j['config']['recheckX'] and j['config']['xPlan']==5
    assert alias in ask('pulse')['skipX']
    observations=[dict(id='987',date=day),dict(id='999',date='2099-01-01'),dict(id='no',date=day)]
    assert ask('seenX',job=jid,posts=observations,child=True)=={'previous':0}
    with db.connect() as conn:
        assert [tuple(r) for r in conn.execute('SELECT post,seen_in_thread FROM x_seen')]==[('987',1)]
    conn.close()
    feed(item('Pending'),item('Old'),item('Gone'),dict(item('Old'),url=alias))
    assert not ask('next',job=jid)
    for name in ['Old','Gone','Pending']:
        feed(dict(item('Other'),url='https://t.co/different'+name))
        with patch('dedicated.resolve',return_value=item(name)['url']):
            assert not ask('next',job=jid)
        assert not ask('next',job=jid)
    assert not ask('status')['counts']
    assert ask('list',query='DemoOld')['items'][0]['state']=='ok'
    assert ask('list',query='DemoPending')['items'][0]['state']=='pending'
    ask('discover',job=jid,items=[dict(item('Unique'),date=day)],term='pass',roundId=2,
        xStats=dict(candidates=6,excluded=5))
    ask('result',job=jid,id=ask('next',job=jid)['id'],state='ok',dest=item('Unique')['url'],reason='Claude báo đã áp dụng')
    ask('pulse',job=jid,progress={'cursor':{'X':{'verified':{'987':3}}},
        'sources':{'X':{'ranges':{'2':dict(variant='vi',term='pass',replies=True,since='2026-03-01',until='2026-03-09',result='read')},
                        'candidates':6,'excluded':5}}})
    closed=ask('control',job=jid,action='stop')
    assert closed['perRound']['2']==dict(added=1,ok=1)
    info=brief(db.path)['recentX'][0]
    assert info['gap']==0 and info['freshX']=={'ok':1} and not info['reviewedX']
    clock.return_value+=86400001
    ask('start',mode='find',sources=['X'])
    restored=ask('pulse')
    assert restored['verifiedX']['987']==3
    assert ask('seenX',job=restored['id'],posts=observations)=={'previous':1}
    assert ask('seenX',job=restored['id'],posts=observations)=={'previous':0}
    assert restored['coverageX'][0][5:7]==[1,1]
    span=dict(variant='week',term='pass',replies=None,since='2026-07-27',until='2026-08-27')
    for stats in [dict(result='interrupted',blocks=150,replyBlocks=87,previous=135),
                  dict(result='access',blocks=0)]:
        jid=ask('status')['id']
        ask('pulse',job=jid,progress={'sources':{'X':{'ranges':{'0':span|stats}}}})
        ask('control',action='stop',job=jid)
        ask('start',mode='find',sources=['X'])
    weeks=[r for r in ask('pulse')['coverageX'] if r[0]=='week']
    assert len(weeks)==1 and weeks[0][4]=='interrupted' and weeks[0][9:]==[237,135]
    print('PASS strict default, pending, archive, redirect, attribution and history across days')
