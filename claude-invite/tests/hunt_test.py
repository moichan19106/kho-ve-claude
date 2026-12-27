"""No external sites or real inventory. Check extraction, dispatch and ten confirmed destinations."""
import base64
import sys
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import quote
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
from forum import READ, anchor, bing_topic, extract, next_index, older_index, topic_url
from host import clean
from hunt import main,progress
from manage import brief
from store import Store
from reddit_public import items as reddit_items
from telegram_public import Preview,channel,collect_telegram
from public_feeds import Links,collect
from datetime import datetime

base='https://claude.ai/referral/'
link=base+'Synthetic0'
topic='https://www.r10.net/claude/1234567-test.html'
wrapped='https://www.r10.net/yonlendir/?adres='+quote(link+'?src=demo',safe='')
assert anchor(wrapped)==link
assert not anchor(wrapped.replace('www.r10.net','elsewhere.invalid'))
assert not anchor(wrapped+'&adres='+link)
assert not topic_url('https://www.r10.net.other.invalid/claude/1234567-test.html')
assert bing_topic('https://www.bing.com/ck/a?u=a1'+base64.urlsafe_b64encode(topic.encode()).decode())==topic
assert not bing_topic('https://www.bing.com/ck/a?u=a1bad')
assert next_index('https://www.r10.net/claude/', ['https://www.r10.net/claude/index2.html'])=='https://www.r10.net/claude/index2.html'
assert not next_index(topic,[topic])
assert older_index(['26-09-2026','25-09-2026'],'2026-09-27')
assert not older_index(['27-09-2026'],'2026-09-27')
assert not older_index([],'2026-09-27') and not older_index(['invalid'],'2026-09-27')
old='2026-03-03'
def items(*urls):
    return [dict(date=old,url=u) for u in urls]

from playwright.sync_api import sync_playwright
def comment(day, text, **data):
    return dict(kind='t1',data=dict(created_utc=datetime.fromisoformat(day).timestamp(),
                body=text,subreddit_type='public')|data)
recent='2026-11-01'
replies=dict(kind='Listing',data=dict(children=[
    comment(recent,base+'TooRecent'),
    comment(old,base+'Private00',subreddit_type='private'),
    comment(old,base+'Changed00',edited=datetime.fromisoformat(recent).timestamp()),
    comment(old,base+'Removed00',removed_by_category='moderator'),
    comment(old,base+'Deleted00',body='[deleted]'),
    comment(old,'> '+base+'Quoted00'),
    comment(old,'[guest]('+link+')')]))
assert reddit_items([comment('2026-08-01','No URL',replies=replies)],'2026-09-26')==items(link)

assert channel('https://t.me/s/Example')=='example'
assert not channel('https://t.me/+private')
assert not channel('https://t.me/s/Example?before=123')
assert not channel('https://invalid.example/s/Example')
def message(num,day,text,name='demo'):
    return (f'<div class="tgme_widget_message" data-post="{name}/{num}">'
            f'<div class="tgme_widget_message_text">{text}</div>'
            f'<a class="tgme_widget_message_date"><time datetime="{day}T12:00:00+07:00"></time></a></div>')
body=('<a class="tme_messages_more" data-before="7"></a>'+
      message(8,old,'<blockquote>'+base+'Quoted01</blockquote> <a href="'+link+'">card</a>')+
      message(9,'bad date',base+'NoStamp01')+message(10,recent,base+'TooRecent')+
      message(11,old,base+'OtherName','notdemo'))
preview=Preview('demo','2026-09-26')
preview.feed(body)
preview.close()
assert (preview.posts,preview.dated,preview.before)==(3,2,'7') and preview.items()==items(link)
fragment=(base+'Synthe<wbr>ti&#8203;c0 <a href="'+link+'">'+base+'Truncated</a>'
          '<script>'+base+'Script01</script><style>'+base+'Style01</style>')
joined=Links()
for chunk in [fragment[:12],fragment[12:]]:joined.feed(chunk)
joined.close()
assert joined.values=={link}
preview=Preview('demo','2026-09-26')
preview.feed(message(12,old,fragment)+message(13,recent,base+'Recent<wbr>Code'))
preview.close()
assert preview.items()==items(link)
sent=[]
with patch('telegram_public.fetch',side_effect=[(200,body),(200,body),(429,'')]) as fetch:
    collect_telegram(lambda:True,lambda source,rows:sent.extend(rows),'2026-09-26',
                     ['demo','DEMO','more'],report=lambda _:None)
    assert fetch.call_count==3 and sent==items(link)
