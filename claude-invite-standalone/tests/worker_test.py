"""Full offline run from UI request through both browsers and the SQLite receipt."""
import asyncio,json,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from urllib.parse import urlsplit
from isolation_test import BOX, ITEM, REPLY, FAST, DETAIL, tweet
from desktop_watch import DesktopWatch
from desktop import Api
from workspace import initialize,holds
from worker import Worker
from manage import brief

async def run(folder):
    db=initialize(Path(folder)/"dev")
    api=Api(db)
    calls=[]
    article=ITEM.replace("2026-09-14","2024-09-14")
    reply=REPLY.replace("2026-09-15","2024-09-15")
    async def fixture(route):
        u=urlsplit(route.request.url)
        calls.append(u.path)
        status=200
        if u.path=='/explore':
            html=BOX
        elif u.path=='/search':
            html=BOX+"""<button role="tab" aria-selected="false">Mới nhất</button>
            <main style="height:2300px"></main><script>
            document.querySelector("button").onclick=function(e){
              if(!sessionStorage.submitted||!e.isTrusted)return;
              this.setAttribute("aria-selected","true");
              document.querySelector("main").innerHTML=CONTENT;
            }</script>""".replace("CONTENT",repr(article))
        elif u.path=='/fixture/TweetDetail':
            return await route.fulfill(json={"data":[tweet("123"),tweet("456","123"),
                tweet("457","456"),tweet("999",None,"999")]})
        elif u.path=='/fixture/status/123':
            nested=reply.replace("456","457")
            unrelated=reply.replace("456","999").replace("ReplyMock9","Unrelated9")
            html=DETAIL+'<main>'+article+reply+nested+unrelated+'</main>'
        elif u.hostname=='t.co':
            status=403
            html='Forbidden'
        elif u.hostname=='claude.ai':
            html='Claude Pro 7 days Guest pass applied' if 'Reply' in u.path else 'This link is unavailable'
        else:
            return await route.abort()
        await route.fulfill(status=status,content_type="text/html; charset=utf-8",body=html)
    with patch('desktop.wake') as wake:
        j=api.call(dict(cmd='start',mode='find',minutes=1,months=3))['data']
        wake.assert_called_once()
    orders=[('url:"claude.ai/referral" since:2024-09-01 until:2024-09-20','url',False)]
    await asyncio.wait_for(Worker(db,j,fixture=fixture,orders=orders,pace=FAST).run(),35)
    r=brief(db.path)['recentX'][0]
    assert r['status']=='paused' and r['gap']==0,r
    assert not r['errors'] and 't.co' in r['reason'] and 'Đã duyệt' in r['readerStatus'],r
    assert r['inputs']=={'reader':3} and r['freshX']=={'pending':1,'ok':1,'dead':1},r
    applied,=r['applied']
    assert applied['fresh']==1 and applied['checked'] and applied['id']>0
    assert r['verificationHolds']=={'t.co':'HTTP 403'}
    assert holds(db.root)=={'t.co':'HTTP 403'}
    assert calls.count('/card12')==1 and calls.count('/explore')==1,calls
    assert 'claude.ai/' not in json.dumps(r)
    with closing(db.connect()) as c:
        steps=[row[0] for row in c.execute("SELECT step FROM x_actions ORDER BY id")]
        assert steps[:6]==["explore","focus_search","enter_text","submit","latest","confirmed"]
        assert "open_post" in steps and "position_restored" in steps
        assert c.execute("select count(*) from read_posts").fetchone()[0]==3
        assert c.execute("select count(*) from x_links").fetchone()[0]==4
        assert c.execute("select parent from read_posts where id='456'").fetchone()[0]=='123'
        assert c.execute("select parent from read_posts where id='457'").fetchone()[0]=='456'
        assert c.execute("select finished from read_posts where id='123'").fetchone()[0]
        assert r['reader']['completeThreads']==1 and r['reader']['directReplies']==1
        assert r['reader']['nestedReplies']==1 and not r['reader']['unknownReplies']
    print("PASS one query, post and reply, three links, two independent verdicts, t.co held, gap zero")
    api.call(dict(cmd='control',action='stop',job=j['id']))
    with patch('desktop.wake'):
        j=api.call(dict(cmd='start',mode='find',minutes=1,months=3))['data']
    async def blocked(route):
        await route.fulfill(status=403,body='Forbidden',content_type="text/html")
    await Worker(db,j,fixture=blocked,orders=orders,pace=FAST).run()
    assert db.request({'cmd':'status'})['status']=='paused'
    assert holds(db.root)['X']=='http_403'
    with patch('desktop.wake') as launch:
        assert 'error' in api.call(dict(cmd='control',job=j['id'],action='resume'))
        launch.assert_not_called()
    print("PASS persistent X refusal before browser launch")

