"""Register the companion for just this Windows user and extension ID."""
import json, re, sys, winreg
from pathlib import Path

folder=Path(__file__).resolve().parent
host="local.claude.invites"
path=r"Software\Google\Chrome\NativeMessagingHosts"+"\\"+host
manifest=folder/"local.claude.invites.json"
try:
    existing=winreg.QueryValue(winreg.HKEY_CURRENT_USER,path)
except FileNotFoundError:
    existing=None
if existing and Path(existing)!=manifest:
    sys.exit("Another folder owns this registration. Remove it there first.")
if "--remove" in sys.argv:
    if existing:winreg.DeleteKey(winreg.HKEY_CURRENT_USER,path)
    print("Unregistered.")
    sys.exit()
from playwright.sync_api import sync_playwright
eid=sys.argv[1] if len(sys.argv)>1 else input("Chrome extension ID: ").strip()
if not re.fullmatch("[a-p]{32}",eid):sys.exit("Invalid extension ID")
runner=folder/"launch.cmd"
runner.write_text('@echo off\n"'+sys.executable+'" -I -B "%~dp0host.py"\n',encoding="mbcs")
manifest.write_text(json.dumps({"name":host,"description":"Isolated Claude invite checker",
    "type":"stdio","path":str(runner),"allowed_origins":["chrome-extension://"+eid+"/"]}),encoding="utf-8")
with winreg.CreateKey(winreg.HKEY_CURRENT_USER,path) as key:
    winreg.SetValueEx(key,"",0,winreg.REG_SZ,str(manifest))
print("Registered for this user:",eid)
