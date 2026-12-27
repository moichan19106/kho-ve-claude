"""Real Chromium, entirely local routes. No account, desktop app or production DB."""
import asyncio
from datetime import date
from pathlib import Path
import random
import sys
import tempfile
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from playwright.async_api import async_playwright
from desktop_watch import DesktopWatch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native"))
from x_reader import Reader, Stopped, Pace, relation, reply_links

QUERY = 'url:"claude.ai/referral" since:2026-09-11 until:2026-09-25'
FAST = Pace(.01, .03, .005, .08)
BOX = """<form action="/search"><input role="searchbox" name="q" required></form>
<script>
const box=document.querySelector('input');
box.value = new URLSearchParams(location.search).get('q')||'';
box.onclick=()=>sessionStorage.clicked="yes";
box.oninput=()=>sessionStorage.filled="yes";
box.form.onsubmit=e=>{
 if(!sessionStorage.clicked || !sessionStorage.filled || !e.isTrusted) e.preventDefault();
 else sessionStorage.submitted="yes";
}
</script>"""
ITEM = """<article><a href="/fixture/status/123"><time datetime="2026-09-14">day</time></a>
<div data-testid="tweetText">Claude guest pass
<a href="https://t.co/mock123" title="https://claude.ai/ref/MockCode12">claude.ai/ref/Mock…</a>
<a href="https://t.co/card12"><span>From claude.ai</span></a>
<a href="https://t.co/unrelated">unrelated.example</a>
</div><button data-testid="reply" aria-label="1 reply">Reply</button></article>"""
REPLY = """<article><a href="/y/status/456"><time datetime="2026-09-15">day</time></a>
<div data-testid="tweetText">claude.ai/ref/ReplyMock9</div></article>"""
DETAIL = "<script>fetch('/fixture/TweetDetail')</script>"


def tweet(key, parent=None, conversation="123"):
    return {"rest_id":key, "legacy":{"conversation_id_str":conversation,
            "in_reply_to_status_id_str":parent}}


def check_threads():
    data = [tweet("123")] + [tweet(str(k), "123") for k in range(1,8)]
    data.extend([tweet("8","1"),tweet("9","8"),tweet("10",None,"10")])
    links = dict(reply_links({"results":data}))
    kinds = [relation(k,"123",links) for k in links]
    assert kinds.count("direct")==7 and kinds.count("nested")==2 and kinds.count("other")==1
    assert relation("9","1",links)=="nested" and relation("2","1",links)=="other"
    assert relation("8","1",links)=="direct" and relation("11","123",links)=="unknown"
    assert relation("8","123",{})=="unknown"
    print("PASS direct, nested, unrelated, missing and subthread relationships")