parser=Links()
parser.handle_data('Code claude.ai/referral/Synthetic0。 '+link+'?source=test '+base+'Missing... '+
                   'https://example.org/claude.ai/referral/External00 http://claude.ai/referral/NoHttps0')
assert parser.values=={link}
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page()
    page.route('**/*',lambda route:route.abort())
    def post(stamp,body):
        return '<li class="post"><div class="head"><div class="left">'+stamp+'</div></div><div class="postContent">'+body+'</div></li>'
    page.set_content('<ol>'+post('03-03-2026, 15:12:00',link+' <a href="'+wrapped+'">card</a><blockquote>'+base+'Quote111</blockquote>')+
                     post('21-12-2026, 05:00:00',base+'Recent00')+post('not dated',base+'NoDate00')+
                     post('04-03-2026, 00:20:30','<a hidden href="'+base+'Card0000">hidden</a>')+'</ol>')
    data=page.evaluate(READ)
    assert len(data['posts'])==4 and not data.get('blocked')
    assert extract(data['posts'],'2026-09-26')==items(link)+[dict(date='2026-03-04',url=base+'Card0000')]
    page.set_content('<ol><li><div class="mobile"><span class="left">27-09-2026</span></div></li>'+
                     post('26-09-2026, 23:59:59',link)+post('27-09-2026, 00:00:00',link)+
                     post('27-11-2026, 00:00:00',base+'NewDay00')+'</ol>')
    data=page.evaluate(READ)
    assert data['dates']==['27-09-2026']
    assert extract(data['posts'],'2026-11-26','2026-09-27')==[dict(date='2026-09-27',url=link)]
    page.set_content('<title>Just a moment</title><p>verify you are human</p>')
    assert page.evaluate(READ)['blocked']
    browser.close()

