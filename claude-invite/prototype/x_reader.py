"""Isolated X interface experiment. No dependency on the operator's Chrome or the live store."""
import asyncio
from dataclasses import dataclass
from pathlib import Path
import random
import re
from urllib.parse import urlsplit, parse_qs

from playwright.async_api import Error as BrowserError, TimeoutError as BrowserTimeout

HERE = Path(__file__).resolve().parent
CORE = (HERE.parent / "extension" / "core.js").read_text("utf-8")
POSTS = (HERE / "posts.js").read_text("utf-8").replace("/* shared core */", CORE)
ENTRY = "https://x.com/explore"
SEARCH = 'input[data-testid="SearchBox_Search_Input"]:visible, input[role="searchbox"]:visible'
LATEST = re.compile(r"^(latest|mới nhất)$", re.I)
MORE = re.compile(r"^(show (?:more )?replies|view more replies|xem (?:thêm )?(?:phản hồi|câu trả lời))$", re.I)
ALERT = re.compile(r"rate limit|too many requests|quá nhiều yêu cầu|giới hạn truy cập|daily limit", re.I)
CHALLENGE = re.compile(r"verify (?:that )?you are human|confirm you are a human|captcha|xác minh danh tính|security check|just a moment|access denied|scan code with a phone", re.I)
LOGIN = re.compile(r"log in to x|sign in to x|đăng nhập vào x|sign in to continue", re.I)
EMPTY = re.compile(r"no results (?:found|for)|không (?:có|tìm thấy) kết quả", re.I)


class Stopped(Exception):
    """A fixed, redacted reason, safe to put in a report."""


@dataclass(frozen=True)
class Pace:
    minimum: float = 1.0
    spread: float = 1.1
    per_post: float = 0.17
    settle: float = 0.65


