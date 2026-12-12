"""性能监控页：实时占用、温度、进程与优化建议。"""
import threading
import time
import tkinter as tk

from core import advisor
from core.monitor import Monitor, probe_cpu_temp
from core.winutil import human_size, human_uptime

from .. import theme as T
from ..app import Page, page_header
from ..widgets import Bar, Card, Gauge, Pill, RoundedButton, ScrollFrame, Sparkline


def temp_color(t):
    if t is None:
        return T.TEXT_SUB
    if t >= 85:
        return T.RED
    if t >= 75:
        return T.AMBER
    return T.GREEN


class MonitorPage(Page):
    key = "monitor"
    title = "性能监控"
    subtitle = "温度与占用"

    def __init__(self, master, app):
        super().__init__(master, app)
        self.mon = Monitor()
        self._running = False
        self._tick = 0
        self._last = None
        self.app_info = None
        self._build()
        threading.Thread(target=probe_cpu_temp, daemon=True).start()
        threading.Thread(target=self._load_info, daemon=True).start()

    def _load_info(self):
        try:
            from core import sysinfo
            self.app_info = sysinfo.collect(fast=True)
        except Exception:
            self.app_info = None

    # ---------- 构建 ----------
    def _build(self):
        head, actions = page_header(self, "性能监控", "每 2 秒采样一次，本地计算，不联网")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.btn = RoundedButton(actions, "暂停", self._toggle, "ghost", width=76)
        self.btn.pack(side="left")
        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        # 仪表盘
        kpi = Card(root, padding=18, bg=T.PANEL_ALT)
        kpi.pack(fill="x", pady=(0, 14))
        box = kpi.body
        self.gauges = {}
        specs = [("cpu", "CPU 使用率", T.ACCENT, "%"), ("mem", "内存占用", T.PURPLE, "%"),
                 ("gpu", "GPU 使用率", T.GREEN, "%"), ("gtemp", "GPU 温度", T.AMBER, "℃")]
        self.gauge_sub = {}
        for key, label, color, unit in specs:
            col = tk.Frame(box, bg=T.PANEL_ALT)
            col.pack(side="left", expand=True)
            self.gauges[key] = Gauge(col, size=118, color=color, unit=unit)
            self.gauges[key].pack()
            tk.Label(col, text=label, bg=T.PANEL_ALT, fg=T.TEXT_SUB,
                     font=T.font(9)).pack(pady=(4, 0))
            sub = tk.Label(col, text="--", bg=T.PANEL_ALT, fg=T.TEXT_DIM, font=T.font(8))
            sub.pack(pady=(1, 0))
            self.gauge_sub[key] = sub

        # 走势
        trend = Card(root, padding=18)
        trend.pack(fill="x", pady=(0, 14))
        head = tk.Frame(trend.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text="实时走势", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        self.trend_hint = tk.Label(head, text="CPU / GPU / 内存 · 最近 2 分钟", bg=T.PANEL,
                                   fg=T.TEXT_DIM, font=T.font(8))
        self.trend_hint.pack(side="right")
        self.spark = Sparkline(trend.body, series=((T.ACCENT, "CPU"), (T.GREEN, "GPU"),
                                                   (T.PURPLE, "内存")), height=104)
        self.spark.pack(fill="x", pady=(8, 10))
        metrics = tk.Frame(trend.body, bg=T.PANEL)
        metrics.pack(fill="x")
        self.metrics = {}
        for key, label in (("freq", "当前频率"), ("disk", "磁盘读写"), ("net", "网络速率"),
                           ("uptime", "持续运行"), ("health", "健康度")):
            cell = tk.Frame(metrics, bg=T.PANEL)
            cell.pack(side="left", expand=True, anchor="w")
            val = tk.Label(cell, text="--", bg=T.PANEL, fg=T.TEXT, font=T.font(10, "bold"))
            val.pack(anchor="w")
            tk.Label(cell, text=label, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8)).pack(anchor="w")
            self.metrics[key] = val

        # 温度 + 进程
        row = tk.Frame(root, bg=T.BG)
        row.pack(fill="both", expand=True, pady=(0, 20))
        row.columnconfigure(0, weight=1, uniform="m")
        row.columnconfigure(1, weight=1, uniform="m")
        self._build_temp_card(row, 0)
        self._build_proc_card(row, 1)

        # 建议（置于温度/进程之上，便于直接看到）
        self.advice_card = Card(root, padding=18)
        self.advice_card.pack(fill="x", pady=(0, 14), before=row)
        head = tk.Frame(self.advice_card.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text="优化建议", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        self.advice_score = Pill(head, "分析中", T.ACCENT, T.TINT_ACCENT)
        self.advice_score.pack(side="right")
        self.advice_box = tk.Frame(self.advice_card.body, bg=T.PANEL)
        self.advice_box.pack(fill="x", pady=(10, 0))

    def _build_temp_card(self, parent, col):
        card = Card(parent, padding=18)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 8 if col == 0 else 0))
        tk.Label(card.body, text="温度与功耗", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(anchor="w")
        body = tk.Frame(card.body, bg=T.PANEL)
        body.pack(fill="x", pady=(10, 0))
        self.temp_rows = {}
        for key, label in (("cpu_temp", "CPU 温度"), ("gpu_temp", "GPU 温度"),
                           ("fan", "显卡风扇"), ("power", "显卡功耗"),
                           ("clock", "核心频率"), ("vram", "显存占用")):
            r = tk.Frame(body, bg=T.PANEL)
            r.pack(fill="x", pady=3)
            tk.Label(r, text=label, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(9),
                     width=8, anchor="w").pack(side="left")
            val = tk.Label(r, text="--", bg=T.PANEL, fg=T.TEXT, font=T.font(9, "bold"),
                           anchor="w")
            val.pack(side="left", fill="x", expand=True)
            bar = Bar(r, width=90, height=5)
            bar.pack(side="right", padx=(8, 0))
            bar.set(0)
            self.temp_rows[key] = (val, bar)

    def _build_proc_card(self, parent, col):
        card = Card(parent, padding=18)
        card.grid(row=0, column=col, sticky="nsew", padx=(8, 0) if col == 1 else (0, 8))
        head = tk.Frame(card.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text="占用最高的进程", bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        tk.Label(head, text="CPU", bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8)).pack(side="right")
        self.proc_rows = []
        body = tk.Frame(card.body, bg=T.PANEL)
        body.pack(fill="x", pady=(8, 0))
        for _ in range(8):
            r = tk.Frame(body, bg=T.PANEL)
            r.pack(fill="x", pady=2)
            name = tk.Label(r, text="--", bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(9),
                            anchor="w", width=22)
            name.pack(side="left")
            bar = Bar(r, width=70, height=5, auto=False, color=T.ACCENT)
            bar.pack(side="left", padx=(4, 8))
            pct = tk.Label(r, text="", bg=T.PANEL, fg=T.TEXT, font=T.font(9, "bold"), width=6,
                           anchor="e")
            pct.pack(side="left")
            mem = tk.Label(r, text="", bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8), width=8,
                           anchor="e")
            mem.pack(side="right")
            self.proc_rows.append((name, bar, pct, mem))

    # ---------- 运行 ----------
    def on_show(self):
        if not self._running:
            self._start()

    def on_hide(self):
        self._stop()

    def _toggle(self):
        if self._running:
            self._stop()
        else:
            self._start()

    def _start(self):
        if self._running:
            return
        self._running = True
        self.btn.set_text("暂停")
        self._poll()

    def _stop(self):
        self._running = False
        if getattr(self, "_after_id", None):
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        try:
            self.btn.set_text("继续")
        except Exception:
            pass

    def _poll(self):
        if not self._running:
            return
        self._after_id = self.after(2000, self._poll)
        self.app.run_async(self.mon.sample, self._render)

    # ---------- 渲染 ----------
    def _render(self, snap):
        if not snap or not self._running:
            return
        self._last = snap
        self._tick += 1
        cpu, mem = snap["cpu"], snap["mem"]

        def ucol(v):
            return T.RED if v >= 88 else (T.AMBER if v >= 70 else None)

        self.gauges["cpu"].set(cpu, f"{cpu:.0f}", ucol(cpu))
        self.gauges["mem"].set(mem, f"{mem:.0f}", ucol(mem) or T.PURPLE)
        gpus = snap.get("gpus") or []
        g = gpus[0] if gpus else None
        if g:
            util = g.get("util") or 0
            self.gauges["gpu"].set(util, f"{util:.0f}", ucol(util) or T.GREEN)
            t = g.get("temp")
            self.gauges["gtemp"].set((t or 0) * 1.2, f"{t:.0f}" if t else "--",
                                     temp_color(t))
        else:
            self.gauges["gpu"].set(0, "--", T.TEXT_SUB)
            self.gauges["gtemp"].set(0, "--", T.TEXT_SUB)

        score = advisor.health_score(snap)
        self.gauge_sub["cpu"].config(text=f"{snap['freq'] / 1000:.2f} GHz · 健康度 {score}")
        self.gauge_sub["mem"].config(
            text=f"{human_size(snap['mem_used'], 1)} / {human_size(snap['mem_total'], 0)}")
        self.gauge_sub["gpu"].config(
            text=(f"{human_size(g['mem_total'], 0)} 显存" if g and g.get("mem_total")
                  else ("独立显卡" if g else "未检测到独立显卡")))
        self.gauge_sub["gtemp"].config(
            text=(f"风扇 {g['fan']:.0f}% · {g['power']:.0f} W" if g and g.get("fan") is not None
                  and g.get("power") is not None else "--"))

        values = [cpu, (g or {}).get("util") or 0, mem]
        if self._tick == 1:
            for _ in range(3):
                self.spark.push(values)
        self.spark.push(values)
        self.metrics["freq"].config(text=f"{snap['freq'] / 1000:.2f} GHz")
        self.metrics["disk"].config(
            text=f"读 {human_size(snap['disk_r'])}/s · 写 {human_size(snap['disk_w'])}/s")
        self.metrics["net"].config(
            text=f"下行 {human_size(snap['net_down'])}/s · 上行 {human_size(snap['net_up'])}/s")
        self.metrics["uptime"].config(text=human_uptime(time.time() - _boot()))
        self.metrics["health"].config(text=f"{score} 分")

        self._render_temps(snap)
        self._render_procs(snap)
        if self._tick % 4 == 1:
            self._render_advice(snap, score)
        self.app.set_status(f"采样时间 {time.strftime('%H:%M:%S')} · CPU {cpu:.0f}% · "
                            f"内存 {mem:.0f}%")

    def _render_temps(self, snap):
        g = (snap.get("gpus") or [{}])[0]
        cpu_t = snap.get("cpu_temp")
        sys_t = snap.get("sys_temp")
        rows = self.temp_rows
        if cpu_t:
            rows["cpu_temp"][0].config(text=f"{cpu_t:.0f} ℃", fg=temp_color(cpu_t))
            rows["cpu_temp"][1].set(cpu_t)
        elif sys_t:
            rows["cpu_temp"][0].config(text=f"{sys_t:.0f} ℃（主板近似）", fg=temp_color(sys_t))
            rows["cpu_temp"][1].set(sys_t)
        else:
            rows["cpu_temp"][0].config(text="不可用（需硬件传感器）", fg=T.TEXT_DIM)
            rows["cpu_temp"][1].set(0)
        t = g.get("temp")
        rows["gpu_temp"][0].config(text=f"{t:.0f} ℃" if t else "--", fg=temp_color(t))
        rows["gpu_temp"][1].set(t or 0)
        fan = g.get("fan")
        rows["fan"][0].config(text=f"{fan:.0f} %" if fan is not None else "--", fg=T.TEXT)
        rows["fan"][1].set(fan or 0)
        pw, limit = g.get("power"), g.get("power_limit")
        rows["power"][0].config(text=f"{pw:.0f} / {limit:.0f} W" if pw and limit else "--",
                                fg=T.TEXT)
        rows["power"][1].set((pw / limit * 100) if pw and limit else 0)
        clk, cmax = g.get("clock"), g.get("clock_max")
        rows["clock"][0].config(text=f"{clk:.0f} MHz" if clk else "--", fg=T.TEXT)
        rows["clock"][1].set((clk / cmax * 100) if clk and cmax else 0)
        used, total = g.get("mem_used"), g.get("mem_total")
        rows["vram"][0].config(
            text=f"{human_size(used, 1)} / {human_size(total, 0)}" if total else "--", fg=T.TEXT)
        rows["vram"][1].set((used / total * 100) if total else 0)

    def _render_procs(self, snap):
        procs = snap.get("procs") or []
        for i, (name_l, bar, pct_l, mem_l) in enumerate(self.proc_rows):
            if i < len(procs):
                p = procs[i]
                label = p["name"] if len(p["name"]) <= 20 else p["name"][:19] + "…"
                name_l.config(text=label, fg=T.TEXT)
                pct_l.config(text=f"{p['cpu']:.1f}%")
                mem_l.config(text=human_size(p["mem"]))
                bar.set(min(100, p["cpu"] * 4),
                        T.RED if p["cpu"] >= 25 else (T.AMBER if p["cpu"] >= 10 else T.ACCENT))
            else:
                name_l.config(text="", fg=T.TEXT_SUB)
                pct_l.config(text="")
                mem_l.config(text="")

    def _render_advice(self, snap, score):
        for w in self.advice_box.winfo_children():
            w.destroy()
        color = T.GREEN if score >= 88 else (T.AMBER if score >= 70 else T.RED)
        self.advice_score.set(f"健康度 {score}", color,
                              T.TINT_GREEN if score >= 88 else
                              (T.TINT_AMBER if score >= 70 else T.TINT_RED))
        items = advisor.suggest(snap, self.app_info if hasattr(self, "app_info") else None)
        palette = {"high": T.RED, "medium": T.AMBER, "low": T.ACCENT, "good": T.GREEN}
        for it in items[:4]:
            row = tk.Frame(self.advice_box, bg=T.PANEL)
            row.pack(fill="x", pady=(0, 8))
            dot = tk.Canvas(row, width=10, height=10, bg=T.PANEL, highlightthickness=0)
            dot.pack(side="left", anchor="n", pady=(4, 0))
            dot.create_oval(1, 1, 9, 9, fill=palette.get(it["level"], T.ACCENT), outline="")
            txt = tk.Frame(row, bg=T.PANEL)
            txt.pack(side="left", fill="x", expand=True, padx=(8, 0))
            tk.Label(txt, text=it["title"], bg=T.PANEL, fg=T.TEXT, font=T.font(9, "bold"),
                     anchor="w").pack(fill="x")
            tk.Label(txt, text=it["detail"], bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(9),
                     anchor="w", justify="left", wraplength=820).pack(fill="x")


def _boot():
    import psutil
    try:
        return psutil.boot_time()
    except Exception:
        return time.time()
