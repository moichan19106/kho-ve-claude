"""Reconcile #143 without browsing or changing the inventory. Optional --csv export."""
import csv
import hashlib
import json
import os
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ['LOCALAPPDATA']) / 'ClaudeInviteCheck' / 'V3'
SOURCE = BASE / 'abc-143'
TZ = timezone(timedelta(hours=7))


def rows(name):
    with (HERE / name).open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def digest(url):
    return hashlib.sha256(url.encode()).hexdigest()[:32]


def clock(ms):
    return datetime.fromtimestamp(ms/1000, TZ).isoformat(timespec='seconds')


def run(export):
    start = json.loads((SOURCE / 'start.json').read_text('utf8'))
    log = json.loads((SOURCE / 'read.json').read_text('utf8'))
    events = log['events']
    if [e[0] for e in events] != list(range(log['total'])):
        raise ValueError('Missing event sequence')
    db = sqlite3.connect((BASE/'tickets.sqlite3').as_uri()+'?mode=ro', uri=True)
    db.execute('BEGIN')
    status, progress = db.execute('SELECT status,progress FROM jobs WHERE id=143').fetchone()
    progress = json.loads(progress)
    aliases = {digest(u): t for u,t in db.execute('SELECT url,ticket FROM aliases')}
    aliases.update(start['aliases'])
    targets = {i for i, in db.execute("SELECT id FROM tickets WHERE url LIKE 'https://claude.ai/%'")}
    queued = list(db.execute('SELECT ticket,source,fresh,result FROM queue WHERE job=143'))
    db.close()
    baseline = set(start['aliases'].values())
    previous = set(start['seen'])
    ref = set(start['refs'])
    old_pairs = {(r['post'][2:], int(v)) for r in rows('tat-ca-bai.csv')
                 for v in r['target_ids'].replace('#','').split() if v.isdigit()}
    old_replies = {r['post'][2:] for r in rows('phan-hoi-chuan.csv')}
    pages = {row['idx']: row for row in log['summary']}
    pages.setdefault(log['cur']['idx'], log['cur'])
    via = ('net','dom')
    raw = {k:set() for k in via}
    linked = {k:set() for k in via}
    pairs = {k:set() for k in via}
    surface = {'search':set(), 'thread':set()}
    reply_pairs = {k:set() for k in surface}
    info, discovered, attributed = {}, {}, {}
    inflow = defaultdict(set)
    unresolved = set()
    for seq, idx, ms, pid, day, hashes, views, reposts, replies, reply, lang, stream in events:
        assert start['plan']['first'] <= day <= start['plan']['last']
        page = pages[idx]
        channel = 'thread' if page['arm']=='D' else 'search'
        row = info.setdefault(pid, dict(post='X-'+pid, day=day, first=clock(ms),
                             page=idx, kind=page['kind'], previous=int(pid in previous),
                             reference=int(pid in ref), reply='', views='', reposts='', replies=''))
        if stream == 'net':
            row.update(reply=int(reply), views=views, reposts=reposts, replies=replies)
        if hashes:
            linked[stream].add(pid)
        for h in hashes:
            raw[stream].add(h)
            t = aliases.get(h)
            if t not in targets:
                unresolved.add(h)
                continue
            pairs[stream].add((pid,t))
            surface[channel].add((pid,t))
            if stream=='net' and reply:
                reply_pairs[channel].add((pid,t))
            discovered.setdefault(t, idx)
            attributed.setdefault(t, (pid, ms))
            inflow[idx].add(t)

    def report(name, sets):
        a,b = (sets[v] for v in via)
        print(name, 'net_only shared dom_only union', len(a-b), len(a&b), len(b-a), len(a|b))
        return a|b

    print('job',status,'pages',dict(Counter(r['arm'] for r in pages.values())),
          'events',len(events),'unique ids incl. out of range',progress['partner']['blocks'])
    print('eligible',len(info),'previously unseen',len(info.keys()-previous))
    linked_all = report('linked IDs', linked)
    print('new IDs with a link',len(linked_all-previous))
    print('raw URLs',len(raw['net']|raw['dom']),'unresolved',len(unresolved),
          'sent',progress.get('xInputs',{}).get('agent',0))
    combined = report('pairs',pairs)
    all_targets = report('targets',{v:{t for _,t in pairs[v]} for v in via})
    print('outside original inventory',len(all_targets-baseline))
    for channel,items in surface.items():
        print(channel, 'pairs', len(items), 'targets', len({t for _,t in items}),
              'explicit replies with resolved target', len({pid for pid,_ in reply_pairs[channel]}))
    print('thread-only pairs', sorted(surface['thread']-surface['search']))
    print('thread-only targets', sorted({t for _,t in surface['thread']}-{t for _,t in surface['search']}))
    print('historical controls, linked',len(ref&linked_all),'/',len(ref),
          'reply IDs',len(old_replies&linked_all),'/',len(old_replies))
    print('prior pairs #140-141',len(old_pairs&combined),'/',len(old_pairs),
          'missing',sorted(t for pid,t in old_pairs-combined))
    print('queue',dict(Counter((s,f,r) for t,s,f,r in queued)))
    rollup = []
    for idx,page in pages.items():
        first = {t for t in inflow[idx] if discovered[t]==idx}
        rollup.append(dict(idx=idx, arm=page['arm'], block=page['block'], kind=page['kind'],
                           start=clock(page['start']), ms=page.get('ms'), state=page['state'],
                           sent=page['sent'], targets=len(inflow[idx]), first=len(first),
                           new_to_inventory=len(first-baseline)))
    for key in sorted({r['arm'] for r in rollup}):
        subset = [r for r in rollup if r['arm']==key]
        union = set().union(*(inflow[r['idx']] for r in subset))
        print(key,'seconds',sum(r['ms'] or 0 for r in subset)/1000,'targets',len(union),
              'first observed',sum(r['first'] for r in subset),'outside baseline',len(union-baseline))
    if not export:
        return
    if status != 'done' or len(raw['net']|raw['dom']) != progress.get('xInputs',{}).get('agent',0):
        raise ValueError('Incomplete session')
    for pid,row in info.items():
        for v in via:
            row[v+'_link'] = int(pid in linked[v])
            row[v+'_targets'] = ' '.join('#'+str(t) for p,t in sorted(pairs[v]) if p==pid)
        row['missing_prior'] = ' '.join('#'+str(t) for p,t in sorted(old_pairs-combined) if p==pid)
    controls = [dict(post='X-'+pid, prior_pair='#'+str(t), net=int((pid,t) in pairs['net']),
                     dom=int((pid,t) in pairs['dom'])) for pid,t in sorted(old_pairs)]
    by_target = [dict(target='#'+str(t), first=clock(attributed[t][1]), post='X-'+attributed[t][0],
                      previous=int(t in baseline),
                      **{k: int(any(x==t for _,x in items)) for k,items in {**pairs,**surface}.items()})
                 for t in discovered]
    by_pair = [dict(post='X-'+pid, target='#'+str(t), day=info[pid]['day'], reply=info[pid]['reply'],
                    **{k:int((pid,t) in records) for k,records in {**pairs,**surface}.items()})
               for pid,t in sorted(combined)]
    for name,data in [('bai',list(info.values())), ('dich',by_target), ('luot',rollup), ('mau',controls),
                      ('cap',by_pair)]:
        with (HERE/(name+'-143.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)


if __name__ == '__main__':
    run(sys.argv[1:] == ['--csv'])
