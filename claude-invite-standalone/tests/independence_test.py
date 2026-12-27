"""Check the stop condition with a temporary database and isolated, offline Chrome."""
import argparse
import asyncio
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch
from urllib.parse import urlsplit

from isolation_test import BOX, FAST
from desktop_watch import DesktopWatch
from desktop import Api
from manage import brief
from worker import Worker
from workspace import initialize, block, holds, resolved


async def check(root, snapshot=None):
    # The optional input is a self-contained read-only snapshot, never the live directory.
    if snapshot:
        root.mkdir()
        with closing(sqlite3.connect(snapshot.resolve().as_uri()+'?mode=ro',uri=True)) as src, \
                closing(sqlite3.connect(root/'tickets.sqlite3')) as dest:
            src.backup(dest)
    db=initialize(root)
    api=Api(db)
    previous=brief(db.path)['lastJob']
    if snapshot:
        assert previous['status']=='done'
        with closing(db.connect()) as conn:
            saved_pending={r[0] for r in conn.execute(
                "SELECT id FROM tickets WHERE state='pending' AND archived=0")}
    queries=[('first test','url',False),('second test','pass',False)]
    calls=[]
    turns=[]

    async def fixture(route):
        u=urlsplit(route.request.url)
        if u.hostname=='claude.ai':
            calls.append('claude.ai')
            return await route.fulfill(status=403,body="Access denied",content_type='text/html')
        if u.hostname!='x.com':
            return await route.abort()
        if u.path=='/explore':
            html=BOX
        elif u.path=='/search':
            assert not turns, "X read another page before establishing verification"
            item='47000000000001'
            turns.append(item)
            html=BOX+"""<button role="tab" aria-selected="true">Latest</button>
              <main><article><a href="/fixture/status/IDENT"><time datetime="2024-01-01">day</time></a>
              <div data-testid="tweetText">Claude guest pass https://claude.ai/ref/TestOnlyIDENT</div>
              </article></main>""".replace('IDENT',item)
        else:
            return await route.abort()
        await route.fulfill(content_type='text/html',body=html)

    with patch('desktop.wake') as wake:
        if snapshot:
            block(root,'claude.ai','HTTP 403')
            assert 'error' in api.call(dict(cmd='start',mode='find',minutes=1))
            wake.assert_not_called()
            assert brief(db.path)['lastJob']==previous
            resolved(db,'claude.ai')
        j=api.call(dict(cmd='start',mode='find',minutes=1,threads=False))['data']
        wake.assert_called_once()
    await asyncio.wait_for(Worker(db,j,fixture=fixture,orders=queries,pace=FAST).run(),35)
    result=brief(db.path)['recentX'][0]
    assert result['status']=='paused' and result['gap']==0,result
    assert result['freshX']=={'pending':1} and result['reader']['round']==1
    assert result['verificationHolds']=={'claude.ai':'HTTP 403'}
    assert not result['reader']['blocked']
    assert len(turns)==1 and len(calls)==1
    assert result['holdResources']=={'claude.ai':'document'}
    assert holds(root)=={'claude.ai':'HTTP 403'}
    with closing(db.connect()) as conn:
        assert conn.execute('SELECT count(*) FROM x_rounds WHERE job=?',(j['id'],)).fetchone()[0]==0
        assert conn.execute('SELECT count(*) FROM job_checks WHERE job=?',(j['id'],)).fetchone()[0]==0
        if previous:
            assert conn.execute('SELECT status,reason FROM jobs WHERE id=?',(previous['id'],)).fetchone()[:]==('done',previous['reason'])
    print('PASS exactly one X page before refusal, one pending link, no second query')
    db=initialize(root)
    api=Api(db)
    original_hold=(root/'state/claude.ai/attention.json').read_bytes()
    with patch('desktop.wake') as wake:
        assert 'error' in api.call(dict(cmd='control',job=j['id'],action='resume'))
        assert api.call(dict(cmd='control',job=j['id'],action='stop'))['data']['status']=='done'
        for mode in ('find','review','single'):
            assert 'error' in api.call(dict(cmd='start',mode=mode,id=1))
        wake.assert_not_called()
    assert (root/'state/claude.ai/attention.json').read_bytes()==original_hold
    print('PASS held across restart, no find, resume, review or single job while Claude is blocked')

    # Only the temporary test environment is marked resolved.
    resolved(db,'claude.ai')
    with patch('desktop.wake'):
        review=api.call(dict(cmd='start',mode='review',scope='queued'))['data']
    with closing(db.connect()) as conn:
        queued={r[0] for r in conn.execute('SELECT ticket FROM queue WHERE job=?',(review['id'],))}
        pending={r[0] for r in conn.execute("SELECT id FROM tickets WHERE state='pending' AND archived=0")}
        assert queued==pending and len(queued)>=1
        if snapshot:
            assert saved_pending.issubset(queued) and len(queued)==len(saved_pending)+1
    api.call(dict(cmd='control',job=review['id'],action='stop'))
    block(db.root,'X','http_403')
    with patch('desktop.wake') as wake:
        assert 'error' in api.call(dict(cmd='start',mode='find',minutes=1))
        wake.assert_not_called()
    print('PASS queued review excludes other states, access restriction on X still enforced')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as folder, DesktopWatch():
        asyncio.run(check(Path(folder)/'Standalone',args.snapshot))
