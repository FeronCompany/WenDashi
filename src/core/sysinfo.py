"""系统与硬件信息采集（psutil + WMI + 注册表，全部容错）。"""
import os
import platform
import socket
import time
from datetime import datetime

import psutil

from .winutil import human_size, human_uptime, ps_json

MEM_TYPES = {20: "DDR", 21: "DDR2", 22: "DDR2 FB-DIMM", 24: "DDR3", 26: "DDR4",
             27: "LPDDR", 28: "LPDDR2", 29: "LPDDR3", 30: "LPDDR4", 34: "DDR5",
             35: "LPDDR5", 0: "未知"}

_WMI_SCRIPT = r"""
$o=[ordered]@{}
$o.cs = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,SystemType,TotalPhysicalMemory,UserName
$o.board = Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product,Version
$o.bios = Get-CimInstance Win32_BIOS | Select-Object Manufacturer,SMBIOSBIOSVersion,ReleaseDate
$o.cpu = Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed,L2CacheSize,L3CacheSize,VirtualizationFirmwareEnabled
$o.mem = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity,Speed,ConfiguredClockSpeed,SMBIOSMemoryType,Manufacturer,DeviceLocator,PartNumber)
$o.gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,DriverDate,AdapterRAM,CurrentHorizontalResolution,CurrentVerticalResolution,VideoProcessor)
$o.disk = @(Get-PhysicalDisk | Select-Object FriendlyName,MediaType,Size,HealthStatus)
$o|ConvertTo-Json -Depth 5 -Compress
"""


def _dict(v):
    return v if isinstance(v, dict) else {}


def _list(v):
    if isinstance(v, list):
        return [x for x in v if isinstance(x, dict)]
    if isinstance(v, dict):
        return [v]
    return []


def _date(v):
    if not v:
        return "--"
    s = str(v)
    try:
        if s.startswith("/Date("):
            ms = int("".join(ch for ch in s if ch.isdigit())[:13])
            return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d")
        return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%Y-%m-%d")
    except Exception:
        return s[:10]


def _wbem_date(s):
    try:
        return datetime.strptime(s[:8], "%Y%m%d").strftime("%Y-%m-%d")
    except Exception:
        return str(s or "--")


def os_info():
    info = {
        "hostname": socket.gethostname(),
        "user": os.environ.get("USERNAME", "--"),
        "arch": platform.machine(),
        "caption": f"Windows {platform.release()}",
        "build": platform.version(),
        "version": platform.version(),
        "display": "--",
        "install_date": "--",
        "uptime": human_uptime(time.time() - psutil.boot_time()),
        "boot": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M"),
        "edition": "--",
        "kernel": platform.win32_ver()[0] or platform.release(),
    }
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            def get(name):
                try:
                    return winreg.QueryValueEx(k, name)[0]
                except OSError:
                    return None
            build = str(get("CurrentBuildNumber") or "")
            ubr = get("UBR")
            info["edition"] = get("EditionID") or get("ProductName") or "--"
            info["display"] = get("DisplayVersion") or get("ReleaseId") or "--"
            info["build"] = build + (f".{ubr}" if ubr else "")
            ts = get("InstallDate") or get("InstallTime")
            if ts:
                info["install_date"] = datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d")
            caption = get("ProductName") or ""
            if int(build or 0) >= 22000:
                caption = caption.replace("Windows 10", "Windows 11")
            info["caption"] = caption or info["caption"]
    except Exception:
        pass
    return info


def physical_disks(raw=None):
    out = []
    for d in _list(raw if raw is not None else ps_json(_WMI_SCRIPT, timeout=25, default={}).get("disk")):
        out.append({
            "name": d.get("FriendlyName") or "--",
            "media": d.get("MediaType") or "--",
            "size": human_size(d.get("Size") or 0, 0),
            "health": d.get("HealthStatus") or "--",
        })
    return out