async def until_first(folder):
    root=Path(folder)/"until"
    db=initialize(root/"Standalone")
    older=initialize(root/"V3")
    older.request(dict(cmd="import",items=[dict(url="https://claude.ai/ref/MockCode12")]))
    calls=[]
    async def serve(route):
        u=urlsplit(route.request.url)
        calls.append(u.path)
        if u.path=='/explore':
            html=BOX
        elif u.path=='/search':
            block=ITEM.replace('2026-09-14','2024-09-14').replace('</article>',
                '<a href="https://claude.ai/ref/AfterGoal">extra</a></article>')
            html=BOX+"""<button role="tab" aria-selected="true">Latest</button>
                <main></main><script>fetch('/fixture/SearchTimeline').then(r=>r.json()).then(()=>{
                document.querySelector('main').innerHTML=CONTENT;})</script>""".replace("CONTENT",repr(block))
        elif u.path=='/fixture/SearchTimeline':
            t=tweet("123")
            t["legacy"]["entities"]={"urls":[{"url":"https://t.co/card12","expanded_url":"https://claude.ai/ref/RightCard"},
                {"url":"https://t.co/hidden","expanded_url":"https://claude.ai/ref/HiddenCard"}]}
            return await route.fulfill(json={"data":[t]})
        elif u.hostname=='claude.ai':
            html='Claude Pro 7 days Guest pass applied'
        else:
            return await route.abort()
        await route.fulfill(content_type='text/html',body=html)
    j=db.request(dict(cmd='start',mode='find',untilFirst=True,threads=False))
    assert not j['deadline'] and not j['remaining']
    orders=[('url:"claude.ai/referral" since:2024-09-01 until:2024-09-20','url',False)]
    await asyncio.wait_for(Worker(db,j,fixture=serve,orders=orders,pace=FAST).run(),30)
    r=brief(db.path)['recentX'][0]
    assert r['status']=='done' and r['gap']==0 and r['untilFirst'],r
    assert r['freshX']=={'ok':1,'pending':1} and [x['fresh'] for x in r['applied']]==[0,1],r
    assert '/ref/RightCard' in calls and '/card12' not in calls and '/ref/AfterGoal' not in calls,calls
    with closing(db.connect()) as c:
        assert db.find(c,'https://t.co/card12')['url']=='https://claude.ai/ref/RightCard'
        assert not db.find(c,'https://claude.ai/ref/HiddenCard')
    print('PASS public card on visible post only, V3 known ignored, first new verification stops queue')

async def timeout_check(folder,refused):
    db=initialize(Path(folder)/('timeout403' if refused else 'timeout'))
    db.request(dict(cmd='import',items=[{'url':'https://claude.ai/ref/TimeoutExample'}]))
    job=db.request(dict(cmd='start',mode='single',id=1))
    async def delayed(*args,evidence,**kwargs):
        if refused:
            evidence.append(dict(source='claude.ai',status=403,resource='fetch',challenge=True))
        raise TimeoutError
    with patch('worker.verify',side_effect=delayed):
        await Worker(db,job,fixture=delayed,pace=FAST).run()
    assert db.request(dict(cmd='status'))['status']=='paused'
    assert db.request(dict(cmd='list'))['items'][0]['state']=='pending'
    assert holds(db.root)==({'claude.ai':'HTTP 403'} if refused else {})
    print('PASS timeout keeps candidate pending, refusal preserved:',refused)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp, DesktopWatch():
        asyncio.run(until_first(tmp))
        asyncio.run(run(tmp))
        for refused in (False,True):
            asyncio.run(timeout_check(tmp,refused))