class Reader:
    def __init__(self, page, *, rng=None, pace=Pace(), timeout=15):
        self.page = page
        self.rng = rng or random.Random()
        self.pace = pace
        self.timeout = timeout
        self.events = []
        self.posts = {}
        self.blocked = None
        self.http = None
        self._busy = False
        self._reading_results = False
        page.set_default_timeout(timeout * 1000)
        page.on("response", self._response)
        page.on("crash", lambda *_: self._stop("crash"))
        page.on("close", lambda *_: self._stop("closed"))
        page.on("framenavigated", self._navigation)

    def _stop(self, reason):
        self.blocked = self.blocked or reason

    def _navigation(self, frame):
        if frame != self.page.main_frame:
            return
        u = urlsplit(frame.url)
        if u.hostname not in ("x.com", "www.x.com") or u.scheme != "https":
            self._stop("left_x")
        elif u.path.startswith(("/account/access", "/i/flow/verify", "/checkpoint")):
            self._stop("verification")
        elif u.path.startswith(("/login", "/i/flow/login")):
            self._stop("login")

    def _response(self, res):
        if urlsplit(res.url).hostname not in ("x.com", "www.x.com", "api.x.com"):
            return
        main = res.request.is_navigation_request() and res.frame == self.page.main_frame
        if not main and res.request.resource_type not in ("xhr", "fetch"):
            return
        if res.status in (401, 403, 429) or (main and res.status >= 400):
            if not self.blocked:
                self.http = dict(status=res.status, domain=urlsplit(res.url).hostname,
                                 resource="document" if main else res.request.resource_type)
            self._stop("http_" + str(res.status))

    def _guard(self):
        if self.blocked:
            raise Stopped(self.blocked)

    async def check(self):
        self._guard()
        # Inspect visible prompts outside posts. A tweet mentioning CAPTCHA isn't a challenge.
        message = await self.page.evaluate("""() => {
          const visible = el => el.getClientRects().length > 0 && !el.closest('article,[hidden],[aria-hidden="true"]');
          const alerts = [...document.querySelectorAll('[role="alert"],[role="dialog"],[data-testid="emptyState"]')]
              .filter(el => visible(el) && !el.querySelector("article"));
          if (document.querySelector('article time')) return alerts.map(el => el.innerText).join(" ").slice(0,4000);
          return (document.body?.innerText || "").slice(0,4000);
        }""")
        self._guard()
        for pattern, code in ((CHALLENGE, "verification"), (ALERT, "rate_limit"),
                              (LOGIN, "login")):
            if pattern.search(message):
                raise Stopped(code)
        if self._reading_results and EMPTY.search(message):
            raise Stopped("empty")
        if await self.page.locator('input[type=password]:visible').count():
            raise Stopped("login")
        self._guard()

    async def wait_for(self, predicate, reason):
        end = asyncio.get_running_loop().time() + self.timeout
        while True:
            await self.check()
            if await predicate():
                self._guard()
                return
            if asyncio.get_running_loop().time() >= end:
                raise Stopped(reason)
            await asyncio.sleep(0.15)

    async def rest(self, new=0):
        delay = self.rng.uniform(self.pace.minimum, self.pace.minimum + self.pace.spread)
        delay += min(new, 6) * self.pace.per_post
        self.events.append(("read_ms", round(1000 * delay)))
        await asyncio.sleep(delay)
        await self.check()

    async def search(self, query):
        p = self.page
        self._guard()
        if p.url == "about:blank":
            await p.goto(ENTRY, wait_until="domcontentloaded")
            self.events.append("explore")
        elif urlsplit(p.url).hostname == "x.com" and urlsplit(p.url).path in ("/search", "/explore"):
            self.events.append("reuse")
        else:
            raise Stopped("unexpected_page")
        box = p.locator(SEARCH).first
        await self.wait_for(box.is_visible, "no_search_box")
        await box.click()
        self.events.append("focus_search")
        await self.check()
        await box.fill(query)
        self.events.append("enter_text")
        await self.check()
        await box.press("Enter")
        self.events.append("submit")
        await self.select_latest(query)

    async def select_latest(self, query):
        p = self.page
        tab = p.get_by_role("tab", name=LATEST).first
        async def correct_page():
            return parse_qs(urlsplit(p.url).query).get("q") == [query]
        await self.wait_for(correct_page, "wrong_query_or_filter")
        await self.wait_for(tab.is_visible, "no_latest_tab")
        if await tab.get_attribute("aria-selected") != "true":
            await tab.click()
        self.events.append("latest")
        await self.confirm(query)
        self._reading_results = True

    async def confirm(self, query):
        async def matches():
            current = urlsplit(self.page.url)
            if current.path != "/search" or parse_qs(current.query).get("q") != [query]:
                return False
            box = self.page.locator(SEARCH).first
            tab = self.page.get_by_role("tab", name=LATEST).first
            return (await box.is_visible() and await box.input_value() == query and
                    await tab.is_visible() and await tab.get_attribute("aria-selected") == "true")
        await self.wait_for(matches, "wrong_query_or_filter")
        self.events.append("confirmed")

    async def read(self, query, parent=None):
        articles = self.page.locator('main article:visible, [role="main"] article:visible')
        await self.wait_for(articles.count, "no_posts")
        await self.page.locator('main [role="progressbar"]:visible').first.wait_for(state="hidden")
        await self.check()
        rows = await articles.evaluate_all(POSTS, 'url:"claude.ai/ref' in query)
        if not rows:
            raise Stopped("missing_post_identity")
        new = 0
        for row in rows:
            key = row["id"]
            if key not in self.posts:
                self.posts[key] = dict(row, parent=parent if key != parent else None)
                new += 1
            else:
                old = self.posts[key]
                old["items"] = list(dict.fromkeys(old["items"] + row["items"]))
        self.events.append(("new_posts", new))
        return rows, new

    async def thread(self, query, post_id):
        link = self.page.locator('main article a[href$="/status/' + post_id + '"]',
                                 has=self.page.locator("time")).first
        await self.check()
        if not await link.is_visible():
            raise Stopped("post_moved")
        position = await link.evaluate("el=>el.getBoundingClientRect().top")
        await link.click()
        self.events.append("open_post")

        async def arrived():
            return (urlsplit(self.page.url).path.endswith("/status/" + post_id) and
                    await self.page.locator("main article time:visible").count() > 0)
        await self.wait_for(arrived, "wrong_post")
        _, new = await self.read(query, post_id)
        more = self.page.get_by_role("button", name=MORE).first
        if await more.is_visible():
            await self.rest(new)
            before = set(self.posts)
            await more.click()
            self.events.append("more_replies")

            async def updated():
                if not await more.is_visible():
                    return True
                rows = await self.page.locator("main article:visible").evaluate_all(POSTS, False)
                return any(r["id"] not in before for r in rows)
            await self.wait_for(updated, "reply_load_incomplete")
            await self.read(query, post_id)
        await self.check()
        # Chrome may restore the exact previous document from the back/forward
        # cache. Its DOMContentLoaded won't fire again. Verify the actual UI below.
        await self.page.go_back(wait_until="commit")
        self.events.append("back")
        await self.select_latest(query)
        await self.wait_for(link.is_visible, "lost_position")
        await link.evaluate("""(el, top) => {
            window.scrollBy({top: el.getBoundingClientRect().top - top, behavior:'instant'});
        }""", position)
        if abs(await link.evaluate("el=>el.getBoundingClientRect().top") - position) > 12:
            raise Stopped("lost_position")
        self.events.append("position_restored")

    async def sample(self, query, *, scrolls=1, replies=True):
        """Bounded interface smoke test, not a production query or hourly budget."""
        if self._busy:
            raise Stopped("busy")
        self._busy = True
        try:
            await self.search(query)
            opened = False
            for step in range(scrolls + 1):
                rows, new = await self.read(query)
                if replies and not opened:
                    item = next((row for row in rows if row["thread"]), None)
                    if item:
                        await self.rest(new)
                        await self.thread(query, item["id"])
                        opened = True
                if step == scrolls:
                    break
                await self.rest(new)
                ratio = self.rng.uniform(.60, .90)
                delta = round(await self.page.evaluate("innerHeight") * ratio)
                await self.page.mouse.wheel(0, delta)
                self.events.append(("scroll_px", delta))
                await asyncio.sleep(self.pace.settle)
            await self.check()
            return "read"
        except BrowserTimeout:
            self._guard()
            raise Stopped("timeout") from None
        except BrowserError:
            self._guard()
            raise Stopped("browser_error") from None
        finally:
            self._busy = False
            self._reading_results = False
