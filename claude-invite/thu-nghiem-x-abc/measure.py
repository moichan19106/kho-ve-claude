"""Join an observed trial to its frozen references. Never make a request or export URLs."""
import csv, json, sqlite3, os, sys, hashlib, statistics
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone,timedelta

VN=timezone(timedelta(hours=7))
def at(ms):
    return datetime.fromtimestamp(ms/1000,VN).isoformat(timespec='seconds') if ms else ''
def sha(v):
    return hashlib.sha256(v.encode()).hexdigest()[:32]
def save(name, rows):
    if not rows:return
    with (Path(__file__).parent/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def analyze(job=140,export=False):
    where=Path(os.environ['LOCALAPPDATA'])/'ClaudeInviteCheck'/'V3'
    root=where/('abc-'+str(job))
    def read(f):return json.loads((root/(f+'.json')).read_text(encoding='utf8'))
    base,obs=read('start'),read('read')
    old=set(base['aliases'].values()); plan=base['plan']['tasks']
    checks=read('checks') if (root/'checks.json').exists() else []
    with closing(sqlite3.connect((where/'tickets.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        aliases={sha(u):t for u,t in db.execute("select url,ticket from aliases")}
        canonical={t for t, in db.execute("select id from tickets where url like 'https://claude.ai/%'")}
        queue={t:r for t,r in db.execute('select ticket,result from queue where job=? and fresh=1',(job,))}
        status,reason,raw,started,updated=db.execute('select status,reason,progress,started,updated from jobs where id=?',(job,)).fetchone()
        prog=json.loads(raw)
        applied={x['ticket'] for x in prog.get('xApplied',[]) if started<=x['checked']<=updated and queue.get(x['ticket'])=='ok'}
    assert not old&set(queue)
    runs={i['idx']:i for i in obs['summary']}
    complete={'window','end','empty','past'}
    blocks=sorted({z['block'] for z in runs.values() if z['arm'] in 'ABC'})
    good=[b for b in blocks if {z['arm'] for z in runs.values() if z['state'] in complete and z['block']==b}>=set('ABC')]
    data=defaultdict(dict)
    assert [x[0] for x in obs['events']]==list(range(obs['total']))
    for _,idx,ts,p,day,keys,v,rt,rep,isr,lang in obs['events']:
        if idx not in runs:continue
        assert base['plan']['first']<=day<=base['plan']['last']
        item=data[idx].setdefault(p,dict(day=day,views=v,rt=rt,replies=rep,reply=isr,lang=lang,targets=set(),unclear=set(),when=ts))
        for key in keys:
            t=aliases.get(key)
            if t in canonical and (t in old or t in queue):item['targets'].add(t)
            else:item['unclear'].add(key)
    for idx,r in runs.items():
        assert len(data[idx])==r['okAge'],(idx,len(data[idx]),r['okAge'])
    def sets(keys,thresholds=None):
        pp=set();tt=set();bad=set();linked=set()
        for k in keys:
            for pid,m in data[k].items():
                if thresholds and m['when']>runs[k]['start']+thresholds[runs[k]['block']]:continue
                pp.add(pid);tt.update(m['targets']);bad.update(m['unclear'])
                if m['targets']:linked.add(pid)
        return pp,tt,bad,linked
    print('job',job,status,reason,'events',obs['total'],'complete triplets',good,'queue',Counter(queue.values()),'applied',len(applied))
    print('inventory',prog.get('inventory'),'signals',prog.get('referralSignals'))
    print('last',obs.get('cur'))
    rtable=[]
    for i,r in runs.items():
        pp,tt,bad,linked=sets([i])
        rtable.append(dict(job=job,i=i,arm=r['arm'],block=r['block'],kind=r['kind'],state=r['state'],yield_reason=r.get('yieldReason') or obs.get('stop') if r['state'] in ('access','yielded') else '',
             scroll_px=r.get('scroll'),start=at(r['start']),
             seconds=round(r['ms']/1000,3),total=r['n'],too_recent=r['newer'],too_old=r['older'],eligible=len(pp),linked=len(linked),
             first_eligible_s=r.get('firstAge',0)/1000 or '',earliest=r.get('min'),latest=r.get('max'),known_posts=len(pp&set(base['seen'])),
             targets=len(tt),unconfirmed=len(bad),new=len(tt&set(queue)),applied=len(tt&applied),network=json.dumps(r['http'])))
    print('i arm type sec total eligible firstDate links new')
    for r in rtable:print(*(r[k] for k in ('i','arm','kind','seconds','total','eligible','earliest','targets','new')))
    arms='ABC'
    refs=set(base['refs'])
    verified={}
    for i,r in runs.items():
        if r['kind']!='control':continue
        pid=plan[i]['path'].split('/')[-1]
        if pid in data[i] and data[i][pid]['targets'] and data[i][pid]['day']==base['refs'][pid]['day']:
            verified[pid]=data[i][pid]['targets']
    print('known preselected / confirmed',len(base['chosen']),len(verified))
    vst=set().union(*verified.values())
    for selection in ['all','matched','equal']:
        sel=[i for i,r in runs.items() if r['arm'] in arms and (selection=='all' or r['block'] in good)]
        budget={b:min(runs[i]['ms'] for i in sel if runs[i]['block']==b) for b in good} if selection=='equal' else None
        st={a:sets([i for i in sel if runs[i]['arm']==a],budget) for a in arms}
        union=set().union(*(st[a][1] for a in arms))
        print(selection, 'distinct ABC',len(set().union(*(st[a][0] for a in arms))),len(union))
        for a in arms:
            pp,tt,bad,linked=st[a]
            dur=sum(budget.values()) if budget else sum(runs[i]['ms'] for i in sel if runs[i]['arm']==a)
            unique=tt-set().union(*(st[x][1] for x in arms if x!=a))
            print(a, round(dur/1000,2),'posts/linked/knownIDs/refs/confirmedP/confirmedT/targets/exclusive/unresolved/fresh/ok',
              len(pp),len(linked),len(pp&set(base['seen'])),len(pp&refs),len(pp&set(verified)),len(tt&vst),len(tt),len(unique),len(bad),len(tt&set(queue)),len(tt&applied))
    P,T,U,L=sets(runs)
    print('All incl. D',len(P),len(L),len(T),'unclear',len(U),'new',len(T&set(queue)), 'missing queue',len(set(queue)-T))
    mp=defaultdict(set);mt=defaultdict(set);signatures=defaultdict(set);posts=defaultdict(set)
    for i in runs:
        for pid,m in data[i].items():
            mp[pid].add(runs[i]['arm'])
            for t in m['targets']:
                mt[t].add(runs[i]['arm']);posts[t].add(pid);signatures[pid].add(t)
    table=[]
    for i,r in runs.items():
        for pid,m in data[i].items():
            ptype='reply' if r['kind']=='reply' or m['reply'] else 'post' if r['kind']=='post' else 'unverified'
            table.append(dict(job=job,i=i,arm=r['arm'],block=r['block'],post="X-"+pid,date=m['day'],type=ptype,
                  seen=at(m['when']),previous=int(pid in base['seen']),reference=int(pid in refs),verified=int(pid in verified),
                  target_ids=' '.join('#'+str(t) for t in sorted(m['targets'])),unconfirmed=len(m['unclear']),
                  shares=m['rt'],replies=m['replies'],views=m['views'],lang=m['lang'],detected_by=''.join(sorted(mp[pid]))))
    ttable=[dict(target='#'+str(t),seen_by=''.join(sorted(mt[t])),not_seen_by=''.join(sorted(set(arms)-mt[t])),
                distinct_posts=len(posts[t]),novel=int(t in queue),applied=int(t in applied),
                posts=' '.join('X-'+p for p in sorted(posts[t]))) for t in sorted(T)]
    hold=[dict(post="X-"+p,date=base['refs'][p]['day'],prior_job=base['refs'][p]['job'],selected=int(p in base['chosen']),
                verified=int(p in verified),known_target=' '.join('#'+str(t) for t in sorted(verified.get(p,[]))),
                seen_by=''.join(sorted(mp[p])),not_seen_by=''.join(sorted(set(arms)-mp[p]))) for p in sorted(refs)]
    print('multi-post targets',Counter(len(p) for p in posts.values()))
    if export:
        suffix='' if job==140 else '-'+str(job)
        save('luot'+suffix,rtable);save('bai'+suffix,table);save('dich'+suffix,ttable)
        if job==140:save('doi-chung',hold)
        save('kiem-tra'+suffix,[dict(**r,local=at(r['checked'])) for r in checks])
    return locals()

if __name__=='__main__':
    export='--export' in sys.argv
    first=analyze(140,export)
    second=analyze(141,export)
    assert all(first['base'][k]==second['base'][k] for k in ['aliases','seen','refs','chosen'])
    assert first['plan'][4:]==second['plan'][:len(first['plan'])-4]
    evidence=first['table']+second['table']
    assert len(first['verified'])==1
    pk=next(iter(first['verified']))
    assert any(row['post']=='X-'+pk and row['target_ids']=='#162' for row in second['table'])
    print("Same frozen sets. Control #162 verified again in #141.")
    print("Eligible IDs, destinations and novel targets",len(first['P']|second['P']),len(first['T']|second['T']),len(set(first['queue'])|set(second['queue'])))
    if export:
        save('tat-ca-luot',first['rtable']+second['rtable'])
        save('tat-ca-bai',evidence)
