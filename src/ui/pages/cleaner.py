"""磁盘清理页。"""
import time
import tkinter as tk
from tkinter import messagebox

from core import cleaner
from core.winutil import human_size

from .. import theme as T
from ..app import Page, page_header
from ..widgets import Bar, Card, CheckBox, Pill, RoundedButton, ScrollFrame


class CleanerPage(Page):
    key = "clean"
    title = "磁盘清理"
    subtitle = "垃圾扫描与释放"

    def __init__(self, master, app):
        super().__init__(master, app)
        self._items = []
        self._scanned = False
        self._vars = {}
        self._build()

    def _build(self):
        head, actions = page_header(self, "磁盘清理",
                                    "扫描临时文件、缓存与系统残留，安全释放空间")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.btn_scan = RoundedButton(actions, "扫描垃圾", self.scan, "ghost", width=96)
        self.btn_scan.pack(side="left")
        self.btn_clean = RoundedButton(actions, "清理选中", self.clean, "primary", width=100)
        self.btn_clean.pack(side="left", padx=(8, 0))

        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        # 汇总卡
        summary = Card(root, padding=20, bg=T.PANEL_ALT)
        summary.pack(fill="x", pady=(0, 14))
        s = summary.body
        left = tk.Frame(s, bg=T.PANEL_ALT)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="可释放空间", bg=T.PANEL_ALT, fg=T.TEXT_SUB,
                 font=T.font(9)).pack(anchor="w")
        self.big = tk.Label(left, text="--", bg=T.PANEL_ALT, fg=T.TEXT, font=T.font(26, "bold"))
        self.big.pack(anchor="w", pady=(2, 4))
        self.sub = tk.Label(left, text="点击“扫描垃圾”开始分析", bg=T.PANEL_ALT, fg=T.TEXT_DIM,
                            font=T.font(9))
        self.sub.pack(anchor="w")

        right = tk.Frame(s, bg=T.PANEL_ALT)
        right.pack(side="right", anchor="e")
        self.pill_default = Pill(right, "默认勾选安全项", T.GREEN, T.TINT_GREEN)
        self.pill_default.pack(anchor="e", pady=(0, 6))
        self.pill_admin = Pill(right, "管理员权限" if self.app.admin else "需要管理员权限",
                               T.GREEN if self.app.admin else T.AMBER,
                               T.TINT_GREEN if self.app.admin else T.TINT_AMBER)
        self.pill_admin.pack(anchor="e")

        # 列表卡
        self.list_card = Card(root, padding=18)
        self.list_card.pack(fill="both", expand=True, pady=(0, 14))
        head = tk.Frame(self.list_card.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text="清理项目", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        self.sel_label = tk.Label(head, text="已选 0 B", bg=T.PANEL, fg=T.TEXT_DIM,
                                  font=T.font(9))
        self.sel_label.pack(side="right")
        self.rows = tk.Frame(self.list_card.body, bg=T.PANEL)
        self.rows.pack(fill="both", expand=True, pady=(10, 0))
        tk.Label(self.rows, text="尚未扫描", bg=T.PANEL, fg=T.TEXT_DIM,
                 font=T.font(9)).pack(anchor="w", pady=10)

        # 结果卡
        self.result_card = Card(root, padding=16)
        self.result_card.pack(fill="x", pady=(0, 20))
        self.result = tk.Label(self.result_card.body, text="清理结果会显示在这里", bg=T.PANEL,
                               fg=T.TEXT_DIM, font=T.font(9), anchor="w", justify="left")
        self.result.pack(fill="x")

    # ---------- 逻辑 ----------
    def on_show(self):
        if not self._scanned:
            self.scan()

    def scan(self):
        if getattr(self, "_busy", False):
            return
        self._busy = True
        self.btn_scan.set_enabled(False)
        self.btn_scan.set_text("扫描中…")
        self.sub.config(text="正在统计临时文件与缓存大小…")
        self.app.set_status("正在扫描磁盘垃圾…")
        self.app.run_async(cleaner.scan_summary, self._fill, self._fail)

    def _fail(self, exc):
        self._busy = False
        self.btn_scan.set_enabled(True)
        self.btn_scan.set_text("扫描垃圾")
        self.sub.config(text=f"扫描失败：{exc}")

    def _fill(self, res):
        self._busy = False
        self._scanned = True
        self.btn_scan.set_enabled(True)
        self.btn_scan.set_text("重新扫描")
        self._items = res["items"]
        self.big.config(text=res["total_text"])
        self.sub.config(text=f"共 {len(self._items)} 类 · 扫描耗时 {res['elapsed']} 秒")
        self._render_rows()
        self.app.set_status(f"扫描完成，发现约 {res['total_text']} 可清理内容")

    def _render_rows(self):
        for w in self.rows.winfo_children():
            w.destroy()
        self._vars = {}
        max_size = max([i["size"] for i in self._items] + [1])
        for item in self._items:
            row = tk.Frame(self.rows, bg=T.PANEL)
            row.pack(fill="x", pady=3)
            row.columnconfigure(1, weight=1)
            var = tk.BooleanVar(value=bool(item["selected"]) and item["size"] > 0)
            self._vars[item["key"]] = (var, item)
            cb = CheckBox(row, "", var, command=lambda _v: self._update_sel())
            cb.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 8))
            top = tk.Frame(row, bg=T.PANEL)
            top.grid(row=0, column=1, sticky="w")
            tk.Label(top, text=item["name"], bg=T.PANEL, fg=T.TEXT,
                     font=T.font(10, "bold")).pack(side="left")
            if item["risk"] != "safe":
                Pill(top, "谨慎", T.AMBER, T.TINT_AMBER).pack(side="left", padx=(8, 0))
            tk.Label(row, text=item["desc"], bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8),
                     anchor="w").grid(row=1, column=1, sticky="w", pady=(2, 0))
            bar = Bar(row, width=110, height=5,
                      color=T.ACCENT if item["risk"] == "safe" else T.AMBER, auto=False)
            bar.grid(row=0, column=2, rowspan=2, padx=(12, 14))
            bar.set(item["size"] / max_size * 100)
            box = tk.Frame(row, bg=T.PANEL)
            box.grid(row=0, column=3, rowspan=2, sticky="e")
            tk.Label(box, text=item["size_text"], bg=T.PANEL, fg=T.TEXT,
                     font=T.font(10, "bold"), width=10, anchor="e").pack(anchor="e")
            tk.Label(box, text=f"{item['files']} 项", bg=T.PANEL, fg=T.TEXT_DIM,
                     font=T.font(8), anchor="e").pack(anchor="e")
        self._update_sel()

    def _selected(self):
        return [k for k, (v, item) in self._vars.items() if v.get() and item["size"] > 0]

    def _update_sel(self):
        total = sum(item["size"] for k, (v, item) in self._vars.items() if v.get())
        self.sel_label.config(text=f"已选 {human_size(total)}")

    def clean(self):
        keys = self._selected()
        if not keys:
            self.app.set_status("请先扫描并勾选需要清理的项目")
            return
        total = sum(item["size"] for k, (v, item) in self._vars.items() if v.get())
        if not messagebox.askyesno(
                "确认清理",
                f"即将删除约 {human_size(total)} 临时文件，删除后无法恢复。\n"
                "浏览器缓存被清除后，部分网站首次加载会稍慢。\n\n是否继续？"):
            return
        self.btn_clean.set_enabled(False)
        self.btn_clean.set_text("清理中…")
        self.result.config(text="正在清理…", fg=T.TEXT_SUB)
        self.app.set_status("正在清理所选项目…")
        self.app.run_async(lambda: cleaner.clean(keys), self._cleaned, self._clean_fail)

    def _clean_fail(self, exc):
        self.btn_clean.set_enabled(True)
        self.btn_clean.set_text("清理选中")
        self.result.config(text=f"清理失败：{exc}", fg=T.RED)

    def _cleaned(self, stats):
        self.btn_clean.set_enabled(True)
        self.btn_clean.set_text("清理选中")
        msg = (f"已释放 {stats['freed_text']}，删除 {stats['files']} 个文件。"
               if stats["files"] else f"已释放 {stats['freed_text']}。")
        if stats["errors"]:
            msg += f" 有 {stats['errors']} 个文件正被占用或权限不足，已跳过。"
        if stats["need_admin"]:
            msg += " 建议以管理员身份运行以清理系统目录。"
        self.result.config(text=msg, fg=T.GREEN if not stats["errors"] else T.TEXT_SUB)
        self.app.set_status(msg)
        self._scanned = False
        self.scan()
