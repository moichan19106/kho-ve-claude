"""Public Telegram channel previews. Require a date belonging to each message."""
import http.client
import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlencode

from public_feeds import Links


def channel(raw):
    match = re.fullmatch(r'(?:https://t\.me/s/|@)?([a-zA-Z][a-zA-Z0-9_]{3,31})/?', raw)
    return match[1].lower() if match else None


class Preview(HTMLParser):
    def __init__(self, name, cutoff):
        super().__init__()
        self.name = name
        self.cutoff = cutoff
        self.posts = self.dated = 0
        self.before = None
        self.found = {}
        self.depth = self.body = self.skip = 0
        self.in_date = self.quoted = False
        self.stamp = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get('class') or '').split()
        if not self.depth:
            if tag == 'a' and 'tme_messages_more' in classes and re.fullmatch(r'[1-9]\d{0,14}', a.get('data-before') or ''):
                self.before = a['data-before']
            if (tag == 'div' and 'tgme_widget_message' in classes and
                    re.fullmatch(self.name+r'/[1-9]\d*', (a.get('data-post') or '').lower())):
                self.posts += 1
                self.depth = 1
                self.in_date = self.quoted = False
                self.stamp = None
                self.links = Links()
                self.bad = False
            return
        if tag == 'div':
            self.depth += 1
            if not self.skip and any('reply' in c or 'forwarded_from' in c for c in classes):
                self.skip = self.depth
            if not self.skip and not self.body and 'tgme_widget_message_text' in classes:
                self.body = self.depth
        if self.skip:
            return
        if tag == 'blockquote':
            self.links.flush_text()
            self.quoted = True
        if self.body and not self.quoted:
            self.links.handle_starttag(tag,attrs)
        if tag == 'a':
            self.in_date = 'tgme_widget_message_date' in classes
        if tag == 'time' and self.in_date:
            try:
                value = datetime.fromisoformat(a.get('datetime') or '')
                if not value.tzinfo or self.stamp:
                    self.bad = True
                self.stamp = value.astimezone().date().isoformat()
            except (ValueError, OverflowError, OSError):
                self.bad = True

    def handle_data(self, data):
        if self.depth and not self.skip and not self.quoted:
            if self.body:
                self.links.buffer_text(data)
            elif data.strip().lower() == 'edited':
                self.bad = True

    def handle_endtag(self, tag):
        if self.depth and self.body and not self.quoted and not self.skip:
            self.links.handle_endtag(tag)
        if tag == 'blockquote':
            self.quoted = False
        if tag == 'a':
            self.in_date = False
        if tag != 'div' or not self.depth:
            return
        if self.body == self.depth:
            self.body = 0
        if self.skip == self.depth:
            self.skip = 0
        self.depth -= 1
        if not self.depth and self.stamp and not self.bad:
            self.links.flush_text()
            self.dated += 1
            if self.stamp <= self.cutoff:
                for url in self.links.values:
                    self.found[url] = min(self.stamp, self.found.get(url, self.stamp))

    def items(self):
        return [dict(url=url, date=day) for url, day in self.found.items()]


def fetch(name, term, before):
    params = dict(q=term)
    if before:
        params['before'] = before
    conn = http.client.HTTPSConnection('t.me', timeout=14)
    try:
        conn.request('GET', '/s/'+name+'?'+urlencode(params),
                     headers={'Accept':'text/html', 'User-Agent':'ClaudeInviteCheck-public-search'})
        response = conn.getresponse()
        return response.status, response.read().decode('utf-8', 'replace') if response.status == 200 else ''
    finally:
        conn.close()


def collect_telegram(active, submit, cutoff, channels, report=print):
    names = list(dict.fromkeys(filter(None, map(channel, channels))))
    sent = set()
    pages = posts = dated = errors = 0
    for term in ('referral', 'claude.ai/ref/'):
        for name in names:
            before = None
            while active():
                try:
                    status, body = fetch(name, term, before)
                except (OSError, http.client.HTTPException):
                    errors += 1
                    break
                if status in (401, 403, 429) or re.search(
                        r'<title>[^<]*(captcha|verify|just a moment|log in|too many requests)', body, re.I):
                    report(f'Dừng Telegram · HTTP {status} hoặc cần xác minh')
                    return
                if status != 200:
                    errors += 1
                    break
                preview = Preview(name, cutoff)
                preview.feed(body)
                preview.close()
                pages += 1
                posts += preview.posts
                dated += preview.dated
                if not preview.dated and 'tgme_channel_history' not in body:
                    errors += 1
                batch = [r for r in preview.items() if r['url'] not in sent]
                if not active():
                    return
                if batch:
                    submit('Telegram', batch)
                    sent.update(r['url'] for r in batch)
                if not preview.before or not preview.dated or (before and int(before) <= int(preview.before)):
                    break
                before = preview.before
            if not active():
                return
        report(f'Telegram · {len(names)} kênh · {pages} trang · {dated}/{posts} mục có ngày · {len(sent)} đích · {errors} lỗi')
