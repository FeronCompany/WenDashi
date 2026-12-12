"""磁盘垃圾扫描与清理：只作用于白名单缓存目录，逐文件删除。"""
import ctypes
import os
import time
from ctypes import wintypes

from .winutil import human_size, is_admin

LOCAL = os.environ.get("LOCALAPPDATA", "")
PROGRAMDATA = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
WINDIR = os.environ.get("SystemRoot", r"C:\Windows")
TEMP = os.environ.get("TEMP", os.path.join(LOCAL, "Temp"))

# 允许删除的安全根目录（相对路径判断，避免误删）
SAFE_ROOTS = [TEMP, os.path.join(WINDIR, "Temp"),
              os.path.join(WINDIR, "SoftwareDistribution", "Download"),
              os.path.join(WINDIR, "Minidump"),
              os.path.join(PROGRAMDATA, "Microsoft", "Windows", "WER"),
              os.path.join(WINDIR, "ServiceProfiles", "NetworkService", "AppData", "Local",
                           "Microsoft", "Windows", "DeliveryOptimization"),
              LOCAL]


def _browser_cache_dirs():
    dirs = []
    for vendor, sub in ((r"Microsoft\Edge\User Data", "Edge"),
                        (r"Google\Chrome\User Data", "Chrome"),
                        (r"BraveSoftware\Brave-Browser\User Data", "Brave")):
        base = os.path.join(LOCAL, vendor)
        if not os.path.isdir(base):
            continue
        for prof in ("Default", "Profile 1", "Profile 2", "Profile 3", "Guest Profile"):
            root = os.path.join(base, prof)
            if not os.path.isdir(root):
                continue
            for cache in ("Cache", "Code Cache", "GPUCache", "DawnGraphiteCache",
                          "DawnWebGPUCache", "Service Worker\\CacheStorage",
                          "Service Worker\\ScriptCache", "GrShaderCache"):
                p = os.path.join(root, cache)
                if os.path.isdir(p):
                    dirs.append(p)
    ff = os.path.join(LOCAL, r"Mozilla\Firefox\Profiles")
    if os.path.isdir(ff):
        try:
            for prof in os.listdir(ff):
                for cache in ("cache2", "startupCache", "shader-cache"):
                    p = os.path.join(ff, prof, cache)
                    if os.path.isdir(p):
                        dirs.append(p)
        except OSError:
            pass
    return dirs


def _targets():
    """构造清理目标列表（每次调用重新探测，便于新增浏览器配置后刷新）。"""
    return [
        {"key": "user_temp", "name": "用户临时文件", "risk": "safe", "selected": True,
         "desc": "应用运行时产生的临时文件，可安全删除",
         "paths": [TEMP], "kind": "dir"},
        {"key": "win_temp", "name": "系统临时文件", "risk": "safe", "selected": True,
         "desc": "Windows 临时目录，重启后不再使用的文件",
         "paths": [os.path.join(WINDIR, "Temp")], "kind": "dir"},
        {"key": "browser", "name": "浏览器缓存", "risk": "safe", "selected": True,
         "desc": "Edge / Chrome / Firefox 网页与着色器缓存",
         "paths": _browser_cache_dirs(), "kind": "dir"},
        {"key": "inet_cache", "name": "系统网络缓存", "risk": "safe", "selected": True,
         "desc": "IE / 系统组件下载的网页缓存",
         "paths": [os.path.join(LOCAL, r"Microsoft\Windows\INetCache"),
                   os.path.join(LOCAL, r"Microsoft\Windows\WebCache")], "kind": "dir"},
        {"key": "thumb", "name": "缩略图缓存", "risk": "safe", "selected": True,
         "desc": "资源管理器的缩略图与图标缓存数据库",
         "paths": [os.path.join(LOCAL, r"Microsoft\Windows\Explorer")], "kind": "glob",
         "pattern": "thumbcache_*.db"},
        {"key": "wer", "name": "错误报告与转储", "risk": "safe", "selected": True,
         "desc": "程序崩溃时生成的报告、dump 文件",
         "paths": [os.path.join(PROGRAMDATA, r"Microsoft\Windows\WER"),
                   os.path.join(LOCAL, "CrashDumps"),
                   os.path.join(WINDIR, "Minidump")], "kind": "dir"},
        {"key": "d3d", "name": "图形着色器缓存", "risk": "safe", "selected": True,
         "desc": "DirectX 着色器缓存，删除后会自动重建",
         "paths": [os.path.join(LOCAL, "D3DSCache"),
                   os.path.join(LOCAL, r"NVIDIA\DXCache"),
                   os.path.join(LOCAL, r"NVIDIA\GLCache")], "kind": "dir"},
        {"key": "wu", "name": "Windows 更新缓存", "risk": "medium", "selected": False,
         "desc": "已安装更新的安装包残留，删除可释放大量空间",
         "paths": [os.path.join(WINDIR, r"SoftwareDistribution\Download")], "kind": "dir"},
        {"key": "delivery", "name": "传递优化缓存", "risk": "medium", "selected": False,
         "desc": "Windows 更新点对点分发缓存",
         "paths": [os.path.join(WINDIR, r"ServiceProfiles\NetworkService\AppData\Local"
                                        r"\Microsoft\Windows\DeliveryOptimization")], "kind": "dir"},
        {"key": "recycle", "name": "回收站", "risk": "medium", "selected": False,
         "desc": "已删除但尚未清空的文件",
         "paths": [], "kind": "recycle"},
    ]


