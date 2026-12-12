"""注册表修复：先备份（.reg / 文件副本），再删除或恢复默认值。"""
import os
import shutil
import subprocess
import time
import winreg

from .winutil import CREATE_NO_WINDOW

HIVES = {"HKCU": winreg.HKEY_CURRENT_USER,
         "HKLM": winreg.HKEY_LOCAL_MACHINE,
         "HKCR": winreg.HKEY_CLASSES_ROOT}

FIX_LABELS = {"delvalue": "停用此项", "delkey": "移除项目", "setvalue": "恢复默认值",
              "delfile": "移除启动项"}


def backup_dir():
    base = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                        "文大师", "backup")
    os.makedirs(base, exist_ok=True)
    return base


def _stamp():
    return time.strftime("%Y%m%d_%H%M%S")


def export_key(hive, path, tag="key"):
    """用 reg.exe 导出整棵子树，返回备份文件路径。"""
    full = f"{hive}\\{path}"
    name = "".join(c if c.isalnum() else "_" for c in path.split("\\")[-1])[:28] or "key"
    out = os.path.join(backup_dir(), f"{_stamp()}_{tag}_{name}.reg")
    try:
        p = subprocess.run(["reg", "export", full, out, "/y"], capture_output=True,
                           timeout=15, creationflags=CREATE_NO_WINDOW)
        return out if p.returncode == 0 and os.path.exists(out) else ""
    except Exception:
        return ""


def _rec_delete(root, path):
    subs, vals = [], []
    try:
        with winreg.OpenKey(root, path) as k:
            i = 0
            while True:
                try:
                    subs.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
            i = 0
            while True:
                try:
                    vals.append(winreg.EnumValue(k, i)[0])
                except OSError:
                    break
                i += 1
    except OSError:
        return
    for s in subs:
        _rec_delete(root, path + "\\" + s)
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as k:
            for v in vals:
                try:
                    winreg.DeleteValue(k, v)
                except OSError:
                    pass
    except OSError:
        pass
    try:
        winreg.DeleteKey(root, path)
    except OSError:
        pass


def apply(fix):
    """执行修复动作，返回 {ok, msg, backup}。"""
    kind = fix.get("kind")
    hive = fix.get("hive", "HKCU")
    path = fix.get("path", "")
    name = fix.get("name", "")
    root = HIVES.get(hive)
    if root is None or not path:
        return {"ok": False, "msg": "修复信息不完整", "backup": ""}

    if kind == "delfile":
        target = path
        if not os.path.exists(target):
            return {"ok": True, "msg": "文件已不存在", "backup": ""}
        dest = os.path.join(backup_dir(), f"{_stamp()}_{os.path.basename(target)}")
        try:
            shutil.copy2(target, dest)
            os.remove(target)
            return {"ok": True, "msg": "已移除启动文件（已备份）", "backup": dest}
        except OSError as exc:
            return {"ok": False, "msg": f"移除失败：{exc}", "backup": ""}

    backup = export_key(hive, path, kind)
    try:
        if kind == "delvalue":
            with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
            msg = "已删除该注册表值"
        elif kind == "setvalue":
            value = fix.get("value")
            vtype = {"dword": winreg.REG_DWORD,
                     "multi": winreg.REG_MULTI_SZ}.get(fix.get("type"), winreg.REG_SZ)
            with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, name, 0, vtype, value)
            msg = "已恢复为默认值"
        elif kind == "delkey":
            sub = path + ("\\" + name if name else "")
            _rec_delete(root, sub)
            msg = "已移除该注册表项"
        else:
            return {"ok": False, "msg": "未知操作", "backup": backup}
        return {"ok": True, "msg": msg, "backup": backup}
    except FileNotFoundError:
        return {"ok": True, "msg": "该项已不存在", "backup": backup}
    except PermissionError:
        return {"ok": False, "msg": "权限不足，请以管理员身份运行后再处理", "backup": backup}
    except OSError as exc:
        return {"ok": False, "msg": f"操作失败：{exc}", "backup": backup}
