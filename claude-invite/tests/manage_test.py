import io,json,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import manage,store,desktop
from host import clean

assert manage.last_network({})=={}
summary=manage.last_network({'diagnostics':{'search':[{'number':1},{'number':2,'http':{
    'SearchTimeline 200':2,'https://x.com/private':1},'firstMs':301,'url':'https://x.com/private'}],
    'thread':[{'http':{'TweetDetail 429':1},'limit':'TweetDetail','error':'HTTP 429'}]}})
assert summary['search']=={'number':2,'firstMs':301,'http':{'SearchTimeline 200':2}}
assert summary['thread']['limit']=='TweetDetail' and 'private' not in json.dumps(summary)

with tempfile.TemporaryDirectory() as tmp,patch.object(store,'clock',return_value=1800000000000) as clock:
    folder=Path(tmp)
    path=folder/'tickets.sqlite3'
    assert manage.brief(path) and not path.exists()
    db=store.Store(clean,folder,folder)
    assert manage.brief(path)['lastJob'] is None
    if sys.platform=="win32":
        db.request(dict(cmd='pulse'))
        with patch('desktop.subprocess.Popen') as launch,patch('desktop.clock',return_value=clock.return_value+25000):
            desktop.wake(db)
            launch.assert_not_called()
            with patch('desktop.panel_connected',return_value=False):
                desktop.wake(db)
            assert '--start-minimized' in launch.call_args.args[0]
            assert launch.call_args.kwargs['startupinfo'].wShowWindow==7
    with patch.object(manage,'Store',return_value=db),patch('desktop.wake') as wake,patch.object(
            sys,'argv',['manage.py','find-x','--minutes','30']):
        j=manage.main()
        assert j['config']['sources']==['X'] and j['config']['minutes']==30
        assert j['config']['months']==3 and not j['config']['unknownDates']
        assert j['config']['engine']=='private' and not j['config']['recheckX']
        wake.assert_called_once_with(db)
    jid=j['id']
    def send(term='url',job=jid):
        return manage.add_x(db,job,term,io.StringIO(json.dumps([
            {'url':'https://claude.ai/ref/AgentDemo','date':'2020-01-01'},
            {'url':'https://claude.ai/ref/FutureDemo','date':'2099-01-01'}])))
    assert send(job=jid+1)['inactive']
    assert send('trial')['trialDisabled']
    assert send()=={'added':1,'filtered':1}
    assert send()['added']==0
    db.request(dict(cmd='discover',job=jid,items=[{'url':'https://claude.ai/ref/PanelDemo','from':'X','date':'2025-01-10'}],
                    xStats=dict(blocks=7,candidates=3,repeated=1,filtered=1)))
    db.request(dict(cmd='control',job=jid,action='stop'))
    assert send()['inactive']
    last=manage.brief(path)['recentX'][0]
    assert last['inputs']=={'agent':2,'panel':1} and last['gap']==0
    assert last['freshX']=={'pending':2} and last['passed']==1
    assert 'claude.ai' not in json.dumps(last)
    db.request(dict(cmd='start',mode='review',scope='pending'))
    clock.return_value+=75000
    info=manage.brief(path)
    assert info['lastJob']['status']=='running' and info['recentX'][0]==last
    assert db.request(dict(cmd='status'))['status']=='paused'
    db.request(dict(cmd='control',job=db.request(dict(cmd='status'))['id'],action='stop'))
    with patch.object(manage,'Store',return_value=db),patch('desktop.wake'),patch.object(
            sys,'argv',['manage.py','find-x','--minutes','30','--engine','dedicated']):
        job=manage.main()
    assert job['config']['engine']=='dedicated'
    payload=dict(cmd='pulse',job=job['id'],progress={'sources':{'X':{'background':True}}})
    db.request(payload)
    clock.return_value+=62000
    assert db.request(payload)['status']=='running'
    clock.return_value+=91000
    assert db.request(dict(cmd='status'))['status']=='paused'
    db.request(dict(cmd='control',job=job['id'],action='stop'))
    assert db.request(dict(cmd='list'))['findEngine']=='dedicated'
    assert db.request(dict(cmd='start',mode='find',sources=['X']))['config']['engine']=='dedicated'
    print('PASS read-only brief, X live command with mocked Chrome, mixed inputs, job guards and stop before pulse')
