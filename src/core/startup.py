"""启动项管理：枚举、启动影响估算、启用/禁用（可逆）。

禁用做法：Run 类注册表值移动到 HKCU\\Software\\文大师\\Startup 存档后删除原值；
启动文件夹项目改名为 *.disabled。两者都能一键恢复。
"""
import hashlib
import os
import time
import winreg

import psutil

from . import regfix
from .registry import RUN_KEYS, resolve_exe
from .winutil import human_size

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
DISABLED_ROOT = r"Software\文大师\Startup"
DISABLED_SUFFIX = ".disabled"


def _item_id(hive, path, name):
    return hashlib.md5(f"{hive}|{path}|{name}".encode("utf-8")).hexdigest()[:14]


def _values(root, path):
    out = []
    try:
        with winreg.OpenKey(root, path) as k:
            i = 0
            while True:
                try:
                    name, val, typ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out.append((name, val, typ))
                i += 1
    except OSError:
        pass
    return out


# ---------------- 进程占用 ----------------
def _process_index():
    """采集进程的内存/CPU，用于估算启动项的实际资源占用。"""
    procs = []
    for p in psutil.process_iter(["pid", "name", "exe", "memory_info"]):
        try:
            info = p.info
            mem = info["memory_info"].rss if info.get("memory_info") else 0
            procs.append({"pid": info["pid"], "name": (info.get("name") or "").lower(),
                          "exe": (info.get("exe") or ""), "mem": mem, "cpu": 0.0})
        except Exception:
            continue
    # 让 cpu_percent 有一个可用的采样间隔
    for p in psutil.process_iter(["cpu_percent"]):
        pass
    time.sleep(0.25)
    cpu = {}
    for p in psutil.process_iter(["pid", "cpu_percent"]):
        try:
            cpu[p.info["pid"]] = p.info["cpu_percent"] or 0.0
        except Exception:
            continue
    ncpu = psutil.cpu_count() or 1
    for pr in procs:
        pr["cpu"] = cpu.get(pr["pid"], 0.0) / ncpu
    return procs


def _usage(exe, procs):
    """匹配同名/同路径进程，返回 (内存, CPU, 进程数)。"""
    if not exe:
        return 0, 0.0, 0
    target = os.path.normcase(os.path.abspath(exe)) if os.path.isabs(exe) else ""
    base = os.path.basename(exe).lower()
    mem, cpu, count = 0, 0.0, 0
    for pr in procs:
        pexe = os.path.normcase(pr["exe"]) if pr["exe"] else ""
        if target and pexe == target:
            mem += pr["mem"]
            cpu += pr["cpu"]
            count += 1
        elif not pexe and pr["name"] == base:
            mem += pr["mem"]
            cpu += pr["cpu"]
            count += 1
        elif pexe and os.path.basename(pexe) == base:
            mem += pr["mem"]
            cpu += pr["cpu"]
            count += 1
    return mem, round(cpu, 1), count


# ---------------- 影响估算 ----------------
def _estimate(exe, kind):
    size = os.path.getsize(exe) if exe and os.path.isfile(exe) else 0
    base = {"registry": 85, "folder": 65}.get(kind, 80)
    ms = base + min(1400, size / (1024 * 1024) * 9)
    return size, int(ms)


def _level(ms, mem, cpu):
    score = ms + mem / (1024 * 1024) * 4 + cpu * 8
    if score >= 1500:
        return "high"
    if score >= 600:
        return "medium"
    return "low"


# ---------------- 禁用记录 ----------------
def _save_record(item, raw_value, vtype):
    key = DISABLED_ROOT + "\\" + item["id"]
    try:
        with winreg.CreateKeyEx(HKCU, key, 0, winreg.KEY_ALL_ACCESS) as k:
            winreg.SetValueEx(k, "hive", 0, winreg.REG_SZ, item["hive"])
            winreg.SetValueEx(k, "path", 0, winreg.REG_SZ, item["reg_path"])
            winreg.SetValueEx(k, "name", 0, winreg.REG_SZ, item["reg_name"])
            winreg.SetValueEx(k, "value", 0, winreg.REG_SZ, raw_value)
            winreg.SetValueEx(k, "vtype", 0, winreg.REG_DWORD, int(vtype))
            winreg.SetValueEx(k, "cmd", 0, winreg.REG_SZ, item["cmd"])
            winreg.SetValueEx(k, "label", 0, winreg.REG_SZ, item["source"])
        return True
    except OSError:
        return False


def _records():
    out = {}
    try:
        with winreg.OpenKey(HKCU, DISABLED_ROOT) as root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                rec = {}
                try:
                    with winreg.OpenKey(root, sub) as k:
                        for name in ("hive", "path", "name", "value", "vtype", "cmd", "label"):
                            try:
                                rec[name] = winreg.QueryValueEx(k, name)[0]
                            except OSError:
                                rec[name] = None
                except OSError:
                    continue
                out[sub] = rec
    except OSError:
        pass
    return out


def _drop_record(item_id):
    try:
        with winreg.OpenKey(HKCU, DISABLED_ROOT + "\\" + item_id, 0, winreg.KEY_ALL_ACCESS) as k:
            hive = winreg.QueryValueEx(k, "hive")[0]
            path = winreg.QueryValueEx(k, "path")[0]
            name = winreg.QueryValueEx(k, "name")[0]
            value = winreg.QueryValueEx(k, "value")[0]
            vtype = winreg.QueryValueEx(k, "vtype")[0]
            cmd = winreg.QueryValueEx(k, "cmd")[0]
            label = winreg.QueryValueEx(k, "label")[0]
        root = HKLM if hive == "HKLM" else HKCU
        with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, int(vtype), value)
        winreg.DeleteKey(HKCU, DISABLED_ROOT + "\\" + item_id)
        return {"ok": True, "msg": "已恢复自启动", "cmd": cmd, "label": label}
    except PermissionError:
        return {"ok": False, "msg": "权限不足，请以管理员身份运行"}
    except OSError as exc:
        return {"ok": False, "msg": f"恢复失败：{exc}"}


