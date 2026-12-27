"""Inspect the caller's blank Incognito tab without sharing any X session."""
import asyncio
import re
from urllib.parse import urlsplit
from playwright.async_api import Error as BrowserError
from host import CORE, DIRECT, ALLOWED, clean, unknown
from workspace import attention


def service(url):
    domain=urlsplit(url).hostname
    if domain in DIRECT:
        return 'claude.ai'
    return 't.co' if domain in ('t.co','www.t.co') else 'short'


def denied(source,code,resource='prompt'):
    return unknown(f'{source} · {code}',hold=source,code=code,resource=resource)


def referral_request(req):
    u=urlsplit(req.url)
    return (u.hostname in DIRECT and req.resource_type in ('fetch','xhr')
            and u.path.startswith('/api/referral/code/'))


async def verify(page, raw, *, known=lambda _:False, root=None, fixture=None, evidence=None, interactive=False,
                 on_status=None):
    """Only an explicitly opened window can wait for the operator. It never solves a prompt."""
    url=clean(raw)
    if not url:
        return unknown('URL không hợp lệ')
    if root is not None:
        for name in dict.fromkeys(('claude.ai',service(url))):
            if interactive and name=='claude.ai':
                continue
            if reason:=attention(root,name):
                return denied(name,reason,'held')
    if page.url!='about:blank':
        raise RuntimeError('unexpected_ticket_page')
    context=page.context
    browser=context.browser
    dest=url if service(url)=='claude.ai' else None
    problem=None
    challenges=set()
    refused_fetches={}
    checking=set()
    incomplete=set()
    document=None
    rejected_document=False
    page.on("popup",lambda popup: asyncio.create_task(popup.close()))

    def unresolved(fallback):
        # A failed navigation or a closed tab cannot resolve an outstanding refusal.
        if fallback.get('hold')=='claude.ai':
            return fallback
        return next(iter(refused_fetches.values()),fallback)

    def awaiting_challenge():
        return interactive and (bool(challenges) or
            any(r.get('challenge') for r in refused_fetches.values()))

    def permit(address,kind,main,method):
        nonlocal dest,problem,rejected_document
        if problem:
            return False
        if kind!='document':
            return True
        if not main:
            # Let Chrome render embedded content. Never use a frame's text as a verdict.
            return interactive or urlsplit(address).scheme=='https'
        u=urlsplit(address)
        if u.scheme!='https' or u.netloc not in ALLOWED:
            problem=unknown('Đích ngoài tên miền hỗ trợ')
            return False
        if root is not None and not (interactive and service(address)=='claude.ai') and (reason:=attention(root,service(address))):
            problem=denied(service(address),reason,'held')
            return False
        target=clean(address)
        if service(address)=='claude.ai':
            if target:
                if dest and dest!=target:
                    problem=unknown('Chuyển sang mã vé khác')
                    return False
                if not dest and known(target):
                    problem=dict(dest=target,merged=True)
                    return False
                dest=target
            elif u.path.rstrip('/') in ('/ref','/referral'):
                problem=dict(state='broken',reason='Thiếu mã vé')
                return False
            elif (awaiting_challenge() and method=='GET' and dest and u.netloc==urlsplit(dest).netloc
                  and not u.path.startswith(('/ref/', '/referral/'))):
                # Allow the site's own verification page in the user-facing window.
                # Its contents cannot clear the refused request or confirm a ticket.
                return True
            elif u.path.rstrip('/') not in ('','/login','/signup','/new','/onboarding','/upgrade'):
                # A blocked document request is not a committed navigation.
                # Keep rejecting it. Trust the rendered result only on the original 200 page.
                if document and document==dest==clean(page.url):
                    rejected_document=True
                else:
                    problem=unknown('Đích khác trang vé')
                return False
        return True

    async def route(r):
        req=r.request
        if not permit(req.url,req.resource_type,req.frame==page.main_frame,req.method):
            return await r.abort()
        return await fixture(r)

    async def intercept(event):
        # Playwright routing only sees the first request in a redirect chain.
        # The browser's Fetch domain pauses every hop before it is sent.
        req=event['request']
        allowed=permit(req['url'],event['resourceType'].lower(),event['frameId']==frame_id,req['method'])
        params={'requestId':event['requestId']}
        try:
            if allowed:
                await cdp.send('Fetch.continueRequest',params)
            else:
                await cdp.send('Fetch.failRequest',dict(params,errorReason='BlockedByClient'))
        except BrowserError:
            pass  # Context can close while resources are still pending.

    def request(req):
        if referral_request(req):
            checking.add(req)

    def failed(req):
        if req in checking:
            checking.remove(req)
            incomplete.add((req.resource_type,req.method,req.url))

    def response(res):
        nonlocal problem,document
        if problem or urlsplit(res.url).netloc not in ALLOWED:
            return
        main=res.request.is_navigation_request() and res.frame==page.main_frame
        kind='document' if main else res.request.resource_type
        challenge=res.headers.get('cf-mitigated')=='challenge'
        if main:
            document=clean(res.url) if res.status==200 and service(res.url)=='claude.ai' else None
        referral=referral_request(res.request)
        if evidence is not None and (main or referral or res.status in (403,429)):
            record=dict(source=service(res.url),status=res.status,resource=kind,challenge=challenge)
            if referral:
                record['referral']=True
            evidence.append(record)
        if service(res.url)=='claude.ai' and kind in ('xhr','fetch'):
            # A 200 HTML shell cannot overrule the referral service's refusal.
            key=(kind,res.request.method,res.url)
            if res.status==403:
                rejection=denied('claude.ai','HTTP 403',kind)
                if interactive:
                    refused_fetches[key]=dict(rejection,challenge=challenge)
                else:
                    problem=rejection
                return
            if 200<=res.status<300:
                refused_fetches.pop(key,None)
                incomplete.discard(key)
            elif referral:
                incomplete.add(key)
        if interactive and main and service(res.url)=='claude.ai':
            if res.status==403 and challenge:
                challenges.add('document')
                return
            if 200<=res.status<300:
                challenges.clear()
        # A navigation beacon can be challenged as the verification page opens.
        # Preserve the evidence and the original refusal until the site resolves it.
        if (kind=='ping' and res.status==403 and challenge and service(res.url)=='claude.ai'
                and awaiting_challenge()):
            return
        if res.status in (403,429):
            problem=denied(service(res.url),f'HTTP {res.status}',kind)
        elif main and res.status in (404,410):
            problem=dict(state='broken',reason=f'Không tồn tại · HTTP {res.status}')
        elif main and res.status>=400:
            problem=unknown(f'HTTP {res.status}')

    if fixture:
        await context.route('**/*',route)
    else:
        cdp=await context.new_cdp_session(page)
        frame_id=(await cdp.send('Page.getFrameTree'))['frameTree']['frame']['id']
        cdp.on('Fetch.requestPaused',intercept)
        await cdp.send('Fetch.enable',{'patterns':[{'resourceType':'Document','requestStage':'Request'}]})
    page.on('request',request)
    page.on('requestfinished',lambda req: checking.discard(req))
    page.on('requestfailed',failed)
    page.on('response',response)
    try:
        await page.goto(url,wait_until='domcontentloaded',timeout=12000)
    except BrowserError:
        return unresolved(problem or unknown('Không tải được trang đích'))
    end=asyncio.get_running_loop().time()+(180 if interactive else 11)
    before=None
    phase=None
    reported_events=0
    def report(current):
        nonlocal phase,reported_events
        count=len(evidence or [])
        if on_status and (phase!=current or (current=='challenge' and count!=reported_events)):
            on_status(current)
            reported_events=count
        phase=current
    last=unknown('Chưa thấy thông báo vé')
    while asyncio.get_running_loop().time()<end:
        if problem:
            return unresolved(problem)
        if page.is_closed() or not browser.is_connected():
            return unresolved(unknown('Đã đóng cửa sổ kiểm tra'))
        if challenges or refused_fetches:
            report('challenge')
            before=None
            await asyncio.sleep(.3)
            continue
        try:
            u=urlsplit(page.url)
            text=(await page.title()+' '+await page.locator('body').inner_text(timeout=1200))[:16000]
            if re.search(r'captcha|access denied|temporarily blocked|xác minh danh tính',text,re.I):
                if interactive and re.search(r'captcha|xác minh danh tính',text,re.I):
                    report('challenge')
                    before=None
                    await asyncio.sleep(.3)
                    continue
                return denied(service(page.url),'Yêu cầu xác minh')
            verdict=await page.evaluate('([text,path])=>{const globalThis={};'+CORE+
                                        '\nreturn globalThis.Invite.classify(text,path)}',[text,u.path])
        except BrowserError:
            await asyncio.sleep(.2)
            continue
        if problem:
            return unresolved(problem)
        if challenges or refused_fetches:
            before=None
            continue
        if verdict.get('throttle'):
            if interactive and verdict.get('block')=='challenge':
                report('challenge')
                before=None
                await asyncio.sleep(.3)
                continue
            return denied(service(page.url),verdict['reason'])
        if u.hostname not in DIRECT:
            await asyncio.sleep(.3)
            continue
        if rejected_document and (not document or clean(page.url)!=document or document!=dest):
            return unresolved(unknown('Đã rời trang vé'))
        now=asyncio.get_running_loop().time()
        last=verdict
        if dest:
            last['dest']=dest
        if verdict['state']=='ok':
            if not dest:
                return unresolved(unknown('Chưa xác nhận được đích vé'))
            if not re.search(r'\b(?:7[ -]?(?:days?|ngày)|1[ -]?(?:week|tuần)|one week)\b',text,re.I):
                last=dict(state='unknown',reason='Đã áp dụng, chưa xác nhận thời hạn 7 ngày',dest=dest)
            elif not re.search(r'\b(?:Claude\s+)?Pro\b',text,re.I):
                last=dict(state='unknown',reason='Đã áp dụng, chưa xác nhận gói Pro',dest=dest)
        if checking or incomplete:
            before=None
            if incomplete:
                report('incomplete')
            await asyncio.sleep(.2)
            continue
        if last['state'] in ('dead','ok') and not (dest and clean(page.url)==document==dest):
            return unknown('Chưa xác nhận đúng trang vé')
        if rejected_document:
            if last['state'] not in ('dead','ok'):
                before=None
                await asyncio.sleep(.25)
                continue
            last['rejectedDocument']=True
        key=(page.url,last['state'],last['reason'],rejected_document)
        if key!=before:
            before=key
            since=now
        wait={'login':2,'unknown':4.5}.get(last['state'],.65)
        if interactive:
            report(last['state'])
            if last['state'] in ('login','unknown'):
                await asyncio.sleep(.35)
                continue
        if now-since>=wait:
            return last
        await asyncio.sleep(.2)
    if problem:
        return unresolved(problem)
    if challenges:
        return denied('claude.ai','Chưa hoàn tất xác minh')
    if refused_fetches:
        return next(iter(refused_fetches.values()))
    if checking or incomplete:
        return unknown('Chưa tải xong kết quả kiểm tra mã vé')
    if rejected_document:
        return unknown('Đã chặn tài liệu phụ, chưa có thông báo vé')
    return problem or (last if last['state']=='unknown' else unknown('Thông báo chưa ổn định'))
