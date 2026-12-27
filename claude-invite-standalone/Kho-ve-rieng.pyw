"""Launch only the control panel. Workers start on an explicit command."""
from pathlib import Path
import runpy
import subprocess
import sys

app=Path(__file__).resolve().parent
pythonw=app/'.venv'/'Scripts'/'pythonw.exe'
if pythonw.exists() and Path(sys.prefix).resolve()!=pythonw.parents[1].resolve():
    subprocess.Popen([str(pythonw),'-B',str(Path(__file__).resolve())],cwd=app,
                     creationflags=subprocess.CREATE_NO_WINDOW)
else:
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(app/'native'))
    runpy.run_path(str(app/'native'/'desktop.py'),run_name='__main__')
