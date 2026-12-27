"""Local agent commands. Output never includes invitation codes or source URLs."""
import argparse,json,re,sqlite3,sys
from contextlib import closing
from datetime import datetime
from host import clean
from store import BASE,Store,clock,date_of,safe
from desktop import Api,open_extension_page

def last_network(x):
    """Summarize only the latest attempt per reader, without request data."""
    out={}
    for kind in ('search','thread'):
        entries=x.get('diagnostics',{}).get(kind,[])
        if not entries:continue
        entry=entries[-1]
        info={k:entry[k] for k in ('number','start','readyMs','firstMs','elapsedMs','blocks','hidden','loading','hasArticle','expected','replies')
              if type(entry.get(k)) in (int,bool)}
        info['http']={k:n for k,n in entry.get('http',{}).items() if type(n) is int and
                      re.fullmatch(r'(document|SearchTimeline|TweetDetail|TweetResultByRestId|UserByScreenName|UserByRestId|'
                                   r'HomeTimeline|Viewer|NotificationsTimeline|Bookmarks|SimilarPosts|TweetResultById|'
                                   r'graphql|badge|notifications|jot|api|other) ([0-9]{3}|ERR_[A-Z0-9_]+|failed)',k)}
        for key in ('result','error','limit'):
            if entry.get(key):info[key]=safe(entry[key])
        out[kind]=info
    return out