async def test(page, case):
    paths = []

    async def serve(route):
        u = urlsplit(route.request.url)
        paths.append(u.path)
        if u.hostname != "x.com":
            return await route.abort()
        status = 200
        if u.path == "/explore":
            html = BOX
            if case == "missing":
                html = "<main>No input here</main>"
            if case == "login":
                html = "<main>Log in to X</main>"
            if case == "forbidden":
                status = 403
            if case == "limit":
                status = 429
        elif u.path == "/search":
            assert parse_qs(u.query)["q"] == [QUERY]
            html = BOX + """<button role="tab" aria-selected="false">Latest</button>
            <main style="height:4000px"></main>
            <script>
            document.querySelector("button").onclick=function(e) {
              if(!sessionStorage.submitted || !e.isTrusted) return;
              this.setAttribute("aria-selected", "true");
              setTimeout(()=>document.querySelector("main").innerHTML=CONTENT,220);
            }
            </script>""".replace("CONTENT", repr(ITEM))
            if case == "wrong":
                html = html.replace('this.setAttribute("aria-selected", "true");', 'box.value="other";')
            if case == "empty":
                html = html.replace(repr(ITEM), repr("No results for query"))
            if case == "blank":
                html = html.replace(repr(ITEM), "''")
            if case == "challenge":
                html = html.replace(repr(ITEM), repr(ITEM + '<div role="alert">Verify you are human</div>'))
            if case == "mention":
                html = html.replace(repr(ITEM), repr('<article><div role="alert">Rate limit exceeded</div></article>No results for query'))
            if case == "notice":
                html = html.replace(repr(ITEM), repr(ITEM + '<div role="alert">Rate limit exceeded. Try again later.</div>'))
            if case == "api":
                html += "<script>fetch('/fixture/SearchTimeline')</script>"
            if case == "moved":
                html = html.replace(repr(ITEM),repr(ITEM.replace('<a href="/fixture/', '<a onclick="event.preventDefault();history.pushState(null,0,\'/fixture/status/321\')" href="/fixture/')))
        elif u.path == "/fixture/SearchTimeline":
            return await route.fulfill(json={"errors":[{"code":88}]})
        elif u.path == "/fixture/TweetDetail":
            return await route.fulfill(json={"data":[tweet("123"),tweet("456","123")]})
        elif u.path == "/fixture/status/123":
            html = (DETAIL + "<main>" + ITEM + '<button id="more">Show more replies</button></main>'
                    '<script>document.querySelector("#more").onclick=function(){this.remove();' +
                    'setTimeout(()=>document.querySelector("main").insertAdjacentHTML("beforeend",' +
                    repr(REPLY) + '),350)}</script>')
        else:
            return await route.abort()
        await route.fulfill(status=status, content_type="text/html; charset=utf-8", body=html)

    await page.route("**/*", serve)
    r = Reader(page, rng=random.Random(7), pace=FAST, timeout=2 if case == "ok" else .85)
    try:
        if case == "cancel":
            task = asyncio.create_task(r.sample(QUERY))
            async with asyncio.timeout(3):
                while "confirmed" not in r.events:
                    await asyncio.sleep(.02)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert not r._busy and not r.posts
            return
        try:
            outcome = await r.sample(QUERY, scrolls=2)
        except Stopped as error:
            outcome = str(error)
        expected = {"missing":"no_search_box","login":"login","forbidden":"http_403",
                    "limit":"http_429","blank":"no_posts","empty":"empty","challenge":"verification",
                    "wrong":"wrong_query_or_filter","ok":"read","notice":"rate_limit","api":"rate_limit",
                    "mention":"missing_post_identity","moved":"read"}[case]
        assert outcome == expected, (case, outcome, r.events, paths)
        if case == "mention":
            assert not r.blocked and not r.evidence
            return
        assert paths[0] == "/explore"
        if case == "moved":
            assert r.partial and r.events.count('thread_incomplete')==1 and 'back' in r.events
            assert urlsplit(page.url).path=='/search'
            return
        if case in ("notice","api"):
            assert not r.http and r.evidence["signal"]==("api" if case=="api" else "dom")
        if case in ("forbidden", "limit"):
            assert r.http == dict(status=403 if case == "forbidden" else 429,domain="x.com",resource="document")
            assert r.events == ["explore"]
        if case != "ok":
            assert not r.posts and not any(e[0] == "scroll_px" for e in r.events)
            return
        assert r.events[:6] == ["explore","focus_search","enter_text","submit","latest","confirmed"]
        assert set(r.posts) == {"123","456"} and r.posts["456"]["parent"] == "123"
        assert set(r.posts["123"]["items"]) == {"https://claude.ai/ref/MockCode12","https://t.co/card12"}
        assert r.posts["456"]["items"] == ["https://claude.ai/ref/ReplyMock9"]
        assert "back" in r.events and "more_replies" in r.events and "position_restored" in r.events
        assert len({e[1] for e in r.events if e[0] == "scroll_px"}) == 2
        assert len({e[1] for e in r.events if e[0] == "read_ms"}) > 1
        assert ("direct_replies",1) in r.events and ("unknown_replies",0) in r.events
        assert set(paths) <= {"/explore", "/search", "/fixture/status/123", "/fixture/TweetDetail", "/favicon.ico"}
    finally:
        await page.close()


async def returning_to_results(page):
    try:
        r = Reader(page, pace=FAST, timeout=2)
        await page.set_content('<main style="height:4000px;padding-top:850px">'+ITEM+'</main>')
        link = page.locator('main article a[href$="/status/123"]').first
        await page.evaluate("""() => {
            document.documentElement.style.overflowAnchor = 'none';
            setTimeout(()=>document.querySelector('main').style.paddingTop='1150px',100);
            setTimeout(()=>scrollTo(0,420),210);
        }""")
        await r.restore_position(link,[90,760])
        assert abs(await link.evaluate('el=>el.getBoundingClientRect().top')-90)<3
        await page.evaluate("document.querySelector('main').style.paddingTop='0px'")
        await r.restore_position(link,[90,760])
        assert "position_at_boundary" in r.events and await page.evaluate("scrollY")==0
        await page.evaluate("document.querySelector('main').innerHTML=''")
        r.timeout=.9
        try:
            await r.restore_position(link,[90,760])
        except Stopped as e:
            assert str(e)=="lost_position"
        else:
            raise AssertionError("A missing post must not be accepted as restored")
        assert r.events.count("position_restored")==2
        print('PASS delayed layout, late scroll, viewport edge, missing original post')
    finally:
        await page.close()


async def main():
    check_threads()
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(headless=True, args=["--host-resolver-rules=MAP * ~NOTFOUND","--no-proxy-server"])
        try:
            await returning_to_results(await browser.new_page())
            for case in ("ok","mention","notice","api","moved","missing","wrong","empty","blank","login","forbidden","limit","challenge","cancel"):
                await test(await browser.new_page(),case)
                print("PASS", case)
        finally:
            await browser.close()


if __name__ == "__main__":
    with DesktopWatch():
        asyncio.run(main())
