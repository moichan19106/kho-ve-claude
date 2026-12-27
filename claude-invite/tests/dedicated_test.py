"""No real Chrome session or network traffic."""
import sys
import subprocess
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native"))
from host import clean
import dedicated

direct="https://claude.ai/referral/ExampleID"
short="https://t.co/ExampleID"
with patch.object(dedicated.subprocess,"run") as run,patch.object(dedicated.http.client,"HTTPSConnection") as conn:
    res=conn.return_value.getresponse.return_value
    for status,location,state,reason in [
        (429,None,"unknown","limit"),(410,None,"broken","missing"),
        (403,None,"unknown","challenge"),(401,None,"unknown","challenge"),
        (302,"https://claude.ai/referral/?utm_source=test","broken","empty"),
        (302,"https://claude.ai/share/notinvite","unknown","otherpage"),
        (302,"https://example.org/","unknown","outside"),
        (200,None,"unknown","redirect")]:
        res.status=status
        res.getheader.return_value=location
        out=dedicated.check_separate(short,clean)
        assert out["state"]==state and out["reason"]==dedicated.REASONS[reason]
        assert out["throttle"]==(status in (401,403,429)) and out["dest"] is None
    run.assert_not_called()
    res.status=302
    conn.reset_mock()
    res.getheader.side_effect=["/next","https://bit.ly/redirect","https://tinyurl.com/another",
                               direct.replace("claude.ai","WWW.CLAUDE.AI")+"/?source=demo"]
    assert dedicated.destination(short,clean)==(direct,None)
    assert [v.args[0] for v in conn.call_args_list]==["t.co","t.co","bit.ly","tinyurl.com"]
    res.getheader.side_effect=None
    res.getheader.return_value=short
    conn.reset_mock()
    assert dedicated.destination(short,clean)==(None,"redirect")
    assert conn.call_count==1
    run.assert_not_called()
    res.getheader.return_value=direct
    for code in dedicated.REASONS:
        run.return_value=Mock(returncode=0,stdout="verdict="+code+"\n")
        out=dedicated.check_separate(short,clean)
        assert out["dest"]==direct and out["reason"]==dedicated.REASONS[code]
        assert out["throttle"]==(code in ("limit","challenge"))
        assert out["state"]==(code if code in ("ok","dead","login") else "broken" if code in ("empty","missing") else "unknown")
    for exc,key in [(subprocess.TimeoutExpired("test",1),"timeout"),(OSError(),"network")]:
        run.side_effect=exc
        assert dedicated.check_separate(direct,clean)["reason"]==dedicated.REASONS[key]
    print("PASS redirects, distinct verdicts, timeout, network errors and throttling")
