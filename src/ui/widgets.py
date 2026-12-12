"""自绘控件库：圆角卡片、环形仪表、火花线、按钮、勾选框、滚动容器。"""
import math
import os
import tkinter as tk

from . import theme as T


def round_rect(cv, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return cv.create_polygon(pts, smooth=True, **kw)


class Card(tk.Frame):
    """圆角卡片容器，body 用于放置内容。"""

    def __init__(self, master, padding=16, radius=14, bg=None,
                 border=None, auto=True, **kw):
        bg = bg or T.PANEL
        border = border or T.BORDER
        master_bg = master.cget("bg") if isinstance(master, (tk.Frame, tk.Tk, tk.Canvas)) else T.BG
        super().__init__(master, bg=master_bg, highlightthickness=0, bd=0, **kw)
        self._pad, self._radius = padding, radius
        self._bg, self._border, self._auto = bg, border, auto
        self.canvas = tk.Canvas(self, bg=master_bg, highlightthickness=0, bd=0)
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=bg)
        self.body.pack(fill="both", expand=True, padx=padding, pady=padding)
        self._shape = None
        self.bind("<Configure>", self._on_canvas)
        try:
            self.canvas.lower()
        except Exception:
            pass

    def _paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        if self._shape:
            self.canvas.delete(self._shape)
        self._shape = round_rect(self.canvas, 0, 0, w - 1, h - 1, self._radius,
                                 fill=self._bg, outline=self._border, width=1)

    def _on_canvas(self, _e):
        self._paint()

    def set_border(self, color):
        self._border = color
        try:
            self.canvas.itemconfigure(self._shape, outline=color)
        except Exception:
            pass


class Pill(tk.Canvas):
    """小标签/徽章。"""

    def __init__(self, master, text="", color=None, tint=None, padx=8, pady=3):
        color = color or T.ACCENT
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, bg=bg, highlightthickness=0, bd=0, height=20)
        self._color, self._tint = color, tint or T.PANEL_ALT
        self._padx = padx
        self._label = self.create_text(0, 0, text=text, fill=color,
                                       font=T.font(9, "bold"), anchor="w")
        self.bind("<Configure>", lambda e: self._draw())
        self.set(text, color, tint)

    def _draw(self):
        self.delete("bgshape")
        b = self.bbox(self._label) or (0, 0, 10, 10)
        w = b[2] - b[0] + 2 * self._padx
        h = 20
        self.configure(width=w, height=h)
        self.coords(self._label, self._padx - b[0], h / 2)
        round_rect(self, 0, 0, w - 1, h - 1, 6, fill=self._tint, outline="", tags="bgshape")
        self.tag_lower("bgshape")

    def set(self, text=None, color=None, tint=None):
        if text is not None:
            self.itemconfigure(self._label, text=text)
        if color:
            self._color = color
            self.itemconfigure(self._label, fill=color)
        if tint:
            self._tint = tint
        self._draw()


class RoundedButton(tk.Canvas):
    """扁平圆角按钮，支持 primary / ghost / danger 三种风格。"""

    @staticmethod
    def styles():
        """按当前主题实时生成配色（切换主题后重建即生效）。"""
        return {
            "primary": dict(fill=T.ACCENT, hover=T.ACCENT_DARK, fg="#FFFFFF", outline=""),
            "ghost": dict(fill=T.PANEL_ALT, hover=T.PANEL_HOVER, fg=T.TEXT, outline=T.BORDER),
            "chip": dict(fill=T.PANEL, hover=T.PANEL_HOVER, fg=T.TEXT_SUB, outline=T.BORDER),
            "danger": dict(fill=T.TINT_RED, hover=T.PANEL_HOVER, fg=T.RED, outline=T.RED),
        }

    def __init__(self, master, text, command=None, style="primary", width=112, height=34, radius=9):
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        defs = self.styles()
        self._st = dict(defs.get(style, defs["primary"]))
        self._text, self._command = text, command
        self._bw, self._bh, self._br = width, height, radius
        self._enabled = True
        self._shape = round_rect(self, 1, 1, width - 1, height - 1, radius,
                                 fill=self._st["fill"], outline=self._st["outline"] or self._st["fill"])
        self._label = self.create_text(width / 2, height / 2 + 1, text=text,
                                       fill=self._st["fg"], font=T.font(10, "bold"))
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<Button-1>", self._click)

    def _hover(self, on):
        if not self._enabled:
            return
        self.itemconfigure(self._shape, fill=self._st["hover"] if on else self._st["fill"])

    def _click(self, _e):
        if self._enabled and self._command:
            self._command()

    def set_text(self, text):
        self.itemconfigure(self._label, text=text)

    def set_style(self, style):
        defs = self.styles()
        self._st = dict(defs.get(style, defs["primary"]))
        self.itemconfigure(self._shape, fill=self._st["fill"],
                           outline=self._st["outline"] or self._st["fill"])
        self.itemconfigure(self._label, fill=self._st["fg"])

    def set_enabled(self, on):
        self._enabled = bool(on)
        self.itemconfigure(self._shape,
                           fill=self._st["fill"] if on else T.PANEL_ALT,
                           outline=(self._st["outline"] or self._st["fill"]) if on else T.BORDER)
        self.itemconfigure(self._label, fill=self._st["fg"] if on else T.TEXT_DIM)
        self.configure(cursor="hand2" if on else "arrow")


