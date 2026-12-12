@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem ---- 优先运行打包好的可执行文件 ----
if exist "文大师.exe" (
    start "" "文大师.exe"
    exit /b 0
)
if exist "dist\文大师.exe" (
    start "" "dist\文大师.exe"
    exit /b 0
)

rem ---- 回退：源码方式运行，先检查 Python 3.8+ 与 psutil ----
where python >nul 2>nul
if errorlevel 1 goto setup

python -c "import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 goto setup

python -c "import psutil" >nul 2>nul
if errorlevel 1 goto setup

where pythonw >nul 2>nul
if errorlevel 1 (
    start "" python "src\main.py"
) else (
    start "" pythonw "src\main.py"
)
exit /b 0

:setup
echo.
echo   未检测到可用的 Python / psutil，正在启动一键安装……
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup.ps1" -Launch
if errorlevel 1 pause
exit /b 0
