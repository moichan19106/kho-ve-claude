"""Offline migration rehearsal. No URL, code or browser data is printed."""
import argparse, hashlib, sqlite3, tempfile, sys, shutil
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
from workspace import initialize
from manage import brief

def check(backup):
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        v3=base/'V3'/'tickets.sqlite3'
        v3.parent.mkdir()
        shutil.copyfile(backup,v3)
        digest=hashlib.sha256(v3.read_bytes()).digest()
        db=initialize(base/'Standalone')
        with closing(db.connect()) as d:
            d.execute('ATTACH DATABASE ? AS old',(str(v3),))
            assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            for table in ('tickets','aliases','events','jobs','queue','x_origin'):
                for a,b in [('main','old'),('old','main')]:
                    assert not d.execute(f"SELECT * FROM {a}.{table} EXCEPT SELECT * FROM {b}.{table}").fetchone(), table
                print(table,d.execute(f'SELECT count(*) FROM main.{table}').fetchone()[0])
            print('posts imported',d.execute('SELECT count(*) FROM read_posts').fetchone()[0])
            print('archived',d.execute('SELECT count(*) FROM tickets WHERE archived').fetchone()[0])
        assert brief(db.path)['stock']==brief(v3)['stock']
        j=db.request(dict(cmd="start",mode="find",minutes=1))
        db.request(dict(cmd='control',action='stop',job=j['id']))
        assert initialize(base/'Standalone').request(dict(cmd='status'))['id']==j['id']
        assert hashlib.sha256(v3.read_bytes()).digest()==digest
        assert brief(v3)['lastJob']['id']<j['id']
        print('PASS snapshot equivalent, independent new writes, legacy file unchanged')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("backup",type=Path,help="A self-contained SQLite backup of V3")
    check(p.parse_args().backup)
