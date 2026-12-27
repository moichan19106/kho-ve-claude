"""Offline comparison. Runs the installed JS reader on an in-memory DOM.

No signed-in profile, production database, live redirects or external requests.
"""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from playwright.sync_api import sync_playwright

EXT = Path(__file__).resolve().parents[1] / "claude-invite" / "extension"
READER = "\n".join((EXT / name).read_text(encoding="utf8") for name in ("core.js", "scan.js"))
BASE = "https://claude.ai/referral/"
SHORT = "https://t.co/"
OLD = "2026-05-15"
CODE = {k: BASE + "Fixture" + k for k in "ABCDKV"}
# A synthetic redirect oracle, independent of the reader. No requests are made.
REDIRECTS = {SHORT+"opaque": CODE["C"], SHORT+"news00": None,
             SHORT+"domain": CODE["D"], SHORT+"aliasA": CODE["A"]}
TRUTH = {CODE[k] for k in "ABCD"}
ROWS = [
    (OLD, CODE["A"]),
    (OLD, f'<a href="{CODE["A"]}?utm_source=demo#x">same</a>'),
    (OLD, f'<a href="{SHORT}expand" data-expanded-url="{CODE["B"]}">pass</a>'),
    (OLD, f'<a href="{SHORT}opaque">here</a>'),
    (OLD, f'<a href="{SHORT}news00">news</a>'),
    (OLD, f'<a href="{SHORT}domain">From claude.ai</a>'),
    (OLD, f'Claude guest pass <a href="{SHORT}aliasA">here</a>'),
    (OLD, CODE["K"]),
    (OLD, CODE["V"]),
    ("2026-12-25", BASE+"RecentOnly"),
    ("", BASE+"UndatedOnly"),
    (OLD, "https://claude.ai/share/FixtureOther"),
]
HTML = "<main>"
for idx, (date, body) in enumerate(ROWS, start=1):
    stamp = f'<a href="/demo/status/{idx}"><time datetime="{date}T12:00:00Z"></time></a>' if date else ""
    HTML += f"<article>{stamp}{body}</article>"
HTML += "</main>"

def read(context, wide, url_query):
    tab = context.new_page()
    try:
        cdp = context.new_cdp_session(tab)
        errors = []
        cdp.on("Runtime.exceptionThrown", lambda event: errors.append(event["exceptionDetails"]["text"]))
        cdp.send("Runtime.enable")
        query = 'url%3A%22claude.ai%2Freferral%22' if url_query else 'Claude%20guest%20pass'
        tab.goto("https://x.com/search?q="+query)
        frame = cdp.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        world = cdp.send("Page.createIsolatedWorld", {"frameId":frame,"worldName":"offline-check"})
        options = dict(kind="X", threads=True, discovery=True, wide=wide, referralSearch=url_query)
        code = """
        let connect, options;
        const packets=[];
        globalThis.chrome={runtime:{id:'local',onConnect:{addListener:f=>connect=f}}};
        """ + READER + """
        connect({name:'invite-watch',sender:{id:'local'},postMessage:m=>packets.push(m),
            onMessage:{addListener:f=>options=f},onDisconnect:{addListener:()=>{}}});
        options(""" + json.dumps(options) + """);
        packets.flatMap(m=>m.list||[])
        """
        result = cdp.send("Runtime.evaluate", {"contextId":world["executionContextId"],
                                               "expression":code, "returnByValue":True})
        assert not errors and "exceptionDetails" not in result, errors
        return result["result"]["value"]
    finally:
        tab.close()

def audit(candidates):
    # Independent reference filter, not the app's live queue.
    db = sqlite3.connect(":memory:")
    db.execute("create table stock(dest text primary key, archived integer)")
    db.executemany("insert into stock values (?,?)", [(CODE["K"],0),(CODE["V"],1)])
    db.execute("create table accepted(dest text primary key)")
    eligible = {v["url"] for v in candidates if v.get("date") and v["date"] <= "2026-09-26"}
    outside = 0
    for url in eligible:
        dest = REDIRECTS.get(url, url)
        if not dest or not dest.startswith(BASE):
            outside += 1
            continue
        db.execute("insert or ignore into accepted select ? where not exists "
                   "(select 1 from stock where dest=?)", (dest,dest))
    found = {r[0] for r in db.execute("select dest from accepted")}
    db.close()
    assert found <= TRUTH
    return found, {"eligible":len(eligible), "outside":outside, "unique_new":len(found),
                   "missed":len(TRUTH-found)}

def audit_queue():
    """Run the real Store and dedicated dispatcher. Stub network and process launch."""
    sys.path.insert(0, str(EXT.parent / "native"))
    from host import clean
    from store import Store
    import dedicated
    with tempfile.TemporaryDirectory() as tmp, patch("store.clock",return_value=1798290371902):
        db = Store(clean, tmp, tmp)
        db.request(dict(cmd="bootstrap",items=[{"url":CODE["K"]},{"url":CODE["V"],"archived":True}]))
        job = db.request(dict(cmd="start",mode="find",sources=["X"],engine="dedicated",recheckX=False))["id"]
        targets = {SHORT+"test"+str(i):CODE[k] for i,k in enumerate("AAKV")}
        db.request(dict(cmd="discover",job=job,term="url",roundId=0,
                        items=[{"from":"X","date":OLD,"url":v} for v in targets]))
        with patch.object(dedicated,"resolve",side_effect=lambda url,clean:targets[url]), \
             patch.object(dedicated.subprocess,"run",return_value=SimpleNamespace(stdout="verdict=dead",returncode=0)) as launch:
            while (item:=db.request(dict(cmd="next",job=job))).get("id"):
                verdict=dedicated.check_separate(item["url"],clean)
                db.request(dict(cmd="result",job=job,id=item["id"],**verdict))
            calls=[c.kwargs["input"].strip() for c in launch.call_args_list]
        rows=db.request(dict(cmd="status"))["counts"]
        assert sum(r["n"] for r in rows if r["fresh"])==1
        print("Simulated dedicated launches",len(calls),"new",calls.count(CODE["A"]),
              "known",calls.count(CODE["K"]),"archived",calls.count(CODE["V"]),
              "expected total 1", "PASS" if calls==[CODE["A"]] else "FAIL")

if __name__ == "__main__":
    audit_queue()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
            args=["--disable-background-networking","--host-resolver-rules=MAP * ~NOTFOUND"])
        try:
            ctx = browser.new_context(service_workers="block", timezone_id="Asia/Ho_Chi_Minh")
            ctx.route("**/*",lambda route:route.fulfill(content_type="text/html",body=HTML))
            print("Chrome", browser.version, "articles", len(ROWS), "known positives", len(TRUTH))
            union = set()
            for wide, url_query in [(False,False),(True,False),(False,True),(True,True)]:
                found, report = audit(read(ctx,wide,url_query))
                union.update(found)
                print(json.dumps(dict(wide=wide, url_query=url_query, **report)))
            assert union == TRUTH
            print("Combined unique destinations", len(union))
        finally:
            browser.close()
