"""文大师 · Windows 系统管家 —— 程序入口。"""
import ctypes
import os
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
        messagebox.showerror(
            "缺少运行依赖",
            "未检测到 psutil 库。\n\n请在命令行中执行：\n    pip install psutil\n\n"
            "安装完成后重新启动本程序。")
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