class NavButton(tk.Frame):
    """侧边导航项。"""

    def __init__(self, master, text, subtitle, command):
        super().__init__(master, bg=T.SIDEBAR, cursor="hand2")
        self._command, self._active = command, False
        self.bar = tk.Frame(self, bg=T.SIDEBAR, width=3)
        self.bar.pack(side="left", fill="y")
        self.box = tk.Frame(self, bg=T.SIDEBAR)
        self.box.pack(side="left", fill="both", expand=True, padx=(12, 10), pady=7)
        self.title = tk.Label(self.box, text=text, bg=T.SIDEBAR, fg=T.TEXT_SUB,
                              font=T.font(11, "bold"), anchor="w")
        self.title.pack(fill="x")
        self.sub = tk.Label(self.box, text=subtitle, bg=T.SIDEBAR, fg=T.TEXT_DIM,
                            font=T.font(8), anchor="w")
        self.sub.pack(fill="x")
        for w in (self, self.box, self.title, self.sub):
            w.bind("<Button-1>", lambda e: self._command())
            w.bind("<Enter>", lambda e: self._paint(hover=True))
            w.bind("<Leave>", lambda e: self._paint(hover=False))

    def _paint(self, hover=None):
        if self._active:
            bg, fg, sub, bar = T.PANEL_ALT, T.TEXT, T.TEXT_SUB, T.ACCENT
        elif hover:
            bg, fg, sub, bar = T.PANEL, T.TEXT, T.TEXT_SUB, T.BORDER
        else:
            bg, fg, sub, bar = T.SIDEBAR, T.TEXT_SUB, T.TEXT_DIM, T.SIDEBAR
        for w in (self, self.box):
            w.configure(bg=bg)
        self.title.configure(bg=bg, fg=fg)
        self.sub.configure(bg=bg, fg=sub)
        self.bar.configure(bg=bar)

    def set_active(self, active):
        self._active = active
        self._paint(hover=False)


# ---------------- 抗锯齿圆形/环形贴图 ----------------
_GEOM_CACHE = {}
_IMG_CACHE = {}
_SUBS = (0.25, 0.75)


def _rgb(color, bg):
    try:
        return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    except Exception:
        return bg


def _ring_geometry(size, thickness):
    key = (size, thickness)
    if key in _GEOM_CACHE:
        return _GEOM_CACHE[key]
    cx = cy = size / 2.0
    r_out = size / 2.0 - 0.5
    r_in = r_out - thickness
    geo = []
    for y in range(size):
        for x in range(size):
            fr = []
            for sy in _SUBS:
                for sx in _SUBS:
                    dx = x + sx - cx
                    dy = y + sy - cy
                    d2 = dx * dx + dy * dy
                    if r_in * r_in <= d2 <= r_out * r_out:
                        fr.append((math.degrees(math.atan2(dx, -dy)) % 360.0) / 3.6)
            if fr:
                geo.append((y, x, tuple(fr)))
    _GEOM_CACHE[key] = geo
    return geo


