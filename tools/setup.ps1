#requires -version 5.1
<#
  文大师 · 运行环境一键安装
  检测 Python 3.8+ 与 psutil，缺失时自动下载安装，可选直接启动程序。
  用法： powershell -ExecutionPolicy Bypass -File tools\setup.ps1 [-Launch] [-Quiet]
#>
param(
    [switch]$Launch,
    [switch]$Quiet
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

function Line([string]$text, [string]$color = 'Gray') {
    Write-Host "  $text" -ForegroundColor $color
}

function Get-PythonCmd {
    $cands = @(
        @{ Exe = 'py'; Args = @('-3') },
        @{ Exe = 'python'; Args = @() },
        @{ Exe = 'python3'; Args = @() }
    )
    foreach ($c in $cands) {
        if (-not (Get-Command $c.Exe -ErrorAction SilentlyContinue)) { continue }
        try {
            $out = & $c.Exe @($c.Args + @('-c', 'import sys;print(sys.version_info[0]*100+sys.version_info[1])')) 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) {
                $num = [int]($out | Select-Object -First 1)
                if ($num -ge 308) { return $c }
            }
        } catch { }
    }
    return $null
}

$script:Root = Split-Path -Parent $PSScriptRoot

function Start-App($py) {
    $exe = Join-Path $script:Root '文大师.exe'
    if (Test-Path $exe) {
        Start-Process -FilePath $exe
        Line "已启动 文大师（可执行文件）" 'Green'
        return
    }
    $main = Join-Path $script:Root 'src\main.py'
    if (-not (Test-Path $main)) { Line "未找到 src\main.py，跳过启动" 'Yellow'; return }
    if (Get-Command pythonw -ErrorAction SilentlyContinue) {
        Start-Process -FilePath 'pythonw' -ArgumentList @($main) -WorkingDirectory (Split-Path $main)
    } else {
        Start-Process -FilePath $py.Exe -ArgumentList @($py.Args + @($main)) -WorkingDirectory (Split-Path $main)
    }
    Line "已启动 文大师" 'Green'
}

Write-Host ""
Line "文大师 · 运行环境检测与安装" 'White'
Line "────────────────────────────────────────────" 'DarkGray'

# ---------- 1. Python ----------
$py = Get-PythonCmd
if ($py) {
    $ver = (& $py.Exe @($py.Args + @('--version')) 2>$null) -join ' '
    Line "[1/2] 已检测到 $ver" 'Green'
} else {
    Line "[1/2] 未检测到 Python 3.8+，开始自动安装…" 'Yellow'
    $done = $false

    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Line "使用 winget 安装 Python 3.12（可能需要几分钟）"
        try {
            winget install --id Python.Python.3.12 -e --source winget --scope user `
                --accept-package-agreements --accept-source-agreements --disable-interactivity
            if ($LASTEXITCODE -eq 0) { $done = $true }
        } catch { }
        if (-not $done) { Line "winget 安装未成功，改用官方安装包" 'Yellow' }
    }

    if (-not $done) {
        $url = 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe'
        $dst = Join-Path $env:TEMP 'wds-python-setup.exe'
        Line "正在下载官方安装包（约 25 MB）…"
        try {
            Invoke-WebRequest -Uri $url -OutFile $dst -UseBasicParsing -TimeoutSec 600
        } catch {
            Line "下载失败：$url" 'Red'
            Line "请联网后重试，或手动安装 Python 并勾选 Add python.exe to PATH" 'Red'
            if (-not $Quiet) { Read-Host "按回车键退出" | Out-Null }
            exit 1
        }
        Line "静默安装（仅当前用户，自动加入 PATH）…"
        try {
            Start-Process -FilePath $dst -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_test=0' -Wait
        } catch {
            Line "安装程序启动失败：$($_.Exception.Message)" 'Red'
        }
        Remove-Item $dst -ErrorAction SilentlyContinue
    }

    # 刷新 PATH 后重新探测
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
    $py = Get-PythonCmd
    if (-not $py) {
        Line "Python 安装后仍无法调用，请重启电脑后再次运行本脚本" 'Red'
        if (-not $Quiet) { Read-Host "按回车键退出" | Out-Null }
        exit 1
    }
    Line "Python 安装完成：$((& $py.Exe @($py.Args + @('--version')) 2>$null) -join ' ')" 'Green'
}

# ---------- 2. psutil ----------
Line "[2/2] 检查 psutil 依赖"
$mod = & $py.Exe @($py.Args + @('-c', 'import psutil;print(psutil.__version__)')) 2>$null
if ($LASTEXITCODE -eq 0 -and $mod) {
    Line "psutil $(($mod | Select-Object -First 1)) 已就绪" 'Green'
} else {
    & $py.Exe @($py.Args + @('-m', 'ensurepip', '--upgrade')) 2>$null | Out-Null
    $ok = $false
    foreach ($index in @($null, 'https://pypi.tuna.tsinghua.edu.cn/simple')) {
        $pipArgs = @($py.Args + @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', 'psutil'))
        if ($index) {
            $pipArgs += @('-i', $index)
            Line "使用国内镜像重试…"
        } else {
            Line "正在安装 psutil…"
        }
        & $py.Exe @pipArgs
        if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    }
    if ($ok) {
        Line "psutil 安装完成" 'Green'
    } else {
        Line "psutil 安装失败，请检查网络，或手动执行：pip install psutil" 'Red'
        if (-not $Quiet) { Read-Host "按回车键退出" | Out-Null }
        exit 1
    }
}

Write-Host ""
Line "环境已就绪，可以直接启动 文大师" 'Green'

if ($Launch) {
    Start-App $py
} elseif (-not $Quiet) {
    $answer = Read-Host "现在启动 文大师？(Y/n)"
    if ($answer -eq '' -or $answer -match '^[Yy]') { Start-App $py }
}

if (-not $Quiet) { Read-Host "按回车键关闭" | Out-Null }
