"""Initialize a private snapshot without writing to V3. Holds are scoped to a service."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from host import clean
from store import BASE, Store, atomic, clock, encode
from lane import claim


def initialize(root=BASE):
    root = Path(root)
    target = root/'tickets.sqlite3'
    if not target.exists():
        with claim(root/'init'):
            old = root.parent/'V3'/'tickets.sqlite3'
            if not target.exists() and old.exists():
                with tempfile.TemporaryDirectory(dir=root) as tmp:
                    replica = Path(tmp)/'snapshot.sqlite3'
                    with closing(sqlite3.connect(old.resolve().as_uri()+'?mode=ro',uri=True)) as src, \
                         closing(sqlite3.connect(replica)) as copy:
                        src.backup(copy)
                        if copy.execute("PRAGMA integrity_check").fetchone()!=('ok',):
                            raise ValueError('Bản sao kho V3 không toàn vẹn.')
                        last = copy.execute("SELECT status FROM jobs ORDER BY id DESC LIMIT 1").fetchone()
                        if last and last[0]!='done':
                            raise ValueError('V3 còn phiên chưa kết thúc. Giữ nguyên V3, chưa tạo bản sao.')
                        copy.execute("PRAGMA journal_mode=DELETE")
                        copy.execute("DELETE FROM meta WHERE key='worker'")
                        copy.execute("INSERT OR REPLACE INTO meta VALUES('copied_from_v3',?)",(str(clock()),))
                        copy.commit()
                    os.replace(replica,target)
    return Store(clean,root)


def directory(root,source):
    if source not in ('X','t.co','claude.ai','short'):
        raise ValueError('Nguồn không hợp lệ.')
    return root/'state'/source


def attention(root,source):
    path=directory(root,source)/'attention.json'
    if path.exists():
        try:
            return json.loads(path.read_text('utf-8'))['reason']
        except (OSError,ValueError,KeyError):
            return 'attention_required'
    # The previous, isolated experiment's stop condition remains authoritative.
    previous=root.parent/'Experiment'/'attention.json'
    if source=='X' and previous.exists():
        ack=directory(root,source)/'resolved.json'
        if not ack.exists() or ack.stat().st_mtime_ns < previous.stat().st_mtime_ns:
            try:
                return json.loads(previous.read_text('utf-8'))['reason']
            except (OSError,ValueError,KeyError):
                return 'attention_required'
    return None


def holds(root):
    return {n:r for n in ('X','t.co','claude.ai','short') if (r:=attention(root,n))}


def hold_details(root):
    """Only fixed labels may leave the diagnostic files."""
    details={}
    for source,code in holds(root).items():
        try:
            record=json.loads((directory(root,source)/'attention.json').read_text('utf-8'))
            if source=='X' and code=='rate_limit':
                signal=record.get('evidence',{}).get('signal')
                details[source]={'dom':'Thông báo giới hạn trên giao diện X',
                    'api':'X báo giới hạn · mã 88'}.get(signal,'Cảnh báo cũ · chưa xác nhận HTTP 429')
            elif source=='claude.ai' and code in ('HTTP 403','HTTP 429'):
                label={'document':'trang vé','fetch':'yêu cầu nền','xhr':'yêu cầu nền'}.get(record.get('resource'))
                if label:
                    details[source]=code+' · '+label
                last=json.loads((directory(root,source)/'last-check.json').read_text('utf-8'))
                if record['at']==last['at'] and any(e.get('referral') and e.get('status')==int(code[-3:])
                        for e in last['evidence']):
                    details[source]=code+' · yêu cầu kiểm tra mã vé'
        except (OSError,ValueError,KeyError,AttributeError,TypeError):
            continue
    return details


def block(root,source,code,resource=None,*,ticket=None,evidence=None):
    record=dict(source=source,reason=code,at=clock())
    if resource in ('document','xhr','fetch','prompt'):
        record['resource']=resource
    atomic(directory(root,source)/'attention.json',encode(record))
    if source=='claude.ai' and ticket is not None:
        atomic(directory(root,source)/'last-check.json',
               encode(dict(at=record['at'],ticket=ticket,evidence=evidence or [],state='unknown')))


def resolved(db,source):
    if (db.request(dict(cmd='status')) or {}).get('status')=='running':
        raise ValueError('Tạm dừng trước khi xác nhận.')
    folder=directory(db.root,source)
    reason=attention(db.root,source)
    if not reason:
        raise ValueError('Nguồn không có cảnh báo.')
    atomic(folder/'resolved.json',encode(dict(source=source,previous=reason,at=clock())))
    (folder/'attention.json').unlink(missing_ok=True)
    return {'resolved':source,'restarted':False}
