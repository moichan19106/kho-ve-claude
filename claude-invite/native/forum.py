"""Dated public R10 posts. All links are parsed locally, never followed to Claude."""
import base64
import re
from collections import deque
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlsplit, urljoin
from host import clean
from public_feeds import Links

ROOT = 'https://www.r10.net/'
SECTIONS = ('claude', 'yapay-zeka')
TOPIC = re.compile(r'/[a-z0-9-]+/(\d+)-[a-z0-9-]+\.html')
PAGE = re.compile(r'/(claude|yapay-zeka)/(?:index(\d+)\.html)?')
WORDS = re.compile(r'hediye|hafta|ucretsiz|bedava|davet|deneme|deneyin|referans|guest|pass|link|misafir|kis[iy]|7-gun|7gun|dagit|promo|trial')
QUERIES = ['site:r10.net "claude.ai/referral/"', 'site:r10.net "Claude" "davet" "7 gün"',
           'site:r10.net "Claude Pro" "ücretsiz"','site:r10.net "claude.ai/ref/"']

# A header belongs to exactly one post. Strip quotes before reading text or anchor URLs.
READ = r"""() => {
  const text = document.body?.innerText || "";
  const blocked = /checking your browser|just a moment|verify (?:that )?you are human|access denied|güvenlik kontrolü|erişim engellendi|giriş yapmanız gerekmektedir|too many requests/i.test(document.title+" "+text.slice(0,900));
  if(blocked)return {blocked:true};
  const posts=[];
  for(const p of document.querySelectorAll('li.post')){
    const stamp = p.querySelector('.head .left')?.innerText.match(/\b\d{2}-\d{2}-\d{4},\s*\d\d:\d\d:\d\d\b/)?.[0];
    const b=p.querySelector('.postContent')?.cloneNode(true);
    if(!b)continue;
    b.querySelectorAll('blockquote,[class*="quote" i],script,style,noscript').forEach(n=>n.remove());
    const anchors=[...b.querySelectorAll('a[href]')].map(a=>a.href);
    b.querySelectorAll('a[href]').forEach(a=>a.replaceWith(' '));
    b.querySelectorAll('br,p,div,a').forEach(n=>{n.before(' ');n.after(' ')});
    posts.push({stamp,text:b.textContent,anchors});
  }
  const dates=[...document.querySelectorAll('ol .mobile .left')].flatMap(el=>
    el.textContent.match(/\b\d{2}-\d{2}-\d{4}\b/g)||[]);
  return {posts,dates,links:[...document.links].map(a=>a.href)};
}"""


def topic_url(raw):
    try:
        u = urlsplit(raw)
    except ValueError:
        return None
    if u.scheme == 'https' and u.netloc == 'www.r10.net' and (TOPIC.fullmatch(u.path) or PAGE.fullmatch(u.path)):
        return ROOT + u.path[1:]


def bing_topic(raw):
    try:
        u = urlsplit(raw)
        if u.netloc == 'www.bing.com' and u.path == '/ck/a':
            key = parse_qs(u.query).get('u', [''])[0]
            if not key.startswith('a1'):
                return None
            raw = base64.urlsafe_b64decode(key[2:] + '===').decode('utf8')
        return topic_url(raw)
    except (ValueError, UnicodeError):
        return None


def anchor(raw):
    try:
        u = urlsplit(raw)
        if u.scheme == 'https' and u.netloc == 'www.r10.net' and u.path.startswith('/yonlendir'):
            values = parse_qs(u.query).get('adres', [])
            if len(values) != 1:
                return None
            raw = values[0]
    except ValueError:
        return None
    dest = clean(raw)
    if dest and dest.startswith('https://claude.ai/'):
        return dest


def extract(posts, cutoff, since=None):
    out = {}
    for post in posts:
        try:
            day = datetime.strptime(post.get('stamp') or '', '%d-%m-%Y, %H:%M:%S').date().isoformat()
        except ValueError:
            continue
        if day > cutoff or (since and day < since):
            continue
        links = Links()
        links.handle_data(post['text'])
        for raw in post['anchors']:
            links.add(anchor(raw))
        for url in links.values:
            out[url] = min(day, out.get(url, day))
    return [dict(url=u, date=d) for u, d in out.items()]


def rank(url):
    path = urlsplit(url).path
    if not TOPIC.fullmatch(path):
        return None
    subject = path.split('/')[-1]
    if 'claude' not in subject and not path.startswith('/claude/'):
        return None
    if WORDS.search(subject):
        return 0
    if 'claude' in subject and re.search('pro|max|code|cowork|7-|bir-|ref', subject):
        return 1
    return None


def next_index(url, links):
    page = PAGE.fullmatch(urlsplit(url).path)
    if not page:
        return None
    nxt = urljoin(ROOT, page[1] + '/index' + str(int(page[2] or 1)+1) + '.html')
    if any(topic_url(link)==nxt for link in links):
        return nxt


