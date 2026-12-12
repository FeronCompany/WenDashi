"""启动项页：查看开机自启、启动影响，并可取消/恢复自启动。"""
import tkinter as tk

from core import startup

from .. import theme as T
from ..app import Page, page_header
from ..widgets import Bar, Card, Pill, RoundedButton, ScrollFrame

FILTERS = [("all", "全部"), ("on", "已启用"), ("off", "已禁用")]


def level_style(level):
    """按当前主题返回 (文字, 颜色, 底纹)。"""
    return {
        "high": ("高影响", T.RED, T.TINT_RED),
        "medium": ("中影响", T.AMBER, T.TINT_AMBER),
        "low": ("低影响", T.GREEN, T.TINT_GREEN),
        "off": ("已禁用", T.TEXT_DIM, T.PANEL_ALT),
    }.get(level, ("—", T.TEXT_SUB, T.PANEL_ALT))


class StartupPage(Page):
    key = "startup"
    title = "启动项"
    subtitle = "开机自启与启动影响"

    def __init__(self, master, app):
        super().__init__(master, app)
        self._items = []
        self._filter = "all"
        self._busy = False
        self._built = False
        self._build()

    # ---------- 构建 ----------
    def _build(self):
        head, actions = page_header(self, "启动项", "开机自启项的资源占用与启动耗时影响")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.btn = RoundedButton(actions, "刷新", self.refresh, "ghost", width=76)
        self.btn.pack(side="left")

        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        # 汇总
        summary = Card(root, padding=18, bg=T.PANEL_ALT)
        summary.pack(fill="x", pady=(0, 12))
        box = summary.body
        self.stat_labels = {}
        for key, label in (("count", "自启动项"), ("time", "预计启动耗时"),
                           ("mem", "自启进程内存"), ("high", "高影响项")):
            cell = tk.Frame(box, bg=T.PANEL_ALT)
            cell.pack(side="left", expand=True, anchor="w")
            val = tk.Label(cell, text="--", bg=T.PANEL_ALT, fg=T.TEXT, font=T.font(16, "bold"))
            val.pack(anchor="w")
            tk.Label(cell, text=label, bg=T.PANEL_ALT, fg=T.TEXT_DIM,
                     font=T.font(8)).pack(anchor="w", pady=(2, 0))
            self.stat_labels[key] = val
        self.hint = tk.Label(summary.body,
                             text="启动耗时为按文件体积估算；内存与 CPU 取当前正在运行的进程实测值",
                             bg=T.PANEL_ALT, fg=T.TEXT_DIM, font=T.font(8))
        self.hint.pack(side="right", anchor="se")

        # 筛选
        chips = tk.Frame(root, bg=T.BG)
        chips.pack(fill="x", pady=(0, 10))
        self.filter_btns = {}
        for key, text in FILTERS:
            b = RoundedButton(chips, text, lambda k=key: self._set_filter(k),
                              "primary" if key == "all" else "chip", width=76, height=28)
            b.pack(side="left", padx=(0, 8))
            self.filter_btns[key] = b

        # 列表
        self.list_card = Card(root, padding=18)
        self.list_card.pack(fill="both", expand=True, pady=(0, 20))
        self.list_box = tk.Frame(self.list_card.body, bg=T.PANEL)
        self.list_box.pack(fill="both", expand=True)
        tk.Label(self.list_box, text="正在读取启动项…", bg=T.PANEL, fg=T.TEXT_DIM,
                 font=T.font(9)).pack(anchor="w", pady=12)

    # ---------- 数据 ----------
    def on_show(self):
        if not self._built:
            self.refresh()

    def refresh(self):
        if self._busy:
            return
        self._busy = True
        self.btn.set_enabled(False)
        self.btn.set_text("读取中…")
        self.app.set_status("正在读取启动项并统计资源占用…")
        self.app.run_async(startup.collect, self._fill, self._fail)

    def _fail(self, exc):
        self._busy = False
        self.btn.set_enabled(True)
        self.btn.set_text("刷新")
        self.app.set_status(f"读取启动项失败：{exc}")

    def _fill(self, items):
        self._busy = False
        self._built = True
        self.btn.set_enabled(True)
        self.btn.set_text("刷新")
        self._items = items
        enabled = [i for i in items if i["enabled"]]
        total_ms = sum(i["ms"] for i in enabled)
        total_mem = sum(i["mem"] for i in enabled)
        high = len([i for i in enabled if i["level"] == "high"])
        self.stat_labels["count"].config(
            text=f"{len(enabled)} / {len(items)}",
            fg=T.TEXT)
        self.stat_labels["time"].config(
            text=f"{total_ms / 1000:.2f} s" if total_ms >= 1000 else f"{total_ms} ms",
            fg=T.AMBER if total_ms >= 3000 else T.TEXT)
        self.stat_labels["mem"].config(
            text=f"{total_mem / 1024 / 1024:.0f} MB" if total_mem else "0 MB",
            fg=T.AMBER if total_mem > 800 * 1024 * 1024 else T.TEXT)
        self.stat_labels["high"].config(
            text=str(high), fg=T.RED if high else T.GREEN)
        self._render_list()
        self.app.set_status(f"已读取 {len(items)} 个启动项（启用 {len(enabled)}）")

    # ---------- 列表 ----------
    def _set_filter(self, key):
        self._filter = key
        for k, b in self.filter_btns.items():
            b.set_style("primary" if k == key else "chip")
        self._render_list()

    def _render_list(self):
        for w in self.list_box.winfo_children():
            w.destroy()
        if not self._items:
            tk.Label(self.list_box, text="没有找到启动项", bg=T.PANEL, fg=T.TEXT_DIM,
                     font=T.font(9)).pack(anchor="w", pady=12)
            return
        if self._filter == "on":
            rows = [i for i in self._items if i["enabled"]]
        elif self._filter == "off":
            rows = [i for i in self._items if not i["enabled"]]
        else:
            rows = list(self._items)
        if not rows:
            tk.Label(self.list_box, text="当前筛选下没有项目", bg=T.PANEL, fg=T.TEXT_DIM,
                     font=T.font(9)).pack(anchor="w", pady=12)
            return
        for i, it in enumerate(rows):
            self._render_row(it, last=(i == len(rows) - 1))

    def _render_row(self, it, last=False):
        text, color, tint = level_style(it["level"])
        wrap = tk.Frame(self.list_box, bg=T.PANEL)
        wrap.pack(fill="x", pady=(0, 6))
        wrap.columnconfigure(1, weight=1)

        top = tk.Frame(wrap, bg=T.PANEL)
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        top.columnconfigure(1, weight=1)
        Pill(top, text, color, tint).pack(side="left")
        tk.Label(top, text=it["name"], bg=T.PANEL, fg=T.TEXT if it["enabled"] else T.TEXT_SUB,
                 font=T.font(10, "bold"), anchor="w").pack(side="left", padx=(8, 0))
        tk.Label(top, text=f"· {it['source']}", bg=T.PANEL, fg=T.TEXT_DIM,
                 font=T.font(8)).pack(side="left", padx=(6, 0), pady=(2, 0))
        label = "取消自启动" if it["enabled"] else "开启自启动"
        RoundedButton(top, label, lambda i=it: self._toggle(i),
                      "chip" if it["enabled"] else "primary",
                      width=96, height=26).pack(side="right")

        path = it["cmd"] if it["cmd"] else "（空）"
        if len(path) > 92:
            path = path[:90] + "…"
        tk.Label(wrap, text=path, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8), anchor="w",
                 justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 2))

        stats = tk.Frame(wrap, bg=T.PANEL)
        stats.grid(row=2, column=0, columnspan=2, sticky="w")
        self._stat(stats, "启动耗时", f"≈ {it['ms']} ms",
                   T.RED if it["ms"] >= 400 else (T.AMBER if it["ms"] >= 180 else T.TEXT_SUB))
        bar = Bar(stats, width=64, height=5, auto=False, color=T.ACCENT)
        bar.pack(side="left", padx=(0, 14))
        bar.set(min(100, it["ms"] / 6))
        self._stat(stats, "内存", it["mem_text"],
                   T.TEXT if it["mem"] else T.TEXT_DIM)
        cpu_text = f"{it['cpu']}%" if it["procs"] else "—"
        self._stat(stats, "CPU", cpu_text, T.TEXT if it["procs"] else T.TEXT_DIM)
        self._stat(stats, "文件大小", it["size_text"], T.TEXT_DIM)
        if not it["enabled"]:
            self._stat(stats, "状态", "已取消自启动，随时可恢复", T.AMBER)
        if not last:
            tk.Frame(self.list_box, bg=T.BORDER_SOFT, height=1).pack(fill="x", pady=(0, 6))

    def _stat(self, parent, label, value, color=None):
        cell = tk.Frame(parent, bg=T.PANEL)
        cell.pack(side="left", padx=(0, 18))
        tk.Label(cell, text=label, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8)).pack(side="left")
        tk.Label(cell, text=value, bg=T.PANEL, fg=color or T.TEXT,
                 font=T.font(9, "bold")).pack(side="left", padx=(5, 0))

    # ---------- 开关 ----------
    def _toggle(self, item):
        self.app.set_status("正在处理自启动设置…")
        fn = startup.disable if item["enabled"] else startup.enable
        self.app.run_async(lambda: fn(item), self._toggled, self._fail)

    def _toggled(self, res):
        if res.get("ok"):
            self.app.set_status(res.get("msg", "已更新"))
            self.refresh()
        else:
            self.app.set_status(res.get("msg", "操作失败"))
            from tkinter import messagebox
            messagebox.showwarning("操作失败", res.get("msg", "操作失败"))
