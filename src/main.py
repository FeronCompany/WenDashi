"""文大师 · Windows 系统管家 —— 程序入口。"""
import ctypes
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)


def enable_dpi():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def set_app_id():
    """设置 AppUserModelID，让任务栏正确使用应用图标并独立分组。"""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "WenDashi.SystemManager.1")
    except Exception:
        pass


def check_deps():
    try:
        import psutil  # noqa: F401
        return True
    except ImportError:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        auto = messagebox.askyesno(
            "缺少运行环境",
            "未检测到 psutil 依赖库。\n\n"
            "是否现在自动安装？（需要联网，约 1 分钟）\n\n"
            "也可以关闭本窗口后，双击项目中的「安装依赖.bat」。")
        if auto:
            script = os.path.abspath(os.path.join(BASE, os.pardir, "tools", "setup.ps1"))
            try:
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                     "-File", script, "-Launch"],
                    creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10),
                    cwd=os.path.dirname(script))
            except Exception as exc:  # noqa: BLE001
                messagebox.showerror("自动安装未启动",
                                     f"请手动双击「安装依赖.bat」。\n\n{exc}")
        root.destroy()
        return False


def check_runtime():
    """self-check system capabilities (Python runtime is bundled in the exe)."""
    try:
        from core import envcheck
        issues = envcheck.critical_issues()
    except Exception:
        return
    if not issues:
        return
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    detail = "\n\n".join("%s：%s" % (i["label"], i["detail"]) for i in issues)
    messagebox.showwarning(
        "运行环境不完整",
        detail + "\n\n程序仍可使用，但相关功能会降级；\n可在「设置 → 运行环境自检」中查看完整状态。")
    root.destroy()


def main():
    enable_dpi()
    set_app_id()
    if not check_deps():
        return
    check_runtime()
    from ui.app import App
    App().mainloop()


if __name__ == "__main__":
    main()
