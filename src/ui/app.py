"""主窗口：侧边导航 + 页面容器 + 后台任务调度。"""
import ctypes
import os
import queue
import sys
import threading
import tkinter as tk

from core import config
from core.winutil import is_admin

from . import theme as T
from .widgets import NavButton, disc_photo

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _assets_dir():
    """源码运行取仓库 assets/；PyInstaller 单文件运行时取临时解包目录。"""
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return os.path.join(bundled, "assets")
    return os.path.join(ROOT, "assets")


ASSETS = _assets_dir()

NAV = [
    ("overview", "系统概览", "硬件 / 系统 / 网络"),
    ("clean", "磁盘清理", "垃圾扫描与释放"),
    ("monitor", "性能监控", "温度 / 占用 / 建议"),
    ("registry", "注册表体检", "篡改与自启动"),
    ("startup", "启动项", "自启与启动影响"),
    ("apps", "应用管理", "占用 / 风险 / 卸载"),
    ("settings", "设置", "主题与本地数据"),
]

APP_VERSION = "1.0.0"


class Page(tk.Frame):
    key, title, subtitle = "", "", ""

    def __init__(self, master, app):
        super().__init__(master, bg=T.BG)
        self.app = app

    def on_show(self):
        pass

    def on_hide(self):
        pass


