"""Analyze frozen pre-trial cohorts and ID matches. Does not navigate or modify the store."""
import os,json,sqlite3,statistics
from collections import defaultdict,Counter
from pathlib import Path
from contextlib import closing
from measure import save,at

base=Path(os.environ['LOCALAPPDATA'])/'ClaudeInviteCheck'/'V3'

def historical(d, cohort, exclude=()):
    shared=defaultdict(lambda: {'X':[],'outside':[]})
    for v in cohort:
        if v['job'] in exclude or v['time'] is None or v['engine']!='dedicated':continue
        key=v['posted'],at(v['time'])[:10]
        shared[key]['X' if v['source']=='X' else 'outside'].append(v)
    matched=[(x,y) for x,y in ((v['X'],v['outside']) for v in shared.values()) if x and y]
    pairs=[(a,b) for x,y in matched for a in x for b in y]
    if pairs:
        delays=[(b['time']-a['time'])/60000 for a,b in pairs]
        print('shared post & check days',len(matched),'nearest/farthest difference in minutes',round(min(delays),2),round(max(delays),2))
    flat=[v for pair in matched for group in pair for v in group]
    print('excluding',exclude,'matched sample',Counter(('X' if v['source']=='X' else 'outside',v['result']) for v in flat))
    return flat

def prior(d,job):
    root=base/('abc-'+str(job))
    locked=json.loads((root/'start.json').read_text(encoding='utf8'))
    results=json.loads((root/'read.json').read_text(encoding='utf8'))
    tasks=locked['plan']['tasks']
    ref=defaultdict(set)
    for j,raw in d.execute("select id,progress from jobs where id between 95 and 139 and mode='find'"):
        p=json.loads(raw)
        for u,t in p.get('cursor',{}).get('X',{}).get('meta',{}).items():
            pk=u.split('/')[-1]
            r=p.get('sources',{}).get('X',{}).get('ranges',{}).get(str(t.get('roundId')),{})
            if (pk not in locked['refs'] or not t.get('knownOnly') or
                r.get('variant')!='referral' or r.get('replies') is not True or r.get('result')!='read'): continue
            ref[pk].add(j)
    rows=[]
    for pk in sorted(ref,key=lambda p:locked['refs'][p]['day']):
        dd=locked['refs'][pk]['day']
        arms={tasks[i]['arm'] for _,i,_,pid,*_ in results['events'] if pk==pid and i<len(tasks)
              and tasks[i]['block']==1 and tasks[i]['arm'] in 'ABC'}
        rows.append(dict(post='X-'+pk,day=dd,prior_jobs=' '.join(map(str,sorted(ref[pk]))),
                         in_A_window=int('2026-09-21'<=dd<='2026-09-27'),
                         found=''.join(sorted(arms)),unseen=''.join(sorted(set('ABC')-arms))))
    return rows

if __name__=='__main__':
    with closing(sqlite3.connect((base/'tickets.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('BEGIN')
        rows=[dict(r) for r in db.execute("""
           SELECT q.job, q.ticket, q.source, q.result, t.posted,
             json_extract(j.config,'$.engine') AS engine,
             (SELECT min(e.at) FROM events e WHERE e.kind='check' AND e.ticket=q.ticket
              AND e.at BETWEEN j.started AND j.updated) AS time
           FROM queue q JOIN tickets t ON t.id=q.ticket JOIN jobs j ON j.id=q.job
           WHERE q.job<=139 AND q.fresh=1 AND q.result IS NOT NULL AND q.result<>'archived'
           AND q.source NOT IN ('Nhập tay','Đã dán') AND t.posted BETWEEN '2026-03-27' AND '2026-09-27'
        """)]
        assert len(set(r['ticket'] for r in rows))==len(rows)
        print('3-9 months',Counter(('X' if r['source']=='X' else 'outside',r['result']) for r in rows))
        print('missing time',sum(not r['time'] for r in rows))
        flat=historical(db,rows)
        historical(db,rows,(104,))
        save('cung-ngay',[dict(job=r['job'],ticket='#'+str(r['ticket']),posted=r['posted'],
               source=r['source'],checked=at(r['time']),result=r['result']) for r in flat])
        ref=prior(db,140)
        print('independent historical reply IDs',len(ref),'retrieved',Counter(r['found'] for r in ref))
        save('phan-hoi-chuan',ref)
