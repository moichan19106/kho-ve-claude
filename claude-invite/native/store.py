"""Single source of truth for the Windows client and Chrome. No HTTP server."""
import json, os, re, sqlite3, time, tempfile, uuid
from contextlib import closing
from calendar import monthrange
from datetime import datetime,date
from pathlib import Path

BASE=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'ClaudeInviteCheck'/'V3'
KINDS=('X','Facebook','Reddit')
PUBLIC_FEEDS=('Hacker News','GitHub','Lemmy')
WEB_FEEDS=('R10','Bluesky','Linux DO','Telegram','Qiita','Blog')
DATED_FEEDS=PUBLIC_FEEDS+WEB_FEEDS+('Reddit',)
BACKGROUND_GRACE_MS=90000
STATES=('pending','ok','dead','login','unknown','broken','other')
SIGNALS=('guestValid','guestInvalid','contest','noRecord','otherCampaign','conflict')

def reconcile(state,reason,signal):
    # A server response may disqualify an apparent success. It cannot award one.
    if signal=='conflict':
        return 'unknown','Phản hồi không khớp với mã vé hoặc có kết quả mâu thuẫn'
    if signal=='contest':
        return 'other','Claude Invite Contest · Không phải Guest Pass'
    if signal=='otherCampaign':
        return 'unknown','Chưa nhận diện được chương trình của mã giới thiệu'
    if signal=='noRecord':
        return 'unknown','Máy chủ trả null · Chưa có bản ghi cho mã này'
    if signal=='guestInvalid':
        if state=='ok':return 'unknown','Mâu thuẫn giữa Guest Pass và thông báo áp dụng'
        if state in ('login','dead'):return 'dead','Guest Pass khớp mã nhưng hiện không hợp lệ'
    if signal=='guestValid':
        if state=='dead':return 'unknown','Mâu thuẫn giữa Guest Pass và thông báo không hợp lệ'
        if state=='login':return 'login','Guest Pass khớp mã · Chỉ thấy đăng nhập, chưa xác nhận áp dụng'
    return state,reason
