"""One sequential reader driven by X's visible search controls."""
import asyncio
import hashlib
from itertools import count
from dataclasses import dataclass
from pathlib import Path
import random
import re
from urllib.parse import urlsplit, parse_qs

from playwright.async_api import Error as BrowserError, TimeoutError as BrowserTimeout
from host import clean

HERE = Path(__file__).resolve().parent
CORE = (HERE.parent / "ui" / "core.js").read_text("utf-8")
POSTS = (HERE / "posts.js").read_text("utf-8").replace("/* shared core */", CORE)
ENTRY = "https://x.com/explore"
SEARCH = 'input[data-testid="SearchBox_Search_Input"]:visible, input[role="searchbox"]:visible'
LATEST = re.compile(r"^(latest|mới nhất)$", re.I)
MORE = re.compile(r"^(show (?:more )?replies|view more replies|xem (?:thêm )?(?:phản hồi|câu trả lời))$", re.I)
ALERT = re.compile(r"^(?:(?:you(?:’|')ve|you have) (?:reached|exceeded) (?:your |the )?(?:daily |rate )?limit|rate limit (?:exceeded|reached)|too many requests|quá nhiều yêu cầu|(?:bạn )?đã (?:vượt quá|đạt) giới hạn (?:truy cập|yêu cầu))\b", re.I)
CHALLENGE = re.compile(r"verify (?:that )?you are human|confirm you are a human|captcha|xác minh danh tính|security check|just a moment|access denied|scan code with a phone", re.I)
LOGIN = re.compile(r"log in to x|sign in to x|đăng nhập vào x|sign in to continue", re.I)
EMPTY = re.compile(r"no results (?:found|for)|không (?:có|tìm thấy) kết quả", re.I)


class Stopped(Exception):
    """A fixed, redacted reason, safe to put in a report."""


def tweet_metadata(data):
    """Walk only the response the open page has already received."""
    pending = [data]
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            pending.extend(node)
        elif isinstance(node, dict):
            pending.extend(v for v in node.values() if isinstance(v, (dict, list)))
            legacy = node.get("legacy")
            if not isinstance(legacy, dict):
                continue
            key = node.get("rest_id") or legacy.get("id_str")
            if isinstance(key, str) and key.isdecimal():
                yield key, legacy


def reply_links(data):
    for key, legacy in tweet_metadata(data):
        parent = legacy.get("in_reply_to_status_id_str")
        conversation = legacy.get("conversation_id_str")
        if isinstance(conversation, str) and conversation.isdecimal():
            if parent is None or isinstance(parent, str) and parent.isdecimal():
                yield key, (parent, conversation)


def public_targets(data):
    for key, legacy in tweet_metadata(data):
        entities = legacy.get("entities")
        urls = entities.get("urls") if isinstance(entities, dict) else None
        for item in urls if isinstance(urls, list) else ():
            if not isinstance(item, dict):
                continue
            short, target = clean(item.get("url")), clean(item.get("expanded_url"))
            if short and short.startswith("https://t.co/") and target and target.startswith("https://claude.ai/"):
                yield (key, short), target


def relation(key, root, links):
    """A conversation may include ancestors and siblings of the opened post."""
    if key == root:
        return "root"
    if key not in links:
        return "unknown"
    parent, conversation = links[key]
    if parent == root:
        return "direct"
    if conversation == root and parent:
        return "nested"
    seen = {key}
    while parent and parent not in seen:
        if parent == root:
            return "nested"
        seen.add(parent)
        if parent not in links:
            return "other" if links.get(root, (None, None))[1] != conversation else "unknown"
        parent = links[parent][0]
    return "other" if parent is None else "unknown"


@dataclass(frozen=True)
class Pace:
    minimum: float = 1.0
    spread: float = 1.1
    per_post: float = 0.17
    settle: float = 0.65


