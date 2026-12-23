@echo off
rem HTA-60: bấm đúp để chạy kiểm tra của module trên Windows (ruff, test thuần Python, test Odoo).
rem Lần đầu thêm --setup:  tools\run_tests.cmd --setup     Bỏ phần Docker:  tools\run_tests.cmd --fast
chcp 65001 >nul
set PYTHONUTF8=1
set PY=
where py >nul 2>&1 && py -3.12 --version >nul 2>&1 && set PY=py -3.12
if not defined PY where python >nul 2>&1 && set PY=python
if not defined PY (
    echo Khong tim thay Python. Cai Python 3.12 tu python.org, tick "Add python.exe to PATH", roi chay lai.
    pause
    exit /b 1
)
%PY% "%~dp0run_tests.py" %*
set CODE=%ERRORLEVEL%
echo.
pause
exit /b %CODE%
