"""Chrome native messaging. Accept only supported HTTPS links. No local server."""
import json
import os
import re
import struct
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CORE = (ROOT/"extension/core.js").read_text(encoding="utf-8")
SHORT = set(json.loads(re.search(r"const shorts = (\[.*?\]);", CORE).group(1)))
DIRECT = {"claude.ai","www.claude.ai"}
ALLOWED = SHORT | DIRECT | {"www."+h for h in SHORT}
FLAGS = ["--disable-background-networking","--disable-extensions","--disable-sync",
         "--no-first-run","--mute-audio","--disable-notifications","--disable-component-update",
         "--disable-features=MediaRouter,Translate,OptimizationHints"]
def clean(raw):
    if not isinstance(raw,str) or len(raw)>2048 or re.search(r'[\s\\]',raw): return None
    try:
        u=urlsplit(raw)
        if u.scheme!="https" or u.netloc.lower() not in ALLOWED: return None
        if u.hostname in DIRECT:
            if not re.fullmatch(r"/(?:referral|ref)/[\w-]{6,100}/?",u.path,re.ASCII):return None
            return "https://claude.ai"+u.path.rstrip("/")
        if re.fullmatch(r"/[\w-][\w./~-]{1,199}",u.path,re.ASCII):
            return "https://"+u.hostname+u.path
    except ValueError:
        return None

def unknown(reason,**kwargs):
    return dict(state="unknown",reason=reason,**kwargs)

def referral_signal(value,code):
    if value is None:return "noRecord"
    if not isinstance(value,dict) or type(value.get("is_valid")) is not bool:return None
    if value.get("code")!=code:return "conflict"
    campaign=value.get("campaign")
    if campaign=="claude_invite_contest":return "contest"
    if campaign in ("claude_code_guest_pass","claude_code_guest_pass_a47c"):
        return "guestValid" if value["is_valid"] else "guestInvalid"
    return "otherCampaign"