class Reader:
    def __init__(self, page, *, rng=None, pace=Pace(), timeout=15, options=None, on_rows=None, rank=None, trace=None):
        self.page = page
        self.options = options or {}
        self.on_rows = on_rows
        self.rank = rank
        self.opened = set()
        self.partial = False
        self.rng = rng or random.Random()
        self.pace = pace
        self.timeout = timeout
        self.events = []
        self.trace = trace
        self.posts = {}
        self.blocked = None
        self.http = None
        self._busy = False
        self._reading_results = False
        self.evidence = {}
        self.session = "unknown"
        self._responses = []
        self._targets = {}
        self._in_thread = False
        self._links = {}
        page.set_default_timeout(timeout * 1000)
        page.on("response", self._response)
        page.on("crash", lambda *_: self._stop("crash"))
        page.on("close", lambda *_: self._stop("closed"))
        if page.context.browser:
            page.context.browser.on("disconnected", lambda *_: self._stop("disconnected"))
        page.on("framenavigated", self._navigation)

    def record(self, event):
        if self.trace:
            self.trace(event)
        else:
            self.events.append(event)

    def _stop(self, reason, signal="browser", **details):
        if not self.blocked:
            self.blocked = reason
            self.evidence = dict(signal=signal, session=self.session,
                                 stage="thread" if self._in_thread else "search", **details)

    def _navigation(self, frame):
        if frame != self.page.main_frame:
            return
        u = urlsplit(frame.url)
        if u.hostname not in ("x.com", "www.x.com") or u.scheme != "https":
            self._stop("left_x")
        elif u.path.startswith(("/account/access", "/i/flow/verify", "/checkpoint")):
            self._stop("verification", "navigation")
        elif u.path.startswith(("/login", "/i/flow/login")):
            self._stop("login", "navigation")

    def _response(self, res):
        address = urlsplit(res.url)
        if address.hostname not in ("x.com", "www.x.com", "api.x.com"):
            return
        main = res.request.is_navigation_request() and res.frame == self.page.main_frame
        if not main and res.request.resource_type not in ("xhr", "fetch"):
            return
        op = address.path.rstrip("/").rsplit("/",1)[-1]
        if op not in ("TweetDetail", "SearchTimeline"):
            op = "document" if main else "other"
        elif res.status == 200:
            self._responses.append((op, res))
        if res.status in (401, 403, 429) or (main and res.status >= 400):
            if not self.blocked:
                self.http = dict(status=res.status, domain=urlsplit(res.url).hostname,
                                 resource="document" if main else res.request.resource_type)
            self._stop("http_" + str(res.status), "http", operation=op, status=res.status)

    async def _read_links(self):
        # No second request. Only the visible articles supply text and invitations.
        while self._responses:
            op, res = self._responses.pop(0)
            try:
                async with asyncio.timeout(self.timeout):
                    data = await res.json()
                if not isinstance(data, dict):
                    continue
                errors = data.get("errors")
                for error in errors if isinstance(errors, list) else ():
                    code = error.get("code") if isinstance(error, dict) else None
                    if code in (88, 326):
                        self._stop("rate_limit" if code==88 else "verification", "api",
                                   operation=op, status=res.status, code=code)
                        self._guard()
                if op == "TweetDetail" and self._in_thread:
                    self._links.update(reply_links(data.get("data")))
                self._targets.update(public_targets(data.get("data")))
            except (BrowserError, ValueError, TimeoutError):
                self.record("missing_reply_metadata")
            self._guard()

    def _guard(self):
        if self.blocked:
            raise Stopped(self.blocked)

    async def check(self):
        self._guard()
        await self._read_links()
        # Ignore post text even while X has yet to attach the timestamp.
        state = await self.page.evaluate("""() => {
          const skip = 'article,[data-testid="tweet"],[data-testid="tweetText"],[hidden],[aria-hidden="true"],nav,aside,[role="search"],[role="listbox"]';
          const visible = el => !!el?.getClientRects().length && !el.closest(skip) &&
              !['hidden','collapse'].includes(getComputedStyle(el).visibility);
          const messages = [];
          const prompts = '[role="alert"],[role="dialog"],[role="status"],[data-testid="toast"],[data-testid="emptyState"],[data-testid="error-detail"]';
          for (const el of document.querySelectorAll(prompts)) {
            if (visible(el) && !el.querySelector(skip))
              messages.push([el.getAttribute("role") || el.dataset.testid,el.innerText.slice(0,1000)]);
          }
          const main = document.querySelector('main,[role="main"]') || document.body;
          if (main && !main.querySelector('article,[data-testid="tweet"]')) {
            const nodes = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
            while (nodes.nextNode() && messages.length < 40) {
              const el = nodes.currentNode.parentElement, text = nodes.currentNode.nodeValue.trim();
              if (text && !el.closest(prompts+',a,button,form,[contenteditable],[data-testid="cellInnerDiv"]') && visible(el))
                messages.push(['page',text.slice(0,500)]);
            }
          }
          const account = !!document.querySelector('[data-testid="SideNav_AccountSwitcher_Button"],[data-testid="AppTabBar_Profile_Link"]');
          return {account,messages,password:visible(document.querySelector('input[type="password"]'))};
        }""")
        self._guard()
        if state["account"]:
            self.session = "account_control"
        if state["password"]:
            self._stop("login", "dom", surface="password")
            self._guard()
        for pattern, code in ((CHALLENGE, "verification"), (ALERT, "rate_limit"),
                              (LOGIN, "login")):
            for surface, message in state["messages"]:
                if pattern.match(message.strip()):
                    self._stop(code, "dom", surface=surface)
                    self._guard()
        if self._reading_results and any(EMPTY.match(s.strip()) for _,s in state["messages"]):
            raise Stopped("empty")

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
        self.record(("read_ms", round(1000 * delay)))
        await asyncio.sleep(delay)
        await self.check()

    async def search(self, query):
        p = self.page
        self._guard()
        if p.url == "about:blank":
            await p.goto(ENTRY, wait_until="domcontentloaded")
            self.record("explore")
        elif urlsplit(p.url).hostname == "x.com" and urlsplit(p.url).path in ("/search", "/explore"):
            self.record("reuse")
        else:
            raise Stopped("unexpected_page")
        box = p.locator(SEARCH).first
        await self.wait_for(box.is_visible, "no_search_box")
        await box.click()
        self.record("focus_search")
        await self.check()
        await box.press("Control+a")
        await box.press_sequentially(query, delay=round(min(self.pace.minimum,1)*self.rng.uniform(24,55)))
        if await box.input_value() != query:
            raise Stopped("wrong_query_or_filter")
        self.record("enter_text")
        await self.check()
        await box.press("Enter")
        self.record("submit")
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
        self.record("latest")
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
        self.record("confirmed")

    async def read(self, query, parent=None):
        articles = self.page.locator('main article:visible, [role="main"] article:visible')
        await self.wait_for(articles.count, "no_posts")
        await self.page.locator('main [role="progressbar"]:visible').first.wait_for(state="hidden")
        await self.check()
        rows = await articles.evaluate_all(POSTS, dict(urlQuery='url:"claude.ai/ref' in query,wide=self.options.get('wide',False)))
        if not rows:
            raise Stopped("missing_post_identity")
        if parent:
            await self._read_links()
            rows = [row for row in rows if relation(row["id"], parent, self._links) != "other"]
        new = 0
        for row in rows:
            row["bodyKey"] = hashlib.sha256(row.pop("text","").encode()).hexdigest()
            key = row["id"]
            row["expanded"] = {s:self._targets[key,s] for s in row["items"] if (key,s) in self._targets}
            row["parent"] = self._links.get(key, (None, None))[0] if parent else None
            if key not in self.posts:
                self.posts[key] = dict(row)
                new += 1
            else:
                old = self.posts[key]
                old["items"] = list(dict.fromkeys(old["items"] + row["items"]))
                old.update({k:row[k] for k in ("bodyKey","count","date")})
                if row["parent"]:
                    old["parent"] = row["parent"]
        self.record(("new_posts", new))
        if self.on_rows:
            await self.on_rows(rows)
        return rows, new

    async def restore_position(self, link, position):
        """Wait out delayed scroll restoration and layout changes in the results feed."""
        top, offset = position
        stable = 0
        previous = None
        started = asyncio.get_running_loop().time()
        sought = False

        async def aligned():
            nonlocal stable, previous, sought
            # This locator is scoped to the exact timestamp link of the original post.
            # Measure and adjust in one turn so a recycled DOM node cannot be scrolled.
            point = await link.evaluate_all("""([el], top) => {
                if (!el?.isConnected || !el.getClientRects().length) return null;
                const y = el.getBoundingClientRect().top;
                const limit = Math.max(0,document.scrollingElement.scrollHeight - innerHeight);
                const target = Math.min(limit, Math.max(0,scrollY + y - top));
                if (Math.abs(scrollY - target) > 2) {
                    window.scrollTo({top:target, behavior:'instant'});
                    return false;
                }
                return [y,scrollY,Math.abs(y-top)>12];
            }""", top)
            if not point:
                stable, previous = 0, None
                if point is None and not sought and asyncio.get_running_loop().time()-started > .65:
                    sought = True
                    await self.page.evaluate("y=>scrollTo({top:y,behavior:'instant'})",offset)
                    self.record("seek_previous_screen")
                return False
            if previous and all(abs(point[i]-previous[i])<=2 for i in (0,1)):
                stable += 1
            else:
                stable = 0
            previous = point
            return stable >= 2

        await self.wait_for(aligned, "lost_position")
        if previous[2]:
            self.record("position_at_boundary")
        self.record("position_restored")

    async def thread(self, query, post_id):
        self._in_thread = True
        self._reading_results = False
        try:
            await self._thread(query, post_id)
        except (Stopped, BrowserTimeout) as error:
            if isinstance(error, Stopped) and str(error) not in (
                    "wrong_post", "post_moved", "lost_position", "no_posts", "missing_post_identity"):
                raise
            await self.check()
            current = urlsplit(self.page.url)
            if current.hostname not in ("x.com","www.x.com"):
                raise
            if re.fullmatch(r"/(?:\w+|i/web)/status/\d+/?", current.path):
                await self.page.go_back(wait_until="commit")
                self.record("back")
            elif current.path != "/search":
                raise
            await self.select_latest(query)
            self.partial = True
            self.opened.add(post_id)
            self.record("thread_incomplete")
            if self.on_rows:
                await self.on_rows([dict(self.posts[post_id], failed=True)])
        finally:
            self._in_thread = False
            self._links.clear()

    async def _thread(self, query, post_id):
        link = self.page.locator('main article a[href$="/status/' + post_id + '"]',
                                 has=self.page.locator("time")).first
        await self.check()
        if not await link.is_visible():
            raise Stopped("post_moved")
        position = await link.evaluate("el=>[el.getBoundingClientRect().top,scrollY]")
        await link.click()
        self.record("open_post")

        async def arrived():
            return (urlsplit(self.page.url).path.endswith("/status/" + post_id) and
                    await link.is_visible())
        await self.wait_for(arrived, "wrong_post")
        thread_rows, new = await self.read(query, post_id)
        found = {r['id'] for r in thread_rows} - {post_id}
        saw_root = any(r["id"] == post_id for r in thread_rows)
        more = self.page.get_by_role("button", name=MORE).first
        root = self.posts[post_id]
        if root.get("count") and not found and not await more.is_visible():
            # The post can render before either its first reply or the expansion control.
            await self.rest(new)
            thread_rows, new = await self.read(query, post_id)
            found.update(r['id'] for r in thread_rows if r['id']!=post_id)
        incomplete = False
        while self.options.get("more",True) and await more.is_visible():
            await self.rest(new)
            before = found | {post_id}
            await more.click()
            self.record("more_replies")

            async def updated():
                # The button can disappear immediately, before any response arrives.
                rows = await self.page.locator("main article:visible").evaluate_all(POSTS, {})
                await self._read_links()
                return any(r["id"] not in before and relation(r["id"], post_id, self._links) != "other"
                           for r in rows)
            try:
                await self.wait_for(updated, "reply_load_incomplete")
            except Stopped as error:
                if str(error) != "reply_load_incomplete":
                    raise
                incomplete = True
                self.record("reply_load_incomplete")
                break
            more_rows, new = await self.read(query, post_id)
            found.update(r['id'] for r in more_rows if r['id']!=post_id)
            if len(found) == len(before)-1:
                incomplete = True
                break
        await self.check()
        await self._read_links()
        counts = {kind: 0 for kind in ("direct", "nested", "unknown")}
        for key in found:
            kind = relation(key, post_id, self._links)
            if kind in counts:
                counts[kind] += 1
        for kind, total in counts.items():
            self.record((kind + "_replies", total))
        # Chrome may restore the exact previous document from the back/forward
        # cache. Its DOMContentLoaded won't fire again. Verify the actual UI below.
        await self.page.go_back(wait_until="commit")
        self.record("back")
        await self.select_latest(query)
        await self.restore_position(link, position)
        self.opened.add(post_id)
        incomplete |= not saw_root or bool(counts["unknown"]) or counts["direct"] != root.get("count")
        self.partial |= incomplete
        if self.on_rows:
            await self.on_rows([dict(root, opened=True, complete=not incomplete, replyCounts=counts)])

    async def sample(self, query, *, scrolls=1, replies=True):
        """Read one query via the search UI. Persist each screen before moving on."""
        if self._busy:
            raise Stopped("busy")
        self._busy = True
        self._targets.clear()
        try:
            await self.search(query)
            quiet = 0
            self.partial = False
            for step in count():
                rows, new = await self.read(query)
                quiet = quiet + 1 if not new else 0
                if replies:
                    choices = []
                    for row in rows:
                        if not row["thread"] or row["id"] in self.opened:
                            continue
                        score = self.rank(row) if self.rank else 0
                        if score is None:
                            if self.on_rows:
                                await self.on_rows([dict(row, skipped=True)])
                        else:
                            choices.append((score, row["id"]))
                    for score, key in sorted(choices):
                        await self.rest(new)
                        await self.thread(query, key)
                if quiet >= 2 and await self.page.evaluate(
                        "scrollY + innerHeight >= document.scrollingElement.scrollHeight - 2"):
                    break
                if scrolls is not None and step >= scrolls:
                    self.partial = True
                    break
                await self.rest(new)
                ratio = self.rng.uniform(.60, .90)
                height, y = await self.page.evaluate("[innerHeight,scrollY]")
                delta = round(height * ratio)
                await self.page.mouse.wheel(0, delta)
                self.record(("scroll_px", delta))
                await asyncio.sleep(self.pace.settle)
                if quiet >= 2 and await self.page.evaluate("scrollY") == y:
                    self.partial = True
                    break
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
