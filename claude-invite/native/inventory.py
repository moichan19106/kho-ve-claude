"""Review only link-only files created by the X invite scanner."""
from datetime import datetime
from pathlib import Path
import re, shutil, tempfile, os, json

FILE = re.compile(r"Claude-(?:X-(?:\d{4}-\d{2}-\d{2}|\d{8}-\d{6}-1h)|All-\d{8}-\d{6}-30m)\.txt")
LINK = re.compile(r"https://claude\.ai/(?:referral|ref)/[A-Za-z0-9_-]{6,100}")
def inventory(folder):
    for f in sorted(folder.glob("Claude-*.txt")):
        if not FILE.fullmatch(f.name) or f.is_symlink() or not f.is_file() or f.stat().st_size>500000:
            continue
        raw=f.read_bytes()
        try:
            lines=raw.decode("utf-8-sig").splitlines(keepends=True)
        except UnicodeError:
            continue
        if all(not s.strip() or LINK.fullmatch(s.strip()) for s in lines):
            yield f,raw,lines

def links(folder):
    return list(dict.fromkeys(s.strip() for _,_,lines in inventory(folder) for s in lines if s.strip()))

def summaries(folder):
    for f in sorted(folder.glob('Claude-*.json'),key=lambda p:p.name):
        if not FILE.fullmatch(f.stem+'.txt') or f.is_symlink() or not f.is_file():continue
        try:
            if f.stat().st_size>8000:continue
            report=json.loads(f.read_text('utf-8-sig'))
            start,finish,at=[int(report[k]) for k in ('start','end','at')]
            if not (1577836800000<=start<finish and 0<at-start<86400000):continue
            minutes,seconds=divmod((at-start)//1000,60)
            breakdown=[]
            for key in ('X','Facebook','Reddit'):
                src=report.get('sources',{}).get(key)
                if src:breakdown.append(f"{key} {int(src['ok'])}/{int(src['blocks'])}")
            if not breakdown:breakdown=[f"X {int(report['ok'])}/{int(report['blocks'])}"]
            detail=f"V2 · {minutes} phút {seconds} giây / {(finish-start)//60000} phút · Đã áp dụng / mục đọc · "+' · '.join(breakdown)
            yield at,detail+(' · Chưa ghi lý do dừng' if report.get('done') else ' · Báo cáo dở dang')
        except (ValueError,TypeError,AttributeError,KeyError,OSError):continue

def prune(folder,dead):
    dead=set(dead)
    backup=None
    removed=0
    for f,raw,lines in inventory(folder):
        keep=[line for line in lines if line.strip() not in dead]
        if len(keep)==len(lines): continue
        if backup is None:
            prefix="Backup-Claude-X-"+datetime.now().strftime("%Y%m%d-%H%M%S-")
            backup=Path(tempfile.mkdtemp(prefix=prefix,dir=folder))
        copy=backup/f.name
        copy.write_bytes(raw)
        if copy.read_bytes()!=raw:raise OSError("Backup failed")
        new="".join(keep).encode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8")
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as t:
            tmp=Path(t.name)
            t.write(new)
        try:
            if f.is_symlink() or f.read_bytes()!=raw:raise OSError("Source changed")
            os.replace(tmp,f)
            if f.read_bytes()!=new:raise OSError("Write failed")
            removed+=len(lines)-len(keep)
        finally:
            tmp.unlink(missing_ok=True)
    return {"removed":removed,"backup":backup.name if backup else ""}

def operation(msg):
    folder=Path.home()/"Downloads"
    if msg["op"]=="inventory":return {"urls":links(folder)}
    if msg["op"]=="prune":
        dead=msg.get("dead")
        if not isinstance(dead,list) or not all(isinstance(s,str) and LINK.fullmatch(s) for s in dead):
            return {"error":True}
        return prune(folder,dead)
    return {"error":True}
