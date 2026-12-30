@echo off
call "%~dp0radio.cmd" --install
set "status=%errorlevel%"
pause
exit /b %status%