def check(browser, raw, stats=None, known=None):
    url=clean(raw)
    if not url: return unknown("Địa chỉ không hỗ trợ")
    dest = url if url.startswith("https://claude.ai/") else None
    context=browser.new_context(service_workers="block",accept_downloads=False,
        viewport={"width":960,"height":680},reduced_motion="reduce",locale="en-US")
    try:
        tab=context.new_page()
        tab.on("popup",lambda page:page.close())
        blocked=False
        limited=False
        conflict=False
        duplicate=False
        cdp=context.new_cdp_session(tab)
        cdp.send("Page.enable")
        main_frame=cdp.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        def route(r):
            nonlocal dest, blocked, conflict, duplicate
            url=r["request"]["url"]
            u=urlsplit(url)
            ident={"requestId":r["requestId"]}
            if r["resourceType"]!="Document":
                if stats is not None:stats["blocked"]+=1
                return cdp.send("Fetch.failRequest",{**ident,"errorReason":"BlockedByClient"})
            if r["frameId"]==main_frame:
                if u.scheme!="https" or u.netloc not in ALLOWED:
                    blocked=True
                    return cdp.send("Fetch.failRequest",{**ident,"errorReason":"BlockedByClient"})
                token=clean(url)
                if token and token.startswith("https://claude.ai/"):
                    if dest and dest.split("/")[-1]!=token.split("/")[-1]:conflict=True
                    dest=token
                    # The redirect already identifies this ticket. Stop before
                    # requesting its page. Store.result rechecks the alias and
                    # merges it transactionally without replacing the verdict.
                    if known and not conflict and token in known:
                        duplicate=True
                        return cdp.send("Fetch.failRequest",{**ident,"errorReason":"BlockedByClient"})
            return cdp.send("Fetch.continueRequest",ident)
        invite_responses={}
        signals=set()
        access=None
        def response(res):
            nonlocal limited,access
            u=urlsplit(res.url)
            if res.status==429 and u.netloc in ALLOWED:limited=True
            if not dest or u.netloc not in DIRECT or u.scheme!="https":return
            code=dest.split("/")[-1]
            if u.path.rstrip("/")!="/api/referral/code/"+code or res.request.resource_type not in ("fetch","xhr"):return
            if res.status in (401,403):access=res.status
            if res.status==200:invite_responses[res.request]=(res,code)
        def finished(req):
            pair=invite_responses.pop(req,None)
            if not pair:return
            res,code=pair
            try:
                if res.frame!=tab.main_frame or not dest or code!=dest.split("/")[-1]:return
                signal=referral_signal(res.json(),code)
                if signal:signals.add(signal)
            except Exception:pass  # Navigation can evict the response.
        cdp.on("Fetch.requestPaused",route)
        cdp.send("Fetch.enable",{"patterns":[{"resourceType":kind,"requestStage":"Request"}
            for kind in ("Document","Image","Media","Font")]})
        context.on("response",response)
        context.on("requestfinished",finished)
        if stats is not None:cdp.send("Performance.enable")
        def result(out):
            if stats is not None:
                stats["task"]=next(i["value"] for i in cdp.send("Performance.getMetrics")["metrics"] if i["name"]=="TaskDuration")
            if conflict:return unknown("Chuyển sang mã vé khác")
            if dest:
                out["dest"]=dest
                if signals:out["signal"]=next(iter(signals)) if len(signals)==1 else "conflict"
            if limited:return unknown("Trang giới hạn yêu cầu (HTTP 429)",throttle=True)
            if access:return unknown(f"Cần đăng nhập hoặc xác minh (HTTP {access})",throttle=True)
            return out
        start=time.monotonic()
        try:
            document=tab.goto(url,wait_until="commit",timeout=9000)
            status=document.status if document else 0
            if status==429:return unknown("Trang giới hạn yêu cầu (HTTP 429)",throttle=True)
            if status in (401,403):return unknown(f"Cần đăng nhập hoặc xác minh (HTTP {status})",throttle=True)
            if status==408 or 500<=status<600:return unknown(f"Không tải được trang vé (HTTP {status})",throttle=True)
        except Exception:
            if limited:return unknown("Trang giới hạn yêu cầu",throttle=True)
            if duplicate:return result(unknown("Bỏ qua đích đã có trong kho"))
            if blocked:return unknown("Đã chặn đích ngoài danh sách hỗ trợ")
            return unknown("Không kết nối được trang đích")
        previous=None
        since=0
        world=None
        prior_url=""
        last=unknown("Chưa thấy thông báo về vé")
        while time.monotonic()-start<11:
            if access:return unknown(f"Cần đăng nhập hoặc xác minh (HTTP {access})",throttle=True)
            if limited:return result(unknown("Trang giới hạn yêu cầu",throttle=True))
            if duplicate:return result(unknown("Bỏ qua đích đã có trong kho"))
            if blocked:return unknown("Đã chặn đích ngoài danh sách hỗ trợ")
            u=urlsplit(tab.url)
            if tab.url!=prior_url:
                previous=world=None
                prior_url=tab.url
                last=unknown("Chưa xác nhận được trang vé")
            if u.netloc in DIRECT and u.scheme=="https":
                if not re.fullmatch(r"/(?:(?:referral|ref)(?:/[\w-]+)?/?|(?:login|signup|new|onboarding|upgrade)/?)?",u.path):
                    return unknown("Đích không phải trang lời mời hoặc đăng nhập")
                try:
                    if world is None:
                        frame=cdp.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
                        world=cdp.send("Page.createIsolatedWorld",{"frameId":frame,"worldName":"invite-check"})["executionContextId"]
                        cdp.send("Runtime.evaluate",{"contextId":world,"expression":CORE})
                    verdict=cdp.send("Runtime.evaluate",{"contextId":world,"returnByValue":True,
                        "expression":"""(()=>({ready:document.readyState==='complete',...Invite.classify(
                        (document.title+' '+(document.body?.innerText||'')).slice(0,16000),location.pathname)}))()"""})["result"]["value"]
                    ready=verdict.pop("ready")
                except Exception:
                    world=previous=None
                    tab.wait_for_timeout(180)
                    continue
                now=time.monotonic()
                if verdict.get("block")=="rate":
                    return result(dict(verdict,throttle=True))
                if verdict.get("block")=="challenge":
                    if now-start>=5:
                        return result(dict(verdict,throttle=True))
                    previous=None
                    tab.wait_for_timeout(450)
                    continue
                if verdict["state"]!=previous:
                    previous=verdict["state"]
                    since=now
                if previous=="broken" and ready and now-since>=0.3:
                    return result(verdict)
                if not dest and previous not in ("login","broken"):
                    last=unknown("Chưa xác nhận được mã từ link rút gọn")
                    if ready and now-since>4.5:break
                elif previous in ("dead","ok") and now-since>=0.2:
                    return result(verdict)
                elif previous=="login" and ready and now-since>=1.8:
                    return result(verdict)
                elif previous=="unknown":
                    last=verdict
                    if ready and now-since>4.5:break
                else:last=unknown("Thông báo chưa ổn định")
            tab.wait_for_timeout(230)
        return result(last)
    finally:
        context.close()