def _ppm_photo(data, size):
    import tempfile
    path = os.path.join(tempfile.gettempdir(), f"wds_{abs(hash(data)) & 0xFFFFFF:x}.ppm")
    with open(path, "wb") as fp:
        fp.write(data)
    try:
        return tk.PhotoImage(file=path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def ring_photo(size, thickness, pct, color, bg, track=None):
    """生成带抗锯齿的环形图（背景色直接烘焙，无需透明通道）。"""
    track = track or T.BORDER_SOFT
    q = int(round(max(0.0, min(100.0, pct)) / 2.0)) * 2
    key = (size, thickness, q, color, bg, track)
    img = _IMG_CACHE.get(key)
    if img is not None:
        return img
    geo = _ring_geometry(size, thickness)
    bgb, trkb, valb = _rgb(bg, (14, 17, 23)), _rgb(track, (14, 17, 23)), _rgb(color, (0, 0, 0))
    buf = bytearray(bgb * (size * size))
    for y, x, fr in geo:
        hit = 0
        for f in fr:
            if f <= q:
                hit += 1
        cv = hit / 4.0
        ct = (len(fr) - hit) / 4.0
        px = bytearray(3)
        for i in range(3):
            c = bgb[i]
            if ct:
                c = c * (1 - ct) + trkb[i] * ct
            if cv:
                c = c * (1 - cv) + valb[i] * cv
            px[i] = int(c)
        off = (y * size + x) * 3
        buf[off:off + 3] = px
    data = b"P6\n%d %d\n255\n" % (size, size) + bytes(buf)
    img = _ppm_photo(data, size)
    if len(_IMG_CACHE) > 240:
        _IMG_CACHE.clear()
    _IMG_CACHE[key] = img
    return img


class Gauge(tk.Canvas):
    """环形仪表（抗锯齿贴图绘制，中心显示数值与单位）。"""

    def __init__(self, master, size=118, color=None, unit="%", thickness=9):
        color = color or T.ACCENT
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        self._s, self._th = size, thickness
        self._color, self._unit, self._bg = color, unit, bg
        self.create_image(size / 2, size / 2, image=ring_photo(size, thickness, 0, color, bg),
                          tags="ring")
        self._value_id = self.create_text(size / 2, size / 2 - 4, text="--", fill=T.TEXT,
                                          font=T.num_font(19, "bold"))
        self.create_text(size / 2, size / 2 + 16, text=unit, fill=T.TEXT_DIM,
                         font=T.font(8))

    def set(self, pct, text=None, color=None):
        pct = max(0, min(100, float(pct or 0)))
        col = color or self._color
        self.itemconfigure("ring", image=ring_photo(self._s, self._th, pct, col, self._bg))
        self.itemconfigure(self._value_id, text=text if text is not None else f"{pct:.0f}",
                           fill=col if color else T.TEXT)


def disc_photo(size, color, bg):
    """实心圆贴图，用于 Logo / 窗口图标。"""
    key = ("disc", size, color, bg)
    img = _IMG_CACHE.get(key)
    if img is not None:
        return img
    img = ring_photo(size, size / 2 - 1, 100, color, bg, track=color)
    _IMG_CACHE[key] = img
    return img


class Sparkline(tk.Canvas):
    """多序列走势图。"""

    def __init__(self, master, series=None, height=110, max_points=60):
        series = series or ((T.ACCENT, "CPU"),)
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, height=height, bg=bg, highlightthickness=0, bd=0)
        self._series = [dict(color=c, name=n, data=[]) for c, n in series]
        self._maxp = max_points
        self._height = height
        self.bind("<Configure>", lambda e: self.redraw())

    def push(self, values):
        for s, v in zip(self._series, values):
            s["data"].append(max(0.0, min(100.0, float(v or 0))))
            if len(s["data"]) > self._maxp:
                s["data"].pop(0)
        self.redraw()

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self._height - 1
        if w < 20:
            return
        for i in range(1, 4):
            y = h * i / 4
            self.create_line(0, y, w, y, fill=T.BORDER_SOFT)
        if all(len(s["data"]) < 3 for s in self._series):
            self.create_text(w / 2, h / 2 + 4, text="正在采集实时数据…", fill=T.TEXT_DIM,
                             font=T.font(9))
        for s in self._series:
            data = s["data"]
            if len(data) < 2:
                continue
            step = w / (self._maxp - 1)
            pts = [(i * step, h - data[i] / 100 * (h - 6) - 3) for i in range(len(data))]
            poly = [0, h] + [c for p in pts for c in p] + [pts[-1][0], h]
            self.create_polygon(poly, fill=s["color"], outline="", stipple="gray12")
            self.create_line([c for p in pts for c in p], fill=s["color"], width=2,
                             smooth=True)
            x, y = pts[-1]
            self.create_oval(x - 2.5, y - 2.5, x + 2.5, y + 2.5, fill=s["color"], outline="")
        x = 6
        for s in self._series:
            self.create_line(x, 8, x + 14, 8, fill=s["color"], width=3)
            self.create_text(x + 19, 8, text=s["name"], fill=T.TEXT_SUB, font=T.font(8), anchor="w")
            x += 24 + len(s["name"]) * 8


