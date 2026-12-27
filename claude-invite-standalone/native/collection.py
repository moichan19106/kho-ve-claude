"""X coverage, post identity and exactly-once ingestion. All writes use Store transactions."""
import hashlib
import json
import re
from datetime import datetime,date,timedelta
from contextlib import closing
from store import clock,encode,x_cutoff

SCHEMA = """
CREATE TABLE IF NOT EXISTS read_posts(
    id TEXT PRIMARY KEY, first_job INTEGER, last_job INTEGER, fingerprint TEXT,
    replies INTEGER, finished INTEGER, filters TEXT, parent TEXT);
CREATE TABLE IF NOT EXISTS x_lots(
    job INTEGER, receipt TEXT, PRIMARY KEY(job,receipt));
CREATE TABLE IF NOT EXISTS x_links(
    job INTEGER, post TEXT, url TEXT, term TEXT, at INTEGER, PRIMARY KEY(job,post,url));
CREATE INDEX IF NOT EXISTS by_link ON x_links(job,url);
CREATE TABLE IF NOT EXISTS x_rounds(
    job INTEGER, query TEXT, state TEXT, at INTEGER, PRIMARY KEY(job,query));
CREATE TABLE IF NOT EXISTS x_actions(
    id INTEGER PRIMARY KEY,job INTEGER,generation INTEGER,turn INTEGER,at INTEGER,step TEXT,value INTEGER);
CREATE INDEX IF NOT EXISTS by_action_job ON x_actions(job,id);
"""
TERMS = {"url": '(url:"claude.ai/referral" OR url:"claude.ai/ref/")',
         "pass": '("Claude guest pass" OR "Claude guest passes")',
         "trial": '"Claude Pro trial"'}


def prepare(db):
    db.executescript(SCHEMA)
    with db:
        if db.execute("SELECT 1 FROM meta WHERE key='post_import_v1'").fetchone():
            return
        for jid, raw in db.execute("SELECT id,progress FROM jobs WHERE mode='find' ORDER BY id"):
            seen = json.loads(raw).get("cursor", {}).get("X", {}).get("seen", [])
            for url in seen:
                m = re.fullmatch(r"https://x\.com/\w+/status/(\d+)", str(url))
                if m:
                    db.execute("""INSERT INTO read_posts(id,first_job,last_job) VALUES(?,?,?)
                        ON CONFLICT(id) DO UPDATE SET last_job=excluded.last_job""",
                        (m[1],jid,jid))
        db.execute("INSERT OR IGNORE INTO meta VALUES('post_import_v1','1')")


def plan(db, job):
    cfg = job['config']
    end = date.fromisoformat(x_cutoff(job['started'], cfg['months'])) + timedelta(days=1) \
        if cfg['months'] else datetime.fromtimestamp(job['started']/1000).date()+timedelta(days=1)
    windows = [(end-timedelta(days=i+14),end-timedelta(days=i)) for i in range(0,364,14)]
    windows.append((None,windows[-1][0]))
    with closing(db.connect()) as d:
        previous = dict(d.execute("SELECT query,max(at) FROM x_rounds WHERE job<>? AND state!='partial' GROUP BY query",(job['id'],)))
        completed = {r[0] for r in d.execute("SELECT query FROM x_rounds WHERE job=? AND state!='partial'",(job['id'],))}
    orders = []
    for slot,(start,stop) in enumerate(windows):
        for term,words in TERMS.items():
            if term=='trial' and not cfg['includeTrial']:
                continue
            for replies in (False,True):
                query = words + (f" since:{start}" if start else "") + f" until:{stop}"
                query += " filter:replies" if replies else " -filter:replies"
                if query not in completed:
                    rank = (term=='trial',previous.get(query,0),slot,term!='url',replies)
                    orders.append((rank,query,term,replies))
    return [(q,t,r) for _,q,t,r in sorted(orders)]


def fingerprint(row):
    return hashlib.sha256(encode([row.get('date'),row.get('bodyKey'),sorted(row['items'])]).encode()).hexdigest()


def filters(cfg):
    # Older completions counted every article as a direct reply.
    return encode(['reply-parent-v1', *(cfg[k] for k in ('months','unknownDates','more','wide'))])


