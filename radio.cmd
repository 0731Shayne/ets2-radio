@echo off
setlocal
python -I -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto use_python
py -3 -I -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto use_py
echo ETS2 Radio needs Python 3.11 or newer. Please install Python and reopen this terminal.
exit /b 1

:use_python
python -I -B "%~dp0radio.py" %*
exit /b %errorlevel%

:use_py
py -3 -I -B "%~dp0radio.py" %*
exit /b %errorlevel%
