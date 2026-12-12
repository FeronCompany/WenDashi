"""系统概览页。"""
import time
import tkinter as tk

from core import sysinfo
from core.winutil import human_size

from .. import theme as T
from ..app import Page, page_header
from ..widgets import Bar, Card, KVRow, Pill, RoundedButton, ScrollFrame


class OverviewPage(Page):
    key = "overview"
    title = "系统概览"
    subtitle = "硬件与系统信息"

    def __init__(self, master, app):
        super().__init__(master, app)
        self._data = None
        self._ts = 0.0
        self._rows = {}
        self._build()

    # ---------- 构建 ----------
    def _build(self):
        head, actions = page_header(self, "系统概览", "本机硬件、系统与网络配置一览")
        head.pack(fill="x", padx=26, pady=(22, 14))
        self.btn = RoundedButton(actions, "重新扫描", self.refresh, "ghost", width=96)
        self.btn.pack(side="left")
        self.scroll = ScrollFrame(self, T.BG)
        self.scroll.pack(fill="both", expand=True, padx=26, pady=(0, 10))
        root = self.scroll.inner

        self._build_hero(root)

        grid = tk.Frame(root, bg=T.BG)
        grid.pack(fill="both", expand=True, pady=(0, 20))
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        self._build_cpu(grid, 0, 0)
        self._build_mem(grid, 0, 1)
        self._build_gpu(grid, 1, 0)
        self._build_board(grid, 1, 1)
        self._build_storage(grid, 2, 0)
        self._build_net(grid, 2, 1)

    def _build_hero(self, root):
        hero = Card(root, padding=18, bg=T.PANEL_ALT, border=T.BORDER)
        hero.pack(fill="x", pady=(0, 10))
        b = hero.body
        left = tk.Frame(b, bg=T.PANEL_ALT)
        left.pack(side="left", fill="both", expand=True)
        self.hero_host = tk.Label(left, text="正在读取系统信息…", bg=T.PANEL_ALT, fg=T.TEXT,
                                  font=T.font(18, "bold"), anchor="w")
        self.hero_host.pack(anchor="w")
        self.hero_os = tk.Label(left, text="", bg=T.PANEL_ALT, fg=T.TEXT_SUB, font=T.font(9),
                                anchor="w")
        self.hero_os.pack(anchor="w", pady=(4, 10))
        self.hero_chips = tk.Frame(left, bg=T.PANEL_ALT)
        self.hero_chips.pack(anchor="w")

        stats = tk.Frame(b, bg=T.PANEL_ALT)
        stats.pack(side="right", anchor="e")
        self.stat_up = self._stat(stats, "运行时间")
        self.stat_proc = self._stat(stats, "进程数")
        self.stat_svc = self._stat(stats, "运行中服务")
        self.stat_start = self._stat(stats, "启动项")

    def _stat(self, parent, label):
        box = tk.Frame(parent, bg=T.PANEL_ALT)
        box.pack(side="left", padx=16)
        val = tk.Label(box, text="--", bg=T.PANEL_ALT, fg=T.TEXT, font=T.font(16, "bold"))
        val.pack()
        tk.Label(box, text=label, bg=T.PANEL_ALT, fg=T.TEXT_DIM, font=T.font(8)).pack(pady=(2, 0))
        return val

    def _card(self, grid, r, c, title, hint=""):
        card = Card(grid, padding=16)
        card.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 8, 0 if c == 1 else 8),
                  pady=(0, 10))
        head = tk.Frame(card.body, bg=T.PANEL)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=T.PANEL, fg=T.TEXT_SUB,
                 font=T.font(9, "bold")).pack(side="left")
        if hint:
            tk.Label(head, text=hint, bg=T.PANEL, fg=T.TEXT_DIM, font=T.font(8)).pack(side="right")
        body = tk.Frame(card.body, bg=T.PANEL)
        body.pack(fill="both", expand=True, pady=(10, 0))
        return card, body

    def _row(self, parent, name, label, wrap=230):
        row = KVRow(parent, name, "--", wrap=wrap)
        row.pack(fill="x", pady=2)
        self._rows[label] = row
        return row

    def _build_cpu(self, grid, r, c):
        _, b = self._card(grid, r, c, "处理器", "CPU")
        self._row(b, "型号", "cpu_name")
        self._row(b, "核心", "cpu_core")
        self._row(b, "频率", "cpu_freq")
        self._row(b, "缓存", "cpu_cache")

    def _build_mem(self, grid, r, c):
        _, b = self._card(grid, r, c, "内存", "RAM")
        top = tk.Frame(b, bg=T.PANEL)
        top.pack(fill="x", pady=(0, 8))
        self.mem_big = tk.Label(top, text="--", bg=T.PANEL, fg=T.TEXT, font=T.font(18, "bold"))
        self.mem_big.pack(side="left")
        self.mem_pct = tk.Label(top, text="", bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(9))
        self.mem_pct.pack(side="left", padx=(10, 0), pady=(8, 0))
        self.mem_bar = Bar(b, width=240, height=7)
        self.mem_bar.pack(fill="x", pady=(0, 10))
        self._row(b, "已用", "mem_used")
        self._row(b, "可用", "mem_free")
        self._row(b, "规格", "mem_spec")

    def _build_gpu(self, grid, r, c):
        _, b = self._card(grid, r, c, "显卡", "GPU")
        self._row(b, "型号", "gpu_name")
        self._row(b, "显存", "gpu_vram")
        self._row(b, "驱动", "gpu_driver")
        self._row(b, "分辨率", "gpu_res")

    def _build_board(self, grid, r, c):
        _, b = self._card(grid, r, c, "主板与 BIOS", "SYSTEM")
        self._row(b, "主板", "board")
        self._row(b, "BIOS", "bios")
        self._row(b, "整机", "sys_model")
        self._row(b, "类型", "sys_type")

    def _build_storage(self, grid, r, c):
        _, b = self._card(grid, r, c, "存储设备", "DISK")
        self.disks = tk.Frame(b, bg=T.PANEL)
        self.disks.pack(fill="x")
        self._row(self.disks, "--", "disk_loading")

    def _build_net(self, grid, r, c):
        _, b = self._card(grid, r, c, "网络", "NET")
        self.nets = tk.Frame(b, bg=T.PANEL)
        self.nets.pack(fill="x")
        self._row(self.nets, "--", "net_loading")

    # ---------- 数据 ----------
    def on_show(self):
        if not self._data or time.time() - self._ts > 90:
            self.refresh()

    def refresh(self):
        self.btn.set_enabled(False)
        self.btn.set_text("扫描中…")
        self.app.set_status("正在读取系统与硬件信息…")
        self.app.run_async(sysinfo.collect, self._fill, self._fail)

    def _fail(self, exc):
        self.btn.set_enabled(True)
        self.btn.set_text("重新扫描")
        self.app.set_status(f"读取失败：{exc}")

    def _fill(self, d):
        self._data, self._ts = d, time.time()
        self.btn.set_enabled(True)
        self.btn.set_text("重新扫描")
        os_, cpu, mem = d["os"], d["cpu"], d["memory"]

        self.hero_host.config(text=os_["hostname"])
        self.hero_os.config(
            text=f"{os_['caption']} {os_['edition']} · {os_['display']} · 版本 {os_['build']}")
        for w in self.hero_chips.winfo_children():
            w.destroy()
        chips = [(os_["arch"], T.ACCENT, T.TINT_ACCENT),
                 (f"安装于 {os_['install_date']}", T.CYAN, T.TINT_CYAN),
                 (d["system"]["type"] or "x64", T.PURPLE, T.TINT_PURPLE)]
        for text, color, tint in chips:
            Pill(self.hero_chips, text, color, tint).pack(side="left", padx=(0, 8))

        self.stat_up.config(text=os_["uptime"])
        self.stat_proc.config(text=str(d["counts"]["processes"]))
        self.stat_svc.config(text=str(d["counts"]["services"]))
        self.stat_start.config(text=str(d["counts"]["startup"]))

        self._rows["cpu_name"].set(cpu["name"])
        self._rows["cpu_core"].set(f"{cpu['cores']} 核 / {cpu['threads']} 线程")
        self._rows["cpu_freq"].set(
            f"最高 {cpu['max_mhz'] / 1000:.2f} GHz" if cpu["max_mhz"] else "--")
        cache = []
        if cpu["l2"]:
            cache.append(f"L2 {human_size(cpu['l2'] * 1024, 0)}")
        if cpu["l3"]:
            cache.append(f"L3 {human_size(cpu['l3'] * 1024, 0)}")
        self._rows["cpu_cache"].set(" · ".join(cache) or "--")

        self.mem_big.config(text=human_size(mem["total"], 0))
        self.mem_pct.config(text=f"已用 {mem['percent']:.0f}%")
        self.mem_bar.set(mem["percent"])
        self._rows["mem_used"].set(human_size(mem["used"], 1))
        self._rows["mem_free"].set(human_size(mem["available"], 1))
        spec = ""
        if mem["modules"]:
            m0 = mem["modules"][0]
            spec = f"{len(mem['modules'])} 条 · {m0['type']} {m0['speed']} MT/s"
        self._rows["mem_spec"].set(spec or "--")

        if d["gpus"]:
            g = d["gpus"][0]
            self._rows["gpu_name"].set(g["name"])
            self._rows["gpu_vram"].set(g["vram"])
            self._rows["gpu_driver"].set(f"{g['driver']}  ({g['driver_date']})")
            self._rows["gpu_res"].set(g["res"])
            if len(d["gpus"]) > 1:
                self._rows["gpu_name"].set(g["name"] + f" 等 {len(d['gpus'])} 个适配器")
        else:
            self._rows["gpu_name"].set("未检测到显卡")

        board = d["board"]
        self._rows["board"].set(f"{board['vendor']}  {board['model']}")
        self._rows["bios"].set(f"{board['bios_version']} · {board['bios_date']}")
        self._rows["sys_model"].set(f"{d['system']['vendor']}  {d['system']['model']}")
        self._rows["sys_type"].set(d["system"]["type"])

        self._fill_disks(d)
        self._fill_nets(d)
        total_free = sum(v["free"] for v in d["volumes"])
        self.app.set_status(
            f"信息已更新 · {os_['caption']} · 共 {len(d['volumes'])} 个卷 · "
            f"可用空间合计 {human_size(total_free)}")

    def _fill_disks(self, d):
        for w in self.disks.winfo_children():
            w.destroy()
        self._rows.pop("disk_loading", None)
        models = {p["name"] for p in d["phys_disks"] if p["name"] != "--"}
        if models:
            tk.Label(self.disks, text=" · ".join(sorted(models)[:2]), bg=T.PANEL,
                     fg=T.TEXT_DIM, font=T.font(8), anchor="w").pack(fill="x", pady=(0, 6))
        for v in d["volumes"]:
            row = tk.Frame(self.disks, bg=T.PANEL)
            row.pack(fill="x", pady=3)
            tk.Label(row, text=v["device"][:2], bg=T.PANEL, fg=T.TEXT,
                     font=T.font(9, "bold"), width=3, anchor="w").pack(side="left")
            bar = Bar(row, width=96, height=6, invert=True)
            bar.pack(side="left", padx=(2, 8))
            bar.set(v["percent"])
            tk.Label(row, text=f"{human_size(v['free'])} 可用 / {human_size(v['total'])}",
                     bg=T.PANEL, fg=T.TEXT_SUB, font=T.font(9)).pack(side="left")

    def _fill_nets(self, d):
        for w in self.nets.winfo_children():
            w.destroy()
        self._rows.pop("net_loading", None)
        if not d["nets"]:
            tk.Label(self.nets, text="未检测到已连接的网络适配器", bg=T.PANEL,
                     fg=T.TEXT_SUB, font=T.font(9)).pack(anchor="w")
            return
        for n in d["nets"][:3]:
            box = tk.Frame(self.nets, bg=T.PANEL)
            box.pack(fill="x", pady=3)
            tk.Label(box, text=n["name"], bg=T.PANEL, fg=T.TEXT, font=T.font(9, "bold"),
                     anchor="w").pack(fill="x")
            tk.Label(box, text=f"{n['ip']}   ·   {n['mac']}", bg=T.PANEL, fg=T.TEXT_SUB,
                     font=T.font(9), anchor="w").pack(fill="x")
