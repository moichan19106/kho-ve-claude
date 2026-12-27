"""Offline dispatch tests. Optional argument: path to the independent #123 replay."""
import runpy
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
import dedicated
from host import clean
from manage import brief
from store import Store

BASE="https://claude.ai/referral/"
SHORT="https://t.co/"
OLD="2026-05-15"
NOW=1798290371902

def start():
    return db.request(dict(cmd="start",mode="find",sources=["X"],engine="dedicated"))["id"]

def ask(cmd,**opts):
    return db.request(dict(cmd=cmd,job=job,**opts))

def feed(*urls):
    items=[{"url":v,"date":OLD,"from":"X"} for v in urls]
    return ask("discover",term="url",roundId=4,items=items,xStats=dict(candidates=len(items)))

def check(task):
    assert task["url"].startswith(BASE)
    assert ask("launch",**task) is True
    assert ask("launch",**task) is False
    verdict=dedicated.check_separate(task["url"],clean)
    ask("result",id=task["id"],claim=task["claim"],**verdict)

def report():
    result=brief(db.path)["recentX"][0]
    assert result["gap"]==0
    assert "claude.ai" not in str(result) and "t.co/" not in str(result)
    return result

with tempfile.TemporaryDirectory() as tmp,patch("store.clock",return_value=NOW), \
     patch.object(dedicated.subprocess,"run",return_value=SimpleNamespace(stdout="verdict=dead",returncode=0)) as launch, \
     patch.object(dedicated.http.client,"HTTPSConnection",side_effect=AssertionError("unexpected network")):
    db=Store(clean,tmp,tmp)
    known=BASE+"KnownCode"
    archived=BASE+"Archived"
    alias=BASE+"KnownAlias"
    db.request(dict(cmd="bootstrap",items=[dict(url=known,state="ok",aliases=[alias]),
        dict(url=archived,archived=True,state="dead")]))
    job=start()
    targets=dict(first=BASE+"NewCode",second=BASE+"NewCode",old=alias,gone=archived,
                 third=BASE+"newCode",external="outside",bad="otherpage",opaque=None)
    feed(*(SHORT+k for k in targets),SHORT+"first",known,archived)
    assert report()["freshX"]=={}
    with patch.object(dedicated,"resolve",side_effect=lambda url,_:targets[url.split("/")[-1]]) as lookup:
        while (task:=ask("next")).get("id"):
            assert ask("next")=={"busy":True}
            check(task)
        assert lookup.call_count==len(targets)
    assert sorted(c.kwargs["input"].strip() for c in launch.call_args_list)==[BASE+"NewCode",BASE+"newCode"]
    assert report()["inventory"]==dict(known=1,archived=1,merged=2,mergedArchived=1,
        repeatedShort=1,unresolved=1,outside=1,notInvite=1)
    assert report()["freshX"]=={"dead":2}
    assert ask("status")["perRound"]["4"]==dict(added=2,ok=0)
    assert ask("list",state="ok")["items"][0]["checked"]==0
    assert ask("list",archive=True)["items"][0]["checked"]==0
    ask("control",action="stop")
    print("PASS distinct case, aliases, duplicates, outside, unresolved, inventory and round counts")

    job=start()
    feed(SHORT+"paused")
    def pause(url,clean):
        ask("control",action="pause")
        return BASE+"PauseDemo"
    with patch.object(dedicated,"resolve",side_effect=pause) as lookup:
        assert ask("next").get("inactive")
        assert report()["freshX"]=={}
        db=Store(clean,tmp,tmp)
        ask("control",action="resume")
        task=ask("next")
        assert lookup.call_count==1
    ask("control",action="pause")
    assert ask("launch",**task) is not True
    ask("control",action="resume")
    new=ask("next")
    assert new["url"]==task["url"] and new["claim"]!=task["claim"]
    assert not ask("launch",**task)
    assert ask("result",**task,state="ok").get("inactive")
    check(new)
    assert not ask("next") and report()["freshX"]=={"dead":1}
    ask("control",action="stop")
    print("PASS pause during lookup, restart, resume, revoked launch and stale result")

    job=start()
    feed(SHORT+"quickResume")
    def quick_resume(url,clean):
        ask("control",action="pause")
        ask("control",action="resume")
        return known
    with patch.object(dedicated,"resolve",side_effect=quick_resume) as lookup:
        assert ask("next").get("inactive")
        assert ask("next")=={} and lookup.call_count==1
    assert report()["inventory"]=={"merged":1}
    ask("control",action="stop")
    print("PASS quick pause and resume while redirect is still in flight")

    job=start()
    feed(SHORT+"race",SHORT+"race2")
    entered=Event()
    release=Event()
    def wait_for_import(url,clean):
        entered.set()
        assert release.wait(5)
        return BASE+"Concurrent"
    with patch.object(dedicated,"resolve",side_effect=wait_for_import),ThreadPoolExecutor(2) as pool:
        first=pool.submit(ask,"next")
        assert entered.wait(5)
        assert ask("next")=={"busy":True}
        ask("import",items=[dict(url=BASE+"Concurrent")])
        tid=ask("list",query="Concurrent")["items"][0]["id"]
        ask("archive",ids=[tid],value=True)
        release.set()
        assert first.result()=={}
    assert report()["inventory"]["mergedArchived"]==2
    ask("control",action="stop")
    print("PASS concurrent worker, import and archive during HTTPS lookup")

    job=start()
    feed(SHORT+"limit")
    with patch.object(dedicated,"resolve",return_value="limit"):
        assert ask("next").get("inactive")
    assert report()["status"]=="paused" and report()["inventory"]["awaiting"]==1
    ask("control",action="resume")
    def stop(url,clean):
        ask("control",action="stop")
        return BASE+"StopDemo"
    with patch.object(dedicated,"resolve",side_effect=stop):
        assert ask("next").get("inactive")
    assert report()["status"]=="done" and not ask("list",query="StopDemo")["total"]
    assert launch.call_count==3
    print("PASS blocked lookup pauses, stop during resolution does not dispatch")

    job=start()
    feed(BASE+"Unproven",BASE+"Applied",SHORT+"outside")
    assert ask("pulse",yieldRound=4)["awaiting"]==1
    task=ask("next")
    assert ask("launch",**task)
    ask("result",**task,state="ok",dest=task["url"],reason="HTTP 200")
    assert report()["freshX"]["unknown"]==1 and "appliedX" not in report()
    task=ask("next")
    assert ask("launch",**task)
    ask("result",**task,state="ok",dest=task["url"],reason=dedicated.REASONS["ok"])
    with patch.object(dedicated,"resolve",return_value="outside"):
        assert not ask("next")
    feedback=ask("pulse",yieldRound=4)
    assert feedback["added"]==2 and feedback["awaiting"]==0
    assert report()["appliedX"][0]["ticket"]==task["id"]
    assert ask("status")["progress"]["xApplied"]==[dict(ticket=task["id"],checked=NOW)]
    ask("control",action="stop")
    print("PASS synthetic same-job evidence, HTTP 200 rejected, confirmed round yield")

    if len(sys.argv)>1:
        sample=runpy.run_path(sys.argv[1])
        with sample["sync_playwright"]() as pw:
            browser=pw.chromium.launch(channel="chrome",headless=True,
                args=["--disable-background-networking","--host-resolver-rules=MAP * ~NOTFOUND"])
            ctx=browser.new_context(service_workers="block",timezone_id="Asia/Ho_Chi_Minh")
            ctx.route("**/*",lambda route:route.fulfill(content_type="text/html",body=sample["HTML"]))
            for query in (False,True):
                launch.reset_mock()
                root=Path(tmp)/str(query)
                db=Store(clean,root,root)
                db.request(dict(cmd="bootstrap",items=[dict(url=sample["CODE"][k],archived=k=="V") for k in "KV"]))
                job=start()
                cfg=ask("status")["config"]
                items=sample["read"](ctx,cfg["wideX"],query)
                ask("discover",term="url" if query else "pass",roundId=0,
                    items=[v|{"from":"X"} for v in items],xStats=dict(candidates=len(items)))
                with patch.object(dedicated,"resolve",side_effect=lambda url,_:sample["REDIRECTS"][url] or "outside"):
                    while (task:=ask("next")).get("id"):check(task)
                calls=[c.kwargs["input"].strip() for c in launch.call_args_list]
                truth=sample["TRUTH"]
                assert not truth-set(calls) and not set(calls)-truth and len(calls)==len(truth)
                assert report()["inventory"]["outside"]==1 and report()["freshX"]=={"dead":4}
                with closing(db.connect()) as con:
                    assert con.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
                    assert not con.execute("PRAGMA foreign_key_check").fetchall()
                print("PASS #123", "URL" if query else "keyword","actual queue 4/4, missed 0, extra 0, repeated launches 0")
            browser.close()
