"""One user-requested, visible check of the ticket that required verification."""
import asyncio
import json
from contextlib import closing

from playwright.async_api import async_playwright, Error as BrowserError
from lane import claim, Stopped
from flow_host import incognito_window
from store import clock, atomic, encode
from verifier import verify, service
from workspace import directory, attention, block


def challenge_ticket(db):
    folder=directory(db.root,'claude.ai')
    try:
        hold=json.loads((folder/'attention.json').read_text('utf8'))
        last=json.loads((folder/'last-check.json').read_text('utf8'))
        if hold['at']!=last['at'] or hold['reason']!='HTTP 403':
            return None
        if not any(row.get('source')=='claude.ai' and row.get('challenge') and row.get('status')==403
                   for row in last['evidence']):
            return None
        tid=int(last['ticket'])
        with closing(db.connect()) as d:
            row=d.execute('SELECT url FROM tickets WHERE id=? AND archived=0',(tid,)).fetchone()
            if not row:
                return None
            origin=service(row['url'])
            if origin!='claude.ai' and attention(db.root,origin):
                return None
        return tid
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return None


async def visible_check(db,url,evidence):
    def report(phase):
        atomic(directory(db.root,'claude.ai')/'manual-status.json',
               encode(dict(at=clock(),phase=phase,evidence=evidence)))
    def known(target):
        with closing(db.connect()) as d:
            return db.find(d,target) is not None
    async with async_playwright() as pw:
        # No saved credentials, no X profile, no automatic reload or challenge interaction.
        async with incognito_window(pw,offline=False,interactive=True) as page:
            report('open')
            out=await verify(page,url,root=db.root,known=known,interactive=True,evidence=evidence,on_status=report)
            report(out.get('code') or out.get('reason') or out.get('state') or 'merged')
            return out


def confirm_ticket(db,tid):
    try:
        with claim(db.root/'owner'):
            return _confirm(db,tid)
    except Stopped:
        raise ValueError('Chrome riêng đang bận. Chờ cửa sổ hiện tại đóng.') from None
    except (BrowserError,TimeoutError):
        raise ValueError('Không nhận được kết quả từ cửa sổ Chrome. Giữ nguyên cảnh báo.') from None


def _confirm(db,tid):
    if not isinstance(tid,int) or challenge_ticket(db)!=tid:
        raise ValueError('Yêu cầu xác minh đã thay đổi.')
    folder=directory(db.root,'claude.ai')
    hold=folder/'attention.json'
    initial=hold.read_bytes()
    with closing(db.connect()) as d:
        last=db.job(d)
        if not last or last['status']=='running':
            raise ValueError('Chờ phiên hiện tại dừng trước khi xác minh.')
        row=d.execute('SELECT url,checked FROM tickets WHERE id=? AND archived=0',(tid,)).fetchone()
        if not row:
            raise ValueError('Vé đã bị gỡ.')
    evidence=[]
    out=asyncio.run(visible_check(db,row['url'],evidence))
    if not hold.exists() or hold.read_bytes()!=initial:
        raise ValueError('Cảnh báo đã thay đổi. Chưa ghi kết quả.')
    if out.get('hold') and out['hold']!='claude.ai':
        if out.get('resource')!='held':
            block(db.root,out['hold'],out['code'],out.get('resource'))
        raise ValueError('Nguồn chuyển hướng đang bị giới hạn. Giữ nguyên vé.')
    if out.get('hold') and out.get('code')=='HTTP 429':
        block(db.root,'claude.ai',out['code'],out.get('resource'),ticket=tid,evidence=evidence)
    if (out.get('hold') or out.get('state') not in ('ok','dead') or not out.get('dest')
            or not any(item['source']=='claude.ai' and item['resource']=='document'
                       and item['status']==200 for item in evidence)):
        raise ValueError('Chưa xác nhận được thông báo vé. Giữ nguyên cảnh báo và hàng đợi.')
    with closing(db.connect()) as d:
        d.execute('BEGIN IMMEDIATE')
        job=db.job(d)
        current=d.execute('SELECT url,checked FROM tickets WHERE id=? AND archived=0',(tid,)).fetchone()
        if not current or tuple(row)!=tuple(current) or job['id']!=last['id'] or job['status']!=last['status']:
            raise ValueError('Kho hoặc phiên đã thay đổi. Chưa ghi kết quả.')
        separate=job['status']=='done'
        if separate:
            db.start(d,dict(mode='single',id=tid))
            job=db.job(d)
        elif not d.execute('SELECT 1 FROM queue WHERE job=? AND ticket=? AND result IS NULL',
                           (job['id'],tid)).fetchone():
            raise ValueError('Vé không còn trong hàng đợi của phiên này.')
        target=db.find(d,out['dest'])
        if target is not None and target['id']!=tid:
            raise ValueError('Đích vé đã có trong kho. Chưa thay đổi dữ liệu.')
        goal=db.result(d,job,dict(id=tid,**out))
        if separate:
            db.change(d,job,'done','Đã kiểm tra lại bằng Chrome riêng')
        elif not goal:
            d.execute("UPDATE jobs SET reason=? WHERE id=?",('Đã xác minh vé · Chờ tiếp tục',job['id']))
            atomic(db.root/'latest.json',encode(db.describe(d,db.job(d))))
        d.commit()
    atomic(folder/'resolved.json',encode(dict(source='claude.ai',at=clock(),ticket=tid,
           verificationJob=job['id'],method='verified_ticket_notice')))
    if hold.read_bytes()==initial:
        hold.unlink()
    return dict(id=tid,state=out['state'],restarted=False)
