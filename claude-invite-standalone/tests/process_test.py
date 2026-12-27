"""Verify worker handover with a temporary install, temporary LOCALAPPDATA and local pages."""
from pathlib import Path
import json,os,shutil,subprocess,sys,tempfile,time
from desktop_watch import DesktopWatch

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp, DesktopWatch():
    folder=Path(tmp)
    app=folder/'app'
    for component in ('native','ui'):
        shutil.copytree(root/component,app/component)
    wrapper=app/'native'/'worker.py'
    # The child is the real worker with a local route instead of external X.
    script=wrapper.read_text('utf8')
    assert 'w=Worker(db,job)' in script
    script=script.replace('w=Worker(db,job)','w=Worker(db,job,fixture=local_only)')
    script=script.replace("if __name__==",'''async def local_only(route):
    await route.fulfill(content_type='text/html',body='<main>Loading</main>')
    (Path(__file__).parent/('loaded'+sys.argv[2])).touch()

import sys
from pathlib import Path
if __name__==''')
    wrapper.write_text(script,'utf8')
    env=dict(os.environ,LOCALAPPDATA=tmp,PYTHONIOENCODING='utf-8',
             PLAYWRIGHT_BROWSERS_PATH=os.environ.get('PLAYWRIGHT_BROWSERS_PATH',
                str(Path(os.environ['LOCALAPPDATA'])/'ms-playwright')))
    def run(*args):
        return json.loads(subprocess.check_output([sys.executable,'-B','native/manage.py',*args],
                          cwd=app,env=env,encoding='utf8'))
    def wait(generation):
        end=time.monotonic()+22
        while not (wrapper.parent/f'loaded{generation}').exists():
            job=run('brief')['lastJob']
            if job['status']!='running' or time.monotonic()>end:
                raise AssertionError(job)
            time.sleep(.15)
    try:
        initial=run('find-x','--minutes','1')
        wait(0)
        info=run("brief")
        assert info["lastJob"]["id"]==initial["id"] and info['workerAgeMs']<2000
        assert run('pause')['status']=='paused'
        hold=folder/'ClaudeInviteCheck/Standalone/state/claude.ai/attention.json'
        hold.parent.mkdir(parents=True,exist_ok=True)
        hold.write_text('{"source":"claude.ai","reason":"HTTP 403"}',encoding='utf8')
        failed=subprocess.run([sys.executable,'-B','native/manage.py','resume'],
            cwd=app,env=env,capture_output=True)
        assert failed.returncode!=0 and b'403' in failed.stderr
        assert run('brief')['lastJob']['status']=='paused' and not (wrapper.parent/'loaded1').exists()
        hold.unlink()
        assert run('resume')['status']=='running'
        wait(1)
        info=run('brief')
        assert info['lastJob']['status']=='running' and info['workerAgeMs']<2000
        assert run('stop')['status']=='done'
        print('PASS child continued, blocked resume refused, released test hold, handover and stop')
    finally:
        if (run('brief')['lastJob'] or {}).get('status')=='running':
            run("stop")
        # Give the owned children time to close resources on Windows.
        time.sleep(2)