class CheckBox(tk.Frame):
    """自绘勾选框 + 文案。"""

    def __init__(self, master, text="", variable=None, command=None, fg=T.TEXT):
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, bg=bg, cursor="hand2")
        self.var = variable or tk.BooleanVar(value=True)
        self._command = command
        self.cv = tk.Canvas(self, width=18, height=18, bg=bg, highlightthickness=0, bd=0)
        self.cv.pack(side="left")
        self.lbl = tk.Label(self, text=text, bg=bg, fg=fg, font=T.font(9))
        if text:
            self.lbl.pack(side="left", padx=(6, 0))
        self._on = None
        for w in (self, self.cv, self.lbl):
            w.bind("<Button-1>", self._toggle)
        self._paint()

    def _toggle(self, _e):
        self.var.set(not self.var.get())
        self._paint()
        if self._command:
            self._command(self.var.get())

    def _paint(self):
        self.cv.delete("all")
        on = self.var.get()
        fill = T.ACCENT if on else T.PANEL_ALT
        outline = T.ACCENT if on else T.BORDER
        round_rect(self.cv, 1, 1, 17, 17, 5, fill=fill, outline=outline)
        if on:
            self.cv.create_line(5, 9, 8, 12.5, 13.5, 5.5, fill="#FFFFFF", width=2,
                                capstyle="round", joinstyle="round")


class ScrollFrame(tk.Frame):
    """带滚轮的滚动区域。"""

    def __init__(self, master, bg=None):
        bg = bg or T.BG
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scroll = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                   width=10, bg=T.BG, troughcolor=T.BG, bd=0,
                                   activebackground=T.BORDER, highlightthickness=0,
                                   relief="flat")
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", self._sync)
        self.canvas.bind("<Configure>", self._sync)

    def _sync(self, _e=None):
        self.canvas.itemconfigure(self._win, width=self.canvas.winfo_width())
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def to_top(self):
        self.canvas.yview_moveto(0)


class Bar(tk.Canvas):
    """细长圆角进度条。"""

    def __init__(self, master, width=140, height=6, color=None, auto=True, invert=False):
        color = color or T.ACCENT
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self._cw, self._ch = width, height
        self._color, self._auto, self._invert = color, auto, invert
        self._pct = 0.0
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def _pick(self, pct):
        if not self._auto:
            return self._color
        v = 100 - pct if self._invert else pct
        if v >= 88:
            return T.RED
        if v >= 70:
            return T.AMBER
        return T.GREEN

    def set(self, pct, color=None):
        self._pct = max(0.0, min(100.0, float(pct or 0)))
        if color:
            self._color, self._auto = color, False
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() or self._cw
        h = self._ch
        round_rect(self, 0, 0, w, h, h / 2, fill=T.BORDER_SOFT, outline="")
        fw = max(0, w * self._pct / 100)
        if fw > h:
            round_rect(self, 0, 0, fw, h, h / 2, fill=self._pick(self._pct), outline="")


class KVRow(tk.Frame):
    """左标签右取值的键值行。"""

    def __init__(self, master, label, value="--", label_width=64, value_color=None,
                 wrap=230, bold=False):
        bg = master.cget("bg") if hasattr(master, "cget") else T.PANEL
        super().__init__(master, bg=bg)
        self.lbl = tk.Label(self, text=label, bg=bg, fg=T.TEXT_DIM, font=T.font(9),
                            width=7, anchor="w")
        self.lbl.pack(side="left", anchor="n")
        self.val = tk.Label(self, text=value, bg=bg, fg=value_color or T.TEXT,
                            font=T.font(9, "bold" if bold else "normal"),
                            anchor="w", justify="left", wraplength=wrap)
        self.val.pack(side="left", fill="x", expand=True)

    def set(self, value, color=None):
        self.val.configure(text=value)
        if color:
            self.val.configure(fg=color)


def hline(master, color=None):
    f = tk.Frame(master, bg=color or T.BORDER_SOFT, height=1)
    return f


def section_title(master, text, sub=None):
    box = tk.Frame(master, bg=master.cget("bg"))
    tk.Label(box, text=text, bg=box.cget("bg"), fg=T.TEXT,
             font=T.font(11, "bold")).pack(anchor="w")
    if sub:
        tk.Label(box, text=sub, bg=box.cget("bg"), fg=T.TEXT_DIM,
                 font=T.font(8)).pack(anchor="w", pady=(2, 0))
    return box
