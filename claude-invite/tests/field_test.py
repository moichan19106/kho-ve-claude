"""Offline field-test boundaries, mixed-source duplicates and profile ownership."""
import sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from public_feeds import candidates,collect,public_lemmy
from host import clean
from manage import brief
from store import Store

old='2026-05-05T12:00:00Z'
new='2026-12-10T10:00:00Z'
base='https://claude.ai/referral/'
link=base+'MixedCase'
item={'date':old[:10],'url':link}
rows=[dict(created_at=old,body='[demo]('+link+'?s=1)'),
      dict(created_at=old,updated_at=new,body=base+'LateEdit'),
      dict(created_at=new,body=base+'NewPost'),dict(body=base+'NoDate'),
      dict(created_at=old,body=link+'… https://evil.example/'+link)]
assert list(candidates('GitHub',rows,'2026-09-26'))==[item]
assert list(candidates('Hacker News',[dict(created_at=old,comment_text='<a href="'+link+'">short</a>')],'2026-09-26'))==[item]
comment=dict(content=link,published=old)
lemmy={'comments':[dict(comment=comment),dict(comment=comment,community=dict(visibility='Private')),
                   dict(comment=comment|dict(updated=new)),dict(comment=comment|dict(removed=True))]}
assert list(candidates('Lemmy',public_lemmy(lemmy),'2026-09-26'))==[item]
with tempfile.TemporaryDirectory() as home,patch('store.clock',return_value=1798290371902):
    db=Store(clean,home,home)
    def ask(cmd,**m):return db.request(dict(cmd=cmd,job=job,**m))
    def start(field):
        return db.request(dict(cmd='start',mode='find',sources=['X'],fieldTest=field,engine='dedicated'))['id']
    job=start(False)
    assert ask('publicFeed',source='Hacker News',items=[item])['inactive']
    assert not ask('partnerPulse')
    ask('control',action='stop')
    job=start(True)
    assert ask('partnerPulse')['config']['partner']
    task=ask('publicFeed',source='Hacker News',items=[item,item,dict(item,date=''),dict(item,url='https://t.co/pending')])
    assert task==dict(added=1,known=1,ineligible=1,invalid=1)
    with patch('public_feeds.page',return_value=(rows,False)):
        collect(db,job)
    assert ask('publicFeed',source='GitHub',items=[])==dict(known=2)
    task=ask('next')
    assert ask('launch',**task)
    ask('partnerPulse',source=dict(blocks=5,candidates=1))
    assert ask('control',action='fail',sources={'X':{}})['busy']
    assert ask('next')['busy']
    ask('discover',items=[item|{'from':'X'}],origin='agent',term='url')
    ask('result',**task,state='ok',dest=link,reason='Claude báo đã áp dụng')
    assert not ask('next')
    info=brief(db.path)['recentX'][0]
    assert info['feedApplied'][0]['ticket']==task['id'] and info['feedResults']==[dict(source='Hacker News',fresh=1,state='ok',n=1)]
    assert info['partner']['blocks']==5 and not info['freshX'] and link not in str(info)
    ask('partnerPulse',source=dict(blocked=True,status='HTTP 429'))
    assert ask('status')['status']=='paused'
    assert not ask('partnerPulse')
    assert ask('publicFeed',source='GitHub',items=[item])['inactive']
    print('PASS shared queue, independent counters, dated public records, stop on blocked secondary')
