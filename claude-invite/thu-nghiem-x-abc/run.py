"""Run one controlled X search in the regular background extension and inventory."""
import sys, os, time, json, hashlib, secrets, sqlite3, re, shutil
from pathlib import Path
from contextlib import closing
from datetime import date, timedelta, datetime
from collections import Counter

HERE=Path(__file__).resolve().parent
EXT=HERE.parent/'extension'
sys.path.insert(0,str(HERE.parent/'native'))
from store import Store, BASE, clock, encode, x_cutoff
from host import clean
from desktop import open_extension_page, panel_connected

def tag(s):
    return hashlib.sha256(s.encode()).hexdigest()[:32]

def snapshot(db):
    first=x_cutoff(clock(),9)
    last=x_cutoff(clock(),3)
    seen=dict(db.execute("SELECT post,posted FROM x_seen WHERE posted BETWEEN ? AND ?",(first,last)))
    known={}
    for j,p in db.execute("SELECT id,progress FROM jobs WHERE id between 95 and 139 and mode='find' ORDER BY id"):
        c=json.loads(p).get('cursor',{}).get("X",{})
        for url,v in c.get('meta',{}).items():
            m=re.fullmatch(r'https://x\.com/(\w+/status/(\d+))',url)
            if m and m[2] in seen and v.get('knownOnly'):
                known[m[2]]=dict(day=seen[m[2]],path='/'+m[1],job=j,term=v.get('term'))
    al={tag(u):t for u,t in db.execute('SELECT url,ticket FROM aliases')}
    return first,last,seen,known,al

def design(first,last,known):
    # Lock references without looking at the outcome of a live search.
    ref=sorted(known,key=lambda k:(known[k]['day'],tag(k)),reverse=True)
    chosen=[]
    for days in [0,1,2,4,7,35,65,90]:
        day=(date.fromisoformat(last)-timedelta(days=days)).isoformat()
        k=next((i for i in ref if known[i]['day']<=day and i not in chosen),None)
        if k:chosen.append(k)
    tasks=[]
    base='url:"claude.ai/referral"'
    for b,(kind,expr,offset,days,order) in enumerate([
        ('reply',base+' filter:replies',0,7,'ABC'),
        ('post',base+' -filter:replies',7,7,'BCA'),
        ('mixed',base,0,30,'CAB'),
        ('reply',base+' filter:replies',84,7,'CBA'),
        ('post',base+' -filter:replies',56,7,'ACB'),
        ('mixed',base,60,30,'BAC'),
        ('pass','"Claude" "guest pass" filter:links',0,30,'ABC'),
        ('ref','url:"claude.ai/ref/"',0,30,'BCA'),
        ('trial','Claude ("1 week" OR "7 days") filter:links',30,30,'CAB')
    ],1):
        end=date.fromisoformat(last)+timedelta(days=1)
        hi=end-timedelta(days=offset)
        lo=max(date.fromisoformat(first),hi-timedelta(days=days))
        for arm in order:
            suffix={'A':f' since:{lo} until:{hi}','B':f' until:{end}','C':''}[arm]
            tasks.append(dict(arm=arm,kind=kind,term='pass' if kind in ('pass','trial') else 'url',
                              q=expr+suffix,block=b,sec=45))
        for i in chosen[(b-1)*2:b*2]:
            tasks.append(dict(arm='D',kind='control',path=known[i]['path'],block=b,sec=18))
    return tasks,chosen

def writefile(path,val):
    path.write_text(encode(val),encoding="utf8")

def begin(store,follow=False,experiment=False):
    with closing(store.connect()) as d:
        d.execute("BEGIN IMMEDIATE")
        j=store.job(d)
        if j and j['status']!='done':raise SystemExit("Một phiên khác đang hoạt động")
        if not panel_connected(d):raise SystemExit("Chưa có bảng Chrome kết nối")
        first,last,seen,known,al=snapshot(d)
        tasks,chosen=design(first,last,known)
        if experiment:
            from searches import searches
            tasks=searches(first,last)
            chosen=[]
        if follow:
            if j['id']!=140 or j['reason']!='Đã nhường tab':
                raise SystemExit("Phiên trước không đúng mốc #140")
            original=BASE/'abc-140'
            lock=json.loads((original/'start.json').read_text(encoding='utf8'))
            trial=json.loads((original/'read.json').read_text(encoding='utf8'))
            if (trial['stop']!='Đã nhường tab' or any('429' in k for r in trial['summary'] for k in r['http'])
                or lock['aliases']!=al or lock['plan']['tasks']!=tasks or lock['refs']!=known or lock['seen']!=seen):
                raise SystemExit("Mốc đối chiếu đã thay đổi")
            tasks=tasks[len(trial['summary']):]
            for _,i,_,pid,_,urls,_,_,rep,*_ in trial['events']:
                if i>2 or not rep or not urls or pid not in known:continue
                path=known[pid]['path']
                if not any(t.get('path')==path for t in tasks):
                    tasks.append(dict(arm='D',kind='thread',block=1,path=path,sec=20))
        result=store.execute(d,dict(cmd="start",mode="find",sources=["X"],months=3,minutes=240,goal=10,
                               fieldTest=True,collector=True,engine="dedicated",recheckX=False,unknownDates=False,
                               threads=not experiment))
        job=result['id']
        # Give the experiment sole use of search. The regular panel owns resolution,
        # verification, elapsed time, stop/pause and the target of 10 fresh successes.
        progress=result['progress']
        progress.update(cursor={"X":dict(index=0,y=0,inner=0,seen=[],queue=[],next=result['deadline'],plan=5)},
                        sources={"X":dict(background=True,blocks=0,candidates=0,status="Đo A/B/C qua tab nền X")})
        d.execute("UPDATE jobs SET progress=? WHERE id=?",(encode(progress),job))
        folder=BASE/('abc-'+str(job))
        folder.mkdir(exist_ok=False)
        plan=dict(job=job,first=first,last=last,tasks=tasks)
        if experiment:plan['experiment']=True
        writefile(folder/'start.json',dict(plan=plan,refs=known,chosen=chosen,seen=seen,aliases=al,started=result['started']))
        print("job",job,first,last,len(known),"known posts",len(chosen),"preselected",len(set(al.values())),"in inventory",flush=True)
        d.commit()
    return plan,folder