def older_index(dates, since):
    """Chronological list pages may contain pinned topics and missing dates."""
    if not since or not dates:
        return False
    try:
        return all(datetime.strptime(day,'%d-%m-%Y').date().isoformat()<since for day in dates)
    except ValueError:
        return False


class Blocked(Exception):
    pass


def read(page, url, selector):
    """A successful response is insufficient. Require the requested DOM."""
    from playwright.sync_api import TimeoutError
    response = page.goto(url, wait_until='domcontentloaded', timeout=18000)
    if response and response.status in (401, 403, 429):
        raise Blocked('HTTP '+str(response.status))
    if not response or response.status >= 400:
        return None
    try:
        page.wait_for_selector(selector, state='attached', timeout=4000)
    except TimeoutError:
        if page.evaluate(READ).get('blocked') or re.search(r'/(?:login|challenge|captcha|giris)\b', page.url):
            raise Blocked('Cần đăng nhập hoặc xác minh')
        return None
    return True


def crawl(alive, submit, cutoff, seeds=(), search=True, boards=True, report=print, since=None):
    from playwright.sync_api import sync_playwright, Error
    known = set()
    ready, secondary, indexes = deque(), deque(), deque()
    def add(raw, seed=False):
        url = topic_url(raw)
        if not url or url in known:
            return
        priority = rank(url)
        if PAGE.fullmatch(urlsplit(url).path):
            if not seed:
                return
            indexes.append(url)
        elif priority == 0 or seed:
            ready.append(url)
        elif priority == 1:
            secondary.append(url)
        else:
            return
        known.add(url)
    for u in seeds:
        add(u, True)
    if boards:
        for section in SECTIONS:
            add(ROOT+section+'/', True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        ctx = browser.new_context(service_workers='block', accept_downloads=False)
        # Restrict top-level navigation and subrequests. Never click an outbound link.
        def route(r):
            u = urlsplit(r.request.url)
            if (u.scheme != 'https' or u.netloc not in ('www.r10.net','www.bing.com')
                    or r.request.resource_type in ('image','media','font')
                    or u.path.startswith('/yonlendir')):
                r.abort()
            else:
                r.continue_()
        ctx.route('**/*', route)
        page = ctx.new_page()
        page.on('popup', lambda popup: popup.close())
        if search:
            for query in QUERIES:
                if not alive():
                    return
                try:
                    url = 'https://www.bing.com/search?'+urlencode(dict(q=query))
                    if not read(page,url,'#b_results .b_algo h2 a'):
                        report('Bing · Không đọc được kết quả')
                        continue
                    hits = page.locator('#b_results .b_algo h2 a').evaluate_all('(a)=>a.map(e=>e.href)')
                    before=len(known)
                    for raw in hits:
                        if target:=bing_topic(raw):
                            add(target, True)
                    report(f'Bing · {len(hits)} kết quả · {len(known)-before} trang R10 mới')
                except Blocked as e:
                    report('Dừng Bing · '+str(e))
                    break
                except Error:
                    report('Bing · Lỗi tải')
        pages = posts = failed = 0
        submitted = set()
        while alive() and (ready or indexes or secondary):
            # Alternate lists with strong matches. Inspect other Claude topics afterwards.
            q = indexes if indexes and (not ready or pages % 4 == 0) else ready or secondary
            url = q.popleft()
            pages += 1
            try:
                sel = 'a[href*=".html"]' if q is indexes else 'li.post .postContent'
                if not read(page,url,sel) or not topic_url(page.url):
                    failed += 1
                    continue
                data = page.evaluate(READ)
                if data.get('blocked'):
                    raise Blocked('Cần xác minh')
                if not alive():
                    break
                if q is indexes:
                    if older_index(data['dates'],since):
                        continue
                    if nxt:=next_index(url,data['links']):
                        add(nxt, True)
                else:
                    posts += len(data['posts'])
                    items = [r for r in extract(data['posts'],cutoff,since) if r['url'] not in submitted]
                    if items:
                        submit('R10',items)
                        submitted.update(r['url'] for r in items)
                for raw in data['links']:
                    # While filling a newly opened date range, follow pagination
                    # of each topic, not unrelated suggestions on older threads.
                    if since and q is not indexes:
                        other = topic_url(raw)
                        topic = TOPIC.fullmatch(urlsplit(page.url).path)
                        target = TOPIC.fullmatch(urlsplit(other).path) if other else None
                        if not topic or not target or topic[1]!=target[1]:
                            continue
                    add(raw)
            except Blocked as e:
                report('Dừng R10 · '+str(e))
                break
            except Error:
                failed += 1
            finally:
                if pages % 5 == 0:
                    report(f'R10 · {pages} trang · {posts} mục · {failed} lỗi · {len(ready)} ưu tiên · {len(secondary)} chủ đề khác · {len(indexes)} trang danh sách chờ')
        report(f'R10 · Tổng {pages} trang · {posts} mục · {failed} lỗi')
        browser.close()
