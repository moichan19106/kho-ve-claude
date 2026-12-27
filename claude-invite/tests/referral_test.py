"""Regression coverage for campaign + page reconciliation. Temporary stock only."""
import sys, json
from tempfile import TemporaryDirectory
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from host import clean, referral_signal
from store import Store, reconcile
from manage import brief

def sample(campaign,valid=True):
    return dict(code='FixtureABC',campaign=campaign,is_valid=valid)

assert referral_signal(None,'FixtureABC')=='noRecord'
assert referral_signal(sample('claude_invite_contest'),'FixtureABC')=='contest'
assert referral_signal(sample('claude_code_guest_pass',False),'FixtureABC')=='guestInvalid'
assert referral_signal(sample('claude_code_guest_pass_a47c'),'FixtureABC')=='guestValid'
assert referral_signal(sample('claude_code_guest_pass_demo'),'FixtureABC')=='otherCampaign'
assert referral_signal(sample('claude_code_guest_pass'),'fixtureabc')=='conflict'
assert referral_signal(sample('claude_code_guest_pass','false'),'FixtureABC') is None
for signal in ('noRecord','contest','conflict','otherCampaign','guestInvalid'):
    assert reconcile('ok','Claude báo đã áp dụng',signal)[0]!='ok'
assert reconcile('login','test','guestValid')[0]=='login'
assert reconcile('dead','test','guestValid')[0]=='unknown'

with TemporaryDirectory() as temp:
    db=Store(clean,temp,temp)
    j=db.request(dict(cmd='start',mode='find',sources=['X'],months=3,fieldTest=True,goal=1))
    assert j['config']['replyFirst'] and not j['config']['recheckX']
    def ask(cmd,**kw):
        return db.request(dict(cmd=cmd,job=j['id'],**kw))
    cases=[('contest','ok','other'), ('noRecord','dead','unknown'), ('guestValid','login','login'),
           ('guestInvalid','ok','unknown'), ('guestInvalid','dead','dead'), ('otherCampaign','ok','unknown'),
           ('guestValid','ok','ok')]
    urls=['https://claude.ai/referral/FixtureABC'+str(i) for i in range(len(cases))]
    ask('discover',term='url',origin='panel',items=[dict(url=u,date='2024-01-01',**{'from':'X'}) for u in urls],
        xStats=dict(blocks=len(urls),candidates=len(urls)))
    for idx,(signal,page,expected) in enumerate(cases):
        t=ask('next')
        assert t.get('id')
        if t.get('claim'):assert ask('launch',**t)
        if idx==0:
            assert ask('result',**t,dest=t['url'],state='ok',signal='contest',throttle=True,reason='HTTP 429')['saved']
            assert ask('status')['status']=='paused'
            assert not ask('status')['progress'].get('referralSignals')
            ask('control',action='resume')
            t=ask('next')
            if t.get('claim'):assert ask('launch',**t)
        assert ask('result',**t,dest=t['url'],state=page,signal=signal,reason='Claude báo đã áp dụng' if page=='ok' else 'test')['saved']
        status=ask('status')
        assert (status['status']=='done')==(expected=='ok')
        assert ask('list',query='#'+str(t['id']))['items'][0]['state']==expected
        assert sum(status['progress']['referralSignals'].values())==idx+1
    assert len(status['progress']['xApplied'])==1
    assert ask('list',state='other')['total']==1
    b=brief(Path(temp)/'tickets.sqlite3')
    assert b['recentX'][0]['referralSignals']['contest']==1 and b['recentX'][0]['gap']==0
    assert 'FixtureABC' not in json.dumps(b)
    print('PASS confirmed destination, contest, null, mismatch, goal, access pause, separate counters')