def priority(db, job, row):
    """Never infer a completed thread from presence in a prior queue."""
    with closing(db.connect()) as d:
        seen = d.execute("SELECT * FROM read_posts WHERE id=?", (row['id'],)).fetchone()
    if not seen:
        return 0
    same = (seen['fingerprint']==fingerprint(row) and seen['filters']==filters(job['config'])
            and seen['replies']==row.get('count') and row.get('count') is not None)
    if same and seen['finished'] and 0 <= clock()-seen['finished'] < 3600000:
        return None
    if seen['first_job']==job['id']:
        return 0
    return 1 if seen['fingerprint'] and not same else 2


def day_of(value):
    try:
        return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone().date().isoformat()
    except (ValueError, TypeError, AttributeError):
        return ''


def eligible(job,row):
    date_text = day_of(row.get('date'))
    limit = x_cutoff(job['started'], job['config']['months'])
    return (not limit or date_text <= limit) if date_text else job['config']['unknownDates']


def batch(store,d,j,m):
    if not j or j['id']!=m['job'] or j['status']!='running' or j['mode']!='find':
        return {'inactive':True}
    progress = json.loads(j['progress'])
    if progress.get('generation',0)!=m['generation']:
        return {'inactive':True}
    jid = j['id']
    rows = m['rows']
    finish = m.get('finish')
    receipt = hashlib.sha256(encode([m['query'],rows,finish]).encode()).hexdigest()
    if not d.execute('INSERT OR IGNORE INTO x_lots VALUES(?,?)',(jid,receipt)).rowcount:
        return {'saved':True,'duplicate':True}
    x = progress.setdefault('sources',{}).setdefault('X',{})
    cfg = json.loads(j['config'])
    job = dict(config=cfg,started=j['started'])
    items = []
    def inc(key):
        x[key] = x.get(key,0)+1
    for row in rows:
        key = row['id']
        if not re.fullmatch('[0-9]+',key):
            raise ValueError('ID bài X không hợp lệ')
        old = d.execute('SELECT * FROM read_posts WHERE id=?',(key,)).fetchone()
        sig = fingerprint(row)
        completed = clock() if row.get('complete') and row.get('count') else None
        if not old or old['last_job']!=jid:
            inc('blocks')
            inc('revisited' if old else 'newPosts')
        if row.get('failed'):
            inc('failed')
        elif not row.get('opened') and old and old['fingerprint']==sig and old['replies']==row.get('count') and old['filters']==filters(cfg):
            completed = completed or old['finished']
        d.execute("""INSERT INTO read_posts VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET last_job=excluded.last_job,fingerprint=excluded.fingerprint,
            replies=excluded.replies,finished=excluded.finished,filters=excluded.filters,
            parent=coalesce(excluded.parent,read_posts.parent)""",
            (key,jid,jid,sig,row.get('count'),completed,filters(cfg),row.get('parent')))
        if row.get('opened'):
            inc('posts')
            if 'replyCounts' in row:
                x['completeThreads'] = x.get('completeThreads', 0) + int(row['complete'])
                for kind in ('direct', 'nested', 'unknown'):
                    field = kind + 'Replies'
                    x[field] = x.get(field, 0) + row['replyCounts'][kind]
        if row.get('skipped'):
            inc('cached')
        for url in row['items']:
            if not d.execute("INSERT OR IGNORE INTO x_links VALUES(?,?,?,?,?)",
                             (jid,key,url,m['term'],clock())).rowcount:
                continue
            inc('candidates')
            if not eligible(job,row):
                inc('filtered')
                continue
            if not d.execute('INSERT OR IGNORE INTO x_lots VALUES(?,?)',
                             (jid,'url:'+hashlib.sha256(url.encode()).hexdigest())).rowcount:
                inc('repeated')
                continue
            item={'url':url,'date':day_of(row.get('date')),'from':'X'}
            dest=store.clean(row.get('expanded',{}).get(url))
            if (url.startswith('https://t.co/') and dest and dest.startswith('https://claude.ai/')
                    and not store.find(d,url)):
                item.update(url=dest,short=url)
                inc('expanded')
            items.append(item)
    if finish:
        d.execute("""INSERT INTO x_rounds VALUES(?,?,?,?) ON CONFLICT(job,query)
            DO UPDATE SET state=excluded.state,at=excluded.at WHERE x_rounds.state='partial'""",
            (jid,m['query'],finish,clock()))
        if finish=='empty':
            inc('empty')
        if finish=='partial':
            inc('partial')
    d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),jid))
    result = store.ingest(d,store.job(d),dict(cmd='discover',job=jid,origin='reader',term=m['term'],items=items))
    return {'saved':True,**result}
