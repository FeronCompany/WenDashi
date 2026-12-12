"""已安装应用：枚举、运行占用、风险侦测与卸载；支持手动标记信任。"""
import ctypes
import hashlib
import os
import re
import subprocess
import time
import winreg

from . import config
from .startup import _process_index, _usage
from .winsig import check_signatures
from .winutil import CREATE_NO_WINDOW, is_admin

LEVEL_TEXT_CN = {"high": "高危", "medium": "可疑", "low": "关注", "safe": "正常"}

HKLM, HKCU = winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER

UNINSTALL_KEYS = [
    (HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "机器"),
    (HKLM, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", "机器 32位"),
    (HKCU, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "当前用户"),
]

SKIP_NAME = re.compile(r"^(KB\d{6,}|Security Update|Update for |Hotfix|Microsoft Visual C\+\+ \d{4} Redistributable)",
                       re.I)

SECURITY_WORDS = ("杀毒", "反病毒", "安全卫士", "电脑管家", "安全管家", "管家", "卫士", "防护",
                  "防火墙", "病毒", "木马", "查杀", "电脑医生", "安全中心", "杀软", "安全软件",
                  "杀毒软件", "安全防护")
STRONG_JUNK = ("优化", "加速", "清理", "垃圾", "体检", "急救", "修复", "抢票", "下载器",
               "驱动人生", "驱动精灵", "安全工具", "工具箱")
JUNK_WORDS = STRONG_JUNK

KNOWN_VENDORS = ("microsoft", "360", "奇虎", "qihoo", "tencent", "腾讯", "kingsoft", "金山",
                 "huorong", "火绒", "kaspersky", "卡巴斯基", "eset", "avast", "avira",
                 "bitdefender", "mcafee", "symantec", "norton", "trend micro", "趋势",
                 "baidu", "百度", "lenovo", "联想", "dell", "hp inc", "intel", "nvidia",
                 "advanced micro devices", "realtek", "adobe", "google", "valve",
                 "jetbrains", "wps", "oracle", "python software foundation", "gitkraken")

LEVEL_ORDER = {"safe": 0, "low": 1, "medium": 2, "high": 3}


# ---------------- 信任名单 ----------------
def trust_key(name, publisher):
    raw = f"{(name or '').strip().lower()}|{(publisher or '').strip().lower()}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def trusted_map():
    data = config.load().get("trusted_apps")
    return data if isinstance(data, dict) else {}


def set_trust(item, on):
    """把应用加入/移出本地信任名单（保存在 settings.json）。"""
    data = dict(trusted_map())
    key = trust_key(item.get("name"), item.get("publisher"))
    if on:
        data[key] = {"name": item.get("name") or "", "publisher": item.get("publisher") or "",
                     "time": time.strftime("%Y-%m-%d %H:%M")}
    else:
        data.pop(key, None)
    config.save({"trusted_apps": data})
    return {"ok": True, "trusted": bool(on),
            "msg": f"已将「{item.get('name')}」标记为信任" if on
            else f"已将「{item.get('name')}」移出信任名单"}


def _read(root, path, name):
    try:
        with winreg.OpenKey(root, path) as k:
            val = winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None
    if isinstance(val, (str, int)):
        return val
    return str(val)


def _subkeys(root, path):
    out = []
    try:
        with winreg.OpenKey(root, path) as k:
            i = 0
            while True:
                try:
                    out.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
    except OSError:
        pass
    return out


def _icon_exe(icon):
    """从 DisplayIcon 里取出可执行文件路径。"""
    if not icon:
        return ""
    s = str(icon).strip()
    if s.startswith('"'):
        end = s.find('"', 1)
        if end > 0:
            return s[1:end]
    if "," in s:
        s = s.rsplit(",", 1)[0]
    s = s.strip().strip('"')
    if s.lower().endswith((".exe", ".dll")):
        return s if s.lower().endswith(".exe") else ""
    return ""


def _usage_of(exe, location, procs):
    base = os.path.basename(exe).lower() if exe else ""
    loc = os.path.normcase(location.rstrip("\\")) if location else ""
    mem, cpu, count = 0, 0.0, 0
    for pr in procs:
        pexe = os.path.normcase(pr["exe"]) if pr["exe"] else ""
        hit = False
        if pexe and base and os.path.basename(pexe) == base:
            hit = True
        elif pexe and loc and pexe.startswith(loc + "\\"):
            hit = True
        if hit:
            mem += pr["mem"]
            cpu += pr["cpu"]
            count += 1
    return mem, round(cpu, 1), count


def _bump(level, target):
    return target if LEVEL_ORDER.get(target, 0) > LEVEL_ORDER.get(level, 0) else level


def _risk(item, sigmap):
    """返回 (等级, 原因列表, 是否安全类)。"""
    name = item["name"]
    pub = (item.get("publisher") or "")
    low_pub = pub.lower()
    loc = (item.get("location") or "").lower()
    exe = item.get("exe") or ""
    sec = any(w in name for w in SECURITY_WORDS)
    strong = any(w in name for w in STRONG_JUNK)
    known = any(v in low_pub for v in KNOWN_VENDORS)
    sig = sigmap.get(os.path.normcase(exe)) if exe else None
    signed = bool(sig and sig.get("valid"))
    trusted = signed or known
    reasons = []
    level = "safe"

    if sec:
        if trusted:
            level = "low"
            reasons.append("安全/管家类软件，来源可识别，请确认是否本人安装")
        else:
            level = "high"
            reasons.append("以“管家/杀毒/卫士”命名，但发布者与签名均不可识别，常见于推广或流氓软件")
        if strong and not trusted:
            reasons.append("名称同时包含“优化/加速/清理”等诱导性词汇")
    elif strong:
        level = "low" if trusted else "medium"
        reasons.append("名称包含“优化/加速/清理”等推广类词汇")

    if not pub.strip():
        reasons.append("缺少发布者信息")
        level = _bump(level, "low")
    if not item.get("uninstall"):
        reasons.append("缺少卸载入口（可能为残留记录）")
        level = _bump(level, "low")
    suspicious_loc = bool(loc) and (
        "\\users\\public\\" in loc or "\\programdata\\" in loc
        or ("\\appdata\\" in loc and "\\programs\\" not in loc))
    if suspicious_loc and not pub.strip():
        reasons.append("安装在用户目录/公共目录，且缺少发布者信息")
        level = _bump(level, "low")
    if sig is not None:
        if signed:
            reasons.append(f"数字签名有效：{sig.get('signer') or '第三方'}")
        else:
            level = _bump(level, "medium" if (sec or strong) else "low")
            reasons.append("可执行文件未签名")
    elif exe and not os.path.isfile(exe):
        reasons.append("登记的程序文件不存在（可能已卸载或路径失效）")
        level = _bump(level, "low")
    return level, reasons, sec


def collect(progress=None):
    """枚举已安装应用（已合并重复项），附带运行占用与风险评级。"""
    def tick(pct, text):
        if progress:
            progress(text, pct)

    tick(10, "读取卸载注册表…")
    raw, seen = [], set()
    for root, path, arch in UNINSTALL_KEYS:
        for sub in _subkeys(root, path):
            keyp = path + "\\" + sub
            name = _read(root, keyp, "DisplayName")
            if not name or not str(name).strip():
                continue
            if _read(root, keyp, "SystemComponent") == 1:
                continue
            if _read(root, keyp, "ParentKeyName"):
                continue
            name = str(name).strip()
            if SKIP_NAME.match(name):
                continue
            version = str(_read(root, keyp, "DisplayVersion") or "").strip()
            key = (name.lower(), version.lower())
            if key in seen:
                continue
            seen.add(key)
            icon = _read(root, keyp, "DisplayIcon") or ""
            loc = str(_read(root, keyp, "InstallLocation") or "").strip()
            raw.append({
                "id": sub,
                "name": name,
                "version": version,
                "publisher": str(_read(root, keyp, "Publisher") or "").strip(),
                "location": loc,
                "exe": _icon_exe(icon),
                "uninstall": str(_read(root, keyp, "UninstallString") or "").strip(),
                "date": str(_read(root, keyp, "InstallDate") or "").strip(),
                "size": int(_read(root, keyp, "EstimatedSize") or 0) * 1024,
                "hive": "HKLM" if root == HKLM else "HKCU",
                "arch": arch,
                "reg_path": keyp,
            })

    tick(40, "匹配运行中的进程…")
    procs = _process_index()
    for it in raw:
        mem, cpu, cnt = _usage_of(it["exe"], it["location"], procs)
        it.update(mem=mem, cpu=cpu, procs=cnt, running=cnt > 0)

    tick(65, "校验可疑程序签名…")
    need = [it["exe"] for it in raw
            if it["exe"] and os.path.isfile(it["exe"])
            and (any(w in it["name"] for w in SECURITY_WORDS + JUNK_WORDS)
                 or not it["publisher"])]
    sigmap = check_signatures(need[:60]) if need else {}

    tick(90, "生成风险评估…")
    trust = trusted_map()
    for it in raw:
        level, reasons, sec = _risk(it, sigmap)
        trusted = trust_key(it["name"], it["publisher"]) in trust
        it.update(base_level=level, base_reasons=reasons, security=sec, trusted=trusted,
                  size_text=(f"{it['size'] / 1024 / 1024:.0f} MB" if it["size"] else ""))
        if trusted:
            it.update(level="safe",
                      reasons=[f"已在信任名单中（原始评级：{LEVEL_TEXT_CN.get(level, level)}）"])
        else:
            it.update(level=level, reasons=reasons)
    raw.sort(key=lambda x: (-LEVEL_ORDER[x["level"]], not x["running"], x["name"].lower()))
    return raw


def uninstall(item):
    """启动官方卸载程序（HKLM 项在非管理员下尝试提权）。"""
    cmd = (item.get("uninstall") or "").strip()
    if not cmd:
        return {"ok": False, "msg": "该应用没有提供卸载命令，请到「设置 → 应用」中卸载"}
    try:
        if item.get("hive") == "HKLM" and not is_admin():
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe",
                                                     "/c " + cmd, None, 1)
            ok = rc > 32
        else:
            subprocess.Popen(["cmd.exe", "/c", cmd], creationflags=CREATE_NO_WINDOW)
            ok = True
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "msg": f"启动卸载程序失败：{exc}"}
    if not ok:
        return {"ok": False, "msg": "启动卸载程序被拒绝，请以管理员身份运行本程序后重试"}
    return {"ok": True, "msg": "已启动官方卸载程序，请在弹出的窗口中完成卸载"}


def open_location(item):
    path = item.get("location") or (os.path.dirname(item["exe"]) if item.get("exe") else "")
    if not path or not os.path.isdir(path):
        return {"ok": False, "msg": "未找到安装目录"}
    try:
        os.startfile(path)
        return {"ok": True, "msg": f"已打开：{path}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "msg": f"打开失败：{exc}"}