def page_header(master, title, subtitle):
    """页面标题行，返回 (整行, 右侧操作区容器)，按钮请以操作区为 master 创建。"""
    row = tk.Frame(master, bg=T.BG)
    left = tk.Frame(row, bg=T.BG)
    left.pack(side="left", anchor="w")
    tk.Label(left, text=title, bg=T.BG, fg=T.TEXT, font=T.font(17, "bold")).pack(anchor="w")
    tk.Label(left, text=subtitle, bg=T.BG, fg=T.TEXT_DIM, font=T.font(9)).pack(anchor="w", pady=(3, 0))
    actions = tk.Frame(row, bg=T.BG)
    actions.pack(side="right", anchor="e")
    return row, actions


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        self.report_callback_exception = self._on_tk_error
        self.cfg = config.load()
        T.apply(self.cfg.get("theme", "dark"))
        self.title("文大师 · Windows 系统管家")
        self.configure(bg=T.BG)
        self._center(1260, 830)
        self.minsize(1080, 700)
        self._apply_titlebar()
        self._set_icon()
        self.admin = is_admin()
        self._build_shell()
        self._build_pages()
        self._queue = queue.Queue()
        self._closing = False
        self._pump()
        start = self.cfg.get("last_page") or "overview"
        self.show_page(start if start in self.pages else "overview")
        self.deiconify()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind_all("<MouseWheel>", self._on_wheel)

    def _on_wheel(self, event):
        """把滚轮事件交给鼠标所在的可滚动区域。"""
        from .widgets import ScrollFrame
        try:
            w = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        while w is not None:
            if isinstance(w, ScrollFrame):
                try:
                    first, last = w.canvas.yview()
                except Exception:
                    return
                if first <= 0.0 and last >= 1.0:
                    return
                w.canvas.yview_scroll(int(-event.delta / 120), "units")
                return
            w = getattr(w, "master", None)

    # ---------- 品牌资源 ----------
    @staticmethod
    def _load_png(name):
        path = os.path.join(ASSETS, "png", name)
        if not os.path.isfile(path):
            return None
        try:
            return tk.PhotoImage(file=path)
        except Exception:
            return None

    def _set_icon(self):
        """优先使用 assets/app.ico（含 16~256 七个尺寸）作为窗口与任务栏图标。"""
        ico = os.path.join(ASSETS, "app.ico")
        if os.path.isfile(ico):
            try:
                self.iconbitmap(ico)
                self.iconbitmap(default=ico)
                return
            except Exception:
                pass
        img = self._load_png("app_64.png")
        if img is not None:
            self._icon = img
            try:
                self.iconphoto(True, img)
            except Exception:
                pass

    # ---------- 基础 ----------
    def _center(self, w, h):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x, y = max(0, (sw - w) // 2), max(0, (sh - h) // 2 - 20)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _apply_titlebar(self):
        try:
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            val = ctypes.c_int(1 if T.is_dark() else 0)
            for attr in (20, 19):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:
            pass

    def _build_shell(self):
        self.sidebar = tk.Frame(self, bg=T.SIDEBAR, width=212)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=T.SIDEBAR)
        brand.pack(fill="x", padx=18, pady=(22, 18))
        logo = tk.Canvas(brand, width=44, height=44, bg=T.SIDEBAR, highlightthickness=0)
        logo.pack(side="left")
        mark = self._load_png("app_44.png")
        if mark is not None:
            self._logo_img = mark
            logo.create_image(22, 22, image=mark)
        else:
            logo.create_image(22, 22, image=disc_photo(44, T.ACCENT, T.SIDEBAR))
            logo.create_text(22, 23, text="文", fill="#FFFFFF", font=T.font(16, "bold"))
        txt = tk.Frame(brand, bg=T.SIDEBAR)
        txt.pack(side="left", padx=(10, 0))
        tk.Label(txt, text="文大师", bg=T.SIDEBAR, fg=T.TEXT,
                 font=T.font(14, "bold")).pack(anchor="w")
        tk.Label(txt, text="Windows 系统管家", bg=T.SIDEBAR, fg=T.TEXT_DIM,
                 font=T.font(8)).pack(anchor="w")

        tk.Frame(self.sidebar, bg=T.BORDER_SOFT, height=1).pack(fill="x", padx=16, pady=(2, 12))

        self._nav = {}
        for key, text, sub in NAV:
            btn = NavButton(self.sidebar, text, sub, lambda k=key: self.show_page(k))
            btn.pack(fill="x", padx=8, pady=1)
            self._nav[key] = btn

        bottom = tk.Frame(self.sidebar, bg=T.SIDEBAR)
        bottom.pack(side="bottom", fill="x", padx=18, pady=16)
        role = "管理员权限" if self.admin else "普通权限"
        color = T.GREEN if self.admin else T.AMBER
        tk.Label(bottom, text=f"● {role}", bg=T.SIDEBAR, fg=color,
                 font=T.font(9, "bold")).pack(anchor="w")
        if not self.admin:
            tk.Label(bottom, text="清理系统目录需以管理员",
                     bg=T.SIDEBAR, fg=T.TEXT_DIM, font=T.font(8)).pack(anchor="w", pady=(2, 0))
        tk.Label(bottom, text=f"v{APP_VERSION} · 本地离线运行", bg=T.SIDEBAR, fg=T.TEXT_DIM,
                 font=T.font(8)).pack(anchor="w", pady=(6, 0))

        self.content = tk.Frame(self, bg=T.BG)
        self.content.pack(side="left", fill="both", expand=True)
        self.status = tk.Label(self.content, text="", bg=T.BG, fg=T.TEXT_DIM,
                               font=T.font(8), anchor="w")
        self.status.pack(side="bottom", fill="x", padx=26, pady=(0, 8))

    def _build_pages(self):
        from .pages.apps import AppsPage
        from .pages.cleaner import CleanerPage
        from .pages.monitor import MonitorPage
        from .pages.overview import OverviewPage
        from .pages.registry import RegistryPage
        from .pages.settings import SettingsPage
        from .pages.startup import StartupPage

        self.container = tk.Frame(self.content, bg=T.BG)
        self.container.pack(fill="both", expand=True)
        self.pages = {}
        for cls in (OverviewPage, CleanerPage, MonitorPage, RegistryPage, StartupPage,
                    AppsPage, SettingsPage):
            page = cls(self.container, self)
            self.pages[cls.key] = page
        self.current = None

    def show_page(self, key):
        if key == self.current:
            return
        if self.current:
            self.pages[self.current].on_hide()
            self.pages[self.current].pack_forget()
        page = self.pages[key]
        page.pack(fill="both", expand=True)
        self.current = key
        for k, btn in self._nav.items():
            btn.set_active(k == key)
        config.save({"last_page": key})
        page.on_show()

    # ---------- 主题 ----------
    def set_theme(self, name):
        name = T.apply(name)
        config.save({"theme": name})
        self.cfg = config.load()
        self._reload_ui()
        self.set_status(f"已切换到 {T.LABELS.get(name, name)} 主题")

    def _reload_ui(self):
        current = self.current or "overview"
        for page in list(self.pages.values()):
            try:
                page.on_hide()
            except Exception:
                pass
        self.pages = {}
        self.current = None
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=T.BG)
        self._apply_titlebar()
        self._build_shell()
        self._build_pages()
        self.show_page(current if current in self.pages else "overview")

    def _on_tk_error(self, exc, val, tb):
        """把界面回调异常显示到状态栏，避免 pythonw 下静默失败。"""
        import traceback
        print("".join(traceback.format_exception(exc, val, tb)))
        try:
            self.set_status(f"操作出错：{val}")
        except Exception:
            pass

    def set_status(self, text):
        try:
            self.status.config(text=text)
        except Exception:
            pass

    # ---------- 线程 ----------
    def post(self, fn, *args):
        """把回调安全地投递到主线程（可从任意线程调用）。"""
        self._queue.put((fn, args))

    def run_async(self, fn, on_done=None, on_error=None):
        def worker():
            try:
                result = fn()
            except Exception as exc:  # noqa: BLE001
                result = exc
            self.post(self._dispatch, result, on_done, on_error)
        threading.Thread(target=worker, daemon=True).start()

    def _pump(self):
        if self._closing:
            return
        try:
            while True:
                fn, args = self._queue.get_nowait()
                try:
                    fn(*args)
                except Exception as exc:  # noqa: BLE001
                    self.set_status(f"界面更新失败：{exc}")
        except queue.Empty:
            pass
        self.after(60, self._pump)

    def _dispatch(self, result, on_done, on_error):
        if isinstance(result, Exception):
            if on_error:
                on_error(result)
            else:
                self.set_status(f"操作失败：{result}")
            return
        if on_done is None:
            return
        owner = getattr(on_done, "__self__", None)
        if owner is not None and hasattr(owner, "winfo_exists") and not owner.winfo_exists():
            return  # 页面已被重建（如切换主题），丢弃过期回调
        on_done(result)

    def _on_close(self):
        self._closing = True
        try:
            for page in self.pages.values():
                page.on_hide()
        except Exception:
            pass
        self.destroy()
