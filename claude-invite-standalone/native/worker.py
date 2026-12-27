"""Independent worker. SQLite is the control plane; closing the desktop UI is harmless."""
import asyncio
import argparse
from contextlib import closing
import time

from playwright.async_api import async_playwright, Error as BrowserError
from collection import plan, priority, eligible
from flow_host import chrome_lab, incognito_window
from lane import Lane, Order, claim
from store import clock
from verifier import verify, service, denied
from workspace import initialize, directory, attention, holds, block
from x_reader import Reader, Stopped, Pace

MESSAGES = {
    'no_search_box':'Không tìm thấy ô tìm X',
    'no_latest_tab':'Không tìm thấy bộ lọc Mới nhất',
    'wrong_query_or_filter':'Không xác nhận được truy vấn hoặc bộ lọc',
    'no_posts':'Trang chưa hiện bài',
    'missing_post_identity':'Thiếu ID bài',
    'login':'Cần đăng nhập X trong hồ sơ riêng',
    'verification':'X yêu cầu xác minh',
    'rate_limit':'X hiển thị thông báo giới hạn',
    'lost_position':'Không khôi phục được vị trí sau khi xem phản hồi',
    'closed':'Tab X đã đóng',
    'disconnected':'Mất kết nối với Chrome riêng',
    'crash':'Trang X gặp sự cố',
    'profile_in_use':'Đóng cửa sổ hồ sơ Chrome riêng trước khi tiếp tục',
    'http_403':'X từ chối truy cập · HTTP 403',
    'http_429':'X giới hạn truy cập · HTTP 429',
    'http_401':'X cần đăng nhập · HTTP 401',
    'deadline':'Đủ thời gian',
    'timeout':'Quá thời gian chờ nội dung',
    'left_x':'Trang đã rời X',
    'worker_error':'Lỗi bộ đọc X',
    'browser_error':'Lỗi trình duyệt X',
}


class CheckPaused(Stopped):
    """A verification issue must not overwrite the X reader's status."""


