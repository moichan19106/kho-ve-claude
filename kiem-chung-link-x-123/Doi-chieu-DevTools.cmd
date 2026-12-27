@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
python -X utf8 -B -u devtools_compare.py
set result=%ERRORLEVEL%
popd
pause
exit /b %result%
