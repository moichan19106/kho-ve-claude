"""Local agent commands. Output never includes invitation codes or source URLs."""
import argparse,json,sqlite3,sys
from contextlib import closing
from datetime import datetime
from host import clean
from store import BASE,Store,clock,date_of,safe
from desktop import Api
from workspace import initialize,holds,hold_details

def brief(path=BASE/'tickets.sqlite3'):
    """Read one snapshot without bootstrap, heartbeat or job state transitions."""
    if not path.is_file():return {'database':'Chưa tạo kho','holds':holds(path.parent)}
    now=clock()
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('BEGIN')
        counts=dict(db.execute("""SELECT CASE WHEN archived THEN 'archive' ELSE state END, count(*)
            FROM tickets GROUP BY 1"""))
        has_checks=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='job_checks'").fetchone()
        def summary(row):
            if not row:return None
            results=Store.counts(db,row['id'])
            p=json.loads(row['progress'])
            elapsed=p.get('spent',0)
            if row['status']=='running':elapsed+=max(0,row['updated']-p.get('since',row['started']))
            info=dict(id=row['id'],mode=row['mode'],status=row['status'],reason=safe(row['reason']),
                        updated=datetime.fromtimestamp(row['updated']/1000).astimezone().isoformat(timespec='seconds'),
                        elapsedAtUpdateMs=elapsed,results=results)
            # A later review changes tickets.checked. Only use evidence saved for this job.
            if has_checks and json.loads(row['config']).get('engine')=='standalone':
                info['applied']=[dict(id=tid,fresh=fresh,checked=datetime.fromtimestamp(at/1000)
                    .astimezone().isoformat(timespec='seconds')) for tid,fresh,at in db.execute(
                    """SELECT ticket,fresh,checked FROM job_checks c JOIN queue q USING(job,ticket)
                       WHERE job=? AND c.result='ok' AND q.result='ok' ORDER BY checked,ticket""",(row['id'],))]
                info['verificationHolds']=p.get('holds',{})
                info['holdResources']=p.get('holdResources',{})
                info['verificationDeferred']=p.get('verificationDeferred')
            return info
        latest=summary(db.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 1').fetchone())
        worker=db.execute("SELECT updated FROM jobs WHERE status='running' ORDER BY id DESC LIMIT 1").fetchone()
        recent=[]
        for row in db.execute("SELECT * FROM jobs WHERE mode='find' ORDER BY id DESC"):
            cfg=json.loads(row['config'])
            if 'X' not in cfg.get('sources',[]):continue
            j=summary(row)
            p=json.loads(row['progress'])
            x=p.get('sources',{}).get('X',{})
            inventory=p.get('inventory',{}).get('X')
            inputs=p.get('xInputs')
            fresh={r['state']:r['n'] for r in j.pop('results') if r['source']=='X' and r['fresh']}
            passed=x.get('candidates',0)-x.get('filtered',0)-x.get('repeated',0)
            gap=None
            if inventory is not None and 'candidates' in x:
                extra=sum(inputs.get(k,0) for k in ('agent','unmarked')) if inputs else 0
                gap=passed+extra-sum(fresh.values())-sum(inventory.get(k,0) for k in
                    ('known','archived','invalid','merged','mergedArchived'))
            j.update(minutes=cfg.get('minutes'),months=cfg.get('months'),freshX=fresh,untilFirst=cfg.get('untilFirst',False),
                     passed=passed if 'candidates' in x else None,inputs=inputs,inventory=inventory,gap=gap,
                     reader={k:x[k] for k in ('blocks','candidates','filtered','repeated','round','posts',
                         'newPosts','revisited','cached','partial','empty','failed','blocked',
                         'completeThreads','directReplies','nestedReplies','unknownReplies','expanded','http','evidence') if k in x},
                     readerStatus=Store.reader_status(row['status'],x),
                     errors=[safe(x[k]) for k in ('searchError','lastError') if x.get(k)])
            recent.append(j)
            if len(recent)==5:break
        return dict(holds=holds(path.parent),holdDetails=hold_details(path.parent),stock=counts,lastJob=latest,workerAgeMs=now-int(worker[0]) if worker else None,recentX=recent)

def add_x(db,job,term,stream):
    try:
        entries=json.load(stream)
    except ValueError:
        raise SystemExit('Cần mảng JSON trên stdin.')
    if not isinstance(entries,list) or not entries:raise SystemExit('Thiếu danh sách ứng viên.')
    items=[]
    for entry in entries:
        if not isinstance(entry,dict) or not clean(entry.get('url')) or (entry.get('date') and not date_of(entry['date'])):
            raise SystemExit('URL hoặc ngày không hợp lệ. Chưa nhập lô này.')
        items.append({'url':entry['url'],'date':date_of(entry.get('date')),'from':'X'})
    return db.request(dict(cmd='discover',job=job,term=term,items=items,origin='agent'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action')
    for k in ('brief','status','history','pause','resume','stop','profile','init','check-queued'):sub.add_parser(k)
    trace=sub.add_parser('trace',help='Các bước giao diện X của phiên, không kèm nội dung hay URL')
    trace.add_argument('job',type=int)
    resolve=sub.add_parser('resolved',help='Chỉ xác nhận khi nguồn đã được xử lý thủ công')
    resolve.add_argument('source',choices=['X','t.co','claude.ai','short'])
    resolve.add_argument('--confirmed',action='store_true',required=True)
    find=sub.add_parser('find-x',help='Bắt đầu một phiên tìm trực tiếp trên X')
    goal=find.add_mutually_exclusive_group(required=True)
    goal.add_argument('--minutes',type=int,choices=range(1,241),metavar='1..240')
    goal.add_argument('--until-first',action='store_true',help='Dừng ở vé mới đầu tiên đã xác nhận Claude Pro 7 ngày')
    find.add_argument('--months',type=int,default=3,choices=range(13),metavar='0..12')
    add=sub.add_parser('add-x',help='Gửi ứng viên X do agent tìm vào đúng phiên qua stdin')
    add.add_argument('job',type=int)
    add.add_argument('--term',choices=('url','pass','trial'),required=True)
    for k in ('archive','restore','check'):
        p=sub.add_parser(k)
        p.add_argument('id',type=int)
    args=parser.parse_args()
    if args.action=='brief':return brief()
    db=initialize()
    if args.action=='trace':
        with closing(db.connect()) as d:
            return [dict(row) for row in d.execute(
                "SELECT generation,turn,at,step,value FROM x_actions WHERE job=? ORDER BY id",(args.job,))]
    if args.action=='init':return brief(db.path)
    if args.action=='add-x':return add_x(db,args.job,args.term,sys.stdin)
    app=Api(db)
    def call(**payload):
        r=app.call(payload)
        if 'error' in r:raise SystemExit(r['error'])
        return r['data']
    cmd=args.action or 'status'
    if cmd=='profile':return call(cmd='profile')
    if cmd=='resolved':return call(cmd='resolved',source=args.source,confirmed=args.confirmed)
    if cmd=='find-x':
        return call(cmd='start',mode='find',sources=['X'],minutes=args.minutes,months=args.months,untilFirst=args.until_first)
    if cmd=='status':
        data=call(cmd='list')
        return {'holds':data['holds'],'counts':data['counts'],'total':data['total'],'job':data['job']}
    if cmd=='history':
        data=call(cmd='history')
        return {'stats':data['stats'],'jobs':data['jobs'][:5],'legacy':[e['detail'] for e in data['events'] if e['kind']=='v2']}
    if cmd in ('archive','restore'):
        return call(cmd='archive',ids=[args.id],value=cmd=='archive')
    if cmd=='check':
        return call(cmd='start',mode='single',id=args.id)
    if cmd=='check-queued':
        return call(cmd='start',mode='review',scope='queued')
    job=call(cmd='status')
    if not job or job['status']=='done':raise SystemExit('Không có phiên đang chạy hoặc tạm dừng.')
    return call(cmd='control',action=cmd,job=job['id'])

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(main(),ensure_ascii=False,indent=2))
