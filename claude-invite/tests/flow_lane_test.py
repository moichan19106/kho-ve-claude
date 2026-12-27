"""CapCraft-style dispatch on one headed Chrome tab. Only locally fulfilled documents."""
import asyncio
import json
from pathlib import Path
import random
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit

import psutil
from playwright.async_api import async_playwright
from desktop_watch import DesktopWatch
from isolation_test import BOX, ITEM, REPLY, QUERY, FAST
from unittest.mock import patch
from flow_host import local_session
from lane import Lane, Order, claim
from x_reader import Stopped


async def exercise(pw, directory):
    submitted, visits, checkpoints = [], [], []
    first = Order(QUERY)
    empty = Order("fixture with no results")
    second = Order('"Claude guest pass" filter:replies')
    limited = Order("test limit")
    waiting = Order("unsent")
    ack = asyncio.Event()

    async def fixture(route):
        target = urlsplit(route.request.url)
        visits.append(target.path)
        if target.hostname != "x.com":
            return await route.abort()
        if target.path == "/explore":
            html = BOX
        elif target.path == "/search":
            query = parse_qs(target.query)["q"][0]
            submitted.append(query)
            if query == limited.query:
                return await route.fulfill(status=403, content_type="text/html", body="Forbidden")
            if query == waiting.query:
                return await route.abort()
            article = {first.query: ITEM, empty.query: "No results for query"}.get(query, REPLY)
            html = BOX + """<button role="tab" aria-selected="false">Latest</button>
              <main style="height:2900px"></main>
              <script>
              document.querySelector("button").onclick=function(e){
                if(!e.isTrusted || !sessionStorage.submitted) return;
                this.setAttribute("aria-selected","true");
                document.querySelector("main").innerHTML=ARTICLE;
              };
              </script>""".replace("ARTICLE",repr(article))
        elif target.path == "/fixture/status/123":
            html = "<main>" + ITEM + REPLY + "</main>"
        else:
            return await route.abort()
        await route.fulfill(content_type="text/html; charset=utf-8", body=html)

    async def store(order, rows):
        checkpoints.append((order, [r["id"] for r in rows]))
        if order == first:
            await ack.wait()
        return True

    deadline = asyncio.get_running_loop().time() + 25
    async with local_session(pw, directory, fixture=fixture, checkpoint=store, deadline=deadline,
                             rng=random.Random(10), pace=FAST, timeout=4) as (lane, pid, profile):
        reader = lane.reader
        page = reader.page
        assert await page.evaluate("document.visibilityState") == "visible"
        try:
            with claim(directory):
                raise AssertionError("double claim")
        except Stopped as err:
            assert str(err) == "profile_in_use"
        tasks = [asyncio.create_task(lane.send(order))
                 for order in [first, first, empty, second, limited, waiting]]
        async with asyncio.timeout(12):
            while not checkpoints:
                if tasks[0].done():
                    raise AssertionError((tasks[0].result(), reader.events, visits))
                await asyncio.sleep(.04)
        assert checkpoints == [(first, ["123","456"])]
        assert empty.query not in submitted and second.query not in submitted
        ack.set()
        values = await asyncio.gather(*tasks)
        states = [v.state for v in values]
        assert states == ["read","read","empty","read","http_403","held_back"], (states, reader.events, visits)
        assert values[0].links == 3 and values[1] == values[0]
        assert checkpoints == [(first, ["123","456"]),(second, ["456"])]
        assert visits.count("/explore") == 1 and visits.count("/fixture/status/123") == 1
        assert submitted.count(second.query) == 1 and waiting.query not in submitted
        assert reader.events.count("reuse") == 3
        assert page.context.pages == [page]
        assert lane.reason == "http_403" and not lane.tickets
        assert (await lane.send(waiting)).state == "held_back"
        print("PASS profile lock, one owned Chrome window and tab, duplicate coalescing, ACK, 403 hold")
    assert not psutil.pid_exists(pid)
    assert not profile.exists()
    hold = json.loads((directory / "attention.json").read_text("utf-8"))
    assert hold["reason"] == "http_403" and hold["http"]["resource"] == "document"
    with patch("flow_host.chrome_lab") as launch:
        try:
            async with local_session(pw, directory, fixture=fixture, checkpoint=store, deadline=deadline):
                raise AssertionError("cannot retry after 403")
        except Stopped as err:
            assert str(err) == "attention_required"
        launch.assert_not_called()
    print("PASS browser released, profile removed, hold preserved on restart")


async def stop_in_browser(pw, directory):
    started = asyncio.Event()

    async def loading(route):
        await route.fulfill(content_type="text/html", body="<main>loading</main>")
        started.set()

    async def never(*args):
        raise AssertionError("nothing loaded to save")

    deadline = asyncio.get_running_loop().time() + 20
    async with local_session(pw, directory, fixture=loading, checkpoint=never, deadline=deadline) as session:
        lane, pid, profile = session
        current = asyncio.create_task(lane.send(Order(QUERY)))
        waiting = asyncio.create_task(lane.send(Order("unsent")))
        await asyncio.wait_for(started.wait(), 6)
        await lane.stop()
        assert (await current).state == "stopped"
        assert (await waiting).state == "held_back"
        assert not lane.done
    assert not psutil.pid_exists(pid) and not profile.exists()
    with claim(directory):
        pass
    print("PASS cancel during real page load, no stray process, lock released")


async def cancellations(directory):
    async def store(order, rows):
        return False

    class WaitingReader:
        http = None
        def __init__(self):
            self.posts = {}
            self.started = asyncio.Event()

        async def sample(self, query, **kwargs):
            self.started.set()
            if query == "refuse":
                return "read"
            await asyncio.Event().wait()

    for action, expected in [("cancel","stopped"),("timeout","deadline"),("refuse","checkpoint_refused")]:
        r = WaitingReader()
        deadline = asyncio.get_running_loop().time() + (.2 if action == "timeout" else 5)
        async with Lane(r, directory, store, deadline=deadline) as lane:
            one = asyncio.create_task(lane.send(Order(action)))
            two = asyncio.create_task(lane.send(Order("later")))
            await r.started.wait()
            if action == "cancel":
                await lane.stop()
            assert (await one).state == expected and (await two).state == "held_back"
            assert not lane.tickets and not lane.done
    print("PASS stop, deadline, rejected checkpoint, unfinished orders not committed")


async def main():
    with tempfile.TemporaryDirectory() as root:
        await cancellations(Path(root))
        async with async_playwright() as pw:
            await exercise(pw, Path(root))
            await stop_in_browser(pw, Path(root) / "cancellation")


if __name__ == "__main__":
    with DesktopWatch():
        asyncio.run(main())
