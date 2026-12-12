"""应用管理页：已安装应用、运行占用、风险侦测与卸载。"""
import tkinter as tk
from tkinter import messagebox

from core import apps

from .. import theme as T
from ..app import Page, page_header
from ..widgets import Card, Pill, RoundedButton, ScrollFrame

FILTERS = [("all", "全部"), ("run", "运行中"), ("risk", "有风险"), ("sec", "管家/杀毒"),
           ("trusted", "已信任")]
LEVEL_TEXT = {"high": "高危", "medium": "可疑", "low": "关注", "safe": "正常"}
CHUNK = 18


def level_style(level):
    """按当前主题返回 (文字, 颜色, 底纹)。"""
    return {
        "high": (LEVEL_TEXT["high"], T.RED, T.TINT_RED),
        "medium": (LEVEL_TEXT["medium"], T.AMBER, T.TINT_AMBER),
        "low": (LEVEL_TEXT["low"], T.ACCENT, T.TINT_ACCENT),
        "safe": (LEVEL_TEXT["safe"], T.GREEN, T.TINT_GREEN),
    }.get(level, ("—", T.TEXT_SUB, T.PANEL_ALT))


class AppsPage(Page):
    key = "apps"
    title = "应用管理"
    subtitle = "占用 / 风险 / 卸载"

    def __init__(self, master, app):
        super().__init__(master, app)
        self._items = []
        self._filter = "all"
        self._keyword = ""
        self._busy = False
        self._built = False
        self._gen = 0
        self._build()

    # ---------- 构建 ----------
    def _build(self):
        head, actions = page_header(self, "应用管理",
                                    "已安装应用、运行中的资源占用与风险提示")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.btn = RoundedButton(actions, "刷新", self.refresh, "ghost", width=76)
        self.btn.pack(side="left")

        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        summary = Card(root, padding=18, bg=T.PANEL_ALT)
        summary.pack(fill="x", pady=(0, 12))
        self.stat_labels = {}
        for key, label in (("total", "已安装应用"), ("running", "运行中"),
                           ("mem", "占用内存"), ("high", "高风险")):
            cell = tk.Frame(summary.body, bg=T.PANEL_ALT)
            cell.pack(side="left", expand=True, anchor="w")
            val = tk.Label(cell, text="--", bg=T.PANEL_ALT, fg=T.TEXT, font=T.font(16, "bold"))
            val.pack(anchor="w")
            tk.Label(cell, text=label, bg=T.PANEL_ALT, fg=T.TEXT_DIM,
                     font=T.font(8)).pack(anchor="w", pady=(2, 0))
            self.stat_labels[key] = val

        bar = tk.Frame(root, bg=T.BG)
        bar.pack(fill="x", pady=(0, 10))
        self.filter_btns = {}
        for key, text in FILTERS:
            b = RoundedButton(bar, text, lambda k=key: self._set_filter(k),
                              "primary" if key == "all" else "chip",
                              width=86 if key == "sec" else 72, height=28)
            b.pack(side="left", padx=(0, 8))
            self.filter_btns[key] = b

        self.search_var = tk.StringVar()
        entry = tk.Entry(bar, textvariable=self.search_var, bg=T.PANEL, fg=T.TEXT,
                         insertbackground=T.TEXT, relief="flat", font=T.font(9),
                         highlightthickness=1, highlightbackground=T.BORDER,
                         highlightcolor=T.ACCENT)
        entry.pack(side="right", ipady=4, ipadx=6, padx=(7, 0))
        tk.Label(bar, text="搜索", bg=T.BG, fg=T.TEXT_DIM, font=T.font(8)).pack(side="right")
        self.search_var.trace_add("write", lambda *_: self._on_search())

        self.list_card = Card(root, padding=18)
        self.list_card.pack(fill="both", expand=True, pady=(0, 20))
        self.list_box = tk.Frame(self.list_card.body, bg=T.PANEL)
        self.list_box.pack(fill="both", expand=True)
        self.footer = tk.Label(self.list_card.body, text="", bg=T.PANEL, fg=T.TEXT_DIM,
                               font=T.font(8), anchor="w")
        self.footer.pack(fill="x", pady=(6, 0))
        tk.Label(self.list_box, text="正在读取已安装应用…", bg=T.PANEL, fg=T.TEXT_DIM,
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
        self.app.set_status("正在读取已安装应用并评估风险…")
        self.app.run_async(apps.collect, self._fill, self._fail)

    def _fail(self, exc):
        self._busy = False
        self.btn.set_enabled(True)
        self.btn.set_text("刷新")
        self.app.set_status(f"读取应用失败：{exc}")

    def _fill(self, items):
        self._busy = False
        self._built = True
        self.btn.set_enabled(True)
        self.btn.set_text("刷新")
        self._items = items
        self._update_stats()
        self._render_list()
        running = len([i for i in items if i["running"]])
        self.app.set_status(f"已读取 {len(items)} 个已安装应用（运行中 {running}）")

    def _update_stats(self):
        items = self._items
        running = [i for i in items if i["running"]]
        total_mem = sum(i["mem"] for i in running)
        high = len([i for i in items if i["level"] == "high"])
        sec = len([i for i in items if i["security"]])
        trusted = len([i for i in items if i.get("trusted")])
        self.stat_labels["total"].config(text=str(len(items)))
        self.stat_labels["running"].config(text=str(len(running)),
                                           fg=T.ACCENT if running else T.TEXT)
        self.stat_labels["mem"].config(
            text=f"{total_mem / 1024 / 1024:.0f} MB" if total_mem else "0 MB",
            fg=T.AMBER if total_mem > 2 * 1024 ** 3 else T.TEXT)
        self.stat_labels["high"].config(text=str(high), fg=T.RED if high else T.GREEN)
        self.footer.config(
            text=f"共 {len(items)} 个应用 · 管家/杀毒类 {sec} 个 · 已信任 {trusted} 个"
                 f" · 风险评估基于名称、发布者、签名与安装位置")

    # ---------- 筛选 ----------
    def _set_filter(self, key):
        self._filter = key
        for k, b in self.filter_btns.items():
            b.set_style("primary" if k == key else "chip")
        self._render_list()

    def _on_search(self):
        if getattr(self, "_search_job", None):
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
        self._search_job = self.after(220, self._apply_search)

    def _apply_search(self):
        self._search_job = None
        self._keyword = self.search_var.get().strip().lower()
        self._render_list()

    def _rows(self):
        kw = self._keyword
        rows = []
        for it in self._items:
            if self._filter == "run" and not it["running"]:
                continue
            if self._filter == "risk" and it["level"] == "safe":
                continue
            if self._filter == "sec" and not it["security"]:
                continue
            if self._filter == "trusted" and not it.get("trusted"):
                continue
            if kw and kw not in it["name"].lower() and kw not in (it["publisher"] or "").lower():
                continue
            rows.append(it)
        return rows

    def _render_list(self):
        self._gen += 1
        gen = self._gen
        for w in self.list_box.winfo_children():
            w.destroy()
        rows = self._rows()
        if not rows:
            tk.Label(self.list_box, text="没有匹配的应用", bg=T.PANEL, fg=T.TEXT_DIM,
                     font=T.font(9)).pack(anchor="w", pady=12)
            return
        state = {"i": 0}

        def chunk():
            if gen != self._gen:
                return
            start = state["i"]
            for it in rows[start:start + CHUNK]:
                self._render_row(it)
            state["i"] = start + CHUNK
            if state["i"] < len(rows):
                self._job = self.after(1, chunk)

        chunk()

    def _render_row(self, it):
        trusted = bool(it.get("trusted"))
        text, color, tint = level_style(it["level"])
        if trusted:
            text = "已信任"
        wrap = tk.Frame(self.list_box, bg=T.PANEL)
        wrap.pack(fill="x", pady=(0, 6))

        top = tk.Frame(wrap, bg=T.PANEL)
        top.pack(fill="x")
        Pill(top, text, color, tint).pack(side="left")
        tk.Label(top, text=it["name"], bg=T.PANEL, fg=T.TEXT, font=T.font(10, "bold"),
                 anchor="w").pack(side="left", padx=(8, 0))
        meta = " · ".join(x for x in (it["version"], it["publisher"]) if x)
        if meta:
            tk.Label(top, text=meta[:46], bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8),
                     anchor="w").pack(side="left", padx=(8, 0), pady=(2, 0))
        if it["running"]:
            tk.Label(top, text="● 运行中", bg=T.PANEL, fg=T.GREEN,
                     font=T.font(8)).pack(side="left", padx=(8, 0), pady=(2, 0))

        btn = RoundedButton(top, "卸载", lambda i=it: self._uninstall(i), "danger",
                            width=64, height=24)
        btn.pack(side="right")
        if not it["uninstall"]:
            btn.set_enabled(False)
        RoundedButton(top, "打开位置", lambda i=it: self._open(i), "chip",
                      width=80, height=24).pack(side="right", padx=(0, 6))
        if trusted:
            RoundedButton(top, "取消信任", lambda i=it: self._set_trust(i, False), "chip",
                          width=84, height=24).pack(side="right", padx=(0, 6))
        elif it["level"] != "safe":
            RoundedButton(top, "标记信任", lambda i=it: self._set_trust(i, True), "chip",
                          width=84, height=24).pack(side="right", padx=(0, 6))

        info = tk.Frame(wrap, bg=T.PANEL)
        info.pack(fill="x", pady=(2, 0))
        path = it["location"] or it["exe"] or "（未提供安装路径）"
        if len(path) > 78:
            path = path[:76] + "…"
        tk.Label(info, text=path, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8),
                 anchor="w").pack(side="left")
        if it["running"]:
            metrics = f"内存 {it['mem'] / 1024 / 1024:.1f} MB · CPU {it['cpu']}% · {it['procs']} 个进程"
        else:
            metrics = "未运行"
        tk.Label(info, text=metrics, bg=T.PANEL,
                 fg=T.TEXT_SUB if it["running"] else T.TEXT_DIM,
                 font=T.font(8)).pack(side="right")

        if trusted:
            tk.Label(wrap, text="已加入信任名单，不再提示风险（可随时取消信任）", bg=T.PANEL,
                     fg=T.TEXT_DIM, font=T.font(8), anchor="w").pack(fill="x", pady=(2, 0))
        elif it["level"] != "safe" and it["reasons"]:
            tk.Label(wrap, text=" ｜ ".join(it["reasons"][:2]), bg=T.PANEL, fg=color,
                     font=T.font(8), anchor="w", justify="left").pack(fill="x", pady=(2, 0))
        tk.Frame(self.list_box, bg=T.BORDER_SOFT, height=1).pack(fill="x", pady=(0, 6))

    # ---------- 操作 ----------
    def _uninstall(self, item):
        if not item["uninstall"]:
            self.app.set_status("该应用没有注册卸载命令，请在系统设置中卸载")
            return
        if not messagebox.askyesno(
                "确认卸载",
                f"即将调用官方卸载程序：\n{item['name']}\n\n"
                "卸载过程由应用自带的向导完成，本工具不会强制删除文件。\n是否继续？"):
            return
        self.app.set_status(f"正在启动 {item['name']} 的卸载程序…")
        self.app.run_async(lambda: apps.uninstall(item), self._after_uninstall, self._fail)

    def _after_uninstall(self, res):
        self.app.set_status(res.get("msg", ""))
        if not res.get("ok"):
            messagebox.showwarning("卸载未启动", res.get("msg", "未知原因"))

    def _open(self, item):
        res = apps.open_location(item)
        self.app.set_status(res.get("msg", ""))

    def _set_trust(self, item, on):
        res = apps.set_trust(item, on)
        if not res.get("ok"):
            self.app.set_status(res.get("msg", "操作失败"))
            return
        item["trusted"] = on
        if on:
            item["base_level"] = item.get("base_level") or item["level"]
            item["base_reasons"] = item.get("base_reasons") or list(item.get("reasons") or [])
            item["level"] = "safe"
            item["reasons"] = ["已在信任名单中"]
        else:
            item["level"] = item.get("base_level") or "safe"
            item["reasons"] = item.get("base_reasons") or []
        self._update_stats()
        self._render_list()
        self.app.set_status(res.get("msg", ""))