def collect(fast=False):
    """返回完整系统信息字典；fast=True 时跳过较慢的 WMI 查询。"""
    data = {"os": os_info(), "cpu": {}, "memory": {}, "board": {}, "gpus": [],
            "volumes": [], "nets": [], "system": {}, "phys_disks": [], "counts": {}}

    wmi = {} if fast else ps_json(_WMI_SCRIPT, timeout=25, default={})
    cs, board, bios = _dict(wmi.get("cs")), _dict(wmi.get("board")), _dict(wmi.get("bios"))
    cpu, mem = _dict(wmi.get("cpu")), _list(wmi.get("mem"))

    # ---- CPU ----
    cpu_name = (cpu.get("Name") or "").strip() or platform.processor() or "--"
    freq = psutil.cpu_freq()
    data["cpu"] = {
        "name": cpu_name,
        "cores": cpu.get("NumberOfCores") or psutil.cpu_count(logical=False) or 0,
        "threads": cpu.get("NumberOfLogicalProcessors") or psutil.cpu_count() or 0,
        "max_mhz": round(cpu.get("MaxClockSpeed") or (freq.max if freq else 0) or 0),
        "cur_mhz": round(freq.current) if freq else 0,
        "l2": cpu.get("L2CacheSize") or 0,
        "l3": cpu.get("L3CacheSize") or 0,
        "vt": "已开启" if cpu.get("VirtualizationFirmwareEnabled") else "未开启/未知",
        "load": psutil.cpu_percent(interval=0.35),
    }

    # ---- 内存 ----
    vm = psutil.virtual_memory()
    data["memory"] = {
        "total": vm.total, "used": vm.used, "percent": vm.percent,
        "available": vm.available,
        "modules": [{
            "locator": m.get("DeviceLocator") or "DIMM",
            "size": human_size(m.get("Capacity") or 0, 0),
            "speed": m.get("ConfiguredClockSpeed") or m.get("Speed") or "--",
            "type": MEM_TYPES.get(m.get("SMBIOSMemoryType") or 0, "DDR"),
            "vendor": (m.get("Manufacturer") or "").strip() or "--",
        } for m in mem],
    }

    # ---- 主板 / BIOS / 整机 ----
    data["board"] = {
        "vendor": (board.get("Manufacturer") or "--").strip(),
        "model": (board.get("Product") or "--").strip(),
        "bios_vendor": (bios.get("Manufacturer") or "--").strip(),
        "bios_version": (bios.get("SMBIOSBIOSVersion") or "--").strip(),
        "bios_date": _date(bios.get("ReleaseDate")),
    }
    data["system"] = {
        "vendor": (cs.get("Manufacturer") or "--").strip(),
        "model": (cs.get("Model") or "--").strip(),
        "type": (cs.get("SystemType") or "--").strip(),
    }

    # ---- 显卡 ----
    for g in _list(wmi.get("gpu")):
        name = (g.get("Name") or "").strip()
        if not name:
            continue
        data["gpus"].append({
            "name": name,
            "driver": g.get("DriverVersion") or "--",
            "driver_date": _date(g.get("DriverDate")),
            "vram": human_size(g.get("AdapterRAM") or 0, 0) if g.get("AdapterRAM") else "--",
            "res": (f"{g.get('CurrentHorizontalResolution')}×{g.get('CurrentVerticalResolution')}"
                    if g.get("CurrentHorizontalResolution") else "--"),
        })

    if data["gpus"]:
        try:
            from .monitor import gpu_total_memory
            memmap = {k.lower(): v for k, v in gpu_total_memory().items()}
            for g in data["gpus"]:
                total = memmap.get(g["name"].lower())
                if total:
                    g["vram"] = human_size(total, 0)
        except Exception:
            pass

    # ---- 磁盘卷 ----
    for p in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(p.mountpoint)
        except Exception:
            continue
        if u.total <= 0:
            continue
        data["volumes"].append({
            "device": p.device, "fstype": p.fstype,
            "total": u.total, "used": u.used, "free": u.free, "percent": u.percent,
        })
    data["phys_disks"] = physical_disks(wmi.get("disk")) if not fast else []

    # ---- 网络 ----
    stats = psutil.net_if_stats()
    for name, addrs in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:
            continue
        ip = mac = None
        for a in addrs:
            if a.family == socket.AF_INET and not a.address.startswith("127."):
                ip = ip or a.address
            if getattr(a.family, "name", "") == "AF_LINK" or str(a.family) == "17":
                mac = mac or a.address
        if ip:
            data["nets"].append({"name": name, "ip": ip, "mac": mac or "--",
                                 "speed": stats[name].speed})

    # ---- 计数 ----
    data["counts"] = {
        "processes": len(psutil.pids()),
        "services": _count_services(),
        "startup": startup_count(),
    }
    return data


def _count_services():
    try:
        return sum(1 for s in psutil.win_service_iter() if s.status() == "running")
    except Exception:
        return 0


def startup_count():
    import winreg
    paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
    ]
    n = 0
    for root, path in paths:
        try:
            with winreg.OpenKey(root, path) as k:
                i = 0
                while True:
                    try:
                        winreg.EnumValue(k, i)
                        n += 1
                        i += 1
                    except OSError:
                        break
        except OSError:
            continue
    startup_dirs = [
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
        os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
    ]
    for d in startup_dirs:
        try:
            n += sum(1 for f in os.listdir(d) if not f.lower().endswith(".ini"))
        except OSError:
            pass
    return n
