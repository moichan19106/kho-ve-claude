"""Single source of truth for the Windows client and Chrome. No HTTP server."""
import hashlib, json, os, re, sqlite3, time, tempfile
from contextlib import closing
from calendar import monthrange

from datetime import datetime,date
from pathlib import Path

BASE=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'ClaudeInviteCheck'/'Standalone'
KINDS=('X','Facebook','Reddit')
STATES=('pending','ok','dead','login','unknown','broken')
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
CREATE TABLE IF NOT EXISTS job_checks(job INTEGER,ticket INTEGER,checked INTEGER,result TEXT,
 PRIMARY KEY(job,ticket));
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
            from collection import prepare
            prepare(db)
    def connect(self):
        db=sqlite3.connect(self.path,timeout=8)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def event(self,d,kind,detail,tid=None):
        d.execute('INSERT INTO events(at,kind,ticket,detail) VALUES(?,?,?,?)',(clock(),kind,tid,safe(detail)))
    def find(self,d,url):
        return d.execute("SELECT t.* FROM tickets t JOIN aliases a ON a.ticket=t.id WHERE a.url=?",(url,)).fetchone()
    def seen_in_v3(self,d,tid):
        path=self.root.parent/'V3'/'tickets.sqlite3'
        if not path.is_file():
            return False
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as previous:
            return any(previous.execute('SELECT 1 FROM aliases WHERE url=?',(link,)).fetchone()
                       for link, in d.execute('SELECT url FROM aliases WHERE ticket=?',(tid,)))
    def add(self,d,v,legacy=False,stats=None):
        url=self.clean(v.get('url'))
        if not url:
            if stats is not None:stats['invalid']=stats.get('invalid',0)+1
            return None,False
        source=v.get('from','Nhập tay')
        if source not in (*KINDS,'File X','File TXT','Đã dán','V2','Nhập tay'):source='Nhập tay'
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
    def reader_status(status,x):
        text=safe(x.get('status'))
        if status!='running' and text.startswith('Đang đọc X'):
            return 'Đã dừng đọc X' if status=='done' else 'Đã tạm dừng đọc X'
        return text
    def describe(self,d,j,full=False):
        if not j:return None
        a=dict(j)
        for k in ['config','progress']:a[k]=json.loads(a[k])
        if not full:a['progress'].pop('cursor',None)
        x=a['progress'].get('sources',{}).get('X')
        if x and a['config'].get('engine')=='standalone':
            x['status']=self.reader_status(a['status'],x)
        a['counts']=self.counts(d,a['id'])
        if a['mode']=='find':
            a['keywords']=[dict(r) for r in d.execute("""SELECT term,count(*) added,
                sum(CASE WHEN q.result='ok' THEN 1 ELSE 0 END) ok
                FROM x_origin x JOIN queue q USING(job,ticket)
                WHERE x.job=? AND q.fresh=1 GROUP BY term""",(a['id'],))]
        a['elapsed']=a['progress'].get('spent',0)
        if j['status']=='running':
            a['elapsed']+=max(0,clock()-a['progress'].get('since',j['started']))
        return a
    def change(self,d,j,status,reason,at=None):
        now=clock() if at is None else at
        left=j['remaining']
        if j['status']=='running' and j['deadline']:left=max(0,j['deadline']-now)
        deadline=now+left if status=='running' and left else 0
        p=json.loads(d.execute("SELECT progress FROM jobs WHERE id=?",(j['id'],)).fetchone()[0])
        if j['status']=='running':
            p['spent']=p.get('spent',0)+max(0,now-p.get('since',j['started']))
        p['since']=now
        p['current']=None
        if status=='running':
            p['generation']=p.get('generation',0)+1
            p.pop('verificationDeferred',None)
        d.execute("UPDATE jobs SET progress=? WHERE id=?",(encode(p),j['id']))
        d.execute('UPDATE jobs SET status=?,reason=?,updated=?,deadline=?,remaining=? WHERE id=?',
            (status,safe(reason),now,deadline,left,j['id']))
        self.event(d,'run',f"#{j['id']} · {reason}")
        if status in ('done','paused'):
            try:
                atomic(self.root/'latest.json',encode(self.describe(d,self.job(d))))
            except OSError:
                self.event(d,'error','Không lưu được báo cáo JSON, xem Lịch sử trong ứng dụng')
    def start(self,d,m):
        now=clock()
        mode=m.get('mode')
        if mode not in ('find','review','single'):raise ValueError('Tác vụ không hợp lệ')
        cfg={'engine':'standalone'}
        duration=0
        if mode=='find':
            cfg['sources']=['X']
            cfg['months']=max(0,min(12,int(m.get('months',3))))
            cfg['untilFirst']=m.get('untilFirst') is True
            cfg['minutes']=0 if cfg['untilFirst'] else max(1,min(240,int(m.get('minutes',30))))
            duration=cfg['minutes']*60000
            cfg['unknownDates']=bool(m.get('unknownDates',True))
            cfg['more']=bool(m.get('more',True))
            cfg['wide']=bool(m.get('wide',False))
            cfg['includeTrial']=bool(m.get('includeTrial',False))
            cfg['threads']=bool(m.get('threads',True))
            cfg['light']=bool(m.get('light',True))
        else:cfg['scope']=m.get('scope','live')
        jid=d.execute("""INSERT INTO jobs(mode,status,started,updated,deadline,remaining,reason,config,progress)
            VALUES(?,'running',?,?,?,?,?,?,?)""",(mode,now,now,now+duration if duration else 0,duration,'Bắt đầu',encode(cfg),'{}')).lastrowid
        if mode!='find':
            cond,params='1',()
            if mode=='single':cond,params='id=?',(int(m['id']),)
            elif cfg['scope']=='live':cond="state NOT IN ('dead','broken')"
            elif cfg['scope']=='ok':cond="state='ok'"
            elif cfg['scope']=='queued':cond="state='pending'"
            elif cfg['scope']=='pending':cond="state IN ('pending','unknown','login')"
            elif cfg['scope']!='all':raise ValueError('Phạm vi không hợp lệ.')
            d.execute("INSERT INTO queue(job,ticket,source,fresh) SELECT ?,id,source,0 FROM tickets WHERE archived=0 AND "+cond,(jid,*params))
            if not d.execute("SELECT 1 FROM queue WHERE job=?",(jid,)).fetchone():raise ValueError('Không có vé trong phạm vi này.')
        self.event(d,'run',f"#{jid} · Bắt đầu "+('tìm vé' if mode=='find' else 'kiểm tra'))
    def result(self,d,j,m):
        jid=j['id']
        tid=int(m['id'])
        row=d.execute("SELECT t.*,q.fresh FROM tickets t JOIN queue q ON t.id=q.ticket WHERE t.id=? AND q.job=? AND q.result IS NULL",(tid,jid)).fetchone()
        if not row:return
        if row['archived']:
            d.execute("UPDATE queue SET result='archived' WHERE job=? AND ticket=?",(jid,tid))
            return
        dest=self.clean(m.get('dest'))
        state=m.get('state')
        if state not in STATES[1:]:state='unknown'
        if dest and dest!=row['url'] and dest.startswith('https://claude.ai/'):
            other=self.find(d,dest)
            if row['url'].startswith('https://claude.ai/'):
                state='unknown'
            elif other and other['id']!=tid:
                target=other['id']
                # An older pending alias has already counted as known on ingestion.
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
                if other['archived']:
                    self.event(d,'merge','Bỏ qua link trỏ đến vé đã lưu trữ',target)
                    return
                if m.get('merged'):
                    self.event(d,'merge','Đã gộp bí danh vào vé có sẵn',target)
                    return
                d.execute("INSERT OR IGNORE INTO queue(job,ticket,source,fresh) VALUES(?,?,?,0)",(jid,target,other['source']))
                tid=target
            else:
                d.execute("UPDATE tickets SET url=? WHERE id=?",(dest,tid))
                d.execute("INSERT OR IGNORE INTO aliases VALUES(?,?)",(dest,tid))
        canonical=d.execute("SELECT url FROM tickets WHERE id=?",(tid,)).fetchone()[0]
        if state=='ok' and not canonical.startswith('https://claude.ai/'):state='unknown'
        reason=safe(m.get('reason'))
        checked=clock()
        # A failed recheck is recorded for this job. It cannot revive a confirmed expired link.
        if state in ('unknown','login') and d.execute("SELECT state FROM tickets WHERE id=?",(tid,)).fetchone()[0]=='dead':
            self.event(d,'check','Chưa xác nhận lại được, giữ kết quả không khả dụng trước đó',tid)
        else:
            d.execute("UPDATE tickets SET checked=?,state=?,reason=? WHERE id=?",(checked,state,reason,tid))
        d.execute("UPDATE queue SET result=? WHERE job=? AND ticket=?",(state,jid,tid))
        d.execute("INSERT OR REPLACE INTO job_checks VALUES(?,?,?,?)",(jid,tid,checked,state))
        self.event(d,'check',reason,tid)
        if m.get('rejectedDocument'):
            self.event(d,'check','Đã chặn tài liệu phụ · xác nhận đúng trang và mã vé sau khi tải',tid)
        if (state=='ok' and j['mode']=='find' and json.loads(j['config']).get('untilFirst')
                and d.execute("""SELECT 1 FROM queue q JOIN job_checks c USING(job,ticket)
                    WHERE q.job=? AND q.ticket=? AND q.source='X' AND q.fresh=1
                    AND q.result='ok' AND c.result='ok'""",(jid,tid)).fetchone()):
            if self.seen_in_v3(d,tid):
                d.execute('UPDATE queue SET fresh=0 WHERE job=? AND ticket=?',(jid,tid))
                p=json.loads(self.job(d)['progress'])
                inventory=p.setdefault('inventory',{}).setdefault('X',{})
                inventory['known']=inventory.get('known',0)+1
                d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(p),jid))
                self.event(d,'check','Đã có trong V3 · Không tính là vé mới',tid)
                return False
            self.change(d,j,'done',f'Đã xác nhận vé mới #{tid} · Claude Pro 7 ngày')
            return True
    def request(self,m):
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
            if now-j['updated']>60000:
                self.change(d,j,'paused','Mất tín hiệu tiến trình riêng, giữ hàng đợi',j['updated'])
            elif j['deadline'] and now>=j['deadline']:
                self.change(d,j,'done','Đủ thời gian',j['deadline'])
            j=self.job(d)
        live=j and j['status'] in ('running','paused')
        if action in ('import','discover'):
            return self.ingest(d,j,m)
        if action=='batch':
            from collection import batch
            return batch(self,d,j,m)
        if action=='theme':
            theme=m.get('value')
            if theme not in ('dark','light'):raise ValueError('Giao diện không hợp lệ.')
            d.execute("INSERT INTO meta(key,value) VALUES('theme',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(theme,))
            return {'theme':theme}
        if action=='list':
            where=['archived=?'];args=[int(bool(m.get('archive')))]
            if m.get('state') in STATES:where.append('state=?');args.append(m['state'])
            if m.get('state')=='todo':where.append("state IN ('pending','login','unknown')")
            if m.get('source') in KINDS:where.append('source=?');args.append(m['source'])
            if m.get('query'):
                q=m['query'].strip()[:180]
                where.append("(instr(lower(url),lower(?))>0 OR cast(id as text)=?)");args.extend([q,q.lstrip('#').lstrip('0')])
            clause=' AND '.join(where)
            total=d.execute("SELECT count(*) FROM tickets WHERE "+clause,args).fetchone()[0]
            rows=d.execute("SELECT * FROM tickets WHERE "+clause+" ORDER BY max(added,checked) DESC,id DESC LIMIT 50 OFFSET ?",(*args,max(0,int(m.get('offset',0))))).fetchall()
            count={r[0]:r[1] for r in d.execute("SELECT CASE WHEN archived THEN 'archive' ELSE state END, count(*) FROM tickets GROUP BY 1")}
            theme=d.execute("SELECT value FROM meta WHERE key='theme'").fetchone()
            return {'items':[dict(x) for x in rows],'total':total,'counts':count,'job':self.describe(d,j),
                    'theme':theme[0] if theme else 'light'}
        if action=='archive':
            ids=list(dict.fromkeys(int(x) for x in m['ids']))
            flag=int(bool(m['value']))
            changed=[]
            for tid in ids:
                if d.execute('UPDATE tickets SET archived=? WHERE id=? AND archived<>?',(flag,tid,flag)).rowcount:
                    changed.append(tid)
                    if flag and live:d.execute("UPDATE queue SET result='archived' WHERE ticket=? AND job=? AND result IS NULL",(tid,j['id']))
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
        if action=='heartbeat':
            if not live or j['status']!='running' or j['id']!=m['job'] or json.loads(j['progress']).get('generation',0)!=m['generation']:return False
            d.execute('UPDATE jobs SET updated=? WHERE id=?',(now,j['id']))
            return True
        if not live or m.get('job')!=j['id']:return {'inactive':True}
        if 'generation' in m and (j['status']!='running' or json.loads(j['progress']).get('generation',0)!=m['generation']):return {'inactive':True}
        if action=='control':
            k=m['action']
            if k=='stop':self.change(d,j,'done','Người dùng dừng')
            elif k=='pause' and j['status']=='running':self.change(d,j,'paused',m.get('reason') or 'Người dùng tạm dừng')
            elif k=='resume' and j['status']=='paused':self.change(d,j,'running','Tiếp tục')
            elif k in ('finish','fail'):
                if isinstance(m.get('sources'),dict):
                    summary=json.loads(j['progress'])
                    summary.update(sources=m['sources'],current=None)
                    d.execute("UPDATE jobs SET progress=? WHERE id=?",(encode(summary),j['id']))
                self.change(d,j,'done',m.get('reason') or 'Lỗi phiên')
            return self.describe(d,self.job(d))
        if action=='trace' and j['status']=='running':
            d.execute("INSERT INTO x_actions(job,generation,turn,at,step,value) VALUES(?,?,?,?,?,?)",
                      (j['id'],m['generation'],m['turn'],now,m['step'],m['value']))
            return {'saved':True}
        if action=='progress' and j['status']=='running':
            p=json.loads(j['progress'])
            if 'current' in m:p['current']=m['current']
            if 'hold' in m:p.setdefault('holds',{}).update(m['hold'])
            if 'resource' in m:p.setdefault('holdResources',{}).update(m['resource'])
            if 'deferred' in m:p['verificationDeferred']=safe(m['deferred'])
            if 'source' in m:p.setdefault('sources',{}).setdefault('X',{}).update(m['source'])
            d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(p),j['id']))
            return {'saved':True}
        if action=='next' and j['status']=='running':
            from verifier import service
            exclude=set(m.get('exclude',[]))
            rows=d.execute("""SELECT t.id,t.url FROM tickets t JOIN queue q ON t.id=q.ticket WHERE q.job=? AND q.result IS NULL
                AND t.archived=0 ORDER BY t.posted='',t.posted,t.id""",(j['id'],))
            skipped=set(m.get('skipTickets',[]))
            return next((dict(r) for r in rows if r['id'] not in skipped and service(r["url"]) not in exclude),{})
        if action=='result' and j['status']=='running':
            # Access restrictions belong to the verifier. They are never ticket verdicts.
            if m.get('throttle') or m.get('hold'):
                return {'saved':False,'deferred':True}
            if self.result(d,j,m):
                return {'saved':True,'goal':True}
            return {'saved':True}
        return {}

    def ingest(self,d,j,m):
        action=m['cmd']
        discovery=action=='discover'
        if discovery and (not j or j['mode']!='find' or j['id']!=m.get('job') or j['status']!='running'):return {'added':0,'inactive':True}
        n=0
        progress=json.loads(j['progress']) if discovery else None
        agent=discovery and m.get('origin')=='agent'
        filtered=0
        if agent:
            cfg=json.loads(j['config'])
            if 'X' not in cfg['sources'] or progress.get('sources',{}).get('X',{}).get('blocked'):
                return {'added':0,'inactive':True}
            if m.get('term')=='trial' and not cfg.get('includeTrial'):
                return {'added':0,'trialDisabled':True}
            batch=encode([m['term'],m['items']]).encode('utf8')
            receipt='agent:'+hashlib.sha256(batch).hexdigest()
            if not d.execute("INSERT OR IGNORE INTO x_lots VALUES(?,?)",(j['id'],receipt)).rowcount:
                return {'added':0,'filtered':0,'duplicate':True}
            cutoff=x_cutoff(j['started'],cfg['months'])
        for v in m.get('items',[]):
            if agent:
                posted=date_of(v.get('date'))
                if (posted and cutoff and posted>cutoff) or (not posted and not cfg['unknownDates']):
                    filtered+=1
                    continue
            stats=None
            if discovery and v.get('from') in KINDS:
                stats=progress.setdefault('inventory',{}).setdefault(v['from'],{})
                if v['from']=='X':
                    inputs=progress.setdefault('xInputs',{})
                    origin='reader' if m.get('origin')=='reader' else 'agent' if agent else 'unmarked'
                    inputs[origin]=inputs.get(origin,0)+1
            tid,created=self.add(d,v,stats=stats)
            if not tid:continue
            if discovery and m.get('origin')=='reader' and (short:=self.clean(v.get('short'))):
                if short.startswith('https://t.co/') and v['url'].startswith('https://claude.ai/'):
                    d.execute('INSERT OR IGNORE INTO aliases VALUES(?,?)',(short,tid))
            n+=int(created)
            if discovery:
                if created and v.get('from')=='X' and m.get('term') in ('url','pass','trial'):
                    d.execute('INSERT OR IGNORE INTO x_origin VALUES(?,?,?)',(j['id'],tid,m['term']))
                d.execute("""INSERT OR IGNORE INTO queue(job,ticket,source,fresh)
                 SELECT ?,id,source,? FROM tickets WHERE id=? AND archived=0 AND (state='pending' OR ?=1)""",
                   (j['id'],int(created),tid,int(created)))
        if discovery:
            d.execute('UPDATE jobs SET progress=? WHERE id=?',(encode(progress),j['id']))
        elif n:self.event(d,'import',f'Đã nhập {n} link mới')
        return {'added':n,'filtered':filtered} if agent else {'added':n}
