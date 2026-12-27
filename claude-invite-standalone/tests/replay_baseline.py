"""Reconcile the original two sessions against a read-only backup. No URLs in output."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
from collection import priority
from store import SCHEMA
from workspace import initialize


def queued_ids(progress):
    cursor = progress.get("cursor", {}).get("X", {})
    for link in cursor.get("seen", []):
        match = re.fullmatch(r"https://x\.com/\w+/status/(\d+)", link)
        if match:
            yield match[1]


def check_reader(jobs,current):
    # Feed just the historic ID lists before #27 through the actual migration.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"V3").mkdir()
        with closing(sqlite3.connect(root/"V3"/"tickets.sqlite3")) as old:
            old.executescript(SCHEMA)
            for jid,progress in jobs.items():
                if jid >= 27:
                    continue
                seen = [f"https://x.com/test/status/{key}" for key in queued_ids(progress)]
                old.execute("INSERT INTO jobs(id,mode,status,progress) VALUES(?,'find','done',?)",
                            (jid,json.dumps({"cursor":{"X":{"seen":seen}}})))
            old.commit()
        db=initialize(root/"Standalone")
        j=db.request(dict(cmd="start",mode="find",minutes=1))
        rows=[dict(id=key,date="2025-01-01",count=1,items=[]) for key in sorted(current)]
        assert all(priority(db,j,row) is not None for row in rows)
        db.request(dict(cmd="batch",job=j["id"],generation=0,query="replay",term="url",rows=rows))
        reopened=initialize(root/"Standalone")
        x=reopened.request(dict(cmd="status"))["progress"]["sources"]["X"]
        assert (x["blocks"],x["revisited"],x["newPosts"])==(25,21,4)
        assert all(priority(reopened,j,row) is not None for row in rows)
        print("PASS standalone reader recognized 21 prior and 4 new IDs after restart")


def replay(backup):
    with closing(sqlite3.connect(backup.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        jobs = {i: json.loads(p) for i, p in db.execute(
            "SELECT id,progress FROM jobs WHERE mode='find' AND id<=27 ORDER BY id")}
        prior = {key for i, p in jobs.items() if i < 27 for key in queued_ids(p)}
        current = set(queued_ids(jobs[27]))
        report = {"seenBefore": len(prior & current), "firstSeen": len(current - prior)}
        assert (report["seenBefore"], report["firstSeen"]) == (21, 4)
        check_reader(jobs,current)
        for jid, supplements in [(19, [15, 16]), (27, [])]:
            # Supplemental counts are historical evidence from the operator log,
            # not attribution inferred from the old SQLite queue.
            x = jobs[jid]["sources"]["X"]
            inv = jobs[jid]["inventory"]["X"]
            passed = x["candidates"] - x.get("filtered", 0) - x.get("repeated", 0)
            fresh, applied = db.execute(
                """SELECT count(*),coalesce(sum(result='ok'),0) FROM queue
                   WHERE job=? AND source='X' AND fresh=1""", (jid,)).fetchone()
            discarded = sum(inv.get(k, 0) for k in
                            ("known", "archived", "invalid", "merged", "mergedArchived"))
            assert passed + sum(supplements) == discarded + fresh
            assert (passed, fresh, applied) == {19: (81, 41, 1), 27: (45, 0, 0)}[jid]
            report[jid] = dict(panel=passed, manual=supplements, discarded=discarded,
                               fresh=fresh, applied=applied)
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    print(json.dumps(replay(parser.parse_args().backup)))