def encode(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def clock():return int(time.time()*1000)
def day(stamp):return datetime.fromtimestamp(stamp/1000).strftime('%Y-%m-%d')
def date_of(value):
    try:return date.fromisoformat(str(value)).isoformat()
    except ValueError:return ''
def x_cutoff(started,months):
    if not months:return ''
    d=datetime.fromtimestamp(started/1000).date()
    year,month=divmod(d.year*12+d.month-1-months,12)
    return date(year,month+1,min(d.day,monthrange(year,month+1)[1])).isoformat()
def safe(text):
    return re.sub(r'https?://\S+', '[link]', str(text or ''))[:170]
def atomic(path,body):
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        f.write(body.encode('utf8'))
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

SCHEMA="""
CREATE TABLE IF NOT EXISTS tickets(
 id INTEGER PRIMARY KEY AUTOINCREMENT,url TEXT UNIQUE NOT NULL,source TEXT NOT NULL,
 posted TEXT,added INTEGER,checked INTEGER,state TEXT,reason TEXT,archived INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS aliases(url TEXT PRIMARY KEY,ticket INTEGER REFERENCES tickets(id));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,at INTEGER,kind TEXT,ticket INTEGER,detail TEXT);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,mode TEXT,status TEXT,
 started INTEGER,updated INTEGER,deadline INTEGER,remaining INTEGER,reason TEXT,
 config TEXT,progress TEXT);
CREATE TABLE IF NOT EXISTS queue(job INTEGER,ticket INTEGER,result TEXT,source TEXT,
 fresh INTEGER,PRIMARY KEY(job,ticket));
CREATE TABLE IF NOT EXISTS x_origin(job INTEGER,ticket INTEGER,term TEXT,
 PRIMARY KEY(job,ticket));
CREATE TABLE IF NOT EXISTS x_attribution(job INTEGER,ticket INTEGER,round_id INTEGER,
 PRIMARY KEY(job,ticket));
CREATE TABLE IF NOT EXISTS x_seen(post TEXT PRIMARY KEY,first_job INTEGER,last_job INTEGER,
 seen_in_thread INTEGER,posted TEXT);
CREATE TABLE IF NOT EXISTS x_short(job INTEGER,url TEXT,posted TEXT,term TEXT,round_id INTEGER,
 outcome TEXT,dest TEXT,PRIMARY KEY(job,url));
CREATE INDEX IF NOT EXISTS x_pending ON x_short(job,outcome);
CREATE TABLE IF NOT EXISTS x_dispatch(job INTEGER PRIMARY KEY,claim TEXT NOT NULL,
 ticket INTEGER,short TEXT,launched INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
CREATE INDEX IF NOT EXISTS ticket_status ON tickets(archived,state);
"""
class Store:
    def __init__(self,clean,root=BASE,downloads=None):
        self.clean=clean
        self.root=Path(root)
        self.root.mkdir(exist_ok=True,parents=True)
        self.downloads=Path(downloads or Path.home()/'Downloads')
        self.path=self.root/'tickets.sqlite3'
        with closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
    def connect(self):
        db=sqlite3.connect(self.path,timeout=8)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def event(self,d,kind,detail,tid=None):
        d.execute('INSERT INTO events(at,kind,ticket,detail) VALUES(?,?,?,?)',(clock(),kind,tid,safe(detail)))
    def legacy_reports(self,d):
        from inventory import summaries
        if d.execute("SELECT 1 FROM meta WHERE key='reports_v2'").fetchone():return
        for at,detail in sorted(summaries(self.downloads)):
            d.execute('INSERT INTO events(at,kind,detail) VALUES(?,?,?)',(at,'v2',safe(detail)))
        d.execute("INSERT INTO meta VALUES('reports_v2','1')")
    def find(self,d,url):
        return d.execute("SELECT t.* FROM tickets t JOIN aliases a ON a.ticket=t.id WHERE a.url=?",(url,)).fetchone()
    def known_x_targets(self,jid,url):
        with closing(self.connect()) as d:
            d.execute("BEGIN")
            j=self.job(d)
            if (not j or j['id']!=jid or j['mode']!='find' or j['status']!='running'
                    or json.loads(j['config']).get('recheckX',True)):return set()
            row=d.execute("""SELECT ticket FROM queue JOIN tickets ON id=ticket
                WHERE job=? AND tickets.url=? AND queue.source='X' AND fresh=1
                AND result IS NULL AND archived=0""",(jid,url)).fetchone()
            if not row:return set()
            return {v[0] for v in d.execute("""SELECT url FROM aliases
                WHERE ticket<>? AND url LIKE 'https://claude.ai/%'""",(row[0],))}
    def add(self,d,v,legacy=False,stats=None):
        url=self.clean(v.get('url'))
        if not url:
            if stats is not None:stats['invalid']=stats.get('invalid',0)+1
            return None,False
        source=v.get('from','Nhập tay')
        if source not in (*KINDS,*DATED_FEEDS,'File X','File TXT','Đã dán','V2','Nhập tay'):source='Nhập tay'
        posted=date_of(v.get('date'))
        old=self.find(d,url)
        if old:
            if stats is not None:
                key='archived' if old['archived'] else 'known'
                stats[key]=stats.get(key,0)+1
            if posted and (not old['posted'] or old['posted']>posted):
                d.execute('UPDATE tickets SET posted=? WHERE id=?',(posted,old['id']))
            return old['id'],False
        state=v.get('state') if legacy else None
        if state not in STATES:state='pending'
        if state=='ok' and not url.startswith('https://claude.ai/'):state='unknown'
        tid=d.execute('INSERT INTO tickets(url,source,posted,added,checked,state,reason,archived) VALUES(?,?,?,?,?,?,?,?)',
          (url,source,posted,clock(),0,state,safe(v.get('reason')) if legacy else '',int(legacy and bool(v.get('archived'))))).lastrowid
        d.execute('INSERT INTO aliases VALUES(?,?)',(url,tid))
        if legacy:
            for alias in v.get('aliases',[]):
                a=self.clean(alias)
                if a:d.execute('INSERT OR IGNORE INTO aliases VALUES(?,?)',(a,tid))
        return tid,True
    def job(self,d):
        return d.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 1").fetchone()
    @staticmethod
    def counts(d,jid):
        return [dict(r) for r in d.execute("""SELECT source, fresh, coalesce(result,'pending') state, count(*) n
          FROM queue WHERE job=? GROUP BY source,fresh,result""",(jid,))]
    @staticmethod
    def per_round(d,jid):
        return {str(r['round_id']):dict(added=r['added'],ok=r['ok']) for r in d.execute("""
            SELECT round_id,count(*) added,sum(CASE WHEN result='ok' THEN 1 ELSE 0 END) ok
            FROM x_attribution JOIN queue USING(job,ticket) WHERE job=? AND fresh=1 GROUP BY round_id""",(jid,))}
    def describe(self,d,j,full=False):
        if not j:return None
        a=dict(j)
        for k in ['config','progress']:a[k]=json.loads(a[k])
        if not full:a['progress'].pop('cursor',None)
        elif 'X' in a['config'].get('sources',[]):
            # Keep completed coverage distinct from interrupted reads.
            # The latter affect priority only, never the date boundaries.
            previous=set()
            completed_months=[]
            history={}
            verified={}
            if not a['config'].get('recheckX',True):
                # Only the trusted extension panel receives this snapshot.
                urls=[r[0] for r in d.execute('SELECT url FROM aliases')]
                if len(encode(urls).encode())<400000:a['skipX']=urls
            for row in d.execute("""SELECT progress,config,started FROM jobs
                WHERE mode='find' AND id<? ORDER BY id DESC""",(j['id'],)):
                old=json.loads(row[0])
                stats=old.get('sources',{}).get('X',{})
                cfg=json.loads(row['config'])
                cursor=old.get('cursor',{}).get('X',{})
                if (cfg.get('wideX',cfg.get('wide'))==a['config'].get('wideX',a['config'].get('wide'))
                        and all(cfg.get(k)==a['config'].get(k) for k in ('more','months'))):
                    for pid,count in cursor.get('verified',{}).items():
                        if str(pid).isdigit():verified.setdefault(pid,count)
                for key,span in stats.get('ranges',{}).items():
                    if span.get('since') and span.get('until'):
                        signature=(span.get('variant',span.get('term')),span['since'],span['until'],span.get('replies'))
                        metric=old.get('xYield',{}).get(key,{})
                        scanned=span.get('blocks',0)+span.get('replyBlocks',0)
                        entry=[*signature,span.get('result'),metric.get('added',0),
                            metric.get('ok',0),span.get('excluded',0),span.get('candidates',0),scanned,span.get('previous',0)]
                        # A failed page load should not erase an earlier read of the same query.
                        prior=history.get(signature)
                        if prior is None or (not prior[9] and prior[4] not in ('read','empty')):
                            history[signature]=entry
                    if (span.get('term')=='url' and span.get('replies',False) is None
                            and span.get('result') in ('read','empty') and date_of(span.get('until'))):
                        completed_months.append(span['until'])
                cursor=old.get('cursor',{}).get('X',{})
                read=cursor.get('readPosts')
                if read is None:
                    if stats.get('skipped') or stats.get('blocked') or stats.get('failed'):continue
                    read=set(cursor.get('seen',[]))-set(cursor.get('queue',[]))
                for url in read:
                    m=re.fullmatch(r'https://x\.com/\w+/status/([0-9]+)',str(url))
                    if m:previous.add(m[1])
            a['previousX']=sorted(previous)
            a['verifiedX']=verified
            a['coverageX']=list(history.values())
            a['previousXMonths']=completed_months
        a['counts']=self.counts(d,a['id'])
        if a['mode']=='find':
            a['keywords']=[dict(r) for r in d.execute("""SELECT term,count(*) added,
                sum(CASE WHEN q.result='ok' THEN 1 ELSE 0 END) ok
                FROM x_origin x JOIN queue q USING(job,ticket)
                WHERE x.job=? AND q.fresh=1 GROUP BY term""",(a['id'],))]
            a['perRound']=self.per_round(d,j['id'])
        a['elapsed']=a['progress'].get('spent',0)
        if j['status']=='running':
            a['elapsed']+=max(0,clock()-a['progress'].get('since',j['started']))
        return a
    def change(self,d,j,status,reason,at=None):
        if status in ('paused','done'):
            d.execute('DELETE FROM x_dispatch WHERE job=?',(j['id'],))
        if status=='done':
            # Accepted short links now live in aliases. Discard temporary
            # URLs, including external links, retaining only aggregate counts.
            d.execute('DELETE FROM x_short WHERE job=?',(j['id'],))
        now=clock() if at is None else at
        left=j['remaining']
        if j['status']=='running' and j['deadline']:left=max(0,j['deadline']-now)
        deadline=now+left if status=='running' and left else 0
        p=json.loads(d.execute("SELECT progress FROM jobs WHERE id=?",(j['id'],)).fetchone()[0])
        if j['status']=='running':
            p['spent']=p.get('spent',0)+max(0,now-p.get('since',j['started']))
        if j['mode']=='find':p['xYield']=self.per_round(d,j['id'])
        p['since']=now
        d.execute("UPDATE jobs SET progress=? WHERE id=?",(encode(p),j['id']))
        d.execute('UPDATE jobs SET status=?,reason=?,updated=?,deadline=?,remaining=? WHERE id=?',
            (status,safe(reason),now,deadline,left,j['id']))
        self.event(d,'run',f"#{j['id']} · {reason}")
        if status in ('done','paused'):
            try:
                atomic(self.root/'latest.json',encode(self.describe(d,self.job(d))))
            except OSError:
                self.event(d,'error','Không lưu được báo cáo JSON, xem Lịch sử trong ứng dụng')
    @staticmethod
    def find_engine(d):
        for row in d.execute("SELECT config FROM jobs WHERE mode='find' ORDER BY id DESC"):
            cfg=json.loads(row[0])
            if 'X' in cfg.get('sources',[]):
                return 'dedicated' if cfg.get('engine')=='dedicated' else 'private'
        return 'private'
    def start(self,d,m):
        now=clock()
        mode=m.get('mode')
        if mode not in ('find','review','single'):raise ValueError('Tác vụ không hợp lệ')
        cfg={'engine':m.get('engine') if m.get('engine') in ('private','headless','dedicated') else 'private'}
        duration=0
        if mode=='find':
            cfg['sources']=[s for s in KINDS if s in m.get('sources',[])]
            web=m.get('webOnly') is True and m.get('fieldTest') is True and not cfg['sources']
            if not cfg['sources'] and not web:raise ValueError('Chọn ít nhất một nguồn.')
            if web:cfg.update(webOnly=True,resolveX=True)
            x='X' in cfg['sources']
            if x and not m.get('engine'):cfg['engine']=self.find_engine(d)
            cfg['months']=max(0,min(12,int(m.get('months',3 if x else 1))))
            if x and not cfg['months']:
                raise ValueError('Chọn tuổi bài khi tìm trên X. Nên bắt đầu từ 3 tháng.')
            cfg['minutes']=max(1,min(240,int(m.get('minutes',30))))
            duration=cfg['minutes']*60000
            cfg['unknownDates']=cfg['sources']!=['X'] and bool(m.get('unknownDates',True))
            if x:cfg.update(recheckX=bool(m.get('recheckX',False)),xPlan=5,resolveX=True,replyFirst=True)
            if (x or web) and m.get('fieldTest') is True:
                if web:cfg['months']=max(1,cfg['months'])
                if web or m.get('collector') is True:cfg['collector']=True
                cfg.update(fieldTest=True,recheckX=False,unknownDates=False)
                if 'goal' in m:
                    if type(m['goal']) is not int or m['goal']<=0:raise ValueError('Mục tiêu phải là số nguyên dương.')
                    cfg['goal']=m['goal']
            cfg['more']=bool(m.get('more',True))
            cfg['wide']=bool(m.get('wide',False))
            if x:cfg['wideX']=bool(m.get('wideX',m.get('wide',True)))
            cfg['includeTrial']=bool(m.get('includeTrial',False))
            cfg['threads']=bool(m.get('threads',True))
            cfg['light']=bool(m.get('light',True))
        else:cfg['scope']=m.get('scope','live')
        jid=d.execute("""INSERT INTO jobs(mode,status,started,updated,deadline,remaining,reason,config,progress)
            VALUES(?,'running',?,?,?,?,?,?,?)""",(mode,now,now,now+duration if duration else 0,duration,'Bắt đầu',encode(cfg),
            encode({'collectorAt':now} if cfg.get('collector') else {}))).lastrowid
        if mode!='find':
            cond,params='1',()
            if mode=='single':cond,params='id=?',(int(m['id']),)
            elif cfg['scope']=='live':cond="state NOT IN ('dead','broken','other')"
            elif cfg['scope']=='ok':cond="state='ok'"
            elif cfg['scope']=='pending':cond="state IN ('pending','unknown','login')"
            elif cfg['scope']!='all':raise ValueError('Phạm vi không hợp lệ.')
            d.execute("INSERT INTO queue(job,ticket,source,fresh) SELECT ?,id,source,0 FROM tickets WHERE archived=0 AND "+cond,(jid,*params))
            if not d.execute("SELECT 1 FROM queue WHERE job=?",(jid,)).fetchone():raise ValueError('Không có vé trong phạm vi này.')
        self.event(d,'run',f"#{jid} · Bắt đầu "+('tìm vé' if mode=='find' else 'kiểm tra'))
    def set_paused_engine(self,d,j,engine):
        if j['status']!='paused' or engine not in ('private','headless','dedicated'):
            raise ValueError('Chỉ đổi trình kiểm tra hợp lệ khi phiên đang tạm dừng.')
        cfg=json.loads(j['config'])
        if cfg.get('engine')==engine:return
        self.event(d,'run',f"#{j['id']} · Đổi trình kiểm tra từ {cfg.get('engine')} sang {engine}")
        cfg['engine']=engine
        d.execute("UPDATE jobs SET config=? WHERE id=? AND status='paused'",(encode(cfg),j['id']))
    def enqueue(self,d,j,cfg,tid,created,from_x,term,round_id):
        if created and from_x and term in ('url','pass','trial'):
            d.execute('INSERT OR IGNORE INTO x_origin VALUES(?,?,?)',(j['id'],tid,term))
            if type(round_id) is int and round_id>=0:
                d.execute('INSERT OR IGNORE INTO x_attribution VALUES(?,?,?)',(j['id'],tid,round_id))
        revisit=from_x and cfg.get('recheckX',True)
        d.execute("""INSERT OR IGNORE INTO queue(job,ticket,source,fresh)
            SELECT ?,id,CASE WHEN ? THEN 'X' ELSE source END,? FROM tickets
            WHERE id=? AND archived=0 AND (state='pending' OR
                (? AND state IN ('dead','unknown','login') AND checked<?))""",
            (j['id'],from_x,int(created),tid,revisit,j['started']))

    def resolved(self,d,j,m):
        """Commit one redirect under the same write lock as imports and archives."""
        jid=j['id']
        url=m['url']
        dest=self.clean(m['dest'])
        code=m['code']
        row=d.execute('SELECT * FROM x_short WHERE job=? AND url=? AND outcome IS NULL',(jid,url)).fetchone()
        if not row:return False
        owned=d.execute('DELETE FROM x_dispatch WHERE job=? AND claim=? AND short=?',
                        (jid,m['claim'],url)).rowcount
        if not owned or j['status']=='paused':
            # Pause revokes the dispatch. A successful lookup may arrive even
            # after a quick resume. Cache it without claiming the new worker's turn.
            if dest and dest.startswith('https://claude.ai/'):
                d.execute("""UPDATE x_short SET dest=? WHERE job=? AND url=? AND dest IS NULL
                    AND NOT EXISTS (SELECT 1 FROM x_dispatch WHERE job=? AND short=?)""",
                    (dest,jid,url,jid,url))
            return False
        cfg=json.loads(j['config'])
        progress=json.loads(j['progress'])
        stats=progress['inventory']['X']
        key=None
        blocked=code in ('limit','challenge')
        if blocked:
            key='redirectBlocked'
        elif not dest or not dest.startswith('https://claude.ai/'):
            key='outside' if code=='outside' else 'notInvite' if code in ('missing','empty','otherpage') else 'unresolved'
        else:
            old=self.find(d,url) or self.find(d,dest)
            if old:
                tid=old['id']
                key='mergedArchived' if old['archived'] else 'merged'
                if cfg.get('recheckX') and old['url'].startswith('https://claude.ai/'):
                    self.enqueue(d,j,cfg,tid,False,True,None,None)
            else:
                tid,_=self.add(d,{'url':dest,'date':row['posted'],'from':'X'})
                self.enqueue(d,j,cfg,tid,True,True,row['term'],row['round_id'])
            d.execute('INSERT OR IGNORE INTO aliases VALUES(?,?)',(url,tid))
        if key:stats[key]=stats.get(key,0)+1
        if not blocked:
            stats['awaiting']-=1
            if not stats['awaiting']:del stats['awaiting']
            d.execute('UPDATE x_short SET outcome=?,dest=? WHERE job=? AND url=?',(code or key or 'new',dest,jid,url))
        d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),jid))
        if blocked:
            from dedicated import REASONS
            self.change(d,j,'paused',REASONS[code]+' khi phân giải link rút gọn')
        return not blocked

    def next_item(self,d,j):
        jid=j['id']
        cfg=json.loads(j['config'])
        if d.execute('SELECT 1 FROM x_dispatch WHERE job=?',(jid,)).fetchone():return {'busy':True}
        r=d.execute("""SELECT t.id,t.url,q.source,q.fresh FROM tickets t JOIN queue q ON t.id=q.ticket
            WHERE q.job=? AND q.result IS NULL AND t.archived=0
            ORDER BY q.fresh DESC,CASE WHEN q.fresh=0 AND ?='find' THEN t.checked END,
            t.posted='',t.posted,t.id LIMIT 1""",(jid,j['mode'])).fetchone()
        if cfg.get('resolveX') and (not r or not r['fresh']):
            short=d.execute("""SELECT url,dest FROM x_short WHERE job=? AND outcome IS NULL
                ORDER BY rowid LIMIT 1""",(jid,)).fetchone()
            if short:
                claim=uuid.uuid4().hex
                d.execute('INSERT INTO x_dispatch(job,claim,short) VALUES(?,?,?)',(jid,claim,short['url']))
                return dict(resolve=True,claim=claim,**short)
        if not r:return {}
        task=dict(id=r['id'],url=r['url'])
        if cfg.get('resolveX') and r['source'] in ('X',*DATED_FEEDS):
            task['claim']=uuid.uuid4().hex
            d.execute('INSERT INTO x_dispatch(job,claim,ticket) VALUES(?,?,?)',(jid,task['claim'],r['id']))
        return task

    def result(self,d,j,m):
        jid=j['id']
        tid=int(m['id'])
        row=d.execute("SELECT t.*,q.fresh,q.source AS queued_source FROM tickets t JOIN queue q ON t.id=q.ticket WHERE t.id=? AND q.job=? AND q.result IS NULL",(tid,jid)).fetchone()
        if not row:return
        if row['archived']:
            d.execute("UPDATE queue SET result='archived' WHERE job=? AND ticket=?",(jid,tid))
            return
        # A challenge or rate limit is not a verdict. Leave the pending item,
        # aliases and the last completed check intact, even after a redirect.
        if m.get('throttle') is True:
            reason=safe(m.get('reason')) or 'Cần xác minh'
            self.event(d,'check',reason,tid)
            self.change(d,j,'paused',reason)
            return
        dest=self.clean(m.get('dest'))
        state=m.get('state')
        reason=safe(m.get('reason'))
        if state not in STATES[1:] or state=='other':state='unknown'
        if dest and dest!=row['url'] and dest.startswith('https://claude.ai/'):
            other=self.find(d,dest)
            if row['url'].startswith('https://claude.ai/'):
                state,reason='unknown','Chuyển sang mã vé khác'
            elif other and other['id']!=tid:
                target=other['id']
                if j['mode']=='find' and row['fresh']:
                    progress=json.loads(j['progress'])
                    counters=progress.setdefault('inventory',{}).setdefault(row['source'],{})
                    key='mergedArchived' if other['archived'] else 'merged'
                    counters[key]=counters.get(key,0)+1
                    d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),jid))
                d.execute("UPDATE aliases SET ticket=? WHERE ticket=?",(target,tid))
                d.execute("DELETE FROM tickets WHERE id=?",(tid,))
                d.execute("DELETE FROM queue WHERE ticket=? AND job=?",(tid,jid))
                d.execute("DELETE FROM x_origin WHERE ticket=? AND job=?",(tid,jid))
                d.execute("DELETE FROM x_attribution WHERE ticket=? AND job=?",(tid,jid))
                strict=j['mode']=='find' and row['queued_source']=='X' and not json.loads(j['config']).get('recheckX',True)
                if strict and not other['archived']:
                    self.event(d,'merge','Bỏ qua đích đã có trong kho',target)
                    return
                if other['archived']:
                    self.event(d,'merge','Bỏ qua link trỏ đến vé đã lưu trữ',target)
                    return
                source=row['queued_source'] if j['mode']=='find' else other['source']
                d.execute("INSERT OR IGNORE INTO queue(job,ticket,source,fresh) VALUES(?,?,?,0)",(jid,target,source))
                if j['mode']=='find' and d.execute("SELECT 1 FROM queue WHERE job=? AND ticket=? AND result IS NOT NULL",(jid,target)).fetchone():
                    return
                tid=target
            else:
                d.execute("UPDATE tickets SET url=? WHERE id=?",(dest,tid))
                d.execute("INSERT OR IGNORE INTO aliases VALUES(?,?)",(dest,tid))
        canonical=d.execute("SELECT url FROM tickets WHERE id=?",(tid,)).fetchone()[0]
        signal=m.get('signal')
        if signal not in SIGNALS:signal='unseen'
        if signal!='unseen' and (dest!=canonical or not canonical.startswith('https://claude.ai/referral/')):
            signal='conflict'
        state,reason=reconcile(state,reason,signal)
        if state=='ok' and not canonical.startswith('https://claude.ai/'):state='unknown'
        fresh_x=row['fresh'] and row['queued_source']=='X' and tid==row['id']
        cfg=json.loads(j['config'])
        if state=='ok' and (fresh_x or row['queued_source'] in DATED_FEEDS or cfg.get('goal')) and cfg.get('resolveX'):
            if dest!=canonical or reason!='Claude báo đã áp dụng':
                state,reason='unknown','Chưa xác nhận thông báo áp dụng cho đúng đích'
        checked=clock()
        d.execute("UPDATE tickets SET checked=?,state=?,reason=? WHERE id=?",(checked,state,reason,tid))
        d.execute("UPDATE queue SET result=? WHERE job=? AND ticket=?",(state,jid,tid))
        progress=json.loads(j['progress'])
        counts=progress.setdefault('referralSignals',{})
        counts[signal]=counts.get(signal,0)+1
        if state=='ok' and row['fresh'] and (fresh_x or row['queued_source'] in DATED_FEEDS) and reason=='Claude báo đã áp dụng':
            if fresh_x:progress.setdefault('xApplied',[]).append(dict(ticket=tid,checked=checked))
            else:progress.setdefault('feedApplied',[]).append(dict(ticket=tid,checked=checked,source=row['queued_source']))
        d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),jid))
        self.event(d,'check',reason,tid)
        if state=='ok' and row['fresh'] and cfg.get('goal'):
            self.finish_goal(d,j,cfg['goal'])
    def finish_goal(self,d,j,goal):
        # Same write transaction as the verdict. Never start an extra check after the goal.
        n=d.execute("""SELECT count(*) FROM queue q JOIN tickets t ON q.ticket=t.id
            WHERE q.job=? AND q.fresh=1 AND q.result='ok' AND t.state='ok' AND t.archived=0
            AND t.reason='Claude báo đã áp dụng' AND t.checked BETWEEN ? AND ?""",
            (j['id'],j['started'],j['deadline'])).fetchone()[0]
        if n>=goal:self.change(d,j,'done',f'Đủ {goal} vé mới đã áp dụng')
    def request(self,m):
        # HTTPS can be slow. Release SQLite before resolving, then recheck
        # the job, deadline, ownership and inventory in a new transaction.
        while True:
            task=self.transaction(m)
            if m['cmd']!='next' or not task.get('resolve'):return task
            from dedicated import destination
            dest,code=(task['dest'],None) if task['dest'] else destination(task['url'],self.clean)
            if self.transaction(dict(cmd='resolved',job=m['job'],claim=task['claim'],
                                     url=task['url'],dest=dest,code=code)) is not True:
                return {'inactive':True}

    def transaction(self,m):
        with closing(self.connect()) as d:
            d.execute('BEGIN IMMEDIATE')
            ans=self.execute(d,m)
            d.commit()
            return ans
    def execute(self,d,m):
        action=m['cmd']
        now=clock()
        j=self.job(d)
        if j and j['status']=='running':
            # Background Chrome timers have arrived just over 60s apart.
            # Keep the ordinary disconnect guard for checks and other sources.
            background=(j['mode']=='find' and now-j['updated']>60000 and
                        (json.loads(j['config']).get('webOnly') or
                         json.loads(j['progress']).get('sources',{}).get('X',{}).get('background')))
            if now-j['updated']>(BACKGROUND_GRACE_MS if background else 60000):
                self.change(d,j,'paused','Mất kết nối Chrome, giữ hàng đợi',j['updated'])
            elif j['deadline'] and now>=j['deadline']:
                self.change(d,j,'done','Đủ thời gian',j['deadline'])
            j=self.job(d)
        live=j and j['status'] in ('running','paused')
        if action=='bootstrap':
            self.legacy_reports(d)
            if not d.execute("SELECT 1 FROM meta WHERE key='v2'").fetchone():
                from inventory import links
                for v in m.get('items',[]):self.add(d,v,True)
                for url in links(self.downloads):self.add(d,{'url':url,'from':'File TXT'})
                d.execute("INSERT INTO meta VALUES('v2','1')")
                self.event(d,'import','Đã nhập dữ liệu phiên V2')
            return {'count':d.execute("SELECT count(*) FROM tickets").fetchone()[0]}
        if action=='publicFeed':
            if (not j or j['id']!=m.get('job') or j['status']!='running'
                    or not json.loads(j['config']).get('fieldTest')):return {'inactive':True}
            cfg=json.loads(j['config'])
            source=m.get('source')
            if source not in DATED_FEEDS:raise ValueError('Nguồn không hỗ trợ')
            progress=json.loads(j['progress'])
            months=cfg['months']
            if 'webMonths' in m:
                months=m['webMonths']
                if not cfg.get('webOnly') or type(months) is not int or not 1<=months<=12:
                    raise ValueError('Khoảng ngày chỉ dành cho nguồn web trong phiên web riêng.')
                windows=progress.setdefault('webWindows',{})
                windows.setdefault(str(months),now)
            cutoff=x_cutoff(j['started'],months)
            stats=progress.setdefault('feeds',{}).setdefault(source,{})
            for v in m['items']:
                posted=date_of(v.get('date'))
                url=self.clean(v.get('url'))
                if not posted or posted>cutoff:key='ineligible'
                elif not url or not url.startswith('https://claude.ai/'):key='invalid'
                elif old:=self.find(d,url):key='archived' if old['archived'] else 'known'
                else:
                    tid,_=self.add(d,{'url':url,'from':source,'date':posted})
                    self.enqueue(d,j,cfg,tid,True,False,None,None)
                    key='added'
                stats[key]=stats.get(key,0)+1
            d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),j['id']))
            return stats
        if action in ('import','discover'):
            discovery=action=='discover'
            if discovery and (not j or j['mode']!='find' or j['id']!=m.get('job') or j['status']!='running'):return {'added':0,'inactive':True}
            n=0
            progress=json.loads(j['progress']) if discovery else None
            agent=discovery and m.get('origin')=='agent'
            filtered=0
            if discovery:
                cfg=json.loads(j['config'])
                cutoff=x_cutoff(j['started'],cfg['months'] or 3)
            if agent:
                if 'X' not in cfg['sources'] or progress.get('sources',{}).get('X',{}).get('blocked'):
                    return {'added':0,'inactive':True}
                if m.get('term')=='trial' and not cfg.get('includeTrial'):
                    return {'added':0,'trialDisabled':True}
            for v in m.get('items',[]):
                from_x=discovery and v.get('from')=='X'
                if agent or from_x:
                    posted=date_of(v.get('date'))
                    if not posted or posted>cutoff or not from_x or 'X' not in cfg['sources']:
                        filtered+=1
                        if from_x and not agent:
                            rejected=progress.setdefault('inventory',{}).setdefault('X',{})
                            rejected['ineligible']=rejected.get('ineligible',0)+1
                        continue
                stats=None
                if discovery and v.get('from') in KINDS:
                    stats=progress.setdefault('inventory',{}).setdefault(v['from'],{})
                    if v['from']=='X':
                        inputs=progress.setdefault('xInputs',{})
                        origin='panel' if isinstance(m.get('xStats'),dict) else 'agent' if agent else 'unmarked'
                        inputs[origin]=inputs.get(origin,0)+1
                if from_x:
                    url=self.clean(v.get('url'))
                    old=self.find(d,url)
                    if old and not cfg.get('recheckX',True):
                        key='archived' if old['archived'] else 'known'
                        stats[key]=stats.get(key,0)+1
                        continue
                    if cfg.get('resolveX') and url and not old and not url.startswith('https://claude.ai/'):
                        inserted=d.execute("""INSERT OR IGNORE INTO x_short(job,url,posted,term,round_id)
                            VALUES(?,?,?,?,?)""",(j['id'],url,posted,m.get('term'),m.get('roundId'))).rowcount
                        key='awaiting' if inserted else 'repeatedShort'
                        stats[key]=stats.get(key,0)+1
                        continue
                tid,created=self.add(d,v,stats=stats)
                if not tid:continue
                n+=int(created)
                if discovery:
                    self.enqueue(d,j,cfg,tid,created,from_x,m.get('term'),m.get('roundId'))
            if discovery:
                # Keep the accepted batch and its reader counters in one transaction.
                x=m.get('xStats')
                if isinstance(x,dict):
                    source=progress.setdefault('sources',{}).setdefault('X',{})
                    for key in ('blocks','filtered','repeated','candidates','excluded'):
                        if type(x.get(key)) is int and x[key]>=0:source[key]=x[key]
                d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),j['id']))
            elif n:self.event(d,'import',f'Đã nhập {n} link mới')
            return {'added':n,'filtered':filtered} if agent else {'added':n}
        if action=='theme':
            theme=m.get('value')
            if theme not in ('dark','light'):raise ValueError('Giao diện không hợp lệ.')
            d.execute("INSERT INTO meta(key,value) VALUES('theme',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(theme,))
            return {'theme':theme}
        if action=='list':
            where=['archived=?'];args=[int(bool(m.get('archive')))]
            if m.get('state') in STATES:where.append('state=?');args.append(m['state'])
            if m.get('state')=='todo':where.append("state IN ('pending','login','unknown')")
            if m.get('source') in (*KINDS,*DATED_FEEDS):where.append('source=?');args.append(m['source'])
            if m.get('query'):
                q=m['query'].strip()[:180]
                where.append("(instr(lower(url),lower(?))>0 OR cast(id as text)=?)");args.extend([q,q.lstrip('#').lstrip('0')])
            clause=' AND '.join(where)
            total=d.execute("SELECT count(*) FROM tickets WHERE "+clause,args).fetchone()[0]
            rows=d.execute("SELECT * FROM tickets WHERE "+clause+" ORDER BY max(added,checked) DESC,id DESC LIMIT 50 OFFSET ?",(*args,max(0,int(m.get('offset',0))))).fetchall()
            count={r[0]:r[1] for r in d.execute("SELECT CASE WHEN archived THEN 'archive' ELSE state END, count(*) FROM tickets GROUP BY 1")}
            theme=d.execute("SELECT value FROM meta WHERE key='theme'").fetchone()
            return {'items':[dict(x) for x in rows],'total':total,'counts':count,'job':self.describe(d,j),
                    'findEngine':self.find_engine(d),
                    'theme':theme[0] if theme else 'light'}
        if action=='archive':
            ids=list(dict.fromkeys(int(x) for x in m['ids']))
            flag=int(bool(m['value']))
            changed=[]
            for tid in ids:
                if d.execute('UPDATE tickets SET archived=? WHERE id=? AND archived<>?',(flag,tid,flag)).rowcount:
                    changed.append(tid)
                    if flag and live:d.execute("UPDATE queue SET result='archived' WHERE ticket=? AND job=? AND result IS NULL",(tid,j['id']))
                    if flag and live:d.execute("DELETE FROM x_dispatch WHERE job=? AND ticket=?",(j['id'],tid))
                    self.event(d,'archive','Gỡ khỏi kho' if flag else 'Khôi phục',tid)
            return {'ids':changed}
        if action=='history':
            stats=d.execute("""SELECT source, CASE WHEN posted='' THEN 'unknown'
                WHEN julianday('now','localtime')-julianday(posted)<31 THEN 'month'
                WHEN julianday('now','localtime')-julianday(posted)<183 THEN 'half'
                ELSE 'older' END age, count(*) n,sum(state='ok') ok FROM tickets WHERE archived=0 GROUP BY 1,2""")
            return {'events':[dict(r) for r in d.execute("SELECT * FROM events ORDER BY at DESC,id DESC LIMIT 80")],
                    'stats':[dict(r) for r in stats],
                    'jobs':[self.describe(d,r) for r in d.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 20')]}
        if action=='export':
            rows=d.execute("SELECT url FROM tickets WHERE archived=0 AND state='ok' ORDER BY id")
            urls=[x[0] for x in rows]
            name='Ve-Claude-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.txt'
            atomic(self.downloads/name,''.join(u+'\n' for u in urls))
            return {'name':name,'count':len(urls)}
        if action=='start':
            if live:raise ValueError('Đang có một phiên khác.')
            self.start(d,m)
            return self.describe(d,self.job(d))
        if action=='status':return self.describe(d,j)
        if action=='pulse':
            heartbeat=d.execute("""INSERT INTO meta VALUES ('worker',?) ON CONFLICT(key)
                         DO UPDATE SET value=excluded.value WHERE ?-CAST(meta.value AS INTEGER)>=2500""",(now,now))
            if heartbeat.rowcount:
                d.execute("""INSERT INTO meta VALUES ('worker_pid',?) ON CONFLICT(key)
                    DO UPDATE SET value=excluded.value WHERE meta.value<>excluded.value""",(os.getpid(),))
            if live and j['status']=='running':
                if m.get('takeover') is True:
                    # A new panel has acquired the exclusive Chrome worker lock.
                    d.execute('DELETE FROM x_dispatch WHERE job=?',(j['id'],))
                if m.get('job')==j['id'] and 'progress' in m:
                    progress=json.loads(j['progress'])
                    prior=progress.get('sources',{})
                    progress.update({k:v for k,v in m['progress'].items() if k in ('sources','cursor','current')})
                    for name,s in progress.get('sources',{}).items():
                        if s.get('status')!=prior.get(name,{}).get('status'):
                            self.event(d,'source',name+' · '+safe(s.get('status')))
                    d.execute("UPDATE jobs SET updated=?,progress=? WHERE id=?",(now,encode(progress),j['id']))
                else:d.execute("UPDATE jobs SET updated=? WHERE id=?",(now,j['id']))
                if j['mode']!='find' and not d.execute("SELECT 1 FROM queue WHERE job=? AND result IS NULL",(j['id'],)).fetchone():
                    self.change(d,j,'done','Đã kiểm tra hết hàng đợi')
            current=self.job(d)
            if not current or current['status']!='running':return None
            if m.get('job')==current['id']:
                reply={'id':current['id'],'status':'running'}
                rid=m.get('yieldRound')
                if type(rid) is int and rid>=0:
                    reply['yieldRound']=rid
                    reply['added']=self.per_round(d,current['id']).get(str(rid),{}).get('added',0)
                    reply['awaiting']=d.execute("""SELECT count(*) FROM x_short
                        WHERE job=? AND round_id=? AND outcome IS NULL""",(current['id'],rid)).fetchone()[0]
                return reply
            return self.describe(d,current,True)
        if not live or m.get('job')!=j['id']:return {'inactive':True}
        if action=='collector':
            if j['status']!='running' or not json.loads(j['config']).get('fieldTest'):return {'inactive':True}
            saved=json.loads(j['progress'])
            if m.get('ended'):saved.pop('collectorAt',None)
            else:saved['collectorAt']=now
            d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(saved),j['id']))
            return {'running':True}
        if action=='goal':
            cfg=json.loads(j['config'])
            if j['status']!='running' or not cfg.get('fieldTest'):return {'inactive':True}
            goal=m.get('goal')
            if type(goal) is not int or goal<=0:raise ValueError('Mục tiêu phải là số nguyên dương.')
            cfg['goal']=goal
            d.execute('UPDATE jobs SET config=? WHERE id=?',(encode(cfg),j['id']))
            self.finish_goal(d,j,goal)
            return {'goal':goal}
        if action=='partnerPulse':
            cfg=json.loads(j['config'])
            if j['status']!='running' or not cfg.get('fieldTest') or 'X' not in cfg['sources']:return None
            progress=json.loads(j['progress'])
            if progress.get('sources',{}).get('X',{}).get('blocked'):return None
            if progress.get('partner',{}).get('ended'):return None
            if not isinstance(m.get('source'),dict):
                init=self.describe(d,j,True)
                init['config'].update(sources=['X'],partner=True)
                init['progress']={}
                return init
            data=m['source']
            progress['partner']=dict(data,updated=now,ended=bool(m.get('ended')))
            d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),j['id']))
            if data.get('blocked'):
                self.change(d,j,'paused',data.get('status') or 'X yêu cầu xác minh trên hồ sơ phụ')
                return None
            return {'id':j['id'],'status':'running'}
        if action=='seenX':
            cfg=json.loads(j['config'])
            if j['status']!='running' or 'X' not in cfg.get('sources',[]):return {'inactive':True}
            cutoff=x_cutoff(j['started'],cfg['months'] or 3)
            previous=0
            for v in m.get('posts',[]):
                pid=str(v.get('id',''))
                posted=date_of(v.get('date'))
                if not re.fullmatch('[0-9]{1,22}',pid) or not posted or posted>cutoff:continue
                old=d.execute('SELECT last_job FROM x_seen WHERE post=?',(pid,)).fetchone()
                if old and old[0]!=j['id']:previous+=1
                d.execute("""INSERT INTO x_seen VALUES(?,?,?,?,?) ON CONFLICT(post) DO UPDATE SET
                    last_job=excluded.last_job,seen_in_thread=max(seen_in_thread,excluded.seen_in_thread)""",
                    (pid,j['id'],j['id'],int(m.get('child') is True),posted))
            return {'previous':previous}
        if action=='control':
            k=m['action']
            if k=='stop':self.change(d,j,'done','Người dùng dừng')
            elif k=='pause' and j['status']=='running':self.change(d,j,'paused',m.get('reason') or 'Người dùng tạm dừng')
            elif k=='resume' and j['status']=='paused':
                engine=m.get('engine')
                if engine is not None:
                    self.set_paused_engine(d,j,engine)
                self.change(d,j,'running','Tiếp tục')
            elif k=='fail':
                saved=json.loads(j['progress'])
                if saved.get('collectorAt') and now-saved['collectorAt']<BACKGROUND_GRACE_MS:
                    return {'busy':True}
                if json.loads(j['config']).get('fieldTest') and d.execute(
                        "SELECT 1 FROM queue WHERE job=? AND result IS NULL",(j['id'],)).fetchone():
                    return {'busy':True}
                partner=saved.get('partner',{})
                if (partner and not partner.get('ended') and now-partner.get('updated',0)<BACKGROUND_GRACE_MS
                    and not m.get('sources',{}).get('X',{}).get('blocked')):
                    return {'busy':True}
                if isinstance(m.get('sources'),dict):
                    summary=saved
                    summary.update(sources=m['sources'],current=None)
                    d.execute("UPDATE jobs SET progress=? WHERE id=?",(encode(summary),j['id']))
                reason=m.get('reason') or 'Lỗi phiên'
                if json.loads(j['config']).get('webOnly'):
                    reason='Mất tín hiệu bộ đọc web' if saved.get('collectorAt') else 'Đã xử lý xong nguồn web'
                self.change(d,j,'done',reason)
            return self.describe(d,self.job(d))
        if action=='resolved':return self.resolved(d,j,m)
        if action=='next':
            return self.next_item(d,j) if j['status']=='running' else {'inactive':True}
        if action=='launch' and j['status']=='running':
            return bool(d.execute("""UPDATE x_dispatch SET launched=1
                WHERE job=? AND ticket=? AND claim=? AND launched=0 AND EXISTS (
                    SELECT 1 FROM tickets t JOIN queue q ON q.ticket=t.id
                    WHERE q.job=? AND t.id=? AND t.url=? AND t.archived=0 AND q.result IS NULL)""",
                (j['id'],m['id'],m['claim'],j['id'],m['id'],m['url'])).rowcount)
        if action=='result' and j['status']=='running':
            if m.get('claim') and not d.execute("SELECT 1 FROM x_dispatch WHERE job=? AND ticket=? AND claim=? AND launched=1",
                    (j['id'],m['id'],m['claim'])).fetchone():return {'inactive':True}
            d.execute("DELETE FROM x_dispatch WHERE job=? AND ticket=?",(j['id'],m['id']))
            self.result(d,j,m)
            return {'saved':True}
        return {}