# ---------------- 枚举 ----------------
def _folder_entries():
    items = []
    folders = [
        ("用户启动文件夹", os.path.join(os.environ.get("APPDATA", ""),
                                  r"Microsoft\Windows\Start Menu\Programs\Startup")),
        ("公共启动文件夹", os.path.join(os.environ.get("PROGRAMDATA", ""),
                                  r"Microsoft\Windows\Start Menu\Programs\Startup")),
    ]
    for label, folder in folders:
        if not os.path.isdir(folder):
            continue
        try:
            files = sorted(os.listdir(folder))
        except OSError:
            continue
        for f in files:
            full = os.path.join(folder, f)
            if not os.path.isfile(full) or f.lower() == "desktop.ini":
                continue
            enabled = not f.lower().endswith(DISABLED_SUFFIX)
            display = f if enabled else f[:-len(DISABLED_SUFFIX)]
            items.append({
                "id": _item_id("FOLDER", folder, f),
                "kind": "folder", "source": label, "name": display,
                "cmd": full, "exe": full, "enabled": enabled,
                "reg_path": folder, "reg_name": f, "hive": "FOLDER",
                "location": folder,
            })
    return items


def collect():
    """列出全部启动项（含已禁用项），并附带资源占用与耗时估算。"""
    items = []
    for root, path, label in RUN_KEYS:
        hive = "HKLM" if root == HKLM else "HKCU"
        for name, val, typ in _values(root, path):
            cmd = os.path.expandvars(str(val)) if isinstance(val, str) else str(val)
            exe = resolve_exe(cmd)
            items.append({
                "id": _item_id(hive, path, name), "kind": "registry", "source": label,
                "name": name or "(默认)", "cmd": cmd, "exe": exe, "enabled": True,
                "hive": hive, "reg_path": path, "reg_name": name, "vtype": typ,
                "location": f"{hive}\\{path}",
            })
    for rec_id, rec in _records().items():
        hive = rec.get("hive") or "HKCU"
        cmd = rec.get("cmd") or ""
        items.append({
            "id": rec_id, "kind": "registry", "source": rec.get("label") or "注册表",
            "name": rec.get("name") or "(默认)", "cmd": cmd, "exe": resolve_exe(cmd),
            "enabled": False, "hive": hive, "reg_path": rec.get("path") or "",
            "reg_name": rec.get("name") or "", "vtype": int(rec.get("vtype") or 1),
            "location": f"{hive}\\{rec.get('path')}",
        })
    items.extend(_folder_entries())

    procs = _process_index()
    for it in items:
        mem, cpu, count = _usage(it["exe"], procs)
        size, ms = _estimate(it["exe"], it["kind"])
        it.update(mem=mem, mem_text=human_size(mem) if mem else "未运行",
                  cpu=cpu, procs=count, size=size, ms=ms,
                  size_text=human_size(size) if size else "文件缺失",
                  level=_level(ms, mem, cpu) if it["enabled"] else "off")
    items.sort(key=lambda x: (not x["enabled"], -x["ms"]))
    return items


# ---------------- 开关 ----------------
def disable(item):
    """取消自启动：备份后移除（可恢复）。"""
    if item["kind"] == "folder":
        src = item["cmd"]
        if not src.lower().endswith(DISABLED_SUFFIX):
            dst = src + DISABLED_SUFFIX
            try:
                os.rename(src, dst)
                return {"ok": True, "msg": "已取消自启动（文件已改名，可恢复）"}
            except OSError as exc:
                return {"ok": False, "msg": f"操作失败：{exc}"}
        return {"ok": True, "msg": "已是禁用状态"}

    root = HKLM if item["hive"] == "HKLM" else HKCU
    try:
        with winreg.OpenKey(root, item["reg_path"], 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
            raw, vtype = winreg.QueryValueEx(k, item["reg_name"])
    except FileNotFoundError:
        return {"ok": False, "msg": "该项已不存在，请刷新"}
    except OSError as exc:
        return {"ok": False, "msg": f"读取失败：{exc}"}
    regfix.export_key(item["hive"], item["reg_path"], "startup")
    if not _save_record(item, str(raw), vtype):
        return {"ok": False, "msg": "写入备份失败，已中止操作"}
    try:
        with winreg.OpenKey(root, item["reg_path"], 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, item["reg_name"])
        return {"ok": True, "msg": "已取消自启动（可随时重新开启）"}
    except OSError as exc:
        try:  # 删除失败则撤销刚写入的存档，避免出现重复项
            winreg.DeleteKey(HKCU, DISABLED_ROOT + "\\" + item["id"])
        except OSError:
            pass
        if isinstance(exc, PermissionError):
            return {"ok": False, "msg": "权限不足，请以管理员身份运行"}
        return {"ok": False, "msg": f"删除失败：{exc}"}


def enable(item):
    """重新开启：从存档恢复到原位置，或还原被改名的文件。"""
    if item["kind"] == "folder":
        src = item["cmd"]
        dst = src[:-len(DISABLED_SUFFIX)] if src.lower().endswith(DISABLED_SUFFIX) else src
        try:
            if not os.path.exists(dst):
                os.rename(src, dst)
            return {"ok": True, "msg": "已恢复自启动"}
        except OSError as exc:
            return {"ok": False, "msg": f"操作失败：{exc}"}
    return _drop_record(item["id"])
