from pathlib import Path
from tempfile import TemporaryDirectory
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
from inventory import links,prune

with TemporaryDirectory() as tmp:
    root=Path(tmp)
    a=root/"Claude-X-2026-12-24.txt"
    b=root/"Claude-X-20261224-201140-1h.txt"
    original=root/"claude trial 10.txt"
    mixed=root/"Claude-X-2026-10-10.txt"
    dead="https://claude.ai/referral/DeadLink12"
    ok="https://claude.ai/referral/VALID_Test"
    login="https://claude.ai/referral/LoginOnly1"
    a.write_bytes((dead+"\r\n"+ok+"\r\n").encode("utf-8-sig"))
    b.write_bytes((dead+"\n"+login+"\n").encode())
    original.write_text(dead)
    mixed.write_text("Notes\n"+dead)
    assert set(links(root))=={dead,ok,login}
    before={x:x.read_bytes() for x in (a,b,original,mixed)}
    report=prune(root,[dead])
    assert report["removed"]==2
    assert set(links(root))=={ok,login}
    assert a.read_bytes()==(ok+"\r\n").encode("utf-8-sig")
    assert b.read_bytes()==(login+"\n").encode()
    assert all((root/report["backup"]/x.name).read_bytes()==before[x] for x in (a,b))
    assert original.read_bytes()==before[original] and mixed.read_bytes()==before[mixed]
    assert prune(root,[dead])["removed"]==0
    multi=root/"Claude-All-20261224-221330-30m.txt"
    multi.write_text(dead+"\n"+ok+"\n")
    assert set(links(root))=={ok,dead,login}
    report=prune(root,[dead])
    assert report["removed"]==1
    assert multi.read_text()==ok+"\n"
    assert (root/report["backup"]/multi.name).read_text()==dead+"\n"+ok+"\n"
    print("PASS inventory, exact URLs, untouched unknown, backup and restoration bytes")
