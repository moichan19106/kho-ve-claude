"""Run one new-only search, or add a public collector to a running field search."""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from desktop import Api, open_extension_page
from forum import crawl
from host import clean
from public_feeds import collect
from reddit_public import collect_reddit,items as reddit_items
from telegram_public import channel, collect_telegram
from store import BACKGROUND_GRACE_MS, DATED_FEEDS, Store, clock, x_cutoff


def progress(job):
    p = job['progress']
    hits = p.get('xApplied', []) + p.get('feedApplied', [])
    times = {r['ticket']: datetime.fromtimestamp(r['checked']/1000).strftime('%H:%M:%S') for r in hits}
    pending = sum(r['n'] for r in job['counts'] if r['state']=='pending')
    new = sum(r['n'] for r in job['counts'] if r['fresh'])
    outcomes = {}
    for r in job['counts']:
        if r['fresh'] and r['state']!='pending':
            outcomes[r['state']] = outcomes.get(r['state'],0)+r['n']
    return dict(job=job['id'], status=job['status'], goal=job['config'].get('goal'),
                added=new, pending=pending, results=outcomes, applied=times, reason=job['reason'])


def start(db, args):
    if args.job:
        j = db.request(dict(cmd='status'))
        if not j or j['id']!=args.job or j['status']!='running' or not j['config'].get('fieldTest'):
            raise SystemExit('Phiên không chạy hoặc không hỗ trợ tìm đa nguồn.')
        if args.months is not None and not j['config'].get('webOnly'):
            raise SystemExit('Không đổi tuổi bài của phiên có X.')
        if not (args.feed or args.reddit_json) and clock()-j['progress'].get('collectorAt',0)<BACKGROUND_GRACE_MS:
            raise SystemExit('Bộ đọc web của phiên này đang chạy.')
        if args.goal:
            db.request(dict(cmd='goal', goal=args.goal, job=j['id']))
            j=db.request(dict(cmd='status'))
        return j
    answer = Api(db).call(dict(cmd='start', mode='find', sources=[] if args.web_only else ['X'],
                               webOnly=args.web_only, collector=True,fieldTest=True,
                               engine='dedicated', minutes=args.minutes, months=args.months,
                               goal=args.goal or 10, recheckX=False, unknownDates=False))
    if 'error' in answer:
        raise SystemExit(answer['error'])
    job = answer['data']
    if args.profile:
        try:
            open_extension_page('partner.html#'+str(job['id']), profile=args.profile)
        except (OSError,ValueError):
            print('Không mở được hồ sơ phụ. Hồ sơ chính vẫn chạy.', flush=True)
    return job


