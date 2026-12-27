"""Read only public Reddit listings with individual creation and edit timestamps."""
import json
import re
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from public_feeds import Links


def visit(root):
    if isinstance(root, list):
        for child in root:
            yield from visit(child)
    if not isinstance(root, dict) or not isinstance(root.get('data'),dict):
        return
    data = root['data']
    if root.get('kind') == 'Listing':
        yield from visit(data.get('children'))
    elif root.get('kind') in ('t3','t1'):
        if data.get('subreddit_type') != 'public':
            return
        if not data.get('removed_by_category') and not data.get('banned_by'):
            yield root['kind'], data
        yield from visit(data.get('replies'))


def items(listing, cutoff):
    found={}
    for kind, data in visit(listing):
        stamp = data.get('created_utc')
        edit = data.get('edited',False)
        if type(stamp) not in (int,float) or (edit is not False and type(edit) not in (int,float)):
            continue
        try:
            posted = datetime.fromtimestamp(stamp).date().isoformat()
            changed = datetime.fromtimestamp(edit or stamp).date().isoformat()
        except (OSError,OverflowError,ValueError):
            continue
        if max(posted,changed) > cutoff:
            continue
        parser=Links()
        body=data.get('selftext' if kind=='t3' else 'body') or ''
        if not isinstance(body,str) or body.strip() in ('[deleted]','[removed]'):
            continue
        if kind=='t3':
            parser.add(data.get('url'))
        parser.handle_data('\n'.join(line for line in body.splitlines() if not line.lstrip().startswith('>')))
        for url in parser.values:
            found[url]=min(posted,found.get(url,posted))
    return [dict(url=url,date=day) for url,day in found.items()]


def fetch(path, params):
    req=Request('https://www.reddit.com/'+path+'?'+urlencode(params),
                headers={'Accept':'application/json','User-Agent':'ClaudeInviteCheck-public-search'})
    with urlopen(req,timeout=12) as response:
        if response.headers.get_content_type()!='application/json':
            raise ValueError('Không đọc được dữ liệu JSON công khai')
        return json.load(response)


def collect_reddit(active,submit,cutoff,report=print):
    seen=set()
    try:
        for term in ('url:claude.ai/referral/', '"claude.ai/referral/"', '"Claude guest pass"', '"Claude Pro trial"'):
            after=''
            pages=set()
            while active() and after not in pages:
                pages.add(after)
                result=fetch('search.json',dict(q=term,sort='relevance',limit=100,after=after,raw_json=1))
                batch=items(result,cutoff)
                if not active():
                    return
                if batch:
                    submit('Reddit',batch)
                for kind,d in visit(result):
                    key=d.get('id','')
                    if kind!='t3' or key in seen or not re.fullmatch('[a-z0-9]+',key) or not d.get('num_comments'):
                        continue
                    try:
                        if datetime.fromtimestamp(d['created_utc']).date().isoformat()>cutoff:
                            continue
                    except (ValueError,TypeError,OverflowError,KeyError,OSError):
                        continue
                    if not active():
                        return
                    seen.add(key)
                    batch=items(fetch('comments/'+key+'.json',dict(sort='old',raw_json=1)),cutoff)
                    if batch and active():
                        submit('Reddit',batch)
                after=result['data'].get('after')
                if not after:
                    break
    except HTTPError as e:
        report(f'Dừng Reddit · HTTP {e.code}')
    except (URLError, OSError, ValueError, TypeError, KeyError):
        report('Dừng Reddit · Không tải hoặc đọc được dữ liệu công khai')
    report(f'Reddit · {len(seen)} chủ đề đã yêu cầu')
