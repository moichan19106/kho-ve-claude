@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
python -X utf8 -B -u native\hunt.py --goal 10 --months 1 --profile "Profile 25" --telegram-list "kenh-cong-khai.txt"
set result=%ERRORLEVEL%
popd
pause
exit /b %result%