# ---------------- 回收站 ----------------
class SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD),
                ("i64Size", ctypes.c_longlong),
                ("i64NumItems", ctypes.c_longlong)]


def recycle_info():
    total, items = 0, 0
    drives = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        root = f"{letter}:\\"
        if os.path.exists(root):
            drives.append(root)
    for root in drives:
        try:
            info = SHQUERYRBINFO()
            info.cbSize = ctypes.sizeof(info)
            if ctypes.windll.shell32.SHQueryRecycleBinW(ctypes.c_wchar_p(root),
                                                        ctypes.byref(info)) == 0:
                total += info.i64Size
                items += info.i64NumItems
        except Exception:
            continue
    return total, items


def empty_recycle():
    try:
        return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7) == 0
    except Exception:
        return False


# ---------------- 扫描 ----------------
def dir_size(path, max_files=400000):
    total = files = 0
    stack = [(path, 0)]
    while stack and files < max_files:
        cur, depth = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if depth < 10:
                                stack.append((e.path, depth + 1))
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                            files += 1
                    except OSError:
                        continue
        except OSError:
            continue
    return total, files


def _glob_files(folder, pattern):
    import fnmatch
    out = []
    try:
        for f in os.listdir(folder):
            if fnmatch.fnmatch(f.lower(), pattern.lower()):
                p = os.path.join(folder, f)
                if os.path.isfile(p):
                    out.append(p)
    except OSError:
        pass
    return out


def scan(progress=None):
    """扫描所有目标，返回结果列表。"""
    results = []
    targets = _targets()
    for i, t in enumerate(targets):
        size = files = 0
        if t["kind"] == "recycle":
            size, files = recycle_info()
        elif t["kind"] == "glob":
            for folder in t["paths"]:
                for p in _glob_files(folder, t["pattern"]):
                    try:
                        size += os.path.getsize(p)
                        files += 1
                    except OSError:
                        pass
        else:
            for p in t["paths"]:
                if os.path.isdir(p):
                    s, f = dir_size(p)
                    size += s
                    files += f
        item = dict(t)
        item.update(size=size, files=files, size_text=human_size(size))
        results.append(item)
        if progress:
            progress(i + 1, len(targets), item)
    results.sort(key=lambda x: x["size"], reverse=True)
    return results


# ---------------- 清理 ----------------
def _under_safe_root(path):
    p = os.path.abspath(path)
    for root in SAFE_ROOTS:
        try:
            r = os.path.abspath(root)
            if p == r or p.startswith(r + os.sep):
                return True
        except Exception:
            continue
    return False


def _delete_tree(path, stats, depth=0):
    if depth > 10 or not _under_safe_root(path):
        return
    try:
        entries = list(os.scandir(path))
    except OSError:
        return
    for e in entries:
        try:
            if e.is_dir(follow_symlinks=False):
                _delete_tree(e.path, stats, depth + 1)
                try:
                    os.rmdir(e.path)
                except OSError:
                    pass
            else:
                size = e.stat(follow_symlinks=False).st_size
                os.remove(e.path)
                stats["bytes"] += size
                stats["files"] += 1
        except OSError:
            stats["errors"] += 1
            if len(stats["samples"]) < 8:
                stats["samples"].append(os.path.basename(e.path))


def clean(keys, progress=None):
    """按 key 清理，返回统计信息。"""
    stats = {"bytes": 0, "files": 0, "errors": 0, "samples": [], "details": []}
    targets = [t for t in _targets() if t["key"] in keys]
    for i, t in enumerate(targets):
        before = stats["bytes"]
        before_files = stats["files"]
        if t["kind"] == "recycle":
            before_size, _ = recycle_info()
            ok = empty_recycle()
            after_size, _ = recycle_info()
            if not ok:
                stats["errors"] += 1
            stats["bytes"] += max(0, before_size - after_size)
        elif t["kind"] == "glob":
            for folder in t["paths"]:
                for p in _glob_files(folder, t["pattern"]):
                    try:
                        stats["bytes"] += os.path.getsize(p)
                        os.remove(p)
                        stats["files"] += 1
                    except OSError:
                        stats["errors"] += 1
        else:
            for p in t["paths"]:
                if os.path.isdir(p):
                    _delete_tree(p, stats)
        stats["details"].append({"name": t["name"], "bytes": stats["bytes"] - before,
                                 "files": stats["files"] - before_files})
        if progress:
            progress(i + 1, len(targets), t["name"])
    stats["freed_text"] = human_size(stats["bytes"])
    stats["need_admin"] = not is_admin()
    return stats


def scan_summary():
    t0 = time.time()
    res = scan()
    total = sum(r["size"] for r in res)
    return {"items": res, "total": total, "total_text": human_size(total),
            "elapsed": round(time.time() - t0, 1)}
