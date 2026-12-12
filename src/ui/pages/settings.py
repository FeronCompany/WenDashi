"""设置页：主题外观、本地数据与关于信息。"""
import os
import tkinter as tk

from core import config, envcheck, regfix

from .. import theme as T
from ..app import APP_VERSION, Page, page_header
from ..widgets import (Card, KVRow, Pill, RoundedButton, ScrollFrame, round_rect)


class SettingsPage(Page):
    key = "settings"
    title = "设置"
    subtitle = "外观与本地数据"

    def __init__(self, master, app):
        super().__init__(master, app)
        self._build()

    def _build(self):
        head, actions = page_header(self, "设置", "主题外观、本地数据与关于")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        self._build_theme(root)
        self._build_env(root)
        self._build_paths(root)
        self._build_about(root)

    def on_show(self):
        if not getattr(self, "_env_loaded", False):
            self._load_env()

    # ---------- 主题 ----------
    def _build_theme(self, root):
        card = Card(root, padding=20)
        card.pack(fill="x", pady=(0, 14))
        head = tk.Frame(card.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text="主题外观", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        Pill(head, "立即生效", T.GREEN, T.TINT_GREEN).pack(side="right")
        tk.Label(card.body, text="切换后界面会按新配色重建，并自动记住选择。",
                 bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(9), anchor="w").pack(
            fill="x", pady=(4, 4))
        row = tk.Frame(card.body, bg=T.PANEL)
        row.pack(fill="x", pady=(8, 0))
        for key in ("dark", "light"):
            self._theme_tile(row, key)

    def _theme_tile(self, parent, key):
        pal = T.THEMES[key]
        active = T.CURRENT == key
        outer = tk.Frame(parent, bg=T.PANEL, highlightthickness=1,
                         highlightbackground=T.ACCENT if active else T.BORDER)
        outer.pack(side="left", padx=(0, 14))
        cv = tk.Canvas(outer, width=214, height=122, bg=T.PANEL, highlightthickness=0,
                       bd=0, cursor="hand2")
        cv.pack(padx=9, pady=(9, 6))
        self._draw_preview(cv, pal)
        name = tk.Label(outer, text=T.LABELS[key], bg=T.PANEL,
                        fg=T.ACCENT if active else T.TEXT, font=T.font(9, "bold"),
                        cursor="hand2")
        name.pack(anchor="w", padx=10, pady=(0, 9))
        for w in (cv, outer, name):
            w.bind("<Button-1>", lambda e, k=key: self._choose(k))

    def _draw_preview(self, cv, pal):
        round_rect(cv, 2, 2, 212, 120, 10, fill=pal["BG"], outline=pal["BORDER"])
        round_rect(cv, 12, 14, 58, 108, 6, fill=pal["SIDEBAR"], outline=pal["BORDER_SOFT"])
        round_rect(cv, 16, 22, 54, 34, 4, fill=pal["PANEL_ALT"], outline="")
        cv.create_rectangle(19, 26, 26, 30, fill=pal["ACCENT"], outline="")
        for i, y in enumerate((40, 52, 64, 76)):
            cv.create_line(19, y, 50, y, fill=pal["TEXT_DIM"] if i else pal["TEXT_SUB"],
                           width=3 if not i else 2)
        for y in (14, 66):
            round_rect(cv, 66, y, 202, y + 42, 6, fill=pal["PANEL"], outline=pal["BORDER"])
        cv.create_line(74, 28, 128, 28, fill=pal["ACCENT"], width=3)
        cv.create_line(74, 38, 168, 38, fill=pal["TEXT_DIM"], width=2)
        cv.create_line(74, 46, 120, 46, fill=pal["TEXT_DIM"], width=2)
        round_rect(cv, 74, 80, 122, 94, 6, fill=pal["TINT_GREEN"], outline="")
        cv.create_line(80, 87, 112, 87, fill=pal["GREEN"], width=3)
        round_rect(cv, 130, 80, 194, 94, 6, fill=pal["TINT_AMBER"], outline="")
        cv.create_line(136, 87, 182, 87, fill=pal["AMBER"], width=3)
        cv.create_line(74, 102, 150, 102, fill=pal["TEXT_DIM"], width=2)

    def _choose(self, key):
        if key == T.CURRENT:
            self.app.set_status(f"当前已是{T.LABELS.get(key, key)}主题")
            return
        self.app.set_theme(key)

    # ---------- 运行环境自检 ----------
    def _build_env(self, root):
        card = Card(root, padding=20)
        card.pack(fill="x", pady=(0, 14))
        head = tk.Frame(card.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text="运行环境自检", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        self.env_badge = Pill(head, "检测中", T.ACCENT, T.TINT_ACCENT)
        self.env_badge.pack(side="left", padx=(10, 0))
        RoundedButton(head, "重新检测", self._load_env, "chip", width=80,
                      height=26).pack(side="right")
        tk.Label(card.body, text="可执行文件已内置 Python / psutil / Tk 与 VC 运行库，"
                                "此处检查的是 Windows 侧能力。",
                 bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(9), anchor="w",
                 justify="left").pack(fill="x", pady=(4, 8))
        self.env_box = tk.Frame(card.body, bg=T.PANEL)
        self.env_box.pack(fill="x")
        tk.Label(self.env_box, text="正在检测…", bg=T.PANEL, fg=T.TEXT_DIM,
                 font=T.font(9)).pack(anchor="w", pady=6)

    def _load_env(self):
        self._env_loaded = True
        self.env_badge.set("检测中", T.ACCENT, T.TINT_ACCENT)
        for w in self.env_box.winfo_children():
            w.destroy()
        tk.Label(self.env_box, text="正在检测…", bg=T.PANEL, fg=T.TEXT_DIM,
                 font=T.font(9)).pack(anchor="w", pady=6)
        self.app.run_async(lambda: envcheck.collect(deep=True), self._fill_env)

    def _fill_env(self, rows):
        for w in self.env_box.winfo_children():
            w.destroy()
        bad = [r for r in rows if r["status"] == "off"]
        warn = [r for r in rows if r["status"] == "warn"]
        if bad:
            self.env_badge.set(f"{len(bad)} 项不可用", T.RED, T.TINT_RED)
        elif warn:
            self.env_badge.set(f"{len(warn)} 项受限", T.AMBER, T.TINT_AMBER)
        else:
            self.env_badge.set("全部正常", T.GREEN, T.TINT_GREEN)

        palette = {"ok": (T.GREEN, T.TINT_GREEN),
                   "warn": (T.AMBER, T.TINT_AMBER),
                   "off": (T.RED, T.TINT_RED)}
        for row in rows:
            color, tint = palette.get(row["status"], (T.TEXT_SUB, T.PANEL_ALT))
            line = tk.Frame(self.env_box, bg=T.PANEL)
            line.pack(fill="x", pady=3)
            Pill(line, envcheck.STATUS_TEXT.get(row["status"], "—"), color, tint).pack(
                side="left", anchor="n")
            body = tk.Frame(line, bg=T.PANEL)
            body.pack(side="left", fill="x", expand=True, padx=(8, 0))
            tk.Label(body, text=row["label"], bg=T.PANEL, fg=T.TEXT,
                     font=T.font(9, "bold"), anchor="w").pack(fill="x")
            tk.Label(body, text=row["detail"], bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(9),
                     anchor="w", justify="left", wraplength=780).pack(fill="x")
            if row.get("fix"):
                tk.Label(body, text="建议：" + row["fix"], bg=T.PANEL, fg=T.TEXT_DIM,
                         font=T.font(8), anchor="w", justify="left",
                         wraplength=780).pack(fill="x")

    # ---------- 本地数据 ----------
    def _build_paths(self, root):
        card = Card(root, padding=20)
        card.pack(fill="x", pady=(0, 14))
        tk.Label(card.body, text="本地数据", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(anchor="w")
        tk.Label(card.body, text="所有扫描与体检结果仅保存在本机，不上传任何数据。",
                 bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(9), anchor="w").pack(
            fill="x", pady=(4, 8))
        box = tk.Frame(card.body, bg=T.PANEL)
        box.pack(fill="x")
        self._path_row(box, "配置文件", config.config_path(), config.config_dir())
        self._path_row(box, "备份目录", regfix.backup_dir(), regfix.backup_dir())

    def _path_row(self, parent, label, path, open_dir):
        row = tk.Frame(parent, bg=T.PANEL)
        row.pack(fill="x", pady=4)
        tk.Label(row, text=label, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(9), width=7,
                 anchor="w").pack(side="left")
        tk.Label(row, text=path, bg=T.PANEL, fg=T.TEXT, font=T.font(9), anchor="w",
                 justify="left", wraplength=680).pack(side="left", fill="x", expand=True)
        RoundedButton(row, "打开", lambda p=open_dir: self._open(p), "chip", width=64,
                      height=26).pack(side="right")

    def _open(self, path):
        try:
            os.startfile(path)
            self.app.set_status(f"已打开：{path}")
        except Exception as exc:
            self.app.set_status(f"打开失败：{exc}")

    # ---------- 关于 ----------
    def _build_about(self, root):
        card = Card(root, padding=20)
        card.pack(fill="x", pady=(0, 20))
        tk.Label(card.body, text="关于", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(anchor="w")
        rows = [
            ("版本", f"文大师 v{APP_VERSION} · 本地离线运行"),
            ("依赖", "exe 已内置 Python 3.11 / psutil / Tk / VC 运行库，仅需系统自带 PowerShell"),
            ("功能", "系统概览 · 磁盘清理 · 性能监控 · 注册表体检 · 启动项 · 应用管理"),
            ("权限", "以管理员身份运行可清理系统目录、修复 HKLM 项"),
        ]
        body = tk.Frame(card.body, bg=T.PANEL)
        body.pack(fill="x", pady=(8, 0))
        for name, value in rows:
            KVRow(body, name, value, wrap=760).pack(fill="x", pady=3)
