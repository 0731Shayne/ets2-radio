@echo off
call "%~dp0radio.cmd" --restore
set "status=%errorlevel%"
pause
exit /b %status%
