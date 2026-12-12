"""通用 Windows 辅助：静默调用 PowerShell、注册表读取、管理员判断。"""
import ctypes
import json
import os
import subprocess
import tempfile

CREATE_NO_WINDOW = 0x08000000
PS = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                  "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
PRELUDE = ("$ErrorActionPreference='SilentlyContinue';"
           "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;")


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_ps(script, timeout=30):
    """执行 PowerShell 脚本，返回 stdout 文本（失败返回空串）。"""
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        p = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-Command", PRELUDE + script],
                           capture_output=True, timeout=timeout, startupinfo=si,
                           creationflags=CREATE_NO_WINDOW)
        return p.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def ps_json(script, timeout=30, default=None):
    """PowerShell 输出转 JSON 对象。"""
    raw = run_ps(script, timeout)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def run_ps_file(script_text, timeout=60):
    """把脚本写入临时文件执行，避免超长命令行的转义问题。"""
    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(script_text)
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        p = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-File", path],
                           capture_output=True, timeout=timeout, startupinfo=si,
                           creationflags=CREATE_NO_WINDOW)
        return p.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return ""
    finally:
        try:
            os.remove(path)
        except Exception:
            pass


def human_size(n, digits=1):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.{digits}f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024


def human_uptime(seconds):
    seconds = int(seconds or 0)
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"{d} 天 {h} 小时"
    if h:
        return f"{h} 小时 {m} 分"
    return f"{m} 分钟"
