"""Tái kiểm tra số liệu địa phương. Chỉ đọc kho và các bản ghi, không gọi mạng."""
from pathlib import Path
import os, sys, sqlite3, re, json, hashlib, collections

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'claude-invite/native'))
from public_feeds import Links
from host import clean

def read(name):
    return json.loads((HERE/name).read_text('utf-8-sig'))

def saved_codes():
    # The saved source comparison was an intermediate list, not a copy of each post.
    transcript=Path(os.environ["CLAUDE_AUDIT_TRANSCRIPT"]).read_text("utf8")
    data=transcript.split('claude-source-check-1798314317421.txt',1)[1].split('## Activity',1)[0]
    out={s.strip() for s in data.splitlines() if re.fullmatch('[a-zA-Z0-9_-]{10}',s.strip())}
    assert len(out)==284
    return out

def compare(db):
    captured=saved_codes()
    pool={row['id']:row for row in db.execute("""SELECT t.id,t.url,t.posted,q.source,q.result
        FROM queue q JOIN tickets t ON q.ticket=t.id WHERE q.job=128 AND q.fresh=1""")}
    assert len(pool)==129 and len({r['url'] for r in pool.values()})==129
    codes={i:r['url'].split('/')[-1] for i,r in pool.items()}
    assert all(len(c)==10 for c in codes.values())
    assert all(r['url'].startswith('https://claude.ai/referral/') for r in pool.values())
    matches={i for i,c in codes.items() if c in captured}
    assert len(matches)==90
    unusual={i for i,c in codes.items() if c[-1] not in 'AQgw'}
    assert unusual=={963,1012}
    ever_ok=[r[0] for r in db.execute("""SELECT DISTINCT t.url FROM queue q JOIN tickets t ON t.id=q.ticket
        WHERE q.job<=134 AND q.result='ok'""")]
    assert len(ever_ok)==30 and all(u[-1] in 'AQgw' for u in ever_ok)
    # Controlled round trip. Tests the current parser on complete input only.
    passed=0
    for r in pool.values():
        url=r['url']
        assert clean(url)==url
        for sample in (url, '<a href="'+url+'?utm_source=fixture">Claude</a>', '('+url+').'):
            p=Links()
            p.feed(sample)
            p.close()
            passed+=int(p.values=={url})
    assert passed==3*len(pool)
    print('Mẫu #128',len(pool),'khớp danh sách',len(matches),'không khớp',len(pool)-len(matches))
    print('Thử lại bộ đọc Python với địa chỉ đầy đủ',passed,'/',3*len(pool))
    print('Trong 30 địa chỉ từng áp dụng, số có ký tự cuối thuộc nhóm ít gặp',sum(u[-1] not in 'AQgw' for u in ever_ok))
    results=collections.Counter()
    checked=set()
    for fp in sorted(HERE.glob('page-*.json')):
        if fp.name=='page-1019.json':continue  # First page before preserving Network on redirect.
        i=int(fp.stem.split('-')[1])
        assert i not in checked
        checked.add(i)
        r=pool[i]
        p=read(fp.name)
        assert p['id']==i
        response='chưa có kết quả'
        net=HERE/f'network-{i}.json'
        if net.exists():
            n=read(net.name)
            assert n['id']==i and n['requestMatched'] and n['http']==200
            assert any(h['kind']=='invite' and h['http']==200 for h in p['network'])
            assert not p.get('blocked') and not p.get('stopped')
            if 'response' in n and n['response'] is None:
                response='null'
            elif n.get('matchedCode') and n.get('is_valid') is False:
                response='mã khớp, false'
            elif n.get('matchedCode') and n.get('is_valid') is True:
                assert n['campaignFingerprint']==hashlib.sha256(b'claude_invite_contest').hexdigest()[:16].upper()
                response='mã khớp, true'
        dom=p.get('dom',{})
        label='không hợp lệ' if 'Liên kết giới thiệu này không còn hợp lệ' in dom.get('messages',[]) else 'đăng nhập' if dom.get('login') else 'chưa rõ'
        results[(r['result'],response,label)]+=1
        print(i,r['source'],r['posted'],r['result'],'khớp DS' if i in matches else 'thiếu DS',
              'đuôi ít gặp' if i in unusual else 'thường',response,label)
    print('Kết quả',dict(results))
    assert len(checked)==16 and results=={('dead','null','không hợp lệ'):2,
        ('dead','mã khớp, false','không hợp lệ'):10,('login','mã khớp, true','đăng nhập'):4}
    for path in HERE.glob('campaign-*.json'):
        row=read(path.name)
        assert row['campaignFingerprint']==read('network-%d.json'%row['id'])['campaignFingerprint']
        if 'name' in row:
            assert hashlib.sha256(row['name'].encode()).hexdigest()[:16].upper()==row['campaignFingerprint']
    print('Vé đăng nhập và số trùng ngày cuộc thi',tuple(db.execute("""SELECT count(*),
        sum(posted between '2025-05-22' and '2025-06-04') from tickets where state='login' and archived=0""").fetchone()))

def history(db):
    rows=list(db.execute("""SELECT q.job,q.result,t.posted,q.ticket FROM queue q JOIN tickets t ON q.ticket=t.id
        JOIN jobs j ON j.id=q.job WHERE q.job<=134 AND q.fresh=1 AND q.source='X' AND j.mode='find'
        AND t.posted BETWEEN '2026-03-27' AND '2026-09-27'"""))
    for title,group in [('tất cả',rows),('bỏ #104',[r for r in rows if r['job']!=104])]:
        for focus in (True,False):
            rr=[r for r in group if ('2026-06-01'<=r['posted']<='2026-08-31')==focus]
            print(title,'tháng 6–8' if focus else 'còn lại',len(rr),dict(collections.Counter(r['result'] for r in rr)))
    batch=[r for r in rows if r['job']==104 and 760<=r['ticket']<=770]
    assert len(batch)==11 and sum(r['result']=='ok' for r in batch)==4
    # Repeated statuses are distinct from first observations.
    stats=db.execute("""WITH first AS (SELECT ticket, min(job) first_dead FROM queue WHERE result='dead' AND job<=134 GROUP BY ticket)
        SELECT count(*),sum(exists(SELECT 1 FROM queue q WHERE q.ticket=f.ticket AND q.job>f.first_dead AND q.job<=134 AND result='ok'))
        FROM first f WHERE EXISTS(SELECT 1 FROM queue q WHERE q.ticket=f.ticket AND q.job>f.first_dead AND q.job<=134 AND result IN ('ok','dead'))""").fetchone()
    print('Từng dead, có kiểm tra lại ra ok hoặc dead, có chuyển thành ok',tuple(stats))
    for job in (121,125,126,127):
        data=json.loads(db.execute('SELECT progress FROM jobs WHERE id=?',(job,)).fetchone()[0])
        diag=data['sources']['X']['diagnostics']['thread']
        partial=[x for x in diag if x.get('result')=='partial' and x.get('expected',0)>0 and x.get('replies') is not None]
        print('Trang bình luận đọc thiếu',job,len(partial),sum(x['expected'] for x in partial),sum(x['replies'] for x in partial))

if __name__=='__main__':
    db_path=Path(os.environ['LOCALAPPDATA'])/'ClaudeInviteCheck/V3/tickets.sqlite3'
    db=sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    try:
        compare(db)
        history(db)
    finally:
        db.close()
