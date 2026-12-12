"""注册表体检：自动启动项、服务、系统策略、文件关联、浏览器劫持等篡改检测。"""
import os
import winreg

from .winsig import check_signatures

HKLM, HKCU, HKCR = winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER, winreg.HKEY_CLASSES_ROOT
WINDIR = os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows"))

RUN_KEYS = [
    (HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKLM\\Run"),
    (HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM\\RunOnce"),
    (HKLM, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "HKLM\\Run (32位)"),
    (HKLM, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM\\RunOnce (32位)"),
    (HKCU, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKCU\\Run"),
    (HKCU, r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce", "HKCU\\RunOnce"),
    (HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run", "HKLM\\Policies\\Run"),
    (HKCU, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run", "HKCU\\Policies\\Run"),
]

EXTS = (".exe", ".sys", ".dll", ".com", ".scr", ".bat", ".cmd", ".vbs", ".js", ".hta", ".ps1")
SCRIPT_EXTS = (".vbs", ".js", ".jse", ".hta", ".vbe", ".wsf", ".ps1", ".bat", ".cmd", ".scr")

HIGH_PATTERNS = [
    ("-enc", 40), ("-encodedcommand", 40), ("frombase64", 40), ("downloadstring", 40),
    ("invoke-expression", 40), ("iex ", 35), ("mshta", 40), ("certutil -urlcache", 40),
    ("certutil -decode", 40), ("bitsadmin /transfer", 40), ("regsvr32 /s /u /i:", 40),
    ("javascript:", 35), ("vbscript:", 35), ("-windowstyle hidden", 30), ("-w hidden", 30),
    ("vssadmin delete", 40),
]

SUSPICIOUS_DIRS = [
    ("\\temp\\", 30), ("\\tmp\\", 30), ("\\downloads\\", 30), ("\\$recycle.bin", 40),
    ("\\appdata\\local\\temp", 40), ("\\users\\public", 30), ("\\perflogs", 30),
    ("\\appdata\\roaming", 18), ("\\appdata\\local", 18), ("\\programdata\\", 18),
]

SYSTEM_LIKE_NAMES = ["windows update", "windows defender", "securityhealth", "system",
                     "windows security", "microsoft update", "windowsnt", "antivirus"]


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


def _value(root, path, name):
    try:
        with winreg.OpenKey(root, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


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


def _expand(val):
    return os.path.expandvars(val) if isinstance(val, str) else val


def resolve_exe(cmd):
    """从命令行中提取可执行文件路径。"""
    if not cmd:
        return ""
    s = os.path.expandvars(str(cmd).strip())
    if s.startswith('"'):
        end = s.find('"', 1)
        return s[1:end] if end > 0 else s[1:]
    low = s.lower()
    if low.startswith("\\systemroot\\"):
        return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), s[13:])
    if s.startswith("\\??\\"):
        return s[4:]
    if low.startswith("system32\\") or low.startswith("syswow64\\"):
        return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), s)
    cands = [(i + len(e), e) for e in EXTS for i in [low.find(e)] if i > 0]
    if cands:
        return s[:min(cands)[0]]
    return s.split(" ")[0]


def _analyze(cmd, exe, sigmap, name=""):
    """返回 (风险分数, 原因列表)。"""
    score, reasons = 0, []
    low_cmd = (cmd or "").lower()
    low_exe = (exe or "").lower()

    for token, pts in HIGH_PATTERNS:
        if token in low_cmd:
            score += pts
            reasons.append(f"命令行包含可疑指令 “{token}”")
            break

    for token, pts in SUSPICIOUS_DIRS:
        if token in low_exe:
            score += pts
            reasons.append(f"程序位于非常规目录 {os.path.dirname(exe)}")
            break

    if low_exe.endswith(SCRIPT_EXTS):
        score += 22
        reasons.append("脚本类型文件被设置为自动运行")

    if exe and not os.path.isfile(exe):
        score += 18
        reasons.append("指向的文件不存在（可能是残留或已被删除）")

    sig = sigmap.get(os.path.normcase(exe), {}) if exe else {}
    if sig:
        if sig.get("trusted"):
            score -= 35
        elif sig.get("valid"):
            score -= 15
            reasons.append(f"数字签名有效，签发者：{sig.get('signer') or '第三方'}")
        elif sig.get("status") == "HashMismatch":
            score += 30
            reasons.append("文件签名校验失败，可能被篡改")
        else:
            score += 16
            reasons.append("文件没有有效的数字签名")
    elif exe and os.path.isfile(exe):
        score += 10

    base = os.path.basename(exe or "").lower()
    if base and base.count(".") > 1 and base.endswith(".exe"):
        score += 12
        reasons.append("文件名使用双扩展名伪装")

    if name and any(k in name.lower() for k in SYSTEM_LIKE_NAMES):
        if not any(d in low_exe for d in ("\\windows\\", "program files", "\\programdata\\microsoft")):
            score += 20
            reasons.append("显示名称伪装成系统组件")

    return score, reasons


def _severity(score):
    if score >= 60:
        return "high"
    if score >= 28:
        return "medium"
    if score >= 10:
        return "low"
    return "safe"


def _finding(category, title, location, detail, severity="medium", cmd="", exe="",
             reasons=None, advice="", fix=None):
    return {"category": category, "title": title, "location": location, "detail": detail,
            "severity": severity, "cmd": cmd, "exe": exe, "reasons": reasons or [],
            "advice": advice, "fix": fix}


def _collect_autoruns():
    entries = []
    for root, path, label in RUN_KEYS:
        hive = "HKLM" if root == HKLM else "HKCU"
        for name, val, typ in _values(root, path):
            cmd = _expand(val)
            entries.append({
                "kind": "autorun", "location": label, "name": name or "(默认)",
                "cmd": cmd, "exe": resolve_exe(cmd),
                "fix": {"kind": "delvalue", "hive": hive, "path": path, "name": name} if name else None,
            })
    return entries


def _collect_services(limit=150):
    entries = []
    base = r"SYSTEM\CurrentControlSet\Services"
    for name in _subkeys(HKLM, base):
        key = base + "\\" + name
        if _value(HKLM, key, "Start") not in (0, 1, 2):
            continue
        cmd = _expand(_value(HKLM, key, "ImagePath") or "")
        if not cmd:
            continue
        exe = resolve_exe(cmd)
        if os.path.basename(exe).lower() == "svchost.exe":
            dll = _value(HKLM, key + r"\Parameters", "ServiceDll")
            if dll:
                exe = resolve_exe(_expand(dll))
                cmd = f"{cmd}  [ServiceDll: {_expand(dll)}]"
        entries.append({"kind": "service", "location": "服务", "name": name,
                        "cmd": cmd, "exe": exe,
                        "fix": {"kind": "setvalue", "hive": "HKLM", "path": key, "name": "Start",
                                "value": 4, "type": "dword"}})
        if len(entries) >= limit:
            break
    return entries


def _collect_startup_folder():
    entries = []
    folders = [
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
        os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
    ]
    for folder in folders:
        if not os.path.isdir(folder):
            continue
        try:
            files = [f for f in os.listdir(folder) if not f.lower().endswith(".ini")]
        except OSError:
            continue
        for f in files:
            full = os.path.join(folder, f)
            if not os.path.isfile(full):
                continue
            entries.append({"kind": "startup", "location": "启动文件夹", "name": f,
                            "cmd": full, "exe": full,
                            "fix": {"kind": "delfile", "path": full}})
    return entries


def _check_winlogon():
    out = []
    key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
    shell = _value(HKLM, key, "Shell")
    userinit = _value(HKLM, key, "Userinit")
    if shell and str(shell).strip().lower() not in ("explorer.exe", ""):
        out.append(_finding("登录劫持", "Winlogon Shell 被修改", key + r"\Shell",
                            f"当前值为 “{shell}”，正常应为 explorer.exe，登录时会额外执行该程序。",
                            "high", str(shell), resolve_exe(str(shell)),
                            fix={"kind": "setvalue", "hive": "HKLM", "path": key,
                                 "name": "Shell", "value": "explorer.exe"}))
    if userinit and "userinit.exe" not in str(userinit).lower():
        out.append(_finding("登录劫持", "Winlogon Userinit 被修改", key + r"\Userinit",
                            f"当前值为 “{userinit}”，正常应包含 userinit.exe。", "high",
                            str(userinit), resolve_exe(str(userinit)),
                            fix={"kind": "setvalue", "hive": "HKLM", "path": key,
                                 "name": "Userinit",
                                 "value": os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                                       r"system32\userinit.exe,")}))
    uims = _value(HKCU, r"Environment", "UserInitMprLogonScript")
    if uims:
        out.append(_finding("登录劫持", "登录脚本被注入", r"HKCU\Environment\UserInitMprLogonScript",
                            f"该值会在每次登录时执行脚本 “{uims}”。", "high", str(uims),
                            resolve_exe(str(uims)),
                            fix={"kind": "delvalue", "hive": "HKCU", "path": "Environment",
                                 "name": "UserInitMprLogonScript"}))
    notify = _subkeys(HKLM, key + r"\Notify")
    if notify:
        out.append(_finding("登录劫持", "Winlogon Notify 存在自定义钩子", key + r"\Notify",
                            "发现通知钩子：" + "、".join(notify[:6]), "medium",
                            advice="若非安全软件注册，建议备份后删除。"))
    return out


def _check_ifeo():
    out = []
    base = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
    safe_debuggers = ("vsjitdebugger.exe", "windbg.exe", "ntsd.exe")
    for sub in _subkeys(HKLM, base):
        dbg = _value(HKLM, base + "\\" + sub, "Debugger")
        if not dbg or any(s in str(dbg).lower() for s in safe_debuggers):
            continue
        out.append(_finding("映像劫持", f"IFEO 调试器劫持：{sub}", base + "\\" + sub,
                            f"程序 {sub} 被重定向到 “{dbg}”，这是典型的劫持手法。",
                            "high", str(dbg), resolve_exe(str(dbg)),
                            fix={"kind": "delkey", "hive": "HKLM", "path": base, "name": sub}))
    return out


def _check_appinit():
    out = []
    key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows"
    dlls = _value(HKLM, key, "AppInit_DLLs") or ""
    if str(dlls).strip() and _value(HKLM, key, "LoadAppInit_DLLs"):
        out.append(_finding("DLL 注入", "AppInit_DLLs 注入项", key + r"\AppInit_DLLs",
                            f"该 DLL 会被注入到几乎所有用户态进程：“{dlls}”。", "high",
                            str(dlls), resolve_exe(str(dlls)),
                            fix={"kind": "setvalue", "hive": "HKLM", "path": key,
                                 "name": "AppInit_DLLs", "value": ""}))
    cert = r"SYSTEM\CurrentControlSet\Control\Session Manager\AppCertDlls"
    for name, val, _t in _values(HKLM, cert):
        out.append(_finding("DLL 注入", f"AppCertDlls 注入：{name}", cert,
                            f"证书校验时加载的 DLL：“{val}”。", "high", str(val),
                            resolve_exe(str(val)),
                            fix={"kind": "delvalue", "hive": "HKLM", "path": cert,
                                 "name": name}))
    return out


def _check_boot():
    out = []
    key = r"SYSTEM\CurrentControlSet\Control\Session Manager"
    boot = _value(HKLM, key, "BootExecute")
    raw = " ".join(boot) if isinstance(boot, (list, tuple)) else str(boot or "")
    if raw and "autocheck autochk" not in raw.lower():
        out.append(_finding("启动劫持", "BootExecute 被修改", key + r"\BootExecute",
                            f"启动时执行的命令：“{raw}”。", "high", raw, resolve_exe(raw),
                            fix={"kind": "setvalue", "hive": "HKLM", "path": key,
                                 "name": "BootExecute", "value": ["autocheck autochk *"],
                                 "type": "multi"}))
    return out


def _check_policies():
    out = []

    def add(path, name, sev, title, detail, advice=""):
        hive = "HKLM"
        v = _value(HKLM, path, name)
        if v is None:
            v = _value(HKCU, path, name)
            hive = "HKCU"
        if v in (1, "1"):
            out.append(_finding("系统策略", title, f"{path}\\{name}", detail, sev, advice=advice,
                                fix={"kind": "delvalue", "hive": hive, "path": path,
                                     "name": name}))

    sys_pol = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
    add(sys_pol, "DisableTaskMgr", "medium", "任务管理器被禁用",
        "注册表策略 DisableTaskMgr=1，任务管理器无法打开。", "若非公司策略下发，建议恢复为 0。")
    add(sys_pol, "DisableRegistryTools", "medium", "注册表编辑器被禁用",
        "DisableRegistryTools=1，regedit 无法运行。")
    add(r"SOFTWARE\Policies\Microsoft\Windows\System", "DisableCMD", "medium",
        "命令提示符被禁用", "cmd.exe 被策略禁用，常见于恶意锁定。")
    ex_pol = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"
    add(ex_pol, "NoFolderOptions", "low", "文件夹选项被隐藏", "资源管理器“文件夹选项”被策略隐藏。")
    add(ex_pol, "NoRun", "low", "运行对话框被禁用", "Win+R 运行命令被策略禁用。")
    add(ex_pol, "NoViewContextMenu", "low", "右键菜单被禁用", "桌面右键菜单被策略禁用。")
    add(ex_pol, "NoDesktop", "low", "桌面被隐藏", "桌面图标被策略隐藏。")

    uac = _value(HKLM, sys_pol, "EnableLUA")
    if uac == 0:
        out.append(_finding("系统策略", "UAC 用户账户控制已关闭", sys_pol + r"\EnableLUA",
                            "EnableLUA=0，程序可在不提示的情况下提权，风险显著提高。", "high",
                            advice="建议将 EnableLUA 设回 1 并重启。",
                            fix={"kind": "setvalue", "hive": "HKLM", "path": sys_pol,
                                 "name": "EnableLUA", "value": 1, "type": "dword"}))

    defender = r"SOFTWARE\Policies\Microsoft\Windows Defender"
    if _value(HKLM, defender, "DisableAntiSpyware") == 1:
        out.append(_finding("安全软件", "Windows Defender 被策略关闭",
                            defender + r"\DisableAntiSpyware",
                            "恶意软件常用该策略关闭系统防护。", "high",
                            advice="建议删除该策略值并全盘扫描。",
                            fix={"kind": "delvalue", "hive": "HKLM", "path": defender,
                                 "name": "DisableAntiSpyware"}))
    rtp = defender + r"\Real-Time Protection"
    for n in ("DisableRealtimeMonitoring", "DisableBehaviorMonitoring", "DisableOnAccessProtection"):
        if _value(HKLM, rtp, n) == 1:
            out.append(_finding("安全软件", f"Defender 实时保护被关闭 ({n})", rtp + "\\" + n,
                                "实时防护相关策略被置为 1，系统处于无防护状态。", "high",
                                fix={"kind": "delvalue", "hive": "HKLM", "path": rtp,
                                     "name": n}))
            break

    if _value(HKCU, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
              "HideFileExt") == 1:
        out.append(_finding("系统策略", "已知文件扩展名被隐藏", r"HKCU\...\Explorer\Advanced\HideFileExt",
                            "隐藏扩展名会让 “报告.pdf.exe” 这类双扩展名文件更具欺骗性。", "low",
                            advice="建议在文件夹选项中勾选“文件扩展名”。"))

    ie = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings"
    if _value(HKCU, ie, "ProxyEnable") == 1:
        server = _value(HKCU, ie, "ProxyServer") or ""
        if server:
            out.append(_finding("网络劫持", "系统代理已开启", ie + r"\ProxyServer",
                                f"流量被转发到代理 “{server}”，若非本人设置需警惕。", "low",
                                str(server)))
    return out


def _check_assoc():
    out = []

    def expect(path, name, ok, title, sev="high"):
        v = _value(HKCR, path, name)
        if v is None:
            return
        sv = str(v).strip().lower()
        if not any(o in sv for o in ok):
            out.append(_finding("文件关联", title, f"HKCR\\{path}",
                                f"当前值 “{v}” 与系统默认值不一致，可能被劫持。", sev, str(v)))

    expect(".exe", "", ("exefile",), ".exe 文件关联被篡改")
    expect(r"exefile\shell\open\command", "", ('"%1" %*', "%1 %*"), "exe 启动命令被篡改")
    expect(r".txt", "", ("txtfile",), ".txt 文件关联被篡改", "medium")
    expect(r"batfile\shell\open\command", "", ('"%1" %*', "%1 %*", "cmd.exe"),
           ".bat 打开方式被篡改")
    uc = _value(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.exe\UserChoice",
                "ProgId")
    if uc and str(uc).lower() != "exefile":
        out.append(_finding("文件关联", ".exe 用户选择关联异常",
                            r"HKCU\...\FileExts\.exe\UserChoice", f"ProgId 被设为 “{uc}”。",
                            "high", str(uc)))
    return out


def _check_browser():
    out = []
    main = r"Software\Microsoft\Internet Explorer\Main"
    start = _value(HKCU, main, "Start Page")
    if start and not any(k in str(start).lower() for k in ("microsoft", "msn", "about:")):
        out.append(_finding("浏览器劫持", "IE 主页被修改", main + r"\Start Page",
                            f"当前主页为 “{start}”。若非本人设置，可能是捆绑软件篡改。", "low",
                            str(start),
                            advice="可点击“恢复默认值”将主页重置为必应。",
                            fix={"kind": "setvalue", "hive": "HKCU", "path": main,
                                 "name": "Start Page", "value": "https://www.bing.com"}))
    for vendor in ("Google\\Chrome", "Microsoft\\Edge"):
        policy = rf"SOFTWARE\Policies\{vendor}\ExtensionInstallForcelist"
        vals = [v for _n, v, _t in _values(HKLM, policy)]
        if vals:
            out.append(_finding("浏览器劫持", f"{vendor.split(chr(92))[-1]} 被强制安装扩展",
                                policy, "强制安装的扩展：" + "；".join(str(v)[:60] for v in vals[:4]),
                                "medium"))
    hooks = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\ShellExecuteHooks"
    known = "{AEB6717E-7E19-11D0-97EE-00C04FD91972}"
    for name, val, _t in _values(HKLM, hooks):
        if name and name.upper() != known and _value(HKLM, hooks, name):
            out.append(_finding("DLL 注入", "ShellExecuteHooks 钩子", hooks,
                                f"注册了资源管理器执行钩子 “{name}”。", "medium", str(name)))
    bho = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Browser Helper Objects"
    subs = _subkeys(HKLM, bho)
    if subs:
        out.append(_finding("浏览器劫持", f"发现 {len(subs)} 个浏览器辅助对象 (BHO)",
                            bho, "BHO 扩展：" + "、".join(subs[:5]), "low",
                            advice="如来源不明可在浏览器中禁用或卸载对应扩展。"))
    return out


NS_SCOPE = [
    ("此电脑", "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace", "name"),
    ("此电脑", "HKLM", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Explorer"
                        r"\MyComputer\NameSpace", "name"),
    ("此电脑", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace", "name"),
    ("桌面", "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace", "path"),
    ("桌面", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace", "path"),
    ("控制面板", "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer"
                          r"\ControlPanel\NameSpace", "path"),
]

JUNK_WORDS = ("垃圾", "清理", "加速", "优化", "上网", "导航", "急救", "修复", "助手",
              "杀毒", "体检")


def _clsid_meta(guid):
    """返回 (CLSID 自带显示名, 服务器 DLL 路径)。"""
    name = ""
    dll = ""
    try:
        name = str(_value(HKCR, "CLSID\\" + guid, "") or "")
        dll = str(_value(HKCR, "CLSID\\" + guid + r"\InprocServer32", "") or "")
    except Exception:
        pass
    return name.strip(), dll.strip()


def _is_system_dll(dll):
    d = (dll or "").lower().replace("/", "\\")
    if not d:
        return True
    root = os.environ.get("SystemRoot", r"C:\Windows").lower()
    return d.startswith("%systemroot%") or d.startswith(root + "\\")


def _check_explorer_ns():
    """检查“此电脑/桌面/控制面板”里被塞入的第三方入口（如网盘、垃圾清理）。"""
    out = []
    for where, hive, path, mode in NS_SCOPE:
        root = HKLM if hive == "HKLM" else HKCU
        for guid in _subkeys(root, path):
            g = guid.strip()
            if not g.startswith("{"):
                continue
            name, dll = _clsid_meta(g)
            if mode == "name":
                # 此电脑的出厂项都没有 CLSID 显示名，有名字的基本是三方塞入
                if not name or "onedrive" in name.lower():
                    continue
            else:
                if _is_system_dll(dll):
                    continue
            label = name or (os.path.splitext(os.path.basename(dll))[0] if dll else g)
            junk = any(w in label for w in JUNK_WORDS)
            sev = "medium" if junk else "low"
            detail = (f"“{where}”中多出一个非系统入口：{label}"
                      f"（{g}），服务器 {dll or '未知'}。")
            reasons = [f"注册表位置：{hive}\\{path}\\{g}"]
            if junk:
                reasons.append("名称包含“垃圾清理/加速”等诱导性词汇，常见于推广类软件")
            out.append(_finding(
                "资源管理器", f"{where}被加入第三方入口：{label}", f"{hive}\\{path}",
                detail, sev, dll, dll, reasons,
                advice="如不需要该入口，可点击“移除项目”，程序会自动备份后删除对应注册表项；"
                       "若为企业环境下发请忽略。",
                fix={"kind": "delkey", "hive": hive, "path": path, "name": g}))
    return out


ADVICE = {
    "high": "建议先备份该注册表项，再停用并全盘查杀",
    "medium": "确认程序来源，如非本人安装请禁用",
    "low": "建议关注，必要时手动确认",
    "safe": "未发现异常",
}


def _entry_finding(e, score, reasons, sigmap):
    sev = _severity(score)
    name, cmd, exe = e["name"], e["cmd"], e["exe"]
    if e["kind"] == "autorun":
        cat = "自动启动"
        detail = f"命令：{cmd}" if cmd and str(cmd) != exe else f"目标文件：{exe or '（空）'}"
    elif e["kind"] == "service":
        cat = "系统服务"
        detail = f"镜像路径：{cmd}"
    else:
        cat = "启动文件夹"
        detail = f"文件：{cmd}"
    sig = sigmap.get(os.path.normcase(exe), {}) if exe else {}
    if sig.get("trusted"):
        reasons = reasons + ["Microsoft 官方签名"]
    return _finding(cat, name, e["location"], detail, sev, str(cmd or ""), exe or "",
                    reasons, ADVICE[sev], fix=e.get("fix"))


def full_scan(progress=None):
    """执行完整体检，返回 {findings, score, stats, elapsed}。"""
    import time
    t0 = time.time()

    def p(text, pct):
        if progress:
            progress(text, pct)

    p("枚举自动启动项…", 6)
    entries = _collect_autoruns()
    p("枚举系统服务…", 16)
    services = _collect_services()
    p("检查登录、注入与策略…", 32)
    static = []
    for fn in (_check_winlogon, _check_ifeo, _check_appinit, _check_boot, _check_policies,
               _check_assoc, _check_browser, _check_explorer_ns):
        try:
            static.extend(fn())
        except Exception:
            continue
    startup_entries = _collect_startup_folder()
    entries.extend(startup_entries)

    p("校验文件数字签名…", 50)
    paths = [e["exe"] for e in entries if e.get("exe") and os.path.isfile(e["exe"])]
    sigmap = check_signatures(paths[:160])

    p("分析风险…", 84)
    findings = list(static)
    for e in entries:
        try:
            score, reasons = _analyze(e["cmd"], e["exe"], sigmap, e["name"])
        except Exception:
            continue
        if e["kind"] == "service" and score < 10:
            continue
        findings.append(_entry_finding(e, score, reasons, sigmap))
        if (e["kind"] == "service" and e["cmd"] and not str(e["cmd"]).strip().startswith('"')
                and " " in str(e["exe"] or "")):
            findings.append(_finding(
                "系统服务", f"服务路径未加引号：{e['name']}", "服务\\" + e["name"],
                "未加引号的服务路径可能被同名目录中的程序劫持执行。", "low", str(e["cmd"]),
                e["exe"], [], "建议改为带引号的完整路径"))

    order = {"high": 0, "medium": 1, "low": 2, "safe": 3}
    findings.sort(key=lambda f: (order.get(f["severity"], 9), f["category"], f["title"]))

    counts = {k: sum(1 for f in findings if f["severity"] == k) for k in order}
    score = 100 - counts["high"] * 14 - counts["medium"] * 6 - int(counts["low"] * 1.5)
    score = max(5, min(100, score))
    stats = {**counts, "total": len(findings),
             "autoruns": len([e for e in entries if e["kind"] == "autorun"]),
             "services": len(services), "signed": len(sigmap),
             "startup": len(startup_entries)}
    return {"findings": findings, "score": score, "stats": stats,
            "elapsed": round(time.time() - t0, 1)}


def export_report(result, path):
    """把体检结果导出为文本报告。"""
    lines = ["文大师 · 注册表体检报告",
             "=" * 52,
             f"安全评分：{result['score']} / 100",
             f"发现：高危 {result['stats']['high']} · 可疑 {result['stats']['medium']} · "
             f"关注 {result['stats']['low']}",
             f"扫描：自启动项 {result['stats']['autoruns']} · 服务 {result['stats']['services']} · "
             f"签名校验 {result['stats']['signed']}",
             ""]
    for f in result["findings"]:
        if f["severity"] == "safe":
            continue
        lines += [f"[{ {'high': '高危', 'medium': '可疑', 'low': '关注'}.get(f['severity'])}] "
                  f"{f['category']} · {f['title']}",
                  f"  位置：{f['location']}",
                  f"  详情：{f['detail']}"]
        for r in f["reasons"]:
            lines.append(f"  · {r}")
        if f.get("advice"):
            lines.append(f"  建议：{f['advice']}")
        lines.append("")
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    return path

