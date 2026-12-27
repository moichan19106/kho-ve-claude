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
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prototype"))
import probe
from probe import isolated, example_query
from x_reader import Reader, Stopped, Pace

QUERY = example_query(date(2026, 12, 25))
assert QUERY.endswith("since:2026-09-11 until:2026-09-25")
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
        elif u.path == "/fixture/status/123":
            html = ("<main>" + ITEM + '<button id="more">Show more replies</button></main>'
                    '<script>document.querySelector("#more").onclick=function(){this.outerHTML=' +
                    repr(REPLY) + '}</script>')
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
                    "wrong":"wrong_query_or_filter","ok":"read"}[case]
        assert outcome == expected, (case, outcome, r.events, paths)
        assert paths[0] == "/explore"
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
        assert set(paths) <= {"/explore", "/search", "/fixture/status/123", "/favicon.ico"}
    finally:
        await page.close()


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        attention = Path(tmp) / "attention.json"
        attention.write_text('{"source":"X","reason":"http_403"}', "utf-8")
        with patch.object(probe, "HOLD", attention), patch.object(probe, "async_playwright") as launch:
            assert (await probe.run())["outcome"] == "attention_required"
            launch.assert_not_called()
            print("PASS previous 403 prevents launch, even across restart")
        async with async_playwright() as pw:
            async with isolated(pw, Path(tmp) / "lab", offline=True) as first:
                for case in ("ok","missing","wrong","empty","blank","login","forbidden","limit","challenge","cancel"):
                    await test(await first.context.new_page(), case)
                    print("PASS", case)


if __name__ == "__main__":
    with DesktopWatch():
        asyncio.run(main())