with TemporaryDirectory() as home, patch('store.clock',return_value=1798290371902) as now:
    db=Store(clean,home,home)
    db.request(dict(cmd='import',items=items(link,base+'Archive0')))
    db.request(dict(cmd='archive',ids=[2],value=True))
    def start(web=True):
        return db.request(dict(cmd='start',mode='find',engine='dedicated',sources=[] if web else ['X'],
                               webOnly=web,collector=True,fieldTest=True,goal=10,months=3))['id']
    job=start()
    def ask(cmd,**kw):
        return db.request(dict(cmd=cmd,job=job,**kw))
    assert ask('control',action='fail',sources={})['busy']
    assert ask('partnerPulse') is None
    assert ask('collector')['running']
    batch=items(link,base+'Archive0',*[base+'Example%03d'%i for i in range(14)])
    batch.extend([dict(url=base+'NewDate0',date='2026-12-25'),dict(url=base+'NoDate00'),dict(url='https://other.invalid/',date=old)])
    assert ask('publicFeed',source='R10',items=batch)==dict(added=14,archived=1,known=1,invalid=1,ineligible=2)
    assert ask('publicFeed',source='Linux DO',items=batch[:3])==dict(known=2,archived=1)
    assert ask('control',action='fail',sources={})['busy']
    for i in range(13):
        task=ask('next')
        assert task['id']==i+3 and task.get('claim')
        assert ask('next')['busy']
        assert ask('launch',**task)
        assert not ask('launch',**task)
        assert ask('result',**task,state='login' if i==2 else 'ok',
                   reason='Only HTTP 200' if i==1 else 'Claude báo đã áp dụng',
                   dest=link if i==0 else task['url'])['saved']
        if i==0:
            with closing(db.connect()) as conn:
                assert tuple(conn.execute("SELECT state,reason FROM tickets WHERE id=3").fetchone())==('unknown','Chuyển sang mã vé khác')
                assert conn.execute("SELECT checked FROM tickets WHERE id=1").fetchone()[0]==0
                assert conn.execute("SELECT count(*) FROM queue WHERE job=? AND ticket=1",(job,)).fetchone()[0]==0
        assert len(progress(ask('status'))['applied'])==max(0,i-2)
    assert ask('next')['inactive']
    last=brief(db.path)['lastJob']
    assert last['status']=='done' and 'Đủ 10' in last['reason'] and len(last['applied'])==10
    assert last['goal']==10 and 'claude.ai' not in str(last)
    assert sum(r['n'] for r in last['results'] if r['state']=='pending')==1
    job=start(False)
    assert ask('control',action='fail',sources={'X':dict(blocked=True)})['busy']
    assert ask('collector',ended=True)['running']
    assert ask('control',action='fail',reason='X HTTP 429')['status']=='done'
    job=start()
    assert ask('publicFeed',source='R10',items=items(base+'NewPass0'))['added']==1
    task=ask('next')
    assert ask('launch',**task)
    ask('result',**task,throttle=True,reason='HTTP 429')
    assert ask('status')['status']=='paused' and ask('next')['inactive']
    assert ask('collector')['inactive']
    assert ask('publicFeed',source='R10',items=items(base+'Paused00'))['inactive']
    ask('control',action='stop')
    job=start()
    edges=[dict(url=base+'AtCutoff',date='2026-11-26'),dict(url=base+'AfterCut',date='2026-11-27')]
    assert ask('publicFeed',source='R10',items=edges,webMonths=1)==dict(added=1,ineligible=1)
    assert ask('publicFeed',source='Reddit',items=edges,webMonths=1)==dict(known=1,ineligible=1)
    assert ask('publicFeed',source='Reddit',items=edges)==dict(known=1,ineligible=3)
    with patch('public_feeds.page',return_value=([dict(created_at='2026-11-26T10:00:00+07:00',
                comment_text=base+'HnEdge01')],False)) as fetch:
        collect(db,job,('Hacker News',),web_months=1)
        assert fetch.call_args.args[2]=='2026-11-27'
        assert ask('publicFeed',source='Hacker News',items=[])==dict(added=1,known=1)
    assert ask('next')['url']==base+'AtCutoff'
    ask('control',action='stop')
    job=start(False)
    try:
        ask('publicFeed',source='R10',items=edges,webMonths=1)
        raise AssertionError('mixed X job must use configured cutoff')
    except ValueError:
        pass

# Exercise the launcher options through the real CLI entry point. No live profile,
# network call or write to the user's database is permitted in the test.
class Output(StringIO):
    def reconfigure(self, **kwargs):
        pass

with TemporaryDirectory() as home, patch('store.clock',return_value=1798290371902):
    db=Store(clean,home,home)
    channels=Path(__file__).resolve().parents[1]/'kenh-cong-khai.txt'
    def collect_fake(active,submit,cutoff,names,report):
        assert names and active() and cutoff=='2026-11-26'
        submit('Telegram',items(*[base+'Example%03d'%i for i in range(11)]))
        for n in range(10):
            assert active()
            task=db.request(dict(cmd='next',job=1))
            assert db.request(dict(cmd='launch',job=1,**task))
            db.request(dict(cmd='result',job=1,**task,state='ok',dest=task['url'],reason='Claude báo đã áp dụng'))
        assert not active()
    out=Output()
    with (patch.object(sys,'argv',['hunt.py','--goal','10','--months','1','--profile','Profile 25',
                                   '--telegram-list',str(channels)]),patch('hunt.Store',return_value=db),
          patch('hunt.collect_telegram',side_effect=collect_fake),patch('desktop.wake') as wake,
          patch('hunt.open_extension_page') as partner,patch('hunt.collect') as api,
          patch('hunt.collect_reddit') as reddit,patch('hunt.crawl') as forum,redirect_stdout(out)):
        main()
    wake.assert_called_once_with(db)
    partner.assert_called_once_with('partner.html#1',profile='Profile 25')
    api.assert_not_called()
    reddit.assert_not_called()
    forum.assert_not_called()
    assert 'claude.ai' not in out.getvalue()
    result=progress(db.request(dict(cmd='status')))
    assert result['status']=='done' and result['results']=={'ok':10} and result['pending']==1
print('PASS offline Chrome DOM, date, archive, ownership, evidence, stop at 10, source/Claude guard')
