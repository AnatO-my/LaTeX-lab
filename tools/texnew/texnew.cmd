@echo off
rem Lets you type `texnew ...` in Command Prompt / PowerShell once this folder is on PATH.
setlocal
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 "%~dp0texnew.py" %*
) else (
  python "%~dp0texnew.py" %*
)
exit /b %ERRORLEVEL%