def monitor(store,plan,folder):
    job=plan['job']
    name='study'+secrets.token_hex(6)
    page=EXT/(name+'.html'); js=EXT/(name+'.js'); reader=EXT/(name+'-reader.js')
    lastSeen=clock(); lastProgress=0; lastPrint=0; lastState=None; done=None
    events=[]; outcomes=[]; sigs=Counter(); checked=set()
    try:
        if plan.get('experiment'):
            reader.write_text((HERE/'reader.js').read_text('utf8'),encoding='utf8')
            plan['readerFile']=reader.name
        js.write_text('const PLAN='+encode(plan)+';\n'+(HERE/'reader.js').read_text('utf8')+'\n'+(HERE/'public.js').read_text('utf8')+'\n'+(HERE/'study.js').read_text('utf8'),encoding='utf8')
        page.write_text('<!doctype html><meta charset="utf-8"><title>Kho vé · X ABC</title><p id="state">Đang kết nối…</p><script src="core.js"></script><script src="'+name+'.js"></script>',encoding='utf8')
        open_extension_page(page.name+'#'+str(job),profile='Default')
        with closing(store.connect()) as d:
            while True:
                j=d.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
                p=json.loads(j["progress"]); partner=p.get("partner",{}); study=partner.get("study",{})
                q=list(d.execute("SELECT ticket,result,fresh,checked FROM queue JOIN tickets ON ticket=id WHERE job=?",(job,)))
                diff=Counter(p.get('referralSignals',{}))-sigs
                new=[(t,state,f,c) for t,state,f,c in q if state and t not in checked]
                if new:
                    for t,state,f,c in new:
                        checked.add(t)
                        outcomes.append(dict(ticket=t,state=state,fresh=f,checked=c,signal=next(iter(diff)) if sum(diff.values())==len(new)==1 else 'unassigned'))
                    sigs=Counter(p.get('referralSignals',{}))
                    writefile(folder/'checks.json',outcomes)
                    print('verdict',[(t,r,datetime.fromtimestamp(c/1000).strftime('%H:%M:%S')) for t,r,_,c in new],dict(diff),flush=True)
                if study and study['time']>lastProgress:
                    lastSeen=clock();lastProgress=study['time']
                    for event in study['events']:
                        if event[0]>=len(events):events.append(event)
                    current={**study,'events':events}
                    writefile(folder/'read.json',current)
                cur=study.get('cur') or {}
                counts=Counter(r[1] for r in q)
                pending=counts[None]+p.get('inventory',{}).get('X',{}).get('awaiting',0)
                state=(j['status'],cur.get('idx'),cur.get('state'),study.get('stop'),len(q),pending)
                if state!=lastState or clock()-lastPrint>16000:
                    print(datetime.now().strftime('%H:%M:%S'),state,cur.get('label'),cur.get('n'),cur.get('okAge'),cur.get('min'),cur.get('max'),cur.get('http'),"inventory",p.get("inventory",{}).get("X",{}),flush=True)
                    lastState=state;lastPrint=clock()
                if j['status']!='running':
                    print('end',j['status'],j['reason'],dict(counts),flush=True)
                    break
                if partner.get('ended') or clock()-lastSeen>90000:
                    done=study.get('stop') or ("Hoàn tất đối chứng X" if partner.get('ended') else 'Mất kết nối bộ đọc X thử nghiệm')
                    if not pending:
                        source=dict(p['sources']['X'],status=done,blocked='429' in done or 'xác minh' in done or 'giới hạn' in done,
                                    measured=partner.get('blocks',0),round=len(study.get('summary',[])),totalRounds=len(plan['tasks']))
                        store.request(dict(cmd='collector',job=job,ended=True))
                        store.request(dict(cmd='control',action='fail',reason=done,sources={'X':source},job=job))
                        continue
                if not hasattr(monitor,'lastbeat') or clock()-monitor.lastbeat>9000:
                    store.request(dict(cmd='collector',job=job))
                    monitor.lastbeat=clock()
                time.sleep(.55)
    except BaseException:
        store.request(dict(cmd='control',job=job,action='pause',reason="Phiên đo bị ngắt, giữ hàng đợi"))
        raise
    finally:
        page.unlink(missing_ok=True);js.unlink(missing_ok=True);reader.unlink(missing_ok=True)

if __name__=='__main__':
    if sys.argv[1:] in (["--live"],["--remaining-140"],["--find-and-test"]):
        store=Store(clean)
        monitor(store,*begin(store,sys.argv[1:] == ["--remaining-140"],sys.argv[1:]==["--find-and-test"]))
    else:
        with closing(sqlite3.connect((BASE/'tickets.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
            first,last,seen,known,al=snapshot(db)
            tasks,chosen=design(first,last,known)
            print(len(seen),len(known),len(al),len(chosen),len(tasks),panel_connected(db))
            for t in tasks[:3]:print(t)
