@echo off
setlocal enabledelayedexpansion

rem Headless launcher of wizard_cmd.py, used by the Deadline workers.
rem It is started from a UNC path (\\server\share\...), and cmd.exe can't
rem "cd" into a UNC path: pushd maps a temporary drive letter instead, so
rem the relative paths (python/, wizard_cmd.py and the wizard package)
rem resolve to the right files.
pushd "%~dp0"

rem Running python.exe directly off the network share causes random
rem access violation crashes (DLLs mapped over SMB). Instead, mirror the
rem python/ folder to a local disk cache and run it from there, keeping
rem this network share as the single source of truth for updates.
rem robocopy only transfers files that are missing or different, so this
rem is cheap to run on every launch.

set "LOCAL_CACHE=%LOCALAPPDATA%\wizard\python"

robocopy "python" "%LOCAL_CACHE%" /MIR /R:2 /W:1 /NFL /NDL /NJH /NJS
if !errorlevel! GEQ 8 (
    echo Failed to sync local python cache, falling back to network python.
    set "LOCAL_CACHE=python"
)

rem Exposed so the processes launched by wizard_cmd reuse the local python
set "WIZARD_PYTHON=%LOCAL_CACHE%\python.exe"

"%LOCAL_CACHE%\python.exe" wizard_cmd.py %*
set "WIZARD_EXIT_CODE=!errorlevel!"

popd
exit /b !WIZARD_EXIT_CODE!