def brief(path=BASE/'tickets.sqlite3'):
    """Read one snapshot without bootstrap, heartbeat or job state transitions."""
    if not path.is_file():return {'database':'Chưa tạo kho'}
    now=clock()
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('BEGIN')
        counts=dict(db.execute("""SELECT CASE WHEN archived THEN 'archive' ELSE state END, count(*)
            FROM tickets GROUP BY 1"""))
        def summary(row):
            if not row:return None
            results=Store.counts(db,row['id'])
            p=json.loads(row['progress'])
            elapsed=p.get('spent',0)
            if row['status']=='running':elapsed+=max(0,row['updated']-p.get('since',row['started']))
            return dict(id=row['id'],mode=row['mode'],status=row['status'],reason=safe(row['reason']),
                        referralSignals=p.get('referralSignals'),
                        updated=datetime.fromtimestamp(row['updated']/1000).astimezone().isoformat(timespec='seconds'),
                        elapsedAtUpdateMs=elapsed,results=results)
        last=db.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 1').fetchone()
        latest=summary(last)
        if last and (goal:=json.loads(last['config']).get('goal')):
            p=json.loads(last['progress'])
            latest.update(goal=goal,feeds=p.get('feeds',{}),applied=[
                dict(ticket=v['ticket'],source=v.get('source','X'),checked=datetime.fromtimestamp(
                    v['checked']/1000).astimezone().isoformat(timespec='seconds'))
                for v in p.get('xApplied',[])+p.get('feedApplied',[])])
        worker=db.execute("SELECT value FROM meta WHERE key='worker'").fetchone()
        recent=[]
        for row in db.execute("SELECT * FROM jobs WHERE mode='find' ORDER BY id DESC"):
            cfg=json.loads(row['config'])
            if 'X' not in cfg.get('sources',[]):continue
            j=summary(row)
            p=json.loads(row['progress'])
            x=p.get('sources',{}).get('X',{})
            inventory=p.get('inventory',{}).get('X')
            inputs=p.get('xInputs')
            results=j.pop('results')
            fresh={r['state']:r['n'] for r in results if r['source']=='X' and r['fresh']}
            reviewed={r['state']:r['n'] for r in results if r['source']=='X' and not r['fresh']}
            passed=x.get('candidates',0)-x.get('excluded',0)-x.get('filtered',0)-x.get('repeated',0)
            gap=None
            if inventory is not None and 'candidates' in x:
                extra=sum(inputs.get(k,0) for k in ('agent','unmarked')) if inputs else 0
                gap=passed+extra-sum(fresh.values())-sum(inventory.get(k,0) for k in
                    ('known','archived','invalid','merged','mergedArchived','ineligible',
                     'awaiting','repeatedShort','outside','notInvite','unresolved'))
            j.update(minutes=cfg.get('minutes'),months=cfg.get('months'),freshX=fresh,reviewedX=reviewed,
                     passed=passed if 'candidates' in x else None,inputs=inputs,inventory=inventory,gap=gap,
                     reader={k:x[k] for k in ('blocks','candidates','filtered','repeated','excluded','round','posts',
                         'totalRounds','queuedPosts','cached','deferred','failed','blankRounds','partialRounds','skipped','blocked') if k in x},
                     readerStatus=safe(x.get('status')),
                     errors=[safe(x[k]) for k in ('searchError','lastError') if x.get(k)])
            if x.get('diagnostics'):j['network']=last_network(x)
            if cfg.get('fieldTest'):
                partner=p.get('partner',{})
                j['partner']={k:partner[k] for k in ('blocks','candidates','excluded','filtered','round',
                    'blankRounds','blocked','ended','updated','status') if k in partner}
                j['feeds']=p.get('feeds',{})
                j['feedResults']=[v for v in results if v['source'] in j['feeds']]
                j['feedApplied']=p.get('feedApplied',[])
            if p.get('xApplied'):
                j['appliedX']=[dict(ticket=v['ticket'],checked=datetime.fromtimestamp(
                    v['checked']/1000).astimezone().isoformat(timespec='seconds')) for v in p['xApplied']]
            recent.append(j)
            if len(recent)==5:break
        return dict(stock=counts,lastJob=latest,workerAgeMs=now-int(worker[0]) if worker else None,recentX=recent)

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
    for k in ('brief','status','history','pause','resume','stop'):sub.add_parser(k)
    find=sub.add_parser('find-x',help='Bắt đầu một phiên tìm trực tiếp trên X')
    find.add_argument('--minutes',type=int,required=True,choices=range(1,241),metavar='1..240')
    find.add_argument('--months',type=int,default=3,choices=range(1,13),metavar='1..12')
    find.add_argument('--engine',choices=('dedicated','private','headless'))
    find.add_argument('--field-test',action='store_true',help='Thử hai hồ sơ với các khoảng ngày riêng, chỉ lấy vé mới')
    mode=find.add_mutually_exclusive_group()
    mode.add_argument('--new-only',action='store_true',help='Chỉ kiểm tra vé mới (mặc định)')
    mode.add_argument('--recheck',action='store_true',help='Kiểm tra thêm vé cũ gặp lại trên X')
    add=sub.add_parser('add-x',help='Gửi ứng viên X do agent tìm vào đúng phiên qua stdin')
    add.add_argument('job',type=int)
    add.add_argument('--term',choices=('url','pass','trial'),required=True)
    attach=sub.add_parser('attach-profile',help='Mở bộ đọc X phụ cho phiên thử đang chạy')
    attach.add_argument('job',type=int)
    attach.add_argument('profile',help='Tên thư mục hồ sơ Chrome phụ')
    for k in ('archive','restore','check'):
        p=sub.add_parser(k)
        p.add_argument('id',type=int)
    args=parser.parse_args()
    if args.action=='brief':return brief()
    db=Store(clean)
    if args.action=='add-x':return add_x(db,args.job,args.term,sys.stdin)
    if args.action=='attach-profile':
        j=db.request(dict(cmd='status'))
        if not j or j['id']!=args.job or not j['config'].get('fieldTest') or j['status']!='running':
            return {'inactive':True}
        if j['progress'].get('partner',{}).get('ended') or j['progress'].get('sources',{}).get('X',{}).get('blocked'):
            return {'inactive':True}
        try:open_extension_page('partner.html#'+str(args.job),profile=args.profile)
        except (ValueError,OSError):raise SystemExit('Không mở được hồ sơ phụ.')
        return {'job':args.job,'requested':True}
    app=Api(db)
    def call(**payload):
        r=app.call(payload)
        if 'error' in r:raise SystemExit(r['error'])
        return r['data']
    cmd=args.action or 'status'
    if cmd=='find-x':
        if args.field_test and args.recheck:parser.error('Phiên thử chỉ kiểm tra vé mới.')
        return call(cmd='start',mode='find',sources=['X'],minutes=args.minutes,months=args.months,
                    engine=args.engine,unknownDates=False,recheckX=args.recheck,fieldTest=args.field_test)
    if cmd=='status':
        data=call(cmd='list')
        return {'counts':data['counts'],'total':data['total'],'job':data['job']}
    if cmd=='history':
        data=call(cmd='history')
        return {'stats':data['stats'],'jobs':data['jobs'][:5],'legacy':[e['detail'] for e in data['events'] if e['kind']=='v2']}
    if cmd in ('archive','restore'):
        return call(cmd='archive',ids=[args.id],value=cmd=='archive')
    if cmd=='check':
        return call(cmd='start',mode='single',id=args.id)
    job=call(cmd='status')
    if not job or job['status']=='done':raise SystemExit('Không có phiên đang chạy hoặc tạm dừng.')
    return call(cmd='control',action=cmd,job=job['id'])

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(main(),ensure_ascii=False,indent=2))
