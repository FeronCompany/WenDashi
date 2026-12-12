"""注册表体检页。"""
import time
import tkinter as tk
from tkinter import filedialog, messagebox

from core import regfix, registry
from core.regfix import FIX_LABELS

from .. import theme as T
from ..app import Page, page_header
from ..widgets import Bar, Card, Gauge, Pill, RoundedButton, ScrollFrame

LEVEL_TEXT = {"high": "高危", "medium": "可疑", "low": "关注", "safe": "正常"}


def level_color(sev):
    """按当前主题取色调（不可在模块级缓存，切换主题后需重新取值）。"""
    return T.SEVERITY.get(sev, (T.ACCENT, T.TINT_ACCENT))[0]


def level_tint(sev):
    return T.SEVERITY.get(sev, (T.ACCENT, T.TINT_ACCENT))[1]


FILTERS = [("all", "全部"), ("high", "高危"), ("medium", "可疑"), ("low", "关注"),
           ("safe", "正常")]


class RegistryPage(Page):
    key = "registry"
    title = "注册表体检"
    subtitle = "篡改与自启动"

    def __init__(self, master, app):
        super().__init__(master, app)
        self._result = None
        self._filter = "all"
        self._busy = False
        self._build()

    # ---------- 构建 ----------
    def _build(self):
        head, actions = page_header(self, "注册表体检",
                                    "检查自启动、服务、策略与文件关联是否被篡改")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.btn_export = RoundedButton(actions, "导出报告", self.export, "ghost", width=96)
        self.btn_export.pack(side="left")
        self.btn_scan = RoundedButton(actions, "开始体检", self.scan, "primary", width=100)
        self.btn_scan.pack(side="left", padx=(8, 0))

        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        # 评分卡
        self.summary = Card(root, padding=20, bg=T.PANEL_ALT)
        self.summary.pack(fill="x", pady=(0, 14))
        s = self.summary.body
        gbox = tk.Frame(s, bg=T.PANEL_ALT)
        gbox.pack(side="left")
        self.gauge = Gauge(gbox, size=118, color=T.GREEN, unit="分")
        self.gauge.pack()
        tk.Label(gbox, text="安全评分", bg=T.PANEL_ALT, fg=T.TEXT_SUB,
                 font=T.font(9)).pack(pady=(4, 0))
        info = tk.Frame(s, bg=T.PANEL_ALT)
        info.pack(side="left", fill="both", expand=True, padx=(22, 0))
        self.title_lbl = tk.Label(info, text="尚未体检", bg=T.PANEL_ALT, fg=T.TEXT,
                                  font=T.font(15, "bold"), anchor="w")
        self.title_lbl.pack(anchor="w")
        self.desc_lbl = tk.Label(info, text="点击“开始体检”，检查注册表中的异常与恶意篡改痕迹",
                                 bg=T.PANEL_ALT, fg=T.TEXT_SUB, font=T.font(9), anchor="w")
        self.desc_lbl.pack(anchor="w", pady=(4, 10))
        self.counts = tk.Frame(info, bg=T.PANEL_ALT)
        self.counts.pack(anchor="w")
        self.pill_high = Pill(self.counts, "高危 0", T.RED, T.TINT_RED)
        self.pill_high.pack(side="left", padx=(0, 8))
        self.pill_med = Pill(self.counts, "可疑 0", T.AMBER, T.TINT_AMBER)
        self.pill_med.pack(side="left", padx=(0, 8))
        self.pill_low = Pill(self.counts, "关注 0", T.ACCENT, T.TINT_ACCENT)
        self.pill_low.pack(side="left", padx=(0, 8))
        self.pill_safe = Pill(self.counts, "正常 0", T.GREEN, T.TINT_GREEN)
        self.pill_safe.pack(side="left")

        self.progress_box = tk.Frame(info, bg=T.PANEL_ALT)
        self.progress_lbl = tk.Label(self.progress_box, text="", bg=T.PANEL_ALT,
                                     fg=T.TEXT_SUB, font=T.font(8), anchor="w")
        self.progress_lbl.pack(fill="x", pady=(8, 4))
        self.progress_bar = Bar(self.progress_box, width=380, height=5, color=T.ACCENT,
                                auto=False)
        self.progress_bar.pack(fill="x")

        # 筛选
        self.filter_row = tk.Frame(root, bg=T.BG)
        self.filter_row.pack(fill="x", pady=(0, 10))
        self.filter_btns = {}
        for key, text in FILTERS:
            b = RoundedButton(self.filter_row, text, lambda k=key: self._set_filter(k),
                              "primary" if key == "all" else "chip", width=68, height=28)
            b.pack(side="left", padx=(0, 8))
            self.filter_btns[key] = b

        # 结果列表
        self.list_card = Card(root, padding=18)
        self.list_card.pack(fill="both", expand=True, pady=(0, 20))
        self.list_box = tk.Frame(self.list_card.body, bg=T.PANEL)
        self.list_box.pack(fill="both", expand=True)
        self.empty = tk.Label(self.list_box, text="尚无体检结果", bg=T.PANEL, fg=T.TEXT_DIM,
                              font=T.font(9))
        self.empty.pack(anchor="w", pady=12)

    def on_show(self):
        if not self._result and not self._busy:
            self.scan()

    # ---------- 体检 ----------
    def scan(self):
        if self._busy:
            return
        self._busy = True
        self.btn_scan.set_enabled(False)
        self.btn_scan.set_text("体检中…")
        self.progress_box.pack(fill="x", pady=(10, 0))
        self.progress_bar.set(0, T.ACCENT)
        self.progress_lbl.config(text="正在准备…")
        self.app.run_async(lambda: registry.full_scan(self._progress), self._done, self._fail)

    def _progress(self, text, pct):
        self.app.post(self._show_progress, text, pct)

    def _show_progress(self, text, pct):
        self.progress_lbl.config(text=text)
        self.progress_bar.set(pct, T.ACCENT)
        self.app.set_status(f"注册表体检：{text}")

    def _fail(self, exc):
        self._busy = False
        self.btn_scan.set_enabled(True)
        self.btn_scan.set_text("重新体检")
        self.progress_lbl.config(text=f"体检失败：{exc}")

    def _done(self, res):
        self._busy = False
        self._result = res
        self.btn_scan.set_enabled(True)
        self.btn_scan.set_text("重新体检")
        self.progress_box.pack_forget()

        st, score = res["stats"], res["score"]
        color = T.GREEN if score >= 90 else (T.AMBER if score >= 70 else T.RED)
        self.gauge.set(score, str(score), color)
        if st["high"]:
            self.title_lbl.config(text=f"发现 {st['high']} 项高危篡改", fg=T.RED)
            self.desc_lbl.config(text="建议逐项核对来源，先备份再处理，并全盘查杀。")
        elif st["medium"]:
            self.title_lbl.config(text=f"发现 {st['medium']} 项可疑配置", fg=T.AMBER)
            self.desc_lbl.config(text="多数为第三方软件写入，请确认是否认识这些程序。")
        else:
            self.title_lbl.config(text="未发现明显篡改痕迹", fg=T.TEXT)
            self.desc_lbl.config(
                text=f"已检查 {st['autoruns']} 个自启动项、{st['services']} 个服务，"
                     f"校验 {st['signed']} 个文件签名 · 耗时 {res['elapsed']} 秒")
        self.pill_high.set(f"高危 {st['high']}")
        self.pill_med.set(f"可疑 {st['medium']}")
        self.pill_low.set(f"关注 {st['low']}")
        self.pill_safe.set(f"正常 {st['safe']}")
        self._render_list()
        self.app.set_status(
            f"体检完成：高危 {st['high']} · 可疑 {st['medium']} · 关注 {st['low']} · "
            f"正常 {st['safe']}，安全评分 {score}")

    # ---------- 列表 ----------
    def _set_filter(self, key):
        self._filter = key
        for k, b in self.filter_btns.items():
            b.set_style("primary" if k == key else "chip")
        self._render_list()

    def _render_list(self):
        for w in self.list_box.winfo_children():
            w.destroy()
        if not self._result:
            tk.Label(self.list_box, text="尚无体检结果", bg=T.PANEL, fg=T.TEXT_DIM,
                     font=T.font(9)).pack(anchor="w", pady=12)
            return
        rows = [f for f in self._result["findings"]
                if self._filter == "all" or f["severity"] == self._filter]
        if not rows:
            tk.Label(self.list_box, text="当前筛选条件下没有项目", bg=T.PANEL, fg=T.TEXT_DIM,
                     font=T.font(9)).pack(anchor="w", pady=12)
            return
        for i, f in enumerate(rows):
            self._render_item(f, last=(i == len(rows) - 1))

    def _render_item(self, f, last=False):
        sev = f["severity"]
        color = level_color(sev)
        wrap = tk.Frame(self.list_box, bg=T.PANEL)
        wrap.pack(fill="x", pady=(0 if last else 0, 0))
        bullet = tk.Canvas(wrap, width=4, height=30, bg=T.PANEL, highlightthickness=0)
        bullet.pack(side="left", fill="y", padx=(0, 10), pady=(4, 0))
        bullet.create_rectangle(0, 4, 3, 26, fill=color, outline="")
        body = tk.Frame(wrap, bg=T.PANEL)
        body.pack(side="left", fill="x", expand=True, pady=(3, 8))

        head = tk.Frame(body, bg=T.PANEL)
        head.pack(fill="x")
        Pill(head, LEVEL_TEXT.get(sev, sev), color, level_tint(sev)).pack(side="left")
        tk.Label(head, text=f["title"], bg=T.PANEL, fg=T.TEXT, font=T.font(10, "bold"),
                 anchor="w").pack(side="left", padx=(8, 0))
        tk.Label(head, text=f"· {f['category']}", bg=T.PANEL, fg=T.TEXT_DIM,
                 font=T.font(8)).pack(side="left", padx=(7, 0), pady=(2, 0))
        if f.get("fix") and sev != "safe":
            label = FIX_LABELS.get(f["fix"]["kind"], "处理")
            RoundedButton(head, label,
                          lambda ff=f: self._apply_fix(ff.get("fix") or {}, ff["title"]),
                          "chip", width=max(74, 15 * len(label)), height=24).pack(side="right")

        tk.Label(body, text=f["location"], bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8),
                 anchor="w").pack(fill="x", pady=(3, 0))
        if sev != "safe":
            tk.Label(body, text=f["detail"], bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(9),
                     anchor="w", justify="left", wraplength=880).pack(fill="x", pady=(3, 0))
            for r in f["reasons"][:4]:
                tk.Label(body, text=f"· {r}", bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(8),
                         anchor="w", justify="left", wraplength=880).pack(fill="x", pady=(1, 0))
            if f.get("advice"):
                tk.Label(body, text=f"建议：{f['advice']}", bg=T.PANEL, fg=color,
                         font=T.font(8), anchor="w", justify="left",
                         wraplength=880).pack(fill="x", pady=(3, 0))
        if not last:
            tk.Frame(self.list_box, bg=T.BORDER_SOFT, height=1).pack(fill="x", pady=(0, 8))

    # ---------- 处理 ----------
    def _apply_fix(self, fix, title=""):
        if not fix.get("kind"):
            self.app.set_status("该项目暂不支持自动处理")
            return
        detail = fix.get("path", "")
        if not messagebox.askyesno(
                "确认处理",
                f"{title}\n将执行：{FIX_LABELS.get(fix['kind'], '处理')}\n{detail}\n\n"
                f"处理前会自动备份到：\n{regfix.backup_dir()}\n\n是否继续？"):
            return
        self.app.set_status("正在备份并处理…")
        self.app.run_async(lambda: regfix.apply(fix), self._fixed, self._fix_fail)

    def _fix_fail(self, exc):
        messagebox.showwarning("处理失败", str(exc))
        self.app.set_status(f"处理失败：{exc}")

    def _fixed(self, res):
        msg = res.get("msg", "")
        if res.get("ok"):
            extra = f"\n\n备份文件：{res['backup']}" if res.get("backup") else ""
            messagebox.showinfo("处理完成", msg + extra)
            self.scan()
        else:
            messagebox.showwarning("处理失败", msg)
        self.app.set_status(msg)

    # ---------- 导出 ----------
    def export(self):
        if not self._result:
            self.app.set_status("请先完成一次体检")
            return
        default = f"注册表体检报告_{time.strftime('%Y%m%d_%H%M')}.txt"
        path = filedialog.asksaveasfilename(
            title="导出体检报告", defaultextension=".txt", initialfile=default,
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            registry.export_report(self._result, path)
            self.app.set_status(f"报告已导出：{path}")
        except Exception as exc:
            self.app.set_status(f"导出失败：{exc}")