def run(db,args):
    job = start(db,args)
    jid = job['id']
    window = {}
    if args.job and args.months is not None:
        window['webMonths']=args.months
    cutoff = x_cutoff(job['started'],args.months or job['config']['months'])
    last = None
    heartbeat = None
    reading = True
    def active():
        nonlocal last,heartbeat
        j = db.request(dict(cmd='status'))
        if not j or j['id']!=jid:
            return False
        current = progress(j)
        if current != last:
            print(json.dumps(current,ensure_ascii=False), flush=True)
            last = current
        if j['status']!='running':
            return False
        if reading and not (args.feed or args.reddit_json) and (heartbeat is None or time.monotonic()-heartbeat>10):
            heartbeat=time.monotonic()
            return bool(db.request(dict(cmd='collector',job=jid)).get('running'))
        return True

    def submit(source,items):
        result = db.request(dict(cmd='publicFeed',job=jid,source=source,items=items,**window))
        print(source, result, flush=True)

    if not active():
        return
    if args.feed or args.reddit_json:
        try:
            rows=json.load(sys.stdin)
        except ValueError:
            raise SystemExit('Dữ liệu JSON không hợp lệ.')
        if args.reddit_json:
            submit('Reddit',reddit_items(rows,cutoff))
            return
        if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
            raise SystemExit('Cần mảng các bản ghi url và date.')
        submit(args.feed,rows)
        return
    try:
        report=lambda line: print(line,flush=True)
        if args.telegram and active():
            collect_telegram(active,submit,cutoff,args.telegram,report=report)
        if not args.no_api and active():
            collect(db,jid,('Hacker News','Lemmy'),alive=active,web_months=window.get('webMonths'))
            if active():
                collect_reddit(active,submit,cutoff,report=report)
        if active() and not args.no_forum:
            try:
                from playwright.sync_api import Error
            except ImportError:
                report('Không có Playwright để tải diễn đàn. Các nguồn còn lại vẫn được xử lý.')
            else:
                try:
                    crawl(active,submit,cutoff,seeds=args.seed,search=not args.no_search,report=report)
                except (Error,OSError):
                    report('Không đọc được diễn đàn bằng Chrome. Giữ lại các vé đã thu được.')
        reading=False
        db.request(dict(cmd='collector',job=jid,ended=True))
        while active():
            time.sleep(2)
    except KeyboardInterrupt:
        if active():
            db.request(dict(cmd='control',job=jid,action='stop'))
            active()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Tìm vé mới từ X, diễn đàn và API công khai.')
    parser.add_argument('--job',type=int,help='Gắn vào phiên đa nguồn đang chạy.')
    parser.add_argument('--goal',type=int,help='Mục tiêu cho cả phiên, mặc định 10 khi bắt đầu.')
    parser.add_argument('--minutes',type=int,default=240)
    parser.add_argument('--months',type=int,help='Tuổi tối thiểu của bài hoặc phản hồi. Mặc định 1 tháng.')
    parser.add_argument('--profile',help='Thư mục hồ sơ X phụ cho phiên mới.')
    ingest=parser.add_mutually_exclusive_group()
    ingest.add_argument('--feed',choices=DATED_FEEDS,help='Chỉ bổ sung bài đã xác nhận ngày qua stdin.')
    ingest.add_argument('--reddit-json',action='store_true',help='Đọc JSON công khai từ Reddit qua stdin.')
    parser.add_argument('--no-forum',action='store_true')
    parser.add_argument('--no-search',action='store_true')
    parser.add_argument('--no-api',action='store_true')
    parser.add_argument('--web-only',action='store_true',help='Tiếp tục trên web khi X đã bị giới hạn.')
    parser.add_argument('--seed',action='append',default=[],help='Trang hoặc chủ đề R10 ưu tiên.')
    parser.add_argument('--telegram',action='append',default=[],help='Tên kênh Telegram công khai, dùng nhiều lần để thêm kênh.')
    parser.add_argument('--telegram-list',type=Path,help='Tệp UTF-8, mỗi dòng là một kênh công khai.')
    args=parser.parse_args()
    if args.goal is not None and args.goal<1:
        parser.error('Mục tiêu phải là số nguyên dương.')
    if args.job is not None and args.job<1:
        parser.error('Mã phiên không hợp lệ.')
    if not args.job and args.months is None:
        args.months=1
    if (args.months is not None and not 1<=args.months<=12) or not 1<=args.minutes<=240:
        parser.error('Chọn 1–12 tháng và 1–240 phút.')
    if (args.feed or args.reddit_json) and (not args.job or args.goal is not None):
        parser.error('Khi bổ sung dữ liệu, dùng --job và giữ nguyên mục tiêu phiên.')
    if args.telegram_list:
        try:
            lines=args.telegram_list.read_text(encoding='utf-8-sig').splitlines()
        except (OSError,UnicodeError):
            parser.error('Không đọc được tệp danh sách kênh công khai.')
        args.telegram.extend(line.strip() for line in lines if line.strip() and not line.lstrip().startswith('#'))
    if any(not channel(name) for name in args.telegram) or (args.telegram and (args.feed or args.reddit_json)):
        parser.error('Dùng tên kênh Telegram công khai khi chạy bộ thu web.')
    if args.job and args.profile:
        parser.error('Dùng attach-profile khi cần thêm hồ sơ vào phiên đang chạy.')
    if args.web_only and (args.profile or args.job):
        parser.error('Chế độ web không mở hồ sơ X hoặc đổi phiên đang chạy.')
    run(Store(clean),args)


if __name__=='__main__':
    main()