class Worker:
    def __init__(self,db,job,*,fixture=None,orders=None,pace=None):
        self.db,self.job=db,job
        self.id=job['id']
        self.gen=job['progress'].get('generation',0)
        self.cfg=job['config']
        self.fixture=fixture
        self.orders=orders
        self.pace=pace or Pace()
        self.search_finished=asyncio.Event()
        self.check_ready=asyncio.Event()
        self.query=self.term=''
        self.deadline=None
        self.reader=None
        self.turn=0

    def send(self,cmd,**payload):
        return self.db.request(dict(cmd=cmd,job=self.id,generation=self.gen,**payload))

    def current(self):
        return self.send('heartbeat')

    def pause(self,reason):
        self.send('control',action='pause',reason=reason)

    def trace(self,event):
        step,value=event if isinstance(event,tuple) else (event,None)
        if not self.send('trace',turn=self.turn,step=step,value=value).get('saved'):
            raise Stopped('inactive')

    def save(self,rows,finish=None):
        answer=self.send('batch',query=self.query,term=self.term,rows=rows,finish=finish)
        if not answer.get('saved'):
            raise Stopped('inactive')
        return True

    async def screen(self,rows):
        self.save(rows)
        # Validate the first checkable candidate before scrolling past this screen.
        if any(row.get('items') for row in rows):
            while not self.check_ready.is_set():
                if not self.send('next',exclude=list(holds(self.db.root))).get('id'):
                    break
                try:
                    await asyncio.wait_for(self.check_ready.wait(),.5)
                except TimeoutError:
                    pass  # Recheck the queue if the operator archived the pending link.

    async def checkpoint(self,order,rows):
        # Each screen is already committed, never replay stale content over a newer reply count.
        return self.save([],'partial' if self.reader.partial else 'read')

    def rank(self,row):
        if not eligible(self.job,row):
            return None
        return priority(self.db,self.job,row)

    async def scan(self,pw):
        if self.job['mode']!='find':
            self.search_finished.set()
            return
        state=directory(self.db.root,'X')
        if attention(self.db.root,'X'):
            raise Stopped('attention_required')
        orders=self.orders if self.orders is not None else plan(self.db,self.job)
        if not orders:
            self.search_finished.set()
            return
        with claim(state):
            async with chrome_lab(pw,None if self.fixture else self.db.root) as (page,_,__):
                if self.fixture:
                    await page.route("**/*",self.fixture)
                elif self.cfg['light']:
                    async def light(route):
                        if route.request.resource_type in ('image','media','font'):
                            return await route.abort()
                        await route.continue_()
                    await page.context.route("**/*",light)
                self.reader=Reader(page,options=self.cfg,pace=self.pace,on_rows=self.screen,
                                   rank=self.rank,trace=self.trace)
                async with Lane(self.reader,state,self.checkpoint,deadline=self.deadline) as lane:
                    old=self.job['progress'].get('sources',{}).get('X',{})
                    searches=old.get('searches',{}).copy()
                    previous=old.get('round',0)
                    blanks=0
                    for n,(self.query,self.term,replies) in enumerate(orders,previous+1):
                        if not self.current():
                            return
                        searches[self.term]=searches.get(self.term,0)+1
                        self.turn=n
                        self.send('progress',source=dict(term=self.term,replies=replies,round=n,
                            totalRounds=previous+len(orders),searches=searches,status='Đang đọc X',blocked=False))
                        result=await lane.send(Order(self.query,replies=self.cfg['threads'],scrolls=None))
                        code=result.state
                        if code=='empty':
                            self.save([],code)
                        elif code in ('no_posts','missing_post_identity'):
                            self.send('progress',source=dict(lastError=MESSAGES[code]))
                            blanks+=1
                            if blanks>=3:
                                raise Stopped('Ba lượt liên tiếp không đọc được bài X')
                            continue
                        elif code!='read':
                            raise Stopped(code)
                        blanks=0
        self.send('progress',source=dict(status='Đã duyệt các khoảng tìm trên X'))
        self.search_finished.set()

    def known(self,url):
        with closing(self.db.connect()) as c:
            return self.db.find(c,url) is not None

    async def run_checks(self,pw):
        """A failed verifier pauses the job without attributing the failure to X."""
        try:
            await self.check(pw)
        except (BrowserError, OSError, RuntimeError, TimeoutError) as error:
            if str(error)=='incognito_unavailable':
                raise CheckPaused('Chrome chưa mở được cửa sổ ẩn danh. Chưa gửi link vé.') from None
            raise CheckPaused('Lỗi Chrome kiểm tra vé · '+type(error).__name__) from None

    async def check(self,pw):
        skipped=set()
        while True:
            blocked=holds(self.db.root)
            if 'claude.ai' in blocked:
                self.send('progress',hold={'claude.ai':blocked['claude.ai']},current=None)
                raise CheckPaused('Claude · '+blocked['claude.ai'])
            task=self.send('next',exclude=list(blocked),skipTickets=skipped)
            if task.get('inactive'):
                return
            if not task.get('id'):
                if self.search_finished.is_set():
                    if self.send('next').get('id'):
                        raise CheckPaused('Còn link chờ nguồn bị giới hạn · '+', '.join(blocked))
                    return
                await asyncio.sleep(.35)
                continue
            async with incognito_window(pw,offline=self.fixture is not None) as page:
                if not self.current():
                    return
                self.send('progress',current=task['id'])
                evidence=[]
                try:
                    async with asyncio.timeout(26):
                        out=await verify(page,task['url'],root=self.db.root,known=self.known,
                                         fixture=self.fixture,evidence=evidence)
                except TimeoutError:
                    refusal=next((r for r in reversed(evidence) if r['source']=='claude.ai'
                                  and r['status'] in (403,429)),None)
                    if not refusal:
                        raise CheckPaused('Hết thời gian kiểm tra vé · giữ vé chờ') from None
                    out=denied('claude.ai',f"HTTP {refusal['status']}",refusal['resource'])
                if out.get('throttle') and not out.get('hold'):
                    out=denied(service(out.get('dest') or task['url']),'Cần xác minh')
                if out.get('hold'):
                    name=out['hold']
                    resource=out.get('resource')
                    if resource!='held':
                        block(self.db.root,name,out['code'],resource,ticket=task['id'],evidence=evidence)
                    self.send('progress',hold={name:out['code']},current=None,
                              resource={name:resource} if resource and resource!='held' else {})
                    if name=='claude.ai':
                        # Stop the clock before closing Chrome. The heartbeat cancels the reader.
                        self.pause(out['reason'])
                        raise CheckPaused(out['reason'])
                    self.check_ready.set()
                    # A subsequent redirect, not the initial shortener, may be held.
                    if service(task['url'])!=name:
                        skipped.add(task['id'])
                    continue
                saved=self.send('result',id=task['id'],**out)
                if saved.get('goal'):
                    return
                self.send('progress',current=None)
                self.check_ready.set()

    async def watch(self):
        while self.current():
            await asyncio.sleep(.35)

    async def run(self):
        if not self.current():
            return
        loop=asyncio.get_running_loop()
        if self.job['deadline']:
            self.deadline=loop.time()+max(0,(self.job['deadline']-clock())/1000)
        try:
            if reason:=attention(self.db.root,'claude.ai'):
                raise CheckPaused('Claude · '+reason)
            if self.job['mode']=='find' and attention(self.db.root,'X'):
                raise Stopped('X · '+attention(self.db.root,'X'))
            async with async_playwright() as pw:
                tasks={asyncio.create_task(fn(pw)) for fn in (self.scan,self.run_checks)}
                monitor=asyncio.create_task(self.watch())
                try:
                    while tasks:
                        done,_=await asyncio.wait(tasks|{monitor},return_when=asyncio.FIRST_COMPLETED)
                        if monitor in done:
                            await monitor
                            return
                        for task in done:
                            await task
                            tasks.remove(task)
                    reason='Đã kiểm tra hết hàng đợi' if self.job['mode']!='find' else 'Đã kết thúc các lượt đọc X'
                    self.send('control',action='finish',reason=reason)
                finally:
                    for task in tasks|{monitor}:
                        task.cancel()
                    await asyncio.gather(*tasks,monitor,return_exceptions=True)
        except Stopped as e:
            code=str(e)
            reason=MESSAGES.get(code,code)
            if self.job['mode']=='find' and not isinstance(e,CheckPaused):
                evidence=getattr(self.reader,'evidence',{})
                if code=='rate_limit' and evidence.get('signal')=='api':
                    reason='X báo giới hạn trong phản hồi tìm kiếm · mã 88'
                self.send('progress',source=dict(status=reason,lastError=reason,
                    evidence=evidence,http=getattr(self.reader,'http',None),
                    blocked=bool(attention(self.db.root,'X'))))
            self.pause(reason)
        except Exception as e:
            self.pause('Lỗi tiến trình riêng · '+type(e).__name__)
            if self.fixture:
                raise


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('job',type=int)
    parser.add_argument('generation',type=int)
    args=parser.parse_args()
    db=initialize()
    w=None
    # Wait for the preceding generation to finish closing its own Chrome on rapid resume.
    for _ in range(80):
        job=db.request({'cmd':'status'})
        if not job or job['id']!=args.job or job['status']!='running' or job['progress'].get('generation',0)!=args.generation:
            return
        w=Worker(db,job)
        try:
            with claim(db.root/'owner'):
                asyncio.run(w.run())
            return
        except Stopped:
            time.sleep(.15)
    if w and clock()-job['updated']>10000:
        w.pause('Chưa lấy được khóa tiến trình riêng')


if __name__=='__main__':
    main()