def send(obj):
    data=json.dumps(obj,ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I",len(data))+data)
    sys.stdout.buffer.flush()

def main():
    if sys.platform=="win32":
        import msvcrt
        for stream in (sys.stdin,sys.stdout):
            msvcrt.setmode(stream.fileno(),os.O_BINARY)
    engine=browser=database=None
    sys.path.insert(0,str(ROOT/"native"))
    try:
        while True:
            header=sys.stdin.buffer.read(4)
            if len(header)!=4:break
            size=struct.unpack("<I",header)[0]
            if size>262144:break
            msg=json.loads(sys.stdin.buffer.read(size))
            if msg.get("op")=="store":
                try:
                    if database is None:
                        from store import Store
                        database=Store(clean)
                    response={"data":database.request(msg["request"])}
                except ValueError as exc:
                    response={"error":str(exc)[:150]}
                except Exception:
                    response={"error":"Không đọc hoặc ghi được kho trên máy."}
                send(dict(response,seq=msg.get("seq")))
                continue
            if msg.get("op")=="isolated":
                from dedicated import check_separate
                if msg.get("claim"):
                    if database is None:
                        from store import Store
                        database=Store(clean)
                    if database.request(dict(msg,cmd="launch")) is not True:
                        send({"cancelled":True})
                        continue
                send(check_separate(msg.get("url"),clean))
                continue
            if msg.get("op")=="ping":
                send({"ready":True})
                continue
            if msg.get("op")!="check" or not clean(msg.get("url")):
                send(unknown("Link không hợp lệ"))
                continue
            try:
                if not engine:
                    from playwright.sync_api import sync_playwright
                    engine=sync_playwright().start()
                if not browser or not browser.is_connected():
                    try:
                        browser=engine.chromium.launch(headless=True,args=FLAGS,chromium_sandbox=True)
                    except Exception:
                        browser=engine.chromium.launch(channel="chrome",headless=True,args=FLAGS,chromium_sandbox=True)
                known=None
                if type(msg.get("job")) is int and not clean(msg["url"]).startswith("https://claude.ai/"):
                    if database is None:
                        from store import Store
                        database=Store(clean)
                    known=database.known_x_targets(msg["job"],clean(msg["url"]))
                send(check(browser,msg["url"],known=known))
            except Exception:
                send({"halt":"Chrome headless gặp lỗi. Kiểm tra Python, Playwright và Chrome hoặc chọn ẩn danh."})
    finally:
        if browser:browser.close()
        if engine:engine.stop()

if __name__=="__main__":main()
