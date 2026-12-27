"""Read public search results into an opt-in field test. No tokens or cookies."""
import argparse
import html
import http.client
import json
import re
import urllib.parse
from datetime import date, datetime, timedelta
from html.parser import HTMLParser

from host import clean
from store import Store, PUBLIC_FEEDS, x_cutoff


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values=set()
        self._text=[]
        self._skip=None
        self._html=False

    def feed(self,data):
        self._html=True
        super().feed(data)

    def close(self):
        super().close()
        self.flush_text()
        self._html=False

    def add(self,raw):
        url=clean(raw)
        if url and url.startswith('https://claude.ai/'):
            self.values.add(url)

    def handle_starttag(self,tag,attrs):
        if self._skip or tag=='wbr':return
        self.flush_text()
        if tag in ('script','style','noscript','template'):
            self._skip=tag
        if tag=='a' and 'href' in dict(attrs):
            # An abbreviated display label is not a second invitation.
            self.add(dict(attrs)['href'])
            self._skip=tag

    def handle_endtag(self,tag):
        if tag==self._skip:self._skip=None
        if tag!='wbr':self.flush_text()

    def handle_data(self,body):
        self.buffer_text(body)
        if not self._html:self.flush_text()

    def buffer_text(self,body):
        if not self._skip:self._text.append(body)

    def flush_text(self):
        if not self._text:return
        body=''.join(self._text).translate(str.maketrans({'“':' ', '”':' ', '\u200b':'', '\ufeff':''}))
        self._text.clear()
        for m in re.finditer(r'''(?<![\w@./-])(?:https://)?(?:www\.)?claude\.ai/ref(?:erral)?/[\w-]{6,100}/?(?=[\s<>"'()\[\]{}.,;!?#，。！、」]|$)''',
                             html.unescape(body), re.I | re.ASCII):
            if not m.string.startswith(('...', '…'), m.end()):
                raw = m[0]
                self.add(raw if raw.lower().startswith('https://') else 'https://'+raw)


def candidates(source,records,cutoff):
    for v in records:
        try:
            day=datetime.fromisoformat(v['created_at']).astimezone().date().isoformat()
            updated=datetime.fromisoformat(v.get('updated_at') or v['created_at']).astimezone().date().isoformat()
        except (KeyError,TypeError,ValueError):
            continue
        if max(day,updated)>cutoff:continue
        parser=Links()
        if source=='GitHub':
            parser.feed(v.get('body') or '')
        elif source=='Hacker News':
            parser.add(v.get('url'))
            parser.feed(v.get('comment_text') or v.get('story_text') or '')
        elif source=='Lemmy':
            parser.add(v.get('url'))
            parser.feed(v.get('content') or v.get('body') or '')
        parser.close()
        for url in sorted(parser.values):
            yield {'url':url,'date':day}


def public_lemmy(data):
    for kind in ('post','comment'):
        for row in data.get(kind+'s',[]):
            item=row[kind]
            community=row.get('community',{})
            if community.get('visibility','Public').lower()!='public':continue
            if any(r.get('removed') or r.get('deleted') for r in (item,community,row.get('post',{}))):continue
            yield dict(item,created_at=item.get('published'),updated_at=item.get('updated'))


def page(source,term,before,number):
    if source=='Hacker News':
        host,path='hn.algolia.com','/api/v1/search_by_date'
        args=dict(query=term,numericFilters='created_at_i<'+str(int(datetime.fromisoformat(before).timestamp())),
                  hitsPerPage=100,page=number)
    elif source=='Lemmy':
        host,path='lemmy.world','/api/v3/search'
        args=dict(q=term,type_='All',page=number+1,limit=25)
    elif source=='GitHub':
        host,path='api.github.com','/search/issues'
        args=dict(q=f'"{term}" in:body created:<{before} is:public',per_page=100,page=number+1)
    else:raise ValueError('Unsupported feed')
    conn=http.client.HTTPSConnection(host,timeout=18)
    try:
        conn.request('GET',path+'?'+urllib.parse.urlencode(args),headers={'Accept':'application/json','User-Agent':'ClaudeInviteCheck-public-search'})
        res=conn.getresponse()
        if res.status!=200:raise ValueError('HTTP '+str(res.status))
        data=json.load(res)
        if source=='Hacker News':
            return data['hits'],number+1<data['nbPages']
        if source=='Lemmy':
            return list(public_lemmy(data)),max(len(data.get(k,[])) for k in ('posts','comments'))>=25
        return data['items'],'rel="next"' in (res.getheader('Link') or '')
    finally:
        conn.close()


def collect(db,job,sources=PUBLIC_FEEDS,alive=None,web_months=None):
    def running():
        if alive and not alive():return None
        j=db.request({'cmd':'status'})
        return j if j and j['id']==job and j['status']=='running' and j['config'].get('fieldTest') else None
    j=running()
    if not j:raise SystemExit('Không có phiên thử phù hợp đang chạy.')
    window = {}
    if web_months is not None:
        if not j['config'].get('webOnly') or type(web_months) is not int or not 1 <= web_months <= 12:
            raise ValueError('Chỉ mở rộng tuổi bài riêng trong phiên web.')
        window['webMonths']=web_months
    cutoff=x_cutoff(j['started'],web_months or j['config']['months'])
    before=(date.fromisoformat(cutoff)+timedelta(days=1)).isoformat()
    for source in sources:
        try:
            terms=('claude.ai/referral','claude.ai/ref/','Claude guest pass') if source=='Lemmy' else ('claude.ai/referral/','claude.ai/ref/')
            for term in terms:
                number=0
                seen=set()
                while running():
                    rows,more=page(source,term,before,number)
                    signature=tuple(r.get('id',r.get('objectID')) for r in rows)
                    if signature in seen:break
                    seen.add(signature)
                    items=list(candidates(source,rows,cutoff))
                    stats=db.request(dict(cmd='publicFeed',job=job,source=source,items=items,**window))
                    if stats.get('inactive'):return
                    print(source,term,number+1,'records',len(rows),'links',len(items),'cumulative',stats,flush=True)
                    if not more or not rows:break
                    number+=1
        except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError) as e:
            print(source,'stopped',str(e) if re.fullmatch('HTTP [0-9]{3}',str(e)) else type(e).__name__,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job',type=int)
    parser.add_argument('--source',choices=PUBLIC_FEEDS,action='append')
    args=parser.parse_args()
    collect(Store(clean),args.job,args.source or PUBLIC_FEEDS)
