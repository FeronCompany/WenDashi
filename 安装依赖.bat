@echo off
chcp 65001 >nul
title 文大师 - 安装运行环境
cd /d "%~dp0"
echo.
echo   正在检测 Python 与 psutil，缺失时会自动安装……
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup.ps1" -Launch
if errorlevel 1 (
    echo.
    echo   安装未完成，请查看上方提示，或联网后重试。
    pause
)
exit /b 0
