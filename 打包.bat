@echo off
chcp 65001 >nul
title 文大师 - 打包为 exe
cd /d "%~dp0"

echo.
echo   打包 文大师.exe（首次需要联网安装 PyInstaller）
echo   产物只写入指定目录，不会提交进仓库。
echo.
set "DEFAULT=%USERPROFILE%\Documents\文大师发布"
set /p "OUT=请输入输出目录（直接回车使用默认：%DEFAULT%）: "
if "%OUT%"=="" set "OUT=%DEFAULT%"

echo.
echo   输出目录：%OUT%
echo.
python tools\build_exe.py --out "%OUT%"
if errorlevel 1 (
    echo.
    echo   打包失败，请查看上方日志。
    pause
    exit /b 1
)

echo.
echo   打包完成，可直接把该目录或其中的 zip 发给用户。
start "" "%OUT%"
echo.
pause
exit /b 0
