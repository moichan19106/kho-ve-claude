"""Shared URL validation and page verdict rules."""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CORE = (ROOT/"ui/core.js").read_text(encoding="utf-8")
SHORT = set(json.loads(re.search(r"const shorts = (\[.*?\]);", CORE).group(1)))
DIRECT = {"claude.ai","www.claude.ai"}
ALLOWED = SHORT | DIRECT | {"www."+h for h in SHORT}
FLAGS = ["--disable-background-networking","--disable-extensions","--disable-sync",
         "--no-first-run","--mute-audio","--disable-notifications","--disable-component-update",
         "--disable-features=MediaRouter,Translate,OptimizationHints"]
def clean(raw):
    if not isinstance(raw,str) or len(raw)>2048 or re.search(r'[\s\\]',raw): return None
    try:
        u=urlsplit(raw)
        if u.scheme!="https" or u.netloc not in ALLOWED: return None
        if u.hostname in DIRECT:
            if not re.fullmatch(r"/(?:referral|ref)/[\w-]{6,100}/?",u.path,re.ASCII):return None
            return "https://claude.ai"+u.path.rstrip("/")
        if re.fullmatch(r"/[\w-][\w./~-]{1,199}",u.path,re.ASCII):
            return "https://"+u.hostname+u.path
    except ValueError:
        return None

def unknown(reason,**kwargs):
    return dict(state="unknown",reason=reason,**kwargs)
