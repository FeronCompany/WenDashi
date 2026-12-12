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


def main():
    enable_dpi()
    if not check_deps():
        return
    from ui.app import App
    App().mainloop()


if __name__ == "__main__":
    main()
