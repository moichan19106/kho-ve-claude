"""Chrome + DevTools on an isolated desktop, local HTTPS and throwaway profile."""
import sys, tempfile, shutil, subprocess
from pathlib import Path
from browser import ROOT,setup,visits
from desktop_watch import isolated_test

if sys.platform!='win32':raise SystemExit('Windows only')
isolated_test()
sys.stdout=sys.stderr=open(sys.argv[2],'w',encoding='utf8')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    root=Path(tmp)
    server=setup(tmp)
    for script in ('network.ps1','verdict.ps1'):
        shutil.copy(ROOT/'native'/script,root/script)
    src=(ROOT/'native/isolated.ps1').read_text('utf8')
    src=src.replace("Join-Path $env:LOCALAPPDATA 'ClaudeInviteCheck\\Dedicated'","Join-Path $PSScriptRoot 'test-profile'")
    src=src.replace('$browser=Start-Process',
        '$options+=@("--ignore-certificate-errors","--disable-background-networking","--no-proxy-server","--disable-quic",'
        f'"\\\"--host-resolver-rules=MAP * 127.0.0.1:{server.server_port}\\\"")\n$browser=Start-Process'.replace('\\"','""'))
    assert 'test-profile' in src and 'host-resolver-rules' in src
    (root/'isolated.ps1').write_text(src,'utf8')
    try:
        for key,expected in [('Limit','limit'),('Challenge','challenge'),('Dead','guestInvalid'),('Guest','guestValid'),
                             ('Null','noRecord'),('Contest','contest'),('Wrong','conflict')]:
            r=subprocess.run(['pwsh.exe','-NoProfile','-NonInteractive','-File',str(root/'isolated.ps1')],
                input='https://claude.ai/referral/'+key+'Fixture\n',text=True,encoding='utf8',
                capture_output=True,timeout=32,creationflags=subprocess.CREATE_NO_WINDOW)
            print(key,r.returncode,r.stdout,r.stderr[:300],visits[-3:],flush=True)
            assert r.returncode==0 and 'signal='+expected in r.stdout
            if expected in ('limit','challenge'):assert 'verdict='+expected in r.stdout
            assert visits.count(('claude.ai','/api/referral/code/'+key+'Fixture'))==1
    finally:server.shutdown()
