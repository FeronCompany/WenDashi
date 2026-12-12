"""运行环境自检：exe 已内嵌 Python 运行时，这里检查其余系统能力。"""
import os
import shutil
import sys
import tempfile

from . import config
from .winutil import is_admin

SYSTEM_ROOT = os.environ.get("SystemRoot", r"C:\Windows")
STATUS_TEXT = {"ok": "正常", "warn": "受限", "off": "不可用"}


def _row(key, label, status, detail, fix=""):
    return {"key": key, "label": label, "status": status, "detail": detail, "fix": fix}


def powershell_path():
    for name in ("powershell.exe", "pwsh.exe"):
        found = shutil.which(name)
        if found:
            return found
    path = os.path.join(SYSTEM_ROOT, "System32", "WindowsPowerShell", "v1.0",
                        "powershell.exe")
    return path if os.path.isfile(path) else ""


def nvidia_smi_path():
    path = os.path.join(SYSTEM_ROOT, "System32", "nvidia-smi.exe")
    return path if os.path.isfile(path) else ""


def _frozen():
    return bool(getattr(sys, "frozen", False))


def _data_writable():
    try:
        folder = config.config_dir()
        fd, path = tempfile.mkstemp(prefix="wds_", dir=folder)
        os.close(fd)
        os.remove(path)
        return True, folder
    except OSError as exc:
        return False, str(exc)


def collect(deep=False):
    """返回自检项列表；deep=True 时额外探测显卡与温度传感器（较慢）。"""
    rows = []

    try:
        rel = sys.getwindowsversion()
        family = "Windows 11" if rel.build >= 22000 else (
            "Windows 10" if rel.build >= 10240 else "Windows")
        ver = "%s (Build %d)" % (family, rel.build)
    except Exception:
        ver = "Windows"
    rows.append(_row("os", "系统版本", "ok",
                     ver + (" · 单文件运行" if _frozen() else " · 源码运行")))

    ps = powershell_path()
    if ps:
        rows.append(_row("powershell", "PowerShell", "ok",
                         "已就绪，系统信息 / 数字签名 / 注册表备份可用"))
    else:
        rows.append(_row("powershell", "PowerShell", "off",
                         "未找到 powershell.exe，系统概览、签名校验与体检会大幅降级",
                         "在「启用或关闭 Windows 功能」中启用 Windows PowerShell"))

    ok, info = _data_writable()
    rows.append(_row("data", "配置与备份目录", "ok" if ok else "off",
                     ("可写：" + info) if ok else ("不可写：" + info),
                     "" if ok else "检查磁盘空间或杀毒软件的目录保护"))

    admin = is_admin()
    rows.append(_row("admin", "管理员权限", "ok" if admin else "warn",
                     "已获得，可清理系统目录并修复 HKLM 项" if admin
                     else "当前为普通权限，系统目录清理与 HKLM 修复将提示权限不足",
                     "" if admin else "右键程序 → 以管理员身份运行"))

    gpu = nvidia_smi_path()
    detail = "未检测到 nvidia-smi（非 NVIDIA 显卡可忽略）"
    if gpu:
        detail = "已就绪，可读取显卡温度 / 风扇 / 功耗"
    rows.append(_row("gpu", "显卡监控", "ok" if gpu else "warn", detail,
                     "" if gpu else "安装或更新 NVIDIA 驱动后即可显示显卡温度"))

    if deep and ps:
        from . import monitor
        try:
            info = monitor.probe_cpu_temp()
            kind = info.get("kind")
            value = info.get("value")
            if kind == "cpu" and value:
                rows.append(_row("sensor", "CPU 温度传感器", "ok",
                                 "已通过硬件监控读取（约 %.0f ℃）" % value))
            elif value:
                rows.append(_row("sensor", "CPU 温度传感器", "warn",
                                 "仅能读取 ACPI 主板近似值（约 %.0f ℃）" % value,
                                 "运行 LibreHardwareMonitor 可获得精确 CPU 温度"))
            else:
                rows.append(_row("sensor", "CPU 温度传感器", "warn",
                                 "未找到可用的温度数据，监控页将显示“不可用”",
                                 "运行 LibreHardwareMonitor 可获得精确 CPU 温度"))
        except Exception as exc:  # noqa: BLE001
            rows.append(_row("sensor", "CPU 温度传感器", "warn", "探测失败：%s" % exc))
    return rows


def critical_issues(rows=None):
    """启动时需要提醒的问题（目前只有 PowerShell 缺失会影响大量功能）。"""
    rows = rows if rows is not None else collect(deep=False)
    return [r for r in rows if r["status"] == "off" and r["key"] == "powershell"]
