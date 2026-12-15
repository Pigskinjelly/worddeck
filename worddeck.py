# -*- coding: utf-8 -*-
"""WordDeck —— 停靠在桌面右下角的英语单词记录器

特性
  · 启动自动停靠屏幕右下角（无边框小卡片），可拖动标题栏移动
  · 拖动窗口任意边/角可手动缩放，支持 Ctrl+滚轮 或设置面板调透明度
  · 可设置每日单词目标，记录当天已记数量，显示「已记录 / 目标」进度
  · 每日记录持久化到 %APPDATA%\\WordDeck\\worddeck.json，重启后仍可查看历史
  · 完成每日目标后可进入复习：中译英 / 英译中 / 补全单词，题目随机、可反复练
  · 答错会指出具体位置；错词自动重练，连续答对 3 次才算通过
  · 复习范围支持仅当日、全部已记下、随机抽取指定数量，覆盖此前所有记下的词
  · 支持独立的「自定义词库」：Excel 导入、拼写校验、联网补全，进度与复习
    与默认词库完全隔离（存 %APPDATA%\\WordDeck\\custom.json）

运行：双击 WordDeck.exe（无需安装 Python）；开发时可 py -3 worddeck.py
"""

import json
import os
import queue
import random
import socket
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, font as tkfont

import customlib as cl
import dictionary as dic
import review as rv
import wordlib as wl
from wordbank import LEVELS, LEVEL_NAME

# ---------------------------------------------------------------- 基础配置

APP_NAME = "WordDeck"
CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
DATA_FILE = CONFIG_DIR / "worddeck.json"

# 两套主题色板；切换时会重建界面，所以常量在重建前注入
PALETTES = {
    "dark": {
        "C_BG": "#151a22",       # 卡片底色
        "C_BG_ALT": "#1b2129",   # 标题栏 / 次级按钮
        "C_PANEL": "#11161d",    # 设置面板
        "C_BORDER": "#2b3442",   # 边框
        "C_TEXT": "#e9eef7",
        "C_MUTED": "#8b97a9",
        "C_FAINT": "#5b6675",
        "C_ACCENT": "#5aa2ff",
        "C_ACCENT_HOVER": "#7cb8ff",
        "C_ON_ACCENT": "#08111c",
        "C_SUCCESS": "#3ddc97",
        "C_WARN": "#ff7d7d",
        "C_TRACK": "#232c38",
        "C_HOVER": "#273140",
    },
    "light": {
        "C_BG": "#ffffff",
        "C_BG_ALT": "#f1f4f9",
        "C_PANEL": "#f8fafd",
        "C_BORDER": "#d7dfea",
        "C_TEXT": "#1b2431",
        "C_MUTED": "#5f6d80",
        "C_FAINT": "#93a0b3",
        "C_ACCENT": "#2f6fed",
        "C_ACCENT_HOVER": "#4e86f5",
        "C_ON_ACCENT": "#ffffff",
        "C_SUCCESS": "#0d9b63",
        "C_WARN": "#d64545",
        "C_TRACK": "#e4e9f2",
        "C_HOVER": "#e8eef8",
    },
}
THEMES = [("dark", "深黑"), ("light", "雪白")]

C_BG = C_BG_ALT = C_PANEL = C_BORDER = ""
C_TEXT = C_MUTED = C_FAINT = C_ACCENT = C_ACCENT_HOVER = ""
C_ON_ACCENT = C_SUCCESS = C_TRACK = C_HOVER = C_WARN = ""


def use_palette(name):
    """把选定色板写入模块常量，供界面重建时读取。"""
    globals().update(PALETTES.get(name, PALETTES["dark"]))

FN_CN = "Microsoft YaHei UI"
FN_EN = "Segoe UI"

HEADER_H = 26
PAD = 10
MIN_W, MIN_H = 260, 300
BASE_W, BASE_H = 280, 340      # 自适应缩放的参考尺寸
EDGE = 6
WEEKDAYS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
FOOTER_WIDE = "空格记下 · ←/→ 切换 · 拖边缘缩放 · Ctrl+滚轮 调透明度"
FOOTER_NARROW = "空格记下 · 拖边缘缩放 · Ctrl+滚轮 调透明度"

DEFAULT_SETTINGS = {
    "goal": 20,
    "alpha": 0.96,
    "always_on_top": True,
    "width": 280,
    "height": 340,
    "x": None,
    "y": None,
    "word_size": 25,
    "theme": "dark",
    "level": 1,
    "category": "general",
    "simple": False,
    "last_update": "",
    "last_attempt": "",
    "update_added": 0,
    "update_msg": "",
    "lib_mode": "default",
}


# ---------------------------------------------------------------- 存储

def read_store():
    """读取数据文件；损坏时备份并重建，保证总能启动。"""
    data = {}
    if DATA_FILE.exists():
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh) or {}
        except Exception:
            try:
                DATA_FILE.replace(DATA_FILE.with_name(DATA_FILE.stem + ".broken.json"))
            except Exception:
                pass
            data = {}
    if not isinstance(data, dict):
        data = {}

    settings = data.get("settings")
    if not isinstance(settings, dict):
        settings = {}
    for key, val in DEFAULT_SETTINGS.items():
        settings.setdefault(key, val)
    data["settings"] = settings

    if not isinstance(data.get("days"), dict):
        data["days"] = {}
    if not isinstance(data.get("learned"), dict):
        data["learned"] = {}
    return data


def write_store(data):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_name(DATA_FILE.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


def cmp_date(day):
    return f"{day.month:02d}-{day.day:02d}"


# ---------------------------------------------------------------- 绘制工具

def rounded_rect(canvas, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1,
        x2, y1 + r, x2, y2 - r, x2, y2,
        x2 - r, y2, x1 + r, y2, x1, y2,
        x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class RoundButton(tk.Canvas):
    """扁平圆角按钮（Canvas 自绘，可随容器伸缩）。"""

    def __init__(self, master, text, command, *, width=10, height=32,
                 fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=None,
                 bg=C_BG, radius=9):
        super().__init__(master, bg=bg, highlightthickness=0, bd=0,
                         width=width, height=height, cursor="hand2")
        self._text = text
        self._command = command
        self._fill = fill
        self._hover = fill_hover
        self._fg = fg
        self._radius = radius
        self._font = font or (FN_CN, 9)
        self._enabled = True
        self._nodrag = True
        self.bind("<Configure>", lambda e: self._draw(False))
        self.bind("<Enter>", lambda e: self._draw(True))
        self.bind("<Leave>", lambda e: self._draw(False))
        self.bind("<Button-1>", self._click)

    def _click(self, _event=None):
        if self._enabled and self._command:
            self._command()

    def _draw(self, hover):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        fill = self._hover if (hover and self._enabled) else self._fill
        rounded_rect(self, 1, 1, w - 1, h - 1, self._radius, fill=fill, outline="")
        self.create_text(w / 2, h / 2, text=self._text, fill=self._fg, font=self._font)

    def set_text(self, text):
        self._text = text
        self._draw(False)

    def set_style(self, fill, fg, hover=None):
        """运行时改配色（切换难度/主题时用）。"""
        self._fill = fill
        self._fg = fg
        self._hover = hover or fill
        self._draw(False)

    def set_font(self, font):
        self._font = font
        self._draw(False)

    def set_enabled(self, enabled):
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw(False)


class ProgressBar(tk.Canvas):
    def __init__(self, master, bg=C_BG, height=8, color=C_ACCENT):
        super().__init__(master, bg=bg, height=height, highlightthickness=0, bd=0)
        self._pct = 0.0
        self._color = color
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, pct, color=None):
        self._pct = max(0.0, min(1.0, float(pct)))
        if color:
            self._color = color
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 4 or h <= 2:
            return
        r = h / 2
        rounded_rect(self, 0, 0, w, h, r, fill=C_TRACK, outline="")
        fill_w = w * self._pct
        if fill_w >= 2:
            rounded_rect(self, 0, 0, max(fill_w, h), h, r, fill=self._color, outline="")


# ---------------------------------------------------------------- 主窗口

class WordDeck(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()

        self.data = read_store()
        settings = self.data["settings"]

        # 版本迁移：老配置升级到紧凑尺寸（必须在读取各项设置之前执行）
        if int(settings.get("ui_rev", 1)) < 5:
            settings["ui_rev"] = 5
            settings["width"], settings["height"] = 280, 340
            settings["word_size"] = 25
        self.goal = max(1, min(500, int(settings["goal"])))
        self.alpha = max(0.35, min(1.0, float(settings["alpha"])))
        self.topmost = bool(settings["always_on_top"])
        self.word_size = max(10, min(36, int(settings["word_size"])))

        self.theme_name = settings.get("theme") if settings.get("theme") in PALETTES else "dark"
        use_palette(self.theme_name)
        level = int(settings.get("level", 1) or 1)
        self.level = level if level in LEVEL_NAME else 1
        cat1 = settings.get("cat1") or settings.get("category") or "all"
        self.cat1 = cat1 if cat1 in dic.CAT1_NAME else "all"
        cat2 = settings.get("cat2", "all")
        self.cat2 = cat2 if cat2 in dic.CAT2_NAME else "all"
        if self.cat2 != "all" and self.cat1 == "all":
            for parent, pairs in dic.CAT2_ORDER.items():
                if any(code == self.cat2 for code, _ in pairs):
                    self.cat1 = parent
                    break

        self.simple = bool(settings.get("simple"))
        self.lib_mode = "custom" if settings.get("lib_mode") == "custom" else "default"
        self.custom = cl.load_store()

        self._timers = []
        self._resize = None
        self._drag = None
        self._save_job = None
        self._meta_job = None
        self._reset_ready = 0.0
        self._history = None
        self._dictwin = None
        self._customwin = None
        self._review = None
        self._popup = None
        self._modal = None
        self._cn_full = ""
        self._scale = 0
        self._updating = False
        self._update_job = None
        self.panel_visible = False
        self._today = self.today_key()

        self._geo = [0, 0, 280, 340]
        self.pool = []
        self.pool_pos = 0
        self._pool_sig = None
        self.current = ""

        self.overrideredirect(True)
        self.configure(bg=C_BORDER)
        self.title(APP_NAME)

        # 词库：内置 + 本地已存 + 在线新增，首次启动即全量写入本地文件
        wl.init_library()
        # 词典：种子词典（1.2 万条）+ 本地已导入词条
        dic.init_dictionary()

        self._build_ui()
        self._place_window()
        self._bind_events()

        self.attributes("-alpha", self.alpha)
        self.attributes("-topmost", self.topmost)

        self.refresh_filter_ui()
        self.refresh_lib_mode_ui()
        self.refresh_theme_ui()
        self.refresh_simple_ui()
        self.refresh_update_status()
        self.load_word(first=True)
        self.refresh_progress()
        self.refresh_pin()
        self.deiconify()
        self._later(60, self._relayout)
        self._later(400, self.save)        # 首次启动也落盘，保证默认停靠位置被记住
        self._later(1500, self.maybe_auto_update)   # 每天首次启动时检查词库更新
        self._later(300, self._tick)

    # -------------------------------------------------------- 数据

    def today_key(self):
        return date.today().isoformat()

    # -------------------------------------------------------- 词库模式

    def custom_mode(self):
        return self.lib_mode == "custom"

    def lib_data(self):
        """当前模式的数据仓库：默认词库与自定义词库完全隔离。"""
        return self.custom if self.custom_mode() else self.data

    def days_store(self):
        days = self.lib_data().get("days")
        if not isinstance(days, dict):
            days = {}
            self.lib_data()["days"] = days
        return days

    def lib_goal(self):
        if self.custom_mode():
            return max(1, min(500, int(self.custom.get("goal") or 20)))
        return max(1, self.goal)

    def lookup(self, word):
        """当前模式下查词：自定义模式优先查自定义词库。"""
        if self.custom_mode():
            entry = cl.find(self.custom, word)
            if entry:
                return entry
        return wl.get(word)

    def today_record(self):
        days = self.days_store()
        rec = days.get(self._today)
        if not isinstance(rec, dict):
            rec = {}
            days[self._today] = rec
        if not isinstance(rec.get("words"), list):
            rec["words"] = []
        rec.setdefault("count", len(rec["words"]))
        rec.setdefault("goal", self.lib_goal())
        return rec

    def save(self, remember_window=True):
        if self._save_job:
            self.after_cancel(self._save_job)
            self._save_job = None
        if remember_window:
            self._remember_geometry()
        settings = self.data["settings"]
        settings["goal"] = self.goal
        settings["alpha"] = round(self.alpha, 3)
        settings["always_on_top"] = bool(self.topmost)
        settings["word_size"] = self.word_size
        settings["theme"] = self.theme_name
        settings["level"] = self.level
        settings["cat1"] = self.cat1
        settings["cat2"] = self.cat2
        settings["simple"] = bool(self.simple)
        settings["lib_mode"] = self.lib_mode
        try:
            write_store(self.data)
        except Exception:
            pass
        busy = bool(self._customwin is not None
                    and self._customwin.winfo_exists()
                    and getattr(self._customwin, "_busy", False))
        if not busy:                    # 校验线程正在写缓存，先不落盘
            try:
                cl.save_store(self.custom)
            except Exception:
                pass

    def save_soon(self):
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(600, self.save)

    def _remember_geometry(self):
        try:
            self._sync_geo()
            x, y, w, h = self._bounds()
        except Exception:
            return
        settings = self.data["settings"]
        settings["x"], settings["y"] = x, y
        settings["width"], settings["height"] = w, h

    # -------------------------------------------------------- 窗口位置与尺寸

    def work_area(self):
        try:
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

    def _place_window(self):
        settings = self.data["settings"]
        left, top, right, bottom = self.work_area()
        w = max(MIN_W, int(settings.get("width") or 280))
        h = max(MIN_H, int(settings.get("height") or 340))
        w = min(w, max(MIN_W, right - left))
        h = min(h, max(MIN_H, bottom - top))
        x, y = settings.get("x"), settings.get("y")
        if x is None or y is None or not self._on_screen(int(x) + w // 2, int(y) + h // 2):
            # 首次启动或上次位置已不在任何显示器上：停靠主屏右下角
            x = right - w - 16
            y = bottom - h - 16
        else:
            x, y = int(x), int(y)
        # 首次运行时把默认尺寸写回设置，避免下次又算一遍
        settings["width"], settings["height"] = w, h
        self._geo = [x, y, w, h]
        self.geometry(f"{w}x{h}+{x}+{y}")

    @staticmethod
    def _on_screen(x, y):
        """判断某个屏幕坐标是否落在任意一块显示器上（支持多屏、负坐标）。"""
        try:
            import ctypes
            from ctypes import wintypes

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            point = POINT(int(x), int(y))
            handle = ctypes.windll.user32.MonitorFromPoint(point, 0)  # MONITOR_DEFAULTTONULL
            return bool(handle)
        except Exception:
            return True

    def _bounds(self):
        """返回窗口的 (x, y, w, h)。使用缓存的几何值，避免 Tk 尚未应用新
        geometry 时读到旧尺寸（拖动/缩放连续操作会因此跳变）。"""
        return tuple(self._geo)

    def _sync_geo(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        if w >= MIN_W - 1 and h >= MIN_H - 1:
            self._geo = [self.winfo_rootx(), self.winfo_rooty(), w, h]


    def _edge_zone(self, root_x, root_y):
        x, y, w, h = self._bounds()
        px, py = root_x - x, root_y - y
        if px < -2 or py < -2 or px > w + 2 or py > h + 2:
            return ""
        zone = ""
        if px <= EDGE:
            zone += "w"
        elif px >= w - EDGE:
            zone += "e"
        if py <= EDGE:
            zone += "n"
        elif py >= h - EDGE:
            zone += "s"
        return zone

    # -------------------------------------------------------- 界面搭建

    def _build_ui(self):
        self._init_fonts()
        self.outer = tk.Frame(self, bg=C_BORDER)
        self.outer.pack(fill="both", expand=True)
        self.card = tk.Frame(self.outer, bg=C_BG)
        self.card.pack(fill="both", expand=True, padx=1, pady=1)

        self._build_header()

        self.body = tk.Frame(self.card, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=PAD, pady=(8, 8))

        # 从下往上 pack，保证底部控件永远可见
        if not self.simple:
            self._build_footer()
        else:
            self.lbl_footer = None
        self._build_progress()
        self._build_actions()
        self._build_filter_bar()
        self._build_mode_bar()
        self._build_word_area()

        self._build_settings_panel()

    def _init_fonts(self):
        self._icon_labels = []
        self._panel_labels = []
        self._panel_rows = []
        self._scalables = []
        """用命名字体，缩放窗口时可以整体调号而不重建控件。"""
        self.f_word = tkfont.Font(self, family=FN_EN, size=self.word_size, weight="bold")
        self.f_ipa = tkfont.Font(self, family=FN_EN, size=8)
        self.f_meaning = tkfont.Font(self, family=FN_CN, size=9)
        self.f_example = tkfont.Font(self, family=FN_EN, size=8, slant="italic")
        self.f_meta = tkfont.Font(self, family=FN_CN, size=7)
        self.f_progress = tkfont.Font(self, family=FN_CN, size=8, weight="bold")
        self.f_remain = tkfont.Font(self, family=FN_CN, size=8)
        self.f_footer = tkfont.Font(self, family=FN_CN, size=7)

    def _build_header(self):
        bar = tk.Frame(self.card, bg=C_BG_ALT, height=HEADER_H)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)
        self.header = bar

        dot = tk.Canvas(bar, width=10, height=10, bg=C_BG_ALT, highlightthickness=0)
        dot.create_oval(1, 2, 7, 8, fill=C_ACCENT, outline="")
        dot.pack(side="left", padx=(10, 5))
        dot._nodrag = True

        title = tk.Label(bar, text="WordDeck", bg=C_BG_ALT, fg=C_MUTED,
                         font=(FN_EN, 8, "bold"))
        title.pack(side="left")
        title._nodrag = True

        self._icon_button(bar, "✕", self.on_close).pack(side="right", padx=(0, 6))
        self._icon_button(bar, "⚙", self.toggle_settings).pack(side="right", padx=2)
        self._icon_button(bar, "▤", self.open_history).pack(side="right", padx=2)
        self._icon_button(bar, "📖", self.open_dictionary).pack(side="right", padx=2)
        self.theme_btn = self._icon_button(bar, "☀", self.toggle_theme)
        self.pin_btn = self._icon_button(bar, "📌", self.toggle_pin)
        self.simple_btn = self._icon_button(bar, "简", self.toggle_simple)
        self.simple_btn.configure(font=(FN_CN, 8))
        self.simple_btn.pack(side="right", padx=2)
        if not self.simple:                     # 简易模式不显示置顶与主题图标
            self.theme_btn.pack(side="right", padx=2)
            self.pin_btn.pack(side="right", padx=2)

    def _icon_button(self, parent, text, command):
        lbl = tk.Label(parent, text=text, bg=C_BG_ALT, fg=C_MUTED, font=(FN_CN, 9),
                       padx=5, pady=1, cursor="hand2")
        self._icon_labels.append(lbl)
        lbl._nodrag = True
        lbl._idle_fg = C_MUTED
        lbl.bind("<Enter>", lambda e, w=lbl: w.configure(bg=C_HOVER, fg=C_TEXT))
        lbl.bind("<Leave>", lambda e, w=lbl: w.configure(bg=C_BG_ALT, fg=w._idle_fg))
        lbl.bind("<Button-1>", lambda e: command())
        return lbl

    def _build_filter_bar(self):
        """单行筛选：难度三连 + 门类 + 子类，用 grid 等分，随窗口宽度伸缩。"""
        bar = tk.Frame(self.body, bg=C_BG)
        bar.pack(fill="x", side="top", pady=(0, 6))
        self.filter_bar = bar
        for col, weight in enumerate((1, 1, 1, 2, 1)):
            bar.columnconfigure(col, weight=weight, uniform="")

        self.level_btns = {}
        for idx, (lv, name) in enumerate(LEVELS):
            btn = RoundButton(bar, name, lambda v=lv: self.set_level(v), width=38,
                              height=22, fill=C_BG_ALT, fill_hover=C_HOVER,
                              fg=C_MUTED, font=(FN_CN, 7), bg=C_BG, radius=7)
            btn.grid(row=0, column=idx, sticky="we", padx=(0, 3))
            self.level_btns[lv] = btn

        if self.simple:                      # 简易模式只留难度
            self.btn_cat1 = self.btn_cat2 = None
            return

        self.btn_cat1 = RoundButton(bar, "全部门类", lambda: self.open_cat_menu(1), width=66,
                                    height=22, fill=C_BG_ALT, fill_hover=C_HOVER,
                                    fg=C_TEXT, font=(FN_CN, 7), bg=C_BG, radius=7)
        self.btn_cat1.grid(row=0, column=3, sticky="we", padx=(3, 3))
        self.btn_cat2 = RoundButton(bar, "全部", lambda: self.open_cat_menu(2), width=44,
                                    height=22, fill=C_BG_ALT, fill_hover=C_HOVER,
                                    fg=C_TEXT, font=(FN_CN, 7), bg=C_BG, radius=7)
        self.btn_cat2.grid(row=0, column=4, sticky="we")

    def _build_mode_bar(self):
        """自定义词库模式下顶替筛选栏的一行状态条。"""
        bar = tk.Frame(self.body, bg=C_BG)
        self.mode_bar = bar
        tag = tk.Label(bar, text="自定义词库", bg=C_BG, fg=C_ACCENT,
                       font=(FN_CN, 7, "bold"))
        tag.pack(side="left")
        self._panel_labels.append((tag, 7, "bold"))
        self.lbl_mode_info = tk.Label(bar, text="", bg=C_BG, fg=C_MUTED,
                                      font=(FN_CN, 7), anchor="w")
        self.lbl_mode_info.pack(side="left", padx=(6, 4), fill="x", expand=True)
        self._panel_labels.append((self.lbl_mode_info, 7, "normal"))
        self.btn_mode_manage = RoundButton(bar, "管理", self.open_custom, width=40,
                                           height=22, fill=C_BG_ALT, fill_hover=C_HOVER,
                                           fg=C_TEXT, font=(FN_CN, 7), bg=C_BG, radius=7)
        self.btn_mode_manage.pack(side="right")
        self._scalables.append((self.btn_mode_manage, "btn", 7, "normal", 22))

    # 按钮上用的短名，保证窄窗口也放得下
    CAT1_SHORT = {"general": "通用", "econ": "经济", "law": "法学", "med": "医学",
                  "sci": "理学", "eng": "工学", "it": "计算机", "hum": "人文",
                  "agri": "农林", "mil": "军事", "art": "艺术", "name": "专名",
                  "pending": "待确认"}

    def refresh_filter_ui(self):
        for lv, btn in self.level_btns.items():
            active = lv == self.level
            btn.set_style(C_ACCENT if active else C_BG_ALT,
                          C_ON_ACCENT if active else C_MUTED,
                          C_ACCENT_HOVER if active else C_HOVER)
        if self.btn_cat1 is None:
            return
        name1 = self.CAT1_SHORT.get(self.cat1, "全部门类") if self.cat1 != "all" else "全部门类"
        self.btn_cat1.set_text(name1)
        self.btn_cat1.set_style(C_ACCENT if self.cat1 != "all" else C_BG_ALT,
                                C_ON_ACCENT if self.cat1 != "all" else C_TEXT,
                                C_ACCENT_HOVER if self.cat1 != "all" else C_HOVER)
        name2 = dic.CAT2_NAME.get(self.cat2, "全部") if self.cat2 != "all" else "全部"
        self.btn_cat2.set_text(name2)
        self.btn_cat2.set_style(C_ACCENT if self.cat2 != "all" else C_BG_ALT,
                                C_ON_ACCENT if self.cat2 != "all" else C_TEXT,
                                C_ACCENT_HOVER if self.cat2 != "all" else C_HOVER)

    def refresh_lib_mode_ui(self):
        """按当前词库模式切换顶部筛选栏 / 状态条。"""
        if not hasattr(self, "mode_bar") or not self.mode_bar.winfo_exists():
            return
        custom = self.custom_mode()
        if custom:
            try:
                self.filter_bar.pack_forget()
            except tk.TclError:
                pass
            if not self.mode_bar.winfo_manager():
                self.mode_bar.pack(fill="x", side="top", pady=(0, 6), before=self.word_area)
        else:
            try:
                self.mode_bar.pack_forget()
            except tk.TclError:
                pass
            if not self.filter_bar.winfo_manager():
                self.filter_bar.pack(fill="x", side="top", pady=(0, 6), before=self.word_area)
        self._refresh_mode_info()
        if hasattr(self, "btn_mode_default") and self.btn_mode_default.winfo_exists():
            for btn, active in ((self.btn_mode_default, not custom),
                                (self.btn_mode_custom, custom)):
                btn.set_style(C_ACCENT if active else C_BG_ALT,
                              C_ON_ACCENT if active else C_TEXT,
                              C_ACCENT_HOVER if active else C_HOVER)
        if hasattr(self, "lbl_custom_count") and self.lbl_custom_count.winfo_exists():
            self.lbl_custom_count.config(text=f"{len(self.custom.get('words') or [])} 个")

    def _refresh_mode_info(self):
        words = self.custom.get("words") or []
        keys = {str(e.get("w", "")).lower() for e in words}
        pending = len(keys - self.recorded_words())
        try:
            self.lbl_mode_info.config(text=f"{len(words)} 个 · 待背 {pending}")
        except tk.TclError:
            pass

    def set_lib_mode(self, mode):
        """切换默认 / 自定义词库；自定义库为空时先引导导入。"""
        mode = "custom" if mode == "custom" else "default"
        if mode == "custom" and not (self.custom.get("words") or []):
            self.open_custom(hint="先导入一份 Excel 词表，才能切到自定义词库")
            return False
        if mode == self.lib_mode:
            self.refresh_lib_mode_ui()
            return True
        self.lib_mode = mode
        self.pool, self.pool_pos, self._pool_sig = [], 0, None
        self._today = self.today_key()
        self.today_record()
        self.refresh_lib_mode_ui()
        self.load_word(first=True)
        self.refresh_progress()
        self.refresh_meta()
        self.save()
        if self._history is not None and self._history.winfo_exists():
            self._history.refresh()
        if self._customwin is not None and self._customwin.winfo_exists():
            self._customwin.refresh()
        return True

    def set_level(self, level):
        if level == self.level:
            return
        self.level = level
        self.pool, self.pool_pos = [], 0
        # 换难度后某些门类可能没有词，已选的分类要兜底
        if self.cat1 != "all" and not wl.count_of(self.cat1, self.cat2, level):
            self.cat1, self.cat2 = "all", "all"
        elif self.cat2 != "all" and not wl.count_of(self.cat1, self.cat2, level):
            self.cat2 = "all"
        self.refresh_filter_ui()
        self.load_word(first=True)
        self.refresh_meta()
        self.save()

    def set_category(self, cat1="all", cat2="all"):
        if (cat1, cat2) == (self.cat1, self.cat2):
            return
        self.cat1, self.cat2 = cat1, cat2
        self.pool, self.pool_pos = [], 0
        self.refresh_filter_ui()
        self.load_word(first=True)
        self.refresh_meta()
        self.save()

    # -------------------------------------------------- 分类选择

    def _cat1_items(self):
        """只列出当前难度下确实有词的学科，空分类直接过滤掉。"""
        items = [("all", "全部门类", wl.count_of("all", "all", self.level))]
        for code, name in dic.CAT1_ORDER:
            n = wl.count_of(code, "all", self.level)
            if n:
                items.append((code, name, n))
        return items

    def _cat2_items(self):
        items = [("all", "全部子类", wl.count_of(self.cat1, "all", self.level))]
        if self.cat1 == "all":
            pairs = [(c1, code, name) for c1, subs in dic.CAT2_ORDER.items()
                     for code, name in subs]
            for parent, code, name in pairs:
                n = wl.count_of(parent, code, self.level)
                if n:
                    label = name if parent in ("general", "name", "pending") else \
                        f"{name} · {self.CAT1_SHORT.get(parent, parent)}"
                    items.append((code, label, n))
        else:
            for code, name in dic.CAT2_ORDER.get(self.cat1, []):
                n = wl.count_of(self.cat1, code, self.level)
                if n:
                    items.append((code, name, n))
        return items

    def open_cat_menu(self, level):
        """在窗内弹出学科门类 / 子类选择面板。"""
        if getattr(self, "_modal", None) is not None:
            return
        if level == 1:
            overlay = ChoiceOverlay(
                self, "选择学科门类", self._cat1_items(), self.cat1,
                lambda c: self.set_category(c, "all"),
                hint=f"当前难度共 {wl.count_of('all', 'all', self.level):,} 词，空分类已隐藏",
                below_header=HEADER_H + 1, owner=self)
        else:
            title = "选择子类" if self.cat1 == "all" else \
                f"子类 · {dic.CAT1_NAME.get(self.cat1, '')}"
            overlay = ChoiceOverlay(
                self, title, self._cat2_items(), self.cat2,
                lambda c: self.set_category(self.cat1, c),
                hint="点一下即可切换", below_header=HEADER_H + 1, owner=self)
        self._modal = overlay

    def _build_word_area(self):
        area = tk.Frame(self.body, bg=C_BG)
        area.pack(fill="both", expand=True)
        self.word_area = area

        # 上下各留一个可伸缩留白：窗口放大时词块自动居中，缩小时先被压缩
        self.word_pad_top = tk.Frame(area, bg=C_BG, height=0)
        self.word_pad_top.pack(fill="both", expand=True)

        self.lbl_word = tk.Label(area, text="—", bg=C_BG, fg=C_TEXT, anchor="w",
                                 font=self.f_word, justify="left")
        self.lbl_word.pack(fill="x")

        self.lbl_ipa = tk.Label(area, text="", bg=C_BG, fg=C_ACCENT, anchor="w",
                                font=self.f_ipa)
        self.lbl_ipa.pack(fill="x", pady=(2, 0))

        self.lbl_meaning = tk.Label(area, text="", bg=C_BG, fg=C_TEXT, anchor="w",
                                    font=self.f_meaning, justify="left")
        self.lbl_meaning.pack(fill="x", pady=(6, 0))

        self.lbl_example = tk.Label(area, text="", bg=C_BG, fg=C_MUTED, anchor="w",
                                    font=self.f_example, justify="left")
        self.lbl_example.pack(fill="x", pady=(5, 0))

        self.lbl_meta = tk.Label(area, text="", bg=C_BG, fg=C_FAINT, anchor="w",
                                 font=self.f_meta, justify="left")
        self.lbl_meta.pack(fill="x", pady=(7, 0))

        self.word_pad_bottom = tk.Frame(area, bg=C_BG, height=0)
        self.word_pad_bottom.pack(fill="both", expand=True)

        # 词区尺寸稳定后再裁一次释义（启动瞬间的高度还不准）
        area.bind("<Configure>", lambda e: self.after_idle(self._fit_meaning))

    def _build_actions(self):
        row = tk.Frame(self.body, bg=C_BG)
        row.pack(fill="x", side="bottom", pady=(7, 0))
        self.btn_record = RoundButton(
            row, "✓  记下这个词", self.record_word, height=26,
            fill=C_ACCENT, fill_hover=C_ACCENT_HOVER, fg=C_ON_ACCENT,
            font=(FN_CN, 9, "bold"), bg=C_BG, radius=8)
        self.btn_record.pack(side="left", fill="x", expand=True)
        if self.simple:
            self.btn_skip = None
        else:
            self.btn_skip = RoundButton(
                row, "换一个", self.next_word, width=60, height=26,
                fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT,
                font=(FN_CN, 8), bg=C_BG, radius=8)
            self.btn_skip.pack(side="left", padx=(6, 0))

    def _build_progress(self):
        box = tk.Frame(self.body, bg=C_BG)
        box.pack(fill="x", side="bottom", pady=(10, 4))

        top = tk.Frame(box, bg=C_BG)
        top.pack(fill="x")
        self.lbl_progress = tk.Label(top, text="今日 0 / 0", bg=C_BG, fg=C_TEXT,
                                     font=self.f_progress)
        self.lbl_progress.pack(side="left")
        self.lbl_remain = tk.Label(top, text="", bg=C_BG, fg=C_MUTED, font=self.f_remain,
                                   cursor="hand2")
        self.lbl_remain.pack(side="right")
        self.lbl_remain.bind("<Button-1>", lambda e: self.open_review())

        self.bar = ProgressBar(box, bg=C_BG, height=5)
        self.bar.pack(fill="x", pady=(5, 0))

    def _build_footer(self):
        self.lbl_footer = tk.Label(
            self.body, text=FOOTER_WIDE,
            bg=C_BG, fg=C_FAINT, font=self.f_footer, anchor="w")
        self.lbl_footer.pack(fill="x", side="bottom", pady=(0, 1))

    # -------------------------------------------------------- 设置面板

    def _build_settings_panel(self):
        p = tk.Frame(self.card, bg=C_PANEL)
        self.panel = p

        head = tk.Frame(p, bg=C_PANEL)
        head.pack(fill="x", padx=10, pady=(9, 5), side="top")
        title = tk.Label(head, text="设置", bg=C_PANEL, fg=C_TEXT,
                         font=(FN_CN, 10, "bold"))
        title.pack(side="left")
        self._reg(title, 10, "bold")
        hint = tk.Label(head, text="自动保存", bg=C_PANEL, fg=C_FAINT, font=(FN_CN, 7))
        hint.pack(side="right")
        self._reg(hint, 7)

        tk.Frame(p, bg=C_BORDER, height=1).pack(fill="x", padx=10, pady=(0, 6), side="top")

        # 完成按钮固定在底部，内容多时中间区域滚动
        self.btn_done = RoundButton(p, "完成", self.hide_panel, height=26,
                                    fill=C_ACCENT, fill_hover=C_ACCENT_HOVER,
                                    fg=C_ON_ACCENT, font=(FN_CN, 8, "bold"),
                                    bg=C_PANEL, radius=8)
        self.btn_done.pack(fill="x", padx=10, pady=(9, 10), side="bottom")
        self._reg(self.btn_done, 8, "bold", 26)

        wrap = tk.Frame(p, bg=C_PANEL)
        wrap.pack(fill="both", expand=True, side="top")
        self.panel_canvas = tk.Canvas(wrap, bg=C_PANEL, highlightthickness=0, bd=0)
        self.panel_vsb = tk.Scrollbar(wrap, orient="vertical", command=self.panel_canvas.yview,
                                      bg=C_BG_ALT, troughcolor=C_PANEL,
                                      activebackground=C_HOVER, highlightthickness=0,
                                      bd=0, elementborderwidth=0, width=8)
        self.panel_canvas.configure(yscrollcommand=self.panel_vsb.set)
        self.panel_canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(self.panel_canvas, bg=C_PANEL)
        self.panel_inner = inner
        self.panel_canvas.create_window((0, 0), window=inner, anchor="nw", tags="pin")
        inner.bind("<Configure>", lambda e: self._sync_panel_scroll())
        self.panel_canvas.bind("<Configure>",
                               lambda e: self.panel_canvas.itemconfigure("pin", width=e.width))

        # 每日目标
        ctl = self._setting_row(inner, "每日目标")
        minus = RoundButton(ctl, "−", lambda: self.change_goal(-1), width=22, height=20,
                            fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 9),
                            bg=C_PANEL, radius=6)
        minus.pack(side="left")
        self._reg(minus, 9, "normal", 20)
        self.lbl_goal_val = tk.Label(ctl, text=str(self.lib_goal()), bg=C_PANEL, fg=C_TEXT,
                                     font=(FN_CN, 9, "bold"), width=3)
        self.lbl_goal_val.pack(side="left", padx=2)
        self._reg(self.lbl_goal_val, 9, "bold")
        plus = RoundButton(ctl, "+", lambda: self.change_goal(1), width=22, height=20,
                           fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 9),
                           bg=C_PANEL, radius=6)
        plus.pack(side="left")
        self._reg(plus, 9, "normal", 20)
        unit = tk.Label(ctl, text="个/天", bg=C_PANEL, fg=C_FAINT, font=(FN_CN, 7))
        unit.pack(side="left", padx=(6, 0))
        self._reg(unit, 7)

        # 界面主题
        ctl = self._setting_row(inner, "界面主题")
        self.theme_btns = {}
        for i, (code, name) in enumerate(THEMES):
            btn = RoundButton(ctl, name, lambda c=code: self.set_theme(c), width=50,
                              height=20, fill=C_BG_ALT, fill_hover=C_HOVER,
                              fg=C_TEXT, font=(FN_CN, 7), bg=C_PANEL, radius=6)
            btn.pack(side="left", padx=(0, 5) if i == 0 else 0)
            self.theme_btns[code] = btn
            self._reg(btn, 7, "normal", 20)

        # 透明度
        ctl = self._setting_row(inner, "窗口透明度")
        self.scale_alpha = tk.Scale(
            ctl, from_=0.35, to=1.0, resolution=0.01, orient="horizontal", showvalue=0,
            bg=C_PANEL, fg=C_TEXT, troughcolor=C_TRACK, highlightthickness=0, bd=0,
            sliderrelief="flat", sliderlength=14, width=6, activebackground=C_ACCENT,
            command=self.on_alpha_change)
        self.scale_alpha._nodrag = True
        self.scale_alpha.pack(side="left", fill="x", expand=True)
        self._scalables.append((self.scale_alpha, "scale", 0, "normal", None))
        self.lbl_alpha_val = tk.Label(ctl, text=f"{round(self.alpha * 100)}%", bg=C_PANEL,
                                      fg=C_TEXT, font=(FN_CN, 8), width=3)
        self.lbl_alpha_val.pack(side="left")
        self._reg(self.lbl_alpha_val, 8)

        # 字号
        ctl = self._setting_row(inner, "单词字号")
        small = RoundButton(ctl, "A−", lambda: self.change_font(-2), width=28, height=20,
                            fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 7),
                            bg=C_PANEL, radius=6)
        small.pack(side="left")
        self._reg(small, 7, "normal", 20)
        self.lbl_font_val = tk.Label(ctl, text=str(self.word_size), bg=C_PANEL, fg=C_TEXT,
                                     font=(FN_CN, 8), width=3)
        self.lbl_font_val.pack(side="left", padx=2)
        self._reg(self.lbl_font_val, 8)
        big = RoundButton(ctl, "A+", lambda: self.change_font(2), width=28, height=20,
                          fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 7),
                          bg=C_PANEL, radius=6)
        big.pack(side="left")
        self._reg(big, 7, "normal", 20)

        # 置顶
        ctl = self._setting_row(inner, "窗口置顶")
        self.btn_pin_toggle = RoundButton(ctl, "已开启", self.toggle_pin, width=58,
                                          height=20, fill=C_BG_ALT, fill_hover=C_HOVER,
                                          fg=C_TEXT, font=(FN_CN, 7), bg=C_PANEL, radius=6)
        self.btn_pin_toggle.pack(side="left")
        self._reg(self.btn_pin_toggle, 7, "normal", 20)

        # 词库模式
        ctl = self._setting_row(inner, "词库模式")
        self.btn_mode_default = RoundButton(ctl, "默认", lambda: self.set_lib_mode("default"),
                                            width=46, height=20, fill=C_BG_ALT,
                                            fill_hover=C_HOVER, fg=C_TEXT,
                                            font=(FN_CN, 7), bg=C_PANEL, radius=6)
        self.btn_mode_default.pack(side="left")
        self._reg(self.btn_mode_default, 7, "normal", 20)
        self.btn_mode_custom = RoundButton(ctl, "自定义", lambda: self.set_lib_mode("custom"),
                                           width=46, height=20, fill=C_BG_ALT,
                                           fill_hover=C_HOVER, fg=C_TEXT,
                                           font=(FN_CN, 7), bg=C_PANEL, radius=6)
        self.btn_mode_custom.pack(side="left", padx=(5, 0))
        self._reg(self.btn_mode_custom, 7, "normal", 20)

        # 自定义词库管理
        ctl = self._setting_row(inner, "自定义词库")
        manage = RoundButton(ctl, "管理 / 导入…", lambda: self.open_custom(),
                             width=92, height=20, fill=C_BG_ALT, fill_hover=C_HOVER,
                             fg=C_TEXT, font=(FN_CN, 7), bg=C_PANEL, radius=6)
        manage.pack(side="left")
        self._reg(manage, 7, "normal", 20)
        self.lbl_custom_count = tk.Label(ctl, text=f"{len(self.custom.get('words') or [])} 个",
                                         bg=C_PANEL, fg=C_FAINT, font=(FN_CN, 7))
        self.lbl_custom_count.pack(side="left", padx=(6, 0))
        self._reg(self.lbl_custom_count, 7)

        tk.Frame(inner, bg=C_BORDER, height=1).pack(fill="x", padx=10, pady=(8, 7))

        tools = tk.Frame(inner, bg=C_PANEL)
        tools.pack(fill="x", padx=10)
        for col in range(3):
            tools.columnconfigure(col, weight=1, uniform="tool")
        self.btn_reset = RoundButton(tools, "重置今日", self.on_reset, width=62, height=22,
                                     fill=C_BG_ALT, fill_hover="#3a2a2a", fg=C_TEXT,
                                     font=(FN_CN, 7), bg=C_PANEL, radius=7)
        self.btn_reset.grid(row=0, column=0, sticky="we", padx=(0, 3))
        self._reg(self.btn_reset, 7, "normal", 22)
        self.btn_update = RoundButton(tools, "检查更新", self.start_update, width=62,
                                      height=22, fill=C_BG_ALT, fill_hover=C_HOVER,
                                      fg=C_TEXT, font=(FN_CN, 7), bg=C_PANEL, radius=7)
        self.btn_update.grid(row=0, column=1, sticky="we", padx=(0, 3))
        self._reg(self.btn_update, 7, "normal", 22)
        folder = RoundButton(tools, "数据文件夹", self.open_data_folder, width=72, height=22,
                             fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 7),
                             bg=C_PANEL, radius=7)
        folder.grid(row=0, column=2, sticky="we")
        self._reg(folder, 7, "normal", 22)

        self.lbl_update = tk.Label(inner, text="", bg=C_PANEL, fg=C_FAINT, font=(FN_CN, 6),
                                   anchor="w", justify="left", wraplength=240)
        self.lbl_update.pack(fill="x", padx=10, pady=(7, 8))
        self._reg(self.lbl_update, 6)

        self._bind_panel_wheel(inner)

    def _reg(self, widget, size, weight="normal", height=None):
        """登记需要随窗口缩放的面板控件。"""
        if isinstance(widget, RoundButton):
            try:
                widget._base_w = int(widget.cget("width"))
            except (tk.TclError, ValueError):
                widget._base_w = 0
        self._scalables.append((widget, "btn" if isinstance(widget, RoundButton) else "label",
                                size, weight, height))

    def _bind_panel_wheel(self, widget):
        widget.bind("<MouseWheel>", self._on_panel_wheel)
        for child in widget.winfo_children():
            self._bind_panel_wheel(child)

    def _on_panel_wheel(self, event):
        self.panel_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _sync_panel_scroll(self):
        """内容比可视区域高时才显示滚动条。"""
        try:
            self.panel_canvas.update_idletasks()
            need = self.panel_inner.winfo_reqheight()
            have = self.panel_canvas.winfo_height()
            self.panel_canvas.configure(scrollregion=(0, 0, 0, max(need, have)))
            if need > have + 2:
                if not self.panel_vsb.winfo_manager():
                    self.panel_vsb.pack(side="right", fill="y", padx=(2, 0))
            elif self.panel_vsb.winfo_manager():
                self.panel_vsb.pack_forget()
                self.panel_canvas.yview_moveto(0)
        except tk.TclError:
            pass

    def _setting_row(self, parent, text):
        row = tk.Frame(parent, bg=C_PANEL)
        row.pack(fill="x", padx=10, pady=2)
        self._panel_rows.append(row)
        row.columnconfigure(0, minsize=62)
        row.columnconfigure(1, weight=1)
        lbl = tk.Label(row, text=text, bg=C_PANEL, fg=C_MUTED, font=(FN_CN, 8),
                       anchor="w")
        lbl.grid(row=0, column=0, sticky="w")
        self._panel_labels.append((lbl, 8, "normal"))
        ctl = tk.Frame(row, bg=C_PANEL)
        ctl.grid(row=0, column=1, sticky="we")
        return ctl

    # -------------------------------------------------------- 事件绑定

    def _bind_events(self):
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_motion)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Configure>", self._on_configure)

        self.bind("<space>", self._guarded(self.record_word))
        self.bind("<Return>", self._guarded(self.record_word))
        self.bind("<Right>", self._guarded(self.next_word))
        self.bind("<Left>", self._guarded(self.last_word))
        self.bind("<Escape>", self._on_escape)
        self.bind("<Control-MouseWheel>", self._on_ctrl_wheel)

    def _on_configure(self, event):
        if event.widget is not self:
            return
        self._schedule_layout()

    def _schedule_layout(self):
        if getattr(self, "_layout_job", None):
            return
        try:
            self._layout_job = self.after(40, self._relayout)
        except tk.TclError:
            self._layout_job = None

    def _relayout(self):
        """窗口尺寸变化后统一重排：字号、换行宽度、间距、显隐一起调整。"""
        self._layout_job = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return

        scale = min(w / BASE_W, h / BASE_H)
        scale = max(0.86, min(2.2, scale))
        pad = max(7, min(26, int(round(PAD * scale))))
        gap = lambda v: max(1, int(round(v * scale)))

        try:
            self.body.pack_configure(padx=pad, pady=(gap(6), gap(8)))
            # 只调整仍在布局里的那一条；对未 pack 的控件调用 pack_configure
            # 会把它重新塞回界面（自定义模式下筛选栏就是这么冒出来的）
            for bar in (getattr(self, "filter_bar", None), getattr(self, "mode_bar", None)):
                if bar is not None and bar.winfo_manager():
                    bar.pack_configure(pady=(0, gap(6)))
        except tk.TclError:
            return

        width = max(110, self.card.winfo_width() - 2 * pad - 6)
        for lbl in (self.lbl_meaning, self.lbl_example, self.lbl_meta, self.lbl_word):
            lbl.configure(wraplength=width)

        # 窄窗口用短提示
        if self.lbl_footer is not None:
            self.lbl_footer.config(text=FOOTER_WIDE if w >= int(340 * scale) else FOOTER_NARROW)

        # 太矮时收起“累计复习”一行，保证例句与按钮完整
        keep_meta = (not self.simple) and h >= int(292 * scale)
        if keep_meta and not self.lbl_meta.winfo_manager():
            self.lbl_meta.pack(fill="x", pady=(gap(7), 0))
        elif not keep_meta and self.lbl_meta.winfo_manager():
            self.lbl_meta.pack_forget()

        if abs(scale - getattr(self, "_scale", 0)) >= 0.04:
            self._scale = scale
            self._apply_scale(scale, width)

        if getattr(self, "lbl_update", None) is not None and self.lbl_update.winfo_exists():
            self.lbl_update.configure(wraplength=max(120, w - 2 * pad - 12))
        if getattr(self, "panel_visible", False):
            self._sync_panel_scroll()

        self._fit_meaning(width)

        # pack/pack_forget 会把同层控件重新压到最上面，弹层需要再抬一次
        if self._modal_open():
            self._modal.lift()

    @staticmethod
    def _fit_width(btn, base, extra):
        """字号放大后按文字实际宽度撑开按钮，避免文字贴边或溢出。"""
        try:
            fnt = tkfont.Font(font=btn._font)
            btn.configure(width=max(base, fnt.measure(btn._text) + extra))
        except tk.TclError:
            pass

    def _fit_meaning(self, width=None):
        """按词区可用高度决定释义显示多少，避免长释义压到底部按钮上。"""
        full = getattr(self, "_cn_full", "")
        if not full:
            return
        if width is None:
            width = int(self.lbl_meaning.cget("wraplength") or 200)
        area_h = self.word_area.winfo_height()
        if area_h <= 1:
            return
        used = 0
        for lbl in (self.lbl_word, self.lbl_ipa, self.lbl_example, self.lbl_meta):
            if lbl.winfo_manager():
                used += lbl.winfo_reqheight()
        used += int(28 * getattr(self, "_scale", 1.0))
        avail = max(14, area_h - used)
        line_h = max(8, self.f_meaning.metrics("linespace") + 2)
        max_lines = max(1, avail // line_h)
        char_w = max(6, self.f_meaning.measure("中"))
        per_line = max(8, width // char_w)
        limit = max(16, max_lines * per_line)
        shown = full if len(full) <= limit else full[:limit].rstrip("，,；;、 ") + "…"
        if self.lbl_meaning.cget("text") != shown:
            self.lbl_meaning.config(text=shown)

    def _apply_scale(self, scale, width):
        """按比例调整文字大小与按钮字号。"""
        fit = lambda base, lo, hi: max(lo, min(hi, int(round(base * scale))))
        size = fit(self.word_size, 10, 96)
        self.f_word.configure(size=size)
        text = self.lbl_word.cget("text")
        while size > 10 and self.f_word.measure(text) > width:
            size -= 1
            self.f_word.configure(size=size)

        self.f_ipa.configure(size=fit(8, 7, 18))
        self.f_meaning.configure(size=fit(9, 8, 22))
        self.f_example.configure(size=fit(8, 7, 18))
        self.f_meta.configure(size=fit(7, 6, 14))
        self.f_progress.configure(size=fit(8, 7, 18))
        self.f_remain.configure(size=fit(8, 7, 18))
        self.f_footer.configure(size=fit(7, 6, 13))

        for btn in list(getattr(self, "level_btns", {}).values()):
            btn.set_font((FN_CN, fit(7, 7, 14)))
        for btn in (getattr(self, "btn_cat1", None), getattr(self, "btn_cat2", None)):
            if btn is not None and btn.winfo_exists():
                btn.set_font((FN_CN, fit(7, 7, 14)))
        for btn, base in ((getattr(self, "btn_record", None), 9),
                          (getattr(self, "btn_skip", None), 8)):
            if btn is not None and btn.winfo_exists():
                btn.set_font((FN_CN, fit(base, base, 22), "bold" if base == 9 else "normal"))

        # 控件高度跟着放大 / 缩小，避免大字配小按钮
        for btn, base in ((getattr(self, "btn_record", None), 26),
                          (getattr(self, "btn_skip", None), 26),
                          (getattr(self, "btn_cat1", None), 22),
                          (getattr(self, "btn_cat2", None), 22)):
            if btn is not None and btn.winfo_exists():
                btn.configure(height=fit(base, base, int(base * 2.1)))
        for btn in list(getattr(self, "level_btns", {}).values()):
            btn.configure(height=fit(22, 22, 46))
            self._fit_width(btn, 38, 14)
        for btn, base_w, extra in ((getattr(self, "btn_skip", None), 60, 18),
                                   (getattr(self, "btn_cat1", None), 66, 16),
                                   (getattr(self, "btn_cat2", None), 44, 14),
                                   (getattr(self, "btn_mode_manage", None), 40, 12)):
            if btn is not None and btn.winfo_exists():
                self._fit_width(btn, base_w, extra)
        for btn in (getattr(self, "btn_done", None), getattr(self, "btn_update", None),
                    getattr(self, "btn_reset", None)):
            if btn is not None and btn.winfo_exists():
                btn.configure(height=fit(22, 20, 46))
        try:
            self.bar.configure(height=fit(5, 4, 12))
            self.header.pack_configure(height=fit(HEADER_H, HEADER_H, 54))
        except tk.TclError:
            pass
        for lbl in list(getattr(self, "_icon_labels", [])):
            if lbl.winfo_exists():
                lbl.configure(font=(FN_CN, fit(9, 9, 20)))
        for widget, kind, base, weight, height in list(getattr(self, "_scalables", [])):
            try:
                if not widget.winfo_exists():
                    continue
                if kind == "btn":
                    widget.set_font((FN_CN, fit(base, base, base * 2), weight))
                    if height:
                        widget.configure(height=fit(height, height, int(height * 2.2)))
                    base_w = getattr(widget, "_base_w", 0)
                    if base_w:
                        self._fit_width(widget, base_w, 14)
                elif kind == "label":
                    widget.configure(font=(FN_CN, fit(base, base, base * 2), weight))
                elif kind == "scale":
                    widget.configure(width=fit(6, 6, 14), sliderlength=fit(14, 14, 30))
            except tk.TclError:
                continue
        for row in list(getattr(self, "_panel_rows", [])):
            try:
                row.columnconfigure(0, minsize=fit(62, 62, 150))
                row.pack_configure(padx=fit(10, 10, 24), pady=fit(2, 2, 8))
            except tk.TclError:
                continue

        # 释义按当前宽度决定截断长度
        full = getattr(self, "_cn_full", "")
        if full:
            limit = max(40, int(84 * scale))
            shown = full if len(full) <= limit else full[:limit].rstrip("，,；;、 ") + "…"
            self.lbl_meaning.config(text=shown)

    def _on_escape(self, _event=None):
        if self._modal_open():
            self._modal.close()
            return "break"
        self.hide_panel()

    def _modal_open(self):
        modal = getattr(self, "_modal", None)
        return modal is not None and modal.winfo_exists()

    def _guarded(self, fn):
        """选择面板打开时，屏蔽空格/方向键等全局快捷键。"""
        def handler(_event=None):
            if self._modal_open():
                return "break"
            fn()
        return handler

    def _on_press(self, event):
        if self._modal_open() or getattr(event.widget, "_nodrag", False):
            return
        if self.panel_visible and event.y_root - self._bounds()[1] > HEADER_H:
            return
        zone = self._edge_zone(event.x_root, event.y_root)
        if zone:
            x, y, w, h = self._bounds()
            self._drag = None
            self._resize = {"zone": zone, "sx": event.x_root, "sy": event.y_root,
                            "x": x, "y": y, "w": w, "h": h}
            return
        if event.y_root - self._bounds()[1] <= HEADER_H:
            x, y, _, _ = self._bounds()
            self._resize = None
            self._drag = {"dx": event.x_root - x, "dy": event.y_root - y}

    def _on_motion(self, event):
        if self._modal_open():
            return
        if self._resize:
            r = self._resize
            dx = event.x_root - r["sx"]
            dy = event.y_root - r["sy"]
            x, y, w, h = r["x"], r["y"], r["w"], r["h"]
            zone = r["zone"]
            if "e" in zone:
                w = r["w"] + dx
            if "s" in zone:
                h = r["h"] + dy
            if "w" in zone:
                w = r["w"] - dx
                if w < MIN_W:
                    w = MIN_W
                x = r["x"] + (r["w"] - w)
            if "n" in zone:
                h = r["h"] - dy
                if h < MIN_H:
                    h = MIN_H
                y = r["y"] + (r["h"] - h)
            w, h = max(w, MIN_W), max(h, MIN_H)
            self._geo = [x, y, w, h]
            self.geometry(f"{w}x{h}+{x}+{y}")
            return
        if self._drag:
            x = event.x_root - self._drag["dx"]
            y = event.y_root - self._drag["dy"]
            self._geo[0], self._geo[1] = x, y
            self.geometry(f"+{x}+{y}")
            return
        zone = self._edge_zone(event.x_root, event.y_root)
        cursors = {
            "n": "size_ns", "s": "size_ns", "e": "size_we", "w": "size_we",
            "ne": "size_ne_sw", "sw": "size_ne_sw", "nw": "size_nw_se", "se": "size_nw_se",
        }
        try:
            self.configure(cursor=cursors.get(zone, ""))
        except tk.TclError:
            pass

    def _on_release(self, _event):
        if self._resize or self._drag:
            self._resize = None
            self._drag = None
            self._sync_geo()
            self.save_soon()

    def _on_ctrl_wheel(self, event):
        step = 0.03 if event.delta > 0 else -0.03
        self.apply_alpha(self.alpha + step)
        try:
            self.scale_alpha.set(self.alpha)
        except Exception:
            pass

    # -------------------------------------------------------- 单词显示

    def recorded_words(self):
        """当前词库里所有天已记下的单词（小写集合）。取词、判重、复习共用。"""
        out = set()
        days = self.days_store()
        for item in days.values():
            if not isinstance(item, dict):
                continue
            for word in item.get("words") or []:
                key = str(word).strip().lower()
                if key:
                    out.add(key)
        return out

    def _pool_signature(self):
        recorded = len(self.recorded_words())
        if self.custom_mode():
            return ("custom", recorded, len(self.custom.get("words") or []))
        return (self.cat1, self.cat2, self.level, recorded)

    def _refresh_pool(self):
        """按当前词库取词，并剔除记过的词——记过就不再进日常流程。"""
        recorded = self.recorded_words()
        if self.custom_mode():
            self.pool = [str(e.get("w", "")) for e in self.custom.get("words") or []
                         if str(e.get("w", "")).strip().lower() not in recorded]
            self.pool_pos = 0
            self._pool_sig = self._pool_signature()
            return
        base = wl.pick_pool(self.cat1, self.cat2, self.level)
        self.pool = [w for w in base if str(w).lower() not in recorded]
        self.pool_pos = 0
        self._pool_sig = self._pool_signature()

    def load_word(self, first=False):
        sig = self._pool_signature()
        rebuilt = sig != getattr(self, "_pool_sig", None)
        if rebuilt or not self.pool:
            self._refresh_pool()

        if not self.pool:
            self.show_exhausted()
            return

        total = len(self.pool)
        # 池子重建时下标 0 已经指向“下一个未记过的词”，不需要再前进一格
        if not first and not rebuilt:
            self.pool_pos = (self.pool_pos + 1) % total
        self.pool_pos %= total
        self.current = self.pool[self.pool_pos]
        self.show_current()

    def show_exhausted(self):
        """当前词库里已经没有未记过的词。"""
        self.current = ""
        self.lbl_word.config(text="🎉")
        self.lbl_ipa.config(text="")
        if self.custom_mode():
            self._cn_full = "自定义词库都背完了"
            tip = "去复习，或在「管理」里导入新词"
        else:
            self._cn_full = "这个范围里的词都记过了"
            tip = "换个分类或难度继续，或者去复习"
        self.lbl_meaning.config(text=self._cn_full)
        self._set_example("")
        self.lbl_meta.config(text=tip, fg=C_SUCCESS)

    def show_current(self):
        if not self.current:
            return
        item = self.lookup(self.current) or {"w": self.current, "ipa": "", "cn": ""}
        self.lbl_word.config(text=item.get("w", self.current))
        self.lbl_ipa.config(text=item.get("ipa", ""))
        self._cn_full = item.get("cn", "") or ""
        self.lbl_meaning.config(text=self._cn_full)
        self._set_example(item.get("ex", ""))
        self.refresh_meta()
        self._schedule_layout()      # 按窗口高度裁一次释义，避免压到底部按钮

    def _set_example(self, text):
        """在线词条可能没有例句，空的时候把这一行收起来。"""
        if text:
            if not self.lbl_example.winfo_manager():
                try:
                    self.lbl_example.pack(fill="x", pady=(5, 0), before=self.lbl_meta)
                except tk.TclError:
                    self.lbl_example.pack(fill="x", pady=(5, 0))
            self.lbl_example.config(text=text)
        elif self.lbl_example.winfo_manager():
            self.lbl_example.pack_forget()
        if self._modal_open():
            self._modal.lift()

    def refresh_meta(self):
        if self._meta_job:
            self.after_cancel(self._meta_job)
            self._meta_job = None
        if not self.current:              # 池耗尽时保留提示文案
            return
        item = self.lookup(self.current) or {}
        word = item.get("w", self.current)
        learned = self.lib_data().get("learned") or {}
        seen = max(int(item.get("learned_n", 0) or 0), int(learned.get(word, 0)))
        rec = self.today_record()
        parts = []
        if seen:
            parts.append(f"累计复习 {seen} 次")
        if item.get("src") in ("online", "dict", "import"):
            parts.append("补充词条")
        elif item.get("src") in ("local", "custom"):
            parts.append("自定义词条")
        if rec["count"]:
            parts.append(f"今日已完成 {rec['count']} 个")
        self.lbl_meta.config(text=" · ".join(parts) if parts else "第一次见到这个词",
                             fg=C_FAINT)

    def next_word(self):
        self.load_word()
        self.refresh_meta()

    def last_word(self):
        if not self.pool:
            return
        self.pool_pos = (self.pool_pos - 1) % len(self.pool)
        self.current = self.pool[self.pool_pos]
        self.show_current()

    def record_word(self):
        if self.panel_visible or not self.current:
            return
        rec = self.today_record()
        word = self.current
        # 判重覆盖此前所有天：记过的词不再计数，也不会回到日常流程
        if word.lower() in self.recorded_words():
            self.lbl_meta.config(text="这个词之前记过了，换一个", fg=C_MUTED)
            self.load_word()
            return
        before = len(rec["words"])
        rec["words"].append(word)
        rec["count"] = len(rec["words"])
        rec["goal"] = self.lib_goal()
        store = self.lib_data()
        learned = store.setdefault("learned", {})
        learned[word] = int(learned.get(word, 0)) + 1
        if not self.custom_mode():
            try:
                wl.mark_learned(word)
            except Exception:
                pass
        self.save()

        self.refresh_progress()
        self.load_word()
        self.lbl_meta.config(text="✓ 已记录，继续保持", fg=C_SUCCESS)
        if self._meta_job:
            self.after_cancel(self._meta_job)
        self._meta_job = self.after(1400, self.refresh_meta)
        if self._history is not None:
            self._history.refresh()
        if before < self.lib_goal() <= len(rec["words"]):
            self._later(420, self.show_goal_prompt)   # 刚达标，问一句复习还是继续

    def refresh_progress(self):
        rec = self.today_record()
        count = int(rec["count"])
        goal = self.lib_goal()
        prefix = "自定义" if self.custom_mode() else "今日"
        self.lbl_progress.config(text=f"{prefix} {count} / {goal}")
        if count >= goal:
            self.lbl_remain.config(text="🎉 已完成 · 去复习", fg=C_SUCCESS)
            self.bar.set(1.0, C_SUCCESS)
        else:
            self.lbl_remain.config(text=f"还差 {goal - count} 个", fg=C_MUTED)
            self.bar.set(count / goal, C_ACCENT)

    # -------------------------------------------------------- 设置项

    def apply_alpha(self, value):
        self.alpha = max(0.35, min(1.0, float(value)))
        self.attributes("-alpha", self.alpha)
        if hasattr(self, "lbl_alpha_val"):
            self.lbl_alpha_val.config(text=f"{round(self.alpha * 100)}%")
        self.save_soon()

    def on_alpha_change(self, value):
        self.apply_alpha(float(value))

    def change_goal(self, delta):
        if self.custom_mode():
            self.custom["goal"] = max(1, min(500, int(self.custom.get("goal") or 20) + delta))
        else:
            self.goal = max(1, min(500, self.goal + delta))
        if hasattr(self, "lbl_goal_val") and self.lbl_goal_val.winfo_exists():
            self.lbl_goal_val.config(text=str(self.lib_goal()))
        rec = self.today_record()
        rec["goal"] = self.lib_goal()
        self.refresh_progress()
        self.refresh_meta()
        self.save()
        if self._history is not None:
            self._history.refresh()

    def change_font(self, delta):
        self.word_size = max(10, min(36, self.word_size + delta))
        self._scale = 0                     # 强制按新基准重新算一次字号
        self._relayout()
        self.lbl_font_val.config(text=str(self.word_size))
        self.save()

    def toggle_pin(self):
        self.topmost = not self.topmost
        self.attributes("-topmost", self.topmost)
        self.refresh_pin()
        self.save()

    def refresh_pin(self):
        color = C_ACCENT if self.topmost else C_FAINT
        self.pin_btn._idle_fg = color
        self.pin_btn.configure(fg=color)
        if hasattr(self, "btn_pin_toggle"):
            self.btn_pin_toggle.set_text("已开启" if self.topmost else "已关闭")

    def on_reset(self):
        now = time.time()
        if now < self._reset_ready:
            rec = self.today_record()
            rec["count"] = 0
            rec["words"] = []
            self._reset_ready = 0.0
            self.btn_reset.set_text("重置今日")
            self.refresh_progress()
            self.load_word(first=True)
            self.save()
            if self._history is not None:
                self._history.refresh()
        else:
            self._reset_ready = now + 3
            self.btn_reset.set_text("再点一次确认")
            self.after(3000, lambda: self.btn_reset.set_text("重置今日"))

    def open_data_folder(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(CONFIG_DIR)
        except Exception:
            pass

    def show_panel(self):
        self.panel.place(x=0, y=HEADER_H + 1, relwidth=1, relheight=1,
                         height=-(HEADER_H + 1))
        self.panel.lift()
        self.panel_visible = True
        self.lbl_goal_val.config(text=str(self.lib_goal()))
        self.lbl_font_val.config(text=str(self.word_size))
        self.scale_alpha.set(self.alpha)
        self.refresh_theme_ui()
        self.refresh_update_status()
        self.after(30, self._sync_panel_scroll)

    def hide_panel(self):
        self.panel.place_forget()
        self.panel_visible = False

    def toggle_settings(self):
        if self.panel_visible:
            self.hide_panel()
        else:
            self.show_panel()

    # -------------------------------------------------------- 简易模式

    def toggle_simple(self):
        self.simple = not self.simple
        self.data["settings"]["simple"] = self.simple
        self.refresh_simple_ui()
        self.save()
        self._rebuild_ui()

    def refresh_simple_ui(self):
        """标题栏上的“简 / 全”提示当前可切换到的模式。"""
        if getattr(self, "simple_btn", None) is not None and self.simple_btn.winfo_exists():
            self.simple_btn.configure(text="全" if self.simple else "简")

    # -------------------------------------------------------- 词库在线更新

    def maybe_auto_update(self):
        """每天首次启动时联网检查一次；失败的话 30 分钟后允许再试。"""
        settings = self.data["settings"]
        today = self.today_key()
        if settings.get("last_update") == today:
            return
        last_try = settings.get("last_attempt", "")
        if last_try.startswith(today) and len(last_try) >= 16:
            try:
                hour, minute = int(last_try[11:13]), int(last_try[14:16])
                now = datetime.now()
                if now.hour * 60 + now.minute - (hour * 60 + minute) < 30:
                    return
            except ValueError:
                pass
        self.start_update(auto=True)

    def start_update(self, auto=False):
        if self._updating:
            return
        self._updating = True
        if hasattr(self, "btn_update") and self.btn_update.winfo_exists():
            self.btn_update.set_enabled(False)
            self.btn_update.set_text("更新中…")
        if hasattr(self, "lbl_update") and self.lbl_update.winfo_exists():
            self.lbl_update.config(text="正在联网检查词库更新…", fg=C_MUTED)
        threading.Thread(target=self._update_worker, daemon=True).start()

    def _update_worker(self):
        try:
            ok, added, msg = wl.check_update()
        except Exception:
            ok, added, msg = False, 0, "更新失败"
        try:
            self.after(0, lambda: self._update_done(ok, added, msg))
        except Exception:
            pass                     # 窗口已关闭，忽略

    def _update_done(self, ok, added, msg):
        self._updating = False
        settings = self.data["settings"]
        settings["last_attempt"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if ok:
            settings["last_update"] = self.today_key()
        settings["update_added"] = added
        settings["update_msg"] = msg
        if added:
            self.pool, self.pool_pos = [], 0
            self.load_word(first=True)      # 新词并入后重新取词
            self.refresh_filter_ui()
        self.refresh_update_status()
        if hasattr(self, "btn_update") and self.btn_update.winfo_exists():
            self.btn_update.set_enabled(True)
            self.btn_update.set_text("检查更新")
        self.save()

    def refresh_update_status(self):
        settings = self.data["settings"]
        text = (f"词典 {dic.total()} 条 · 学习库 {wl.total()} 词"
                f"（内置 {wl.builtin_count()} · 在线 {wl.online_count()}）")
        last = settings.get("last_update") or settings.get("last_attempt") or ""
        if last:
            text += f"\n上次更新 {last}"
            msg = settings.get("update_msg") or ""
            if msg:
                text += f"，{msg}"
        if hasattr(self, "lbl_update") and self.lbl_update.winfo_exists():
            self.lbl_update.config(text=text)

    # -------------------------------------------------------- 主题

    def refresh_theme_ui(self):
        icon = "☀" if self.theme_name == "dark" else "☾"
        self.theme_btn.configure(text=icon)
        for code, btn in self.theme_btns.items():
            active = code == self.theme_name
            btn.set_style(C_ACCENT if active else C_BG_ALT,
                          C_ON_ACCENT if active else C_TEXT,
                          C_ACCENT_HOVER if active else C_HOVER)

    def toggle_theme(self):
        self.set_theme("light" if self.theme_name == "dark" else "dark")

    def set_theme(self, name):
        if name not in PALETTES or name == self.theme_name:
            return
        self.theme_name = name
        self.data["settings"]["theme"] = name
        use_palette(name)
        self.save()
        self._rebuild_ui()

    def _rebuild_ui(self):
        """换主题后重建界面：控件创建时会读取新的色板常量。"""
        panel_open = self.panel_visible
        self.panel_visible = False
        history_open = bool(self._history is not None and self._history.winfo_exists())
        if history_open:
            self._history.destroy()
            self._history = None
        dict_open = bool(self._dictwin is not None and self._dictwin.winfo_exists())
        if dict_open:
            self._dictwin.destroy()
            self._dictwin = None
        if self._review is not None and self._review.winfo_exists():
            self._review.destroy()
        self._review = None
        if self._customwin is not None and self._customwin.winfo_exists():
            self._customwin.destroy()
        self._customwin = None

        self._modal = None
        for child in list(self.winfo_children()):
            child.destroy()

        self.configure(bg=C_BORDER)
        self._build_ui()
        self.attributes("-alpha", self.alpha)
        self.attributes("-topmost", self.topmost)
        self._geo = [self._geo[0], self._geo[1], self._geo[2], self._geo[3]]
        self.geometry(f"{self._geo[2]}x{self._geo[3]}+{self._geo[0]}+{self._geo[1]}")

        self.refresh_filter_ui()
        self.refresh_lib_mode_ui()
        self.refresh_pin()
        self.refresh_theme_ui()
        self.refresh_simple_ui()
        self.refresh_update_status()
        self.show_current()
        self.refresh_progress()
        self.after(30, self._relayout)
        if panel_open:
            self.show_panel()
        if history_open:
            self.open_history()
        if dict_open:
            self.open_dictionary()

    # -------------------------------------------------------- 历史窗口

    def open_custom(self, hint=""):
        if self._customwin is not None and self._customwin.winfo_exists():
            self._customwin.lift()
            self._customwin.focus_force()
            if hint:
                self._customwin.set_hint(hint)
            return
        self._customwin = CustomWindow(self, hint=hint)

    def open_dictionary(self):
        if self._dictwin is not None and self._dictwin.winfo_exists():
            self._dictwin.lift()
            self._dictwin.focus_force()
            return
        self._dictwin = DictionaryWindow(self)

    def total_recorded(self):
        """当前词库累计已记下的单词数（跨天去重）。"""
        try:
            return len(rv.collect_words(self.lib_data(), rv.SCOPE_ALL))
        except Exception:
            return 0

    def show_goal_prompt(self):
        """达标提示：开始复习 / 继续挑战。"""
        if self._modal_open() or self.panel_visible:
            return
        self._modal = GoalOverlay(self, self.card, HEADER_H + 1,
                                  on_review=self.open_review,
                                  on_continue=lambda: None)

    def open_review(self):
        if self._review is not None and self._review.winfo_exists():
            self._review.lift()
            self._review.focus_force()
            return
        if self._modal_open():
            self._modal.close()
        self._review = ReviewWindow(self)

    def open_history(self):
        if self._history is not None and self._history.winfo_exists():
            self._history.lift()
            self._history.focus_force()
            return
        self._history = HistoryWindow(self)

    # -------------------------------------------------------- 生命周期

    def _later(self, ms, fn):
        """登记定时任务，退出时统一取消。"""
        try:
            self._timers.append(self.after(ms, fn))
        except tk.TclError:
            pass

    def _cancel_timers(self):
        for tid in self._timers:
            try:
                self.after_cancel(tid)
            except Exception:
                pass
        self._timers.clear()

    def _tick(self):
        key = self.today_key()
        if key != self._today:
            self._today = key
            self.today_record()
            self.load_word(first=True)
            self.refresh_progress()
            self.maybe_auto_update()
        self._later(30000, self._tick)

    def on_close(self):
        self.save(remember_window=True)
        self._cancel_timers()
        if self._history is not None and self._history.winfo_exists():
            self._history.destroy()
        self.destroy()


# ---------------------------------------------------------------- 分类弹出面板

class GoalOverlay(tk.Frame):
    """完成每日目标后的提示：去复习，或继续挑战。"""

    def __init__(self, app, host, below_header, on_review, on_continue):
        super().__init__(host, bg=C_PANEL, highlightthickness=1,
                         highlightbackground=C_BORDER)
        self.app = app
        self._on_review = on_review
        self._on_continue = on_continue

        tk.Frame(self, bg=C_PANEL, height=0).pack(fill="both", expand=True)
        pad = tk.Frame(self, bg=C_PANEL)
        pad.pack(fill="x", padx=12)
        tk.Frame(self, bg=C_PANEL, height=0).pack(fill="both", expand=True)
        tk.Label(pad, text="🎉", bg=C_PANEL, fg=C_SUCCESS,
                 font=(FN_CN, 17)).pack()
        tk.Label(pad, text="今日目标已完成", bg=C_PANEL, fg=C_TEXT,
                 font=(FN_CN, 10, "bold")).pack(pady=(1, 1))
        rec = app.today_record()
        tag = "自定义" if app.custom_mode() else "今日"
        tk.Label(pad, text=f"{tag} {rec['count']} / {app.lib_goal()} 个 · 累计 {app.total_recorded()} 个",
                 bg=C_PANEL, fg=C_MUTED, font=(FN_CN, 7)).pack()

        RoundButton(pad, "开始复习", self._review, height=28,
                    fill=C_ACCENT, fill_hover=C_ACCENT_HOVER, fg=C_ON_ACCENT,
                    font=(FN_CN, 9, "bold"), bg=C_PANEL, radius=8).pack(
            fill="x", pady=(10, 5))
        RoundButton(pad, "继续挑战", self._continue, height=24,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT,
                    font=(FN_CN, 8), bg=C_PANEL, radius=8).pack(fill="x")
        tip = "复习只从自定义词库的已记单词出题" if app.custom_mode() else \
            "复习只从已记下的单词出题"
        tk.Label(pad, text=f"{tip}，顺序随机、可反复练",
                 bg=C_PANEL, fg=C_FAINT, font=(FN_CN, 7), wraplength=205,
                 justify="left").pack(pady=(7, 0))

        self.place(x=0, y=below_header, relwidth=1, relheight=1, height=-below_header)
        self.lift()
        self.update_idletasks()
        self.bind("<Escape>", lambda e: self._continue())

    def _review(self):
        self.close()
        self._on_review()

    def _continue(self):
        self.close()
        self._on_continue()

    def close(self):
        if getattr(self.app, "_modal", None) is self:
            self.app._modal = None
        try:
            self.destroy()
        except tk.TclError:
            pass


class ReviewWindow(tk.Toplevel):
    """复习窗口：选范围与题型 → 逐题作答 → 本轮结果。"""

    WIDTH, HEIGHT = 470, 470

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.withdraw()
        self.title("复习 · 自定义 · WordDeck" if app.custom_mode() else "复习 · WordDeck")
        self.configure(bg=C_BG)
        self.minsize(420, 420)
        self.attributes("-alpha", 1.0)

        # 复习只读当前词库的 days：自定义模式不会碰到默认词库的进度
        self.store = app.lib_data()
        self.scope = rv.SCOPE_ALL
        self.kinds = {rv.KIND_CN2EN, rv.KIND_EN2CN, rv.KIND_BLANK}
        self.questions = []
        self.index = 0
        self.correct = 0
        self.answered = False
        self.answered_count = 0
        self.phase = "setup"
        self.first_total = 0
        self.first_correct = 0
        self.mistakes = {}          # word(lower) -> {word, entry, question, streak, wrong, passed}
        self.retry_queue = []
        self.retry_current = None
        self.retry_answered = 0
        self.retry_correct = 0
        self._limit_value = 20
        self._scope_btns = {}
        self._kind_btns = {}

        self._build_shell()
        self.show_setup()

        left, top, right, bottom = app.work_area()
        w, h = self.WIDTH, self.HEIGHT
        ax, ay, _aw, ah = app._bounds()
        x = min(max(left + 16, ax - w - 12), right - w - 70)
        y = min(max(top + 16, ay + ah - h), bottom - h - 70)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(20, self._show)

    # -------------------------------------------------- 外壳

    def _show(self):
        self.deiconify()
        self.attributes("-alpha", 1.0)
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()

    def _build_shell(self):
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=18, pady=(14, 6))
        self.lbl_title = tk.Label(head, text="复习", bg=C_BG, fg=C_TEXT,
                                  font=(FN_CN, 13, "bold"))
        self.lbl_title.pack(side="left")
        self.lbl_sub = tk.Label(head, text="", bg=C_BG, fg=C_MUTED, font=(FN_CN, 8))
        self.lbl_sub.pack(side="left", padx=(8, 0), pady=(4, 0))
        RoundButton(head, "关闭", self.destroy, width=52, height=22,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=7).pack(side="right", pady=(1, 0))

        tk.Frame(self, bg=C_BORDER, height=1).pack(fill="x", padx=18)
        self.body = tk.Frame(self, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=18, pady=(10, 12))

    def _clear_body(self):
        for child in self.body.winfo_children():
            child.destroy()
        self._scope_btns = {}
        self._kind_btns = {}
        self.btn_start = None
        self.ent_limit = None

    # -------------------------------------------------- 选择页

    def show_setup(self):
        self.phase = "setup"
        self._clear_body()
        self.lbl_title.config(text="复习 · 自定义" if self.app.custom_mode() else "复习")
        today_n = len(rv.collect_words(self.store, rv.SCOPE_TODAY, self.app.today_key()))
        total = self.app.total_recorded()
        stats = self.store.get("review") or {}
        asked = int(stats.get("questions", 0) or 0)
        right = int(stats.get("correct", 0) or 0)
        sub = f"今日 {today_n} 个 · 累计 {total} 个"
        if asked:
            sub += f" · 已复习 {asked} 题（正确率 {round(right * 100 / asked)}%）"
        self.lbl_sub.config(text=sub)

        b = self.body
        tk.Label(b, text="复习范围", bg=C_BG, fg=C_FAINT, font=(FN_CN, 8)).pack(anchor="w")
        row = tk.Frame(b, bg=C_BG)
        row.pack(fill="x", pady=(4, 0))
        self._scope_btns = {}
        for code, name in rv.SCOPE_NAMES:
            n = today_n if code == rv.SCOPE_TODAY else total
            btn = RoundButton(row, f"{name} {n}", lambda c=code: self.set_scope(c),
                              width=88, height=24, fill=C_BG_ALT, fill_hover=C_HOVER,
                              fg=C_TEXT, font=(FN_CN, 8), bg=C_BG, radius=7)
            btn.pack(side="left", padx=(0, 6))
            self._scope_btns[code] = btn

        self.ent_limit = tk.Entry(row, bd=0, relief="flat", bg=C_BG_ALT, fg=C_TEXT,
                                  insertbackground=C_TEXT, font=(FN_CN, 9), width=4,
                                  justify="center", highlightthickness=1,
                                  highlightbackground=C_BORDER, highlightcolor=C_ACCENT,
                                  selectbackground=C_ACCENT, selectforeground=C_ON_ACCENT,
                                  disabledbackground=C_BG_ALT, disabledforeground=C_FAINT)
        self.ent_limit.insert(0, str(min(20, max(1, total or 1))))
        self.ent_limit.pack(side="left", ipady=3)
        self.ent_limit.bind("<KeyRelease>", lambda e: self._refresh_setup())
        tk.Label(b, text="", bg=C_BG).pack(pady=(0, 2))

        tk.Label(b, text="题型（可多选）", bg=C_BG, fg=C_FAINT,
                 font=(FN_CN, 8)).pack(anchor="w", pady=(8, 0))
        row2 = tk.Frame(b, bg=C_BG)
        row2.pack(fill="x", pady=(4, 0))
        self._kind_btns = {}
        for code, name in rv.KIND_NAMES:
            btn = RoundButton(row2, name, lambda c=code: self.toggle_kind(c),
                              width=96, height=24, fill=C_BG_ALT, fill_hover=C_HOVER,
                              fg=C_TEXT, font=(FN_CN, 8), bg=C_BG, radius=7)
            btn.pack(side="left", padx=(0, 6))
            self._kind_btns[code] = btn

        self.lbl_tip = tk.Label(b, text="", bg=C_BG, fg=C_FAINT, font=(FN_CN, 7),
                                anchor="w", justify="left", wraplength=420)
        self.lbl_tip.pack(fill="x", pady=(10, 0))

        self.btn_start = RoundButton(b, "开始复习", self.start_review, height=30,
                                     fill=C_ACCENT, fill_hover=C_ACCENT_HOVER,
                                     fg=C_ON_ACCENT, font=(FN_CN, 9, "bold"),
                                     bg=C_BG, radius=8)
        self.btn_start.pack(fill="x", pady=(16, 0))
        tk.Label(b, text="题目顺序随机 · 只考已记下的单词 · 复习次数不限",
                 bg=C_BG, fg=C_FAINT, font=(FN_CN, 7)).pack(pady=(6, 0))

        self._refresh_setup()

    def _refresh_setup(self):
        if self.btn_start is None or not self.btn_start.winfo_exists():
            return                        # 已经离开选择页
        for code, btn in self._scope_btns.items():
            if not btn.winfo_exists():
                continue
            active = code == self.scope
            btn.set_style(C_ACCENT if active else C_BG_ALT,
                          C_ON_ACCENT if active else C_TEXT,
                          C_ACCENT_HOVER if active else C_HOVER)
        for code, btn in self._kind_btns.items():
            if not btn.winfo_exists():
                continue
            active = code in self.kinds
            btn.set_style(C_ACCENT if active else C_BG_ALT,
                          C_ON_ACCENT if active else C_TEXT,
                          C_ACCENT_HOVER if active else C_HOVER)
        if self.ent_limit is not None and self.ent_limit.winfo_exists():
            if self.scope == rv.SCOPE_RANDOM:
                self.ent_limit.config(state="normal", disabledbackground=C_BG_ALT)
            else:
                self.ent_limit.config(state="disabled", disabledbackground=C_BG_ALT,
                                      disabledforeground=C_FAINT)

        total = self.app.total_recorded()
        n = self._question_count()
        self.btn_start.set_text(f"开始复习（{n} 题）")
        self.btn_start.set_enabled(n > 0)
        if total == 0:
            self.lbl_tip.config(text="还没有记下任何单词，先在主窗口记几个再来复习。")
        elif self.scope == rv.SCOPE_RANDOM:
            self.lbl_tip.config(text=f"从累计 {total} 个已记下单词中随机抽 {n} 个，"
                                     f"每次抽取都不一样。")
        elif self.scope == rv.SCOPE_TODAY:
            self.lbl_tip.config(text="只复习今天记下的单词；想练以前的词，选「全部已记下」。")
        else:
            self.lbl_tip.config(text=f"覆盖此前所有记下的 {total} 个单词，新记的词会自动加进来。")

    def set_scope(self, code):
        self.scope = code
        self._refresh_setup()

    def toggle_kind(self, code):
        if code in self.kinds:
            if len(self.kinds) == 1:      # 至少留一种题型
                return
            self.kinds.discard(code)
        else:
            self.kinds.add(code)
        self._refresh_setup()

    def _limit(self):
        """随机抽取的数量；离开选择页后沿用上次的值。"""
        ent = getattr(self, "ent_limit", None)
        if ent is None or not ent.winfo_exists():
            return max(1, min(9999, self._limit_value))
        try:
            value = int(ent.get().strip())
        except (ValueError, tk.TclError):
            value = 20
        self._limit_value = max(1, min(9999, value))
        return self._limit_value

    def _question_count(self):
        total = self.app.total_recorded()
        if total == 0:
            return 0
        if self.scope == rv.SCOPE_TODAY:
            return len(rv.collect_words(self.store, rv.SCOPE_TODAY, self.app.today_key()))
        if self.scope == rv.SCOPE_RANDOM:
            return min(self._limit(), total)
        return total

    # -------------------------------------------------- 答题页

    def start_review(self):
        words = rv.collect_words(self.store, self.scope, self.app.today_key(),
                                 limit=self._limit())
        entries = [e for e in rv.build_entries(words, self.app.lookup)
                   if rv.clean_cn(e.get("cn"))]
        if not entries:
            self.lbl_tip.config(text="这个范围里还没有可复习的单词，换一个范围试试。")
            return
        self.questions = rv.build_questions(entries, list(self.kinds))
        self.index = 0
        self.correct = 0
        self.answered_count = 0
        self.first_total = len(self.questions)
        self.first_correct = 0
        self.mistakes = {}
        self.retry_queue = []
        self.retry_current = None
        self.retry_answered = 0
        self.retry_correct = 0
        self.phase = "main"
        self.show_session()

    def show_session(self):
        self._clear_body()
        if self.phase == "retry":
            self.lbl_title.config(text="错词重练")
            self.lbl_sub.config(text=f"{len(self.mistakes)} 个错词 · 每个连对 3 次")
        else:
            self.lbl_title.config(text="答题中")
            self.lbl_sub.config(text=f"共 {len(self.questions)} 题")
        b = self.body

        top = tk.Frame(b, bg=C_BG)
        top.pack(fill="x")
        self.lbl_q = tk.Label(top, text="", bg=C_BG, fg=C_TEXT, font=(FN_CN, 9, "bold"))
        self.lbl_q.pack(side="left")
        self.lbl_score = tk.Label(top, text="", bg=C_BG, fg=C_MUTED, font=(FN_CN, 8))
        self.lbl_score.pack(side="right")

        self.lbl_kind = tk.Label(b, text="", bg=C_BG, fg=C_ACCENT, font=(FN_CN, 8))
        self.lbl_kind.pack(anchor="w", pady=(6, 0))

        self.lbl_prompt = tk.Label(b, text="", bg=C_BG, fg=C_TEXT,
                                   font=(FN_CN, 15, "bold"), wraplength=410,
                                   justify="left", anchor="w")
        self.lbl_prompt.pack(fill="x", pady=(6, 0))

        self.lbl_hint = tk.Label(b, text="", bg=C_BG, fg=C_FAINT, font=(FN_CN, 8),
                                 anchor="w")
        self.lbl_hint.pack(fill="x", pady=(3, 0))

        box = tk.Frame(b, bg=C_BG_ALT, highlightthickness=1,
                       highlightbackground=C_BORDER, highlightcolor=C_ACCENT)
        box.pack(fill="x", pady=(10, 0))
        self.ent = tk.Entry(box, bd=0, relief="flat", bg=C_BG_ALT, fg=C_TEXT,
                            insertbackground=C_TEXT, font=(FN_CN, 13),
                            highlightthickness=0)
        self.ent.pack(fill="x", padx=10, ipady=5, pady=2)
        self.ent.bind("<Return>", lambda e: self.on_submit())

        self.lbl_feedback = tk.Label(b, text="", bg=C_BG, fg=C_MUTED, font=(FN_CN, 8),
                                     anchor="w", justify="left", wraplength=420)
        self.lbl_feedback.pack(fill="x", pady=(8, 0))

        row = tk.Frame(b, bg=C_BG)
        row.pack(fill="x", side="bottom")
        self.btn_submit = RoundButton(row, "提交", self.on_submit, height=30,
                                      fill=C_ACCENT, fill_hover=C_ACCENT_HOVER,
                                      fg=C_ON_ACCENT, font=(FN_CN, 9, "bold"),
                                      bg=C_BG, radius=8)
        self.btn_submit.pack(side="left", fill="x", expand=True)
        RoundButton(row, "结束本轮", self.show_result, width=70, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))

        self._render_question()

    def _current_question(self):
        if self.phase == "retry" and self.retry_current is not None:
            return self.retry_current["question"]
        if 0 <= self.index < len(self.questions):
            return self.questions[self.index]
        return None

    def _passed_count(self):
        return sum(1 for m in self.mistakes.values() if m.get("passed"))

    def _render_question(self):
        q = self._current_question()
        if q is None:
            return
        self.answered = False
        if self.phase == "retry":
            st = self.retry_current
            streak = int(st.get("streak", 0))
            self.lbl_q.config(text=f"错词重练 · 连续 {streak}/3")
            self.lbl_score.config(text=f"已通过 {self._passed_count()} / {len(self.mistakes)}")
            self.lbl_kind.config(text=f"{rv.KIND_LABEL.get(q.kind, '')} · 连对 3 次通过")
        else:
            self.lbl_q.config(text=f"第 {self.index + 1} / {len(self.questions)} 题")
            self.lbl_score.config(text=f"正确 {self.first_correct}")
            self.lbl_kind.config(text=rv.KIND_LABEL.get(q.kind, ""))
        if q.kind == rv.KIND_EN2CN:
            self.lbl_prompt.config(text=q.prompt, font=(FN_EN, 22, "bold"))
            self.ent.config(font=(FN_CN, 13))
        elif q.kind == rv.KIND_BLANK:
            self.lbl_prompt.config(text=q.prompt, font=("Consolas", 26, "bold"))
            self.ent.config(font=("Consolas", 14))
        else:
            self.lbl_prompt.config(text=q.prompt, font=(FN_CN, 14, "bold"))
            self.ent.config(font=("Consolas", 14))
        self.lbl_hint.config(text=q.hint)
        self.lbl_feedback.config(text="")
        self.ent.config(state="normal")
        self.ent.delete(0, "end")
        self.ent.focus_set()
        self.btn_submit.set_text("提交")

    def on_submit(self):
        q = self._current_question()
        if q is None:
            return
        if self.answered:
            self.next_question()
            return
        text = self.ent.get().strip()
        if not text:
            self.lbl_feedback.config(text="先写答案再提交，或点「结束本轮」", fg=C_MUTED)
            return
        ok = rv.check(q, text)
        self.answered = True
        self.answered_count += 1
        if self.phase == "retry":
            self._submit_retry(q, text, ok)
            return

        if ok:
            self.correct += 1
            self.first_correct += 1
            self.lbl_feedback.config(text="✓ 答对了", fg=C_SUCCESS)
        else:
            self._add_mistake(q)
            reason = rv.explain(q, text)
            self.lbl_feedback.config(
                text=f"✗ {reason}\n正确答案：{q.display_answer}", fg=C_WARN)
        self.lbl_score.config(text=f"正确 {self.first_correct}")
        self.ent.config(state="disabled")
        if self.index + 1 < len(self.questions):
            self.btn_submit.set_text("下一题")
        elif self.mistakes:
            self.btn_submit.set_text(f"错词重练（{len(self.mistakes)}）")
        else:
            self.btn_submit.set_text("看结果")

    def _submit_retry(self, q, text, ok):
        st = self.retry_current
        if ok:
            self.correct += 1
            self.retry_correct += 1
            st["streak"] = int(st.get("streak", 0)) + 1
            if st["streak"] >= 3:
                st["passed"] = True
                self.lbl_feedback.config(
                    text=f"✓ 连续 3 次正确，通过！\n{q.display_answer}", fg=C_SUCCESS)
            else:
                left = 3 - st["streak"]
                self.lbl_feedback.config(
                    text=f"✓ 正确 · 连续 {st['streak']}/3\n"
                         f"再连续答对 {left} 次即可通过", fg=C_SUCCESS)
        else:
            st["streak"] = 0
            st["wrong"] = int(st.get("wrong", 0)) + 1
            reason = rv.explain(q, text)
            self.lbl_feedback.config(
                text=f"✗ {reason}\n正确答案：{q.display_answer}\n"
                     "连续正确已清零，重新连续答对 3 次才算通过", fg=C_WARN)
        self.lbl_q.config(text=f"错词重练 · 连续 {st['streak']}/3")
        self.lbl_score.config(text=f"已通过 {self._passed_count()} / {len(self.mistakes)}")
        self.ent.config(state="disabled")
        self.btn_submit.set_text("继续")

    def next_question(self):
        if self.phase == "retry":
            self._advance_retry()
            return
        self.index += 1
        if self.index >= len(self.questions):
            self._finish_main()
            return
        self._render_question()

    def _finish_main(self):
        if self.mistakes:
            self.show_retry_intro()
        else:
            self.show_result()

    def _add_mistake(self, q):
        key = str(q.word).lower()
        item = self.mistakes.get(key)
        if item is not None:
            item["streak"] = 0
            item["wrong"] = int(item.get("wrong", 0)) + 1
            return
        entry = self.app.lookup(q.word)
        if not entry:
            return
        self.mistakes[key] = {
            "word": q.word,
            "entry": entry,
            "question": rv.make_question(entry, q.kind),
            "streak": 0,
            "wrong": 1,
            "passed": False,
        }

    # -------------------------------------------------- 错词重练

    def show_retry_intro(self):
        self.phase = "intro"
        self._clear_body()
        self.lbl_title.config(text="首轮完成")
        self.lbl_sub.config(text=f"首轮 {self.first_correct} / {len(self.questions)} 正确")
        pending = [m for m in self.mistakes.values() if not m.get("passed")]
        b = self.body
        tk.Label(b, text=f"{len(pending)} 个错词需要重练", bg=C_BG, fg=C_TEXT,
                 font=(FN_CN, 15, "bold")).pack(anchor="w", pady=(2, 2))
        tk.Label(b, text="规则：每个错词连续答对 3 次才算通过；"
                         "中途答错一次，连续计数清零，重新累计 3 次。",
                 bg=C_BG, fg=C_MUTED, font=(FN_CN, 9), anchor="w", justify="left",
                 wraplength=420).pack(fill="x", pady=(2, 8))

        box = tk.Frame(b, bg=C_BG_ALT)
        box.pack(fill="x")
        shown = pending[:12]
        for item in shown:
            line = tk.Frame(box, bg=C_BG_ALT)
            line.pack(fill="x", padx=10, pady=2)
            tk.Label(line, text=item["word"], bg=C_BG_ALT, fg=C_WARN,
                     font=("Consolas", 10, "bold"), anchor="w").pack(side="left")
            tk.Label(line, text=f"首轮答错 {item['wrong']} 次", bg=C_BG_ALT,
                     fg=C_FAINT, font=(FN_CN, 8)).pack(side="right")
        if len(pending) > len(shown):
            tk.Label(box, text=f"…共 {len(pending)} 个", bg=C_BG_ALT, fg=C_FAINT,
                     font=(FN_CN, 8)).pack(anchor="w", padx=10, pady=(4, 6))

        tk.Frame(b, bg=C_BG).pack(fill="both", expand=True)
        row = tk.Frame(b, bg=C_BG)
        row.pack(fill="x", side="bottom", pady=(10, 0))
        RoundButton(row, f"开始错词重练（{len(pending)} 个）", self.start_retry,
                    height=30, fill=C_ACCENT, fill_hover=C_ACCENT_HOVER,
                    fg=C_ON_ACCENT, font=(FN_CN, 9, "bold"), bg=C_BG,
                    radius=8).pack(side="left", fill="x", expand=True)
        RoundButton(row, "结束本轮", self.show_result, width=74, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))

    def start_retry(self):
        pending = [m for m in self.mistakes.values() if not m.get("passed")]
        if not pending:
            self.show_result()
            return
        for item in pending:
            item["streak"] = 0          # 重练从 0 开始累计
        random.shuffle(pending)
        self.phase = "retry"
        self.retry_queue = pending
        self.retry_current = self.retry_queue.pop(0)
        self.show_session()

    def _advance_retry(self):
        st = self.retry_current
        if st is not None and not st.get("passed"):
            self.retry_queue.append(st)
        if not self.retry_queue:
            self.show_result()
            return
        self.retry_current = self.retry_queue.pop(0)
        self._render_question()

    # -------------------------------------------------- 结果页

    def show_result(self):
        total = len(self.questions)
        if not total:
            return
        done = self.answered_count
        rate = round(self.correct * 100 / done) if done else 0
        pending = [m for m in self.mistakes.values() if not m.get("passed")]
        passed = len(self.mistakes) - len(pending)

        stats = self.store.setdefault("review", {})
        stats["sessions"] = int(stats.get("sessions", 0) or 0) + 1
        stats["questions"] = int(stats.get("questions", 0) or 0) + done
        stats["correct"] = int(stats.get("correct", 0) or 0) + self.correct
        stats["last"] = self.app.today_key()
        try:
            self.app.save()
        except Exception:
            pass

        self.phase = "result"
        self._clear_body()
        self.lbl_title.config(text="本轮结果")
        self.lbl_sub.config(text=f"共作答 {done} 题")

        b = self.body
        tk.Frame(b, bg=C_BG, height=0).pack(fill="both", expand=True)
        tk.Label(b, text=f"{rate}%", bg=C_BG, fg=C_SUCCESS if rate >= 60 else C_ACCENT,
                 font=(FN_CN, 30, "bold")).pack()
        tk.Label(b, text=f"答对 {self.correct} 题 · 答错 {done - self.correct} 题",
                 bg=C_BG, fg=C_TEXT, font=(FN_CN, 10)).pack(pady=(2, 0))
        tk.Label(b, text=f"首轮 {self.first_correct} / {total} 正确",
                 bg=C_BG, fg=C_MUTED, font=(FN_CN, 8)).pack(pady=(3, 0))

        if self.mistakes:
            if pending:
                text = (f"{passed} / {len(self.mistakes)} 个错词已连续答对 3 次，"
                        f"还有 {len(pending)} 个未通过")
                color = C_WARN
            else:
                text = f"{len(self.mistakes)} 个错词全部连续答对 3 次，通过"
                color = C_SUCCESS
            tk.Label(b, text=text, bg=C_BG, fg=color, font=(FN_CN, 9),
                     wraplength=420, justify="left").pack(pady=(8, 0))

        if self.index < total:
            tk.Label(b, text=f"提前结束：首轮完成 {min(self.index + 1, total)} / {total} 题",
                     bg=C_BG, fg=C_MUTED, font=(FN_CN, 8)).pack(pady=(3, 0))
        tk.Frame(b, bg=C_BG, height=0).pack(fill="both", expand=True)

        row = tk.Frame(b, bg=C_BG)
        row.pack(fill="x", side="bottom")
        RoundButton(row, "再来一轮", self.start_review, height=30,
                    fill=C_ACCENT, fill_hover=C_ACCENT_HOVER, fg=C_ON_ACCENT,
                    font=(FN_CN, 9, "bold"), bg=C_BG, radius=8).pack(
            side="left", fill="x", expand=True)
        RoundButton(row, "换范围", self.show_setup, width=74, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))
        RoundButton(row, "关闭", self.destroy, width=58, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))

        tk.Label(b, text="再来一轮会重新洗牌，错词连对计数也会重置",
                 bg=C_BG, fg=C_FAINT, font=(FN_CN, 7)).pack(side="bottom", pady=(0, 6))


class ChoiceOverlay(tk.Frame):
    """窗内模态选择面板（学科门类 / 子类）。

    之前用独立 Toplevel 做弹窗：主窗是 overrideredirect 的置顶窗，弹窗偶尔
    会被压在下面不显示，还会抢焦点导致卡顿。改成在主窗内部铺一层选择面板，
    不新建系统窗口，显示稳定、切换即时，滚动也顺滑。
    """

    ROW_H = 27

    def __init__(self, host, title, items, current, on_pick, hint="", below_header=0,
                 owner=None):
        super().__init__(host, bg=C_PANEL, highlightthickness=1,
                         highlightbackground=C_BORDER, highlightcolor=C_BORDER)
        self.host = host
        self.owner = owner or host
        self._on_pick = on_pick
        self._items = list(items)
        self._current = current
        self._rows = []
        self._entry = None

        head = tk.Frame(self, bg=C_PANEL)
        head.pack(fill="x", padx=10, pady=(8, 0))
        tk.Label(head, text=title, bg=C_PANEL, fg=C_TEXT, font=(FN_CN, 9, "bold"),
                 anchor="w").pack(side="left")
        tk.Label(head, text=f"{len(self._items)} 项", bg=C_PANEL, fg=C_FAINT,
                 font=(FN_CN, 7)).pack(side="right", pady=(2, 0))
        if hint:
            tk.Label(self, text=hint, bg=C_PANEL, fg=C_FAINT, font=(FN_CN, 7),
                     anchor="w", justify="left", wraplength=240).pack(
                fill="x", padx=10, pady=(1, 0))

        if len(self._items) > 9:
            box = tk.Frame(self, bg=C_BG_ALT, highlightthickness=1,
                           highlightbackground=C_BORDER, highlightcolor=C_ACCENT)
            box.pack(fill="x", padx=10, pady=(6, 2))
            tk.Label(box, text="筛选", bg=C_BG_ALT, fg=C_FAINT, font=(FN_CN, 7)).pack(
                side="left", padx=(6, 4))
            self._entry = tk.Entry(box, bd=0, relief="flat", bg=C_BG_ALT, fg=C_TEXT,
                                   insertbackground=C_TEXT, font=(FN_CN, 8),
                                   highlightthickness=0)
            self._entry.pack(side="left", fill="x", expand=True, ipady=2, pady=2)
            self._entry.bind("<KeyRelease>", lambda e: self._fill(self._entry.get().strip()))
            self._entry.bind("<Escape>", lambda e: self.close())
            self._entry.bind("<Return>", lambda e: self._pick_first())

        foot = tk.Frame(self, bg=C_PANEL)
        foot.pack(fill="x", padx=10, pady=(6, 8), side="bottom")
        RoundButton(foot, "取消", self.close, width=54, height=22,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_PANEL, radius=7).pack(side="right")
        tk.Label(foot, text="Esc 关闭", bg=C_PANEL, fg=C_FAINT,
                 font=(FN_CN, 7)).pack(side="left", pady=(4, 0))

        wrap = tk.Frame(self, bg=C_PANEL)
        wrap.pack(fill="both", expand=True, padx=(10, 4), pady=(4, 0))
        self.canvas = tk.Canvas(wrap, bg=C_PANEL, highlightthickness=0, bd=0)
        self.vsb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview,
                                bg=C_BG_ALT, troughcolor=C_PANEL, activebackground=C_HOVER,
                                highlightthickness=0, bd=0, elementborderwidth=0, width=8)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y", padx=(3, 0))
        self.inner = tk.Frame(self.canvas, bg=C_PANEL)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw", tags="inner")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            "inner", width=e.width))
        self.canvas.bind("<MouseWheel>", self._on_wheel)

        self._fill("")
        # 铺满整个卡片；负高度在不同父容器尺寸下偶尔算不出有效几何，
        # 这里直接用 relwidth/relheight=1，顶部用留白让出标题栏位置。
        # 让出标题栏高度；place 的几何要等一次空闲处理才生效，这里显式刷新
        # 让出标题栏高度，铺满其余区域
        self.place(x=0, y=below_header, relwidth=1, relheight=1, height=-below_header)
        self.lift()
        self.update_idletasks()
        self.bind("<Escape>", lambda e: self.close())
        self.after(20, self._focus)

    # -------------------------------------------------- 内部

    def _focus(self):
        try:
            if self._entry is not None:
                self._entry.focus_set()
            else:
                self.focus_set()
        except tk.TclError:
            pass

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _fill(self, keyword):
        for child in self.inner.winfo_children():
            child.destroy()
        self._rows = []
        key = keyword.lower()
        shown = 0
        for code, name, count in self._items:
            if key and key not in name.lower() and key not in str(code).lower():
                continue
            shown += 1
            active = code == self._current
            base = C_HOVER if active else C_PANEL
            row = tk.Frame(self.inner, bg=base, cursor="hand2")
            row.pack(fill="x")
            mark = tk.Label(row, text="●" if active else "○", bg=base,
                            fg=C_ACCENT if active else C_FAINT, font=(FN_CN, 6))
            mark.pack(side="left", padx=(4, 4), pady=4)
            lab = tk.Label(row, text=name, bg=base, fg=C_ACCENT if active else C_TEXT,
                           font=(FN_CN, 8), anchor="w")
            lab.pack(side="left")
            cnt = tk.Label(row, text=f"{count:,}", bg=base, fg=C_FAINT, font=(FN_EN, 7))
            cnt.pack(side="right", padx=(6, 6))
            for widget in (row, mark, lab, cnt):
                widget.bind("<Enter>", lambda e, r=row, b=base: self._hover(r, b, True))
                widget.bind("<Leave>", lambda e, r=row, b=base: self._hover(r, b, False))
                widget.bind("<Button-1>", lambda e, c=code: self._choose(c))
                widget.bind("<MouseWheel>", self._on_wheel)
            self._rows.append((code, row))
        if not shown:
            tk.Label(self.inner, text="没有匹配的选项", bg=C_PANEL, fg=C_FAINT,
                     font=(FN_CN, 8)).pack(anchor="w", padx=6, pady=8)
        self.canvas.yview_moveto(0)

    def _hover(self, row, base, inside):
        bg = C_HOVER if inside else base
        row.configure(bg=bg)
        for child in row.winfo_children():
            child.configure(bg=bg)

    def _pick_first(self):
        if self._rows:
            self._choose(self._rows[0][0])

    def _choose(self, code):
        callback = self._on_pick
        self.close()
        callback(code)

    def close(self):
        if getattr(self.owner, "_modal", None) is self:
            self.owner._modal = None
        try:
            self.destroy()
        except tk.TclError:
            pass


class CustomWindow(tk.Toplevel):
    """自定义词库管理：导入 Excel、查看/删除单词、切换词库模式。"""

    WIDTH, HEIGHT = 620, 660

    def __init__(self, app, hint=""):
        super().__init__(app)
        self.app = app
        self.withdraw()
        self.title("自定义词库 · WordDeck")
        self.configure(bg=C_BG)
        self.minsize(500, 480)
        self.attributes("-alpha", 1.0)

        self.store = app.custom
        self._busy = False
        self._hint = hint
        self._queue = queue.Queue()
        self._clear_ready = 0.0
        self._import_info = None

        self._build_shell()
        self.show_list()

        left, top, right, bottom = app.work_area()
        w, h = self.WIDTH, self.HEIGHT
        h = min(h, max(460, bottom - top - 90))
        ax, ay, _aw, ah = app._bounds()
        x = min(max(left + 20, ax - w - 16), right - w - 40)
        y = min(max(top + 20, ay + ah - h), bottom - h - 40)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(20, self._show)

    # -------------------------------------------------- 外壳

    def _show(self):
        self.deiconify()
        self.attributes("-alpha", 1.0)
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()

    def _build_shell(self):
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=22, pady=(18, 6))
        self.lbl_title = tk.Label(head, text="自定义词库", bg=C_BG, fg=C_TEXT,
                                  font=(FN_CN, 15, "bold"))
        self.lbl_title.pack(side="left")
        self.lbl_sub = tk.Label(head, text="", bg=C_BG, fg=C_MUTED, font=(FN_CN, 9))
        self.lbl_sub.pack(side="left", padx=(8, 0), pady=(5, 0))
        RoundButton(head, "关闭", self.destroy, width=52, height=22,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=7).pack(side="right", pady=(2, 0))

        tk.Frame(self, bg=C_BORDER, height=1).pack(fill="x", padx=22)
        self.body = tk.Frame(self, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=22, pady=(12, 14))

    def _clear(self):
        for child in self.body.winfo_children():
            child.destroy()
        self.btn_import = None
        self.btn_use = None
        self.btn_clear = None
        self.lbl_hint = None
        self.lbl_goal = None

    def set_hint(self, text):
        self._hint = text
        if getattr(self, "lbl_hint", None) is not None and self.lbl_hint.winfo_exists():
            self.lbl_hint.config(text=text)

    def refresh(self):
        if self._busy:
            return
        self.show_list()

    # -------------------------------------------------- 列表页

    def show_list(self):
        self._clear()
        self.lbl_title.config(text="自定义词库")
        words = self.store.get("words") or []
        recorded = self._custom_recorded()
        keys = {str(e.get("w", "")).lower() for e in words}
        done = len(keys & recorded)
        pending = len(keys - recorded)
        self.lbl_sub.config(text=f"共 {len(words)} 个 · 已背 {done} 个 · 待背 {pending} 个")

        b = self.body
        row = tk.Frame(b, bg=C_BG)
        row.pack(fill="x")
        tk.Label(row, text="每日目标", bg=C_BG, fg=C_MUTED,
                 font=(FN_CN, 8)).pack(side="left")
        RoundButton(row, "−", lambda: self.change_goal(-1), width=22, height=20,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 9),
                    bg=C_BG, radius=6).pack(side="left", padx=(8, 0))
        self.lbl_goal = tk.Label(row, text=str(self.store.get("goal") or 20), bg=C_BG,
                                 fg=C_TEXT, font=(FN_CN, 10, "bold"), width=3)
        self.lbl_goal.pack(side="left", padx=2)
        RoundButton(row, "+", lambda: self.change_goal(1), width=22, height=20,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 9),
                    bg=C_BG, radius=6).pack(side="left")
        tk.Label(row, text="个/天", bg=C_BG, fg=C_FAINT,
                 font=(FN_CN, 7)).pack(side="left", padx=(6, 0))
        mode = "自定义" if self.app.custom_mode() else "默认"
        tk.Label(row, text=f"当前背：{mode}词库", bg=C_BG,
                 fg=C_ACCENT if self.app.custom_mode() else C_MUTED,
                 font=(FN_CN, 8)).pack(side="right")

        tools = tk.Frame(b, bg=C_BG)
        tools.pack(fill="x", pady=(10, 0))
        self.btn_import = RoundButton(tools, "导入 Excel 词表", self.choose_file, height=28,
                                      fill=C_ACCENT, fill_hover=C_ACCENT_HOVER,
                                      fg=C_ON_ACCENT, font=(FN_CN, 9, "bold"),
                                      bg=C_BG, radius=8)
        self.btn_import.pack(side="left", fill="x", expand=True)
        label = "回到默认词库" if self.app.custom_mode() else "开始背这些词"
        self.btn_use = RoundButton(tools, label, self.toggle_mode, width=112, height=28,
                                   fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT,
                                   font=(FN_CN, 8), bg=C_BG, radius=8)
        self.btn_use.pack(side="left", padx=(6, 0))
        self.btn_clear = RoundButton(tools, "清空词库", self.clear_all, width=74, height=28,
                                     fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT,
                                     font=(FN_CN, 8), bg=C_BG, radius=8)
        self.btn_clear.pack(side="left", padx=(6, 0))

        hint = self._hint or ("表格只需一列单词，支持 .xlsx / .xlsm / .csv；"
                              "拼错或查不到的词会拦住整批导入。")
        self.lbl_hint = tk.Label(b, text=hint, bg=C_BG, fg=C_FAINT, font=(FN_CN, 8),
                                 anchor="w", justify="left", wraplength=560)
        self.lbl_hint.pack(fill="x", pady=(8, 8))

        wrap = tk.Frame(b, bg=C_BG)
        wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(wrap, bg=C_BG, highlightthickness=0, bd=0)
        self.vsb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview,
                                bg=C_BG_ALT, troughcolor=C_BG, activebackground=C_HOVER,
                                highlightthickness=0, bd=0, elementborderwidth=0, width=9)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=C_BG)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw", tags="inner")
        self.inner.bind("<Configure>", lambda e: self._sync_scroll())
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfigure("inner", width=e.width))

        if words:
            for entry in words:
                self._word_row(entry, recorded)
        else:
            tk.Label(self.inner, text="还没有单词\n导入一份 Excel 就能开始背自己的词",
                     bg=C_BG, fg=C_FAINT, font=(FN_CN, 9), justify="left").pack(
                anchor="w", pady=24, padx=4)
        self._bind_wheel(self.inner)
        self._bind_wheel(self.canvas)
        self.after(30, self._sync_scroll)

    def _custom_recorded(self):
        out = set()
        for item in (self.store.get("days") or {}).values():
            if not isinstance(item, dict):
                continue
            for word in item.get("words") or []:
                key = str(word).strip().lower()
                if key:
                    out.add(key)
        return out

    def _word_row(self, entry, recorded):
        word = str(entry.get("w") or "")
        key = word.lower()
        done = key in recorded
        row = tk.Frame(self.inner, bg=C_BG_ALT)
        row.pack(fill="x", pady=2)

        left = tk.Frame(row, bg=C_BG_ALT, width=158)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        # 用等宽字体，避免 rn 连在一起被看成 m（mernber / member）
        name = tk.Label(left, text=word, bg=C_BG_ALT, fg=C_MUTED if done else C_TEXT,
                        font=("Consolas", 10, "bold"), anchor="w")
        name.pack(anchor="w", padx=(10, 4), pady=(5, 0))
        ipa = tk.Label(left, text=entry.get("ipa") or "", bg=C_BG_ALT, fg=C_ACCENT,
                       font=(FN_EN, 7), anchor="w")
        ipa.pack(anchor="w", padx=(10, 4))

        cn = (entry.get("cn") or "").strip()
        if len(cn) > 58:
            cn = cn[:57].rstrip("，,；;、 ") + "…"
        text = tk.Label(row, text=cn or "（暂无释义）", bg=C_BG_ALT,
                        fg=C_MUTED if cn else C_WARN, font=(FN_CN, 8), anchor="w",
                        justify="left", wraplength=330)
        text.pack(side="left", fill="x", expand=True, pady=5)

        if done:
            tk.Label(row, text="已背", bg=C_BG_ALT, fg=C_SUCCESS,
                     font=(FN_CN, 7)).pack(side="right", padx=(4, 2))
        delete = tk.Label(row, text="×", bg=C_BG_ALT, fg=C_FAINT, font=(FN_CN, 12),
                          cursor="hand2", padx=8)
        delete.pack(side="right", fill="y")
        delete.bind("<Enter>", lambda e: delete.configure(fg=C_WARN))
        delete.bind("<Leave>", lambda e: delete.configure(fg=C_FAINT))
        delete.bind("<Button-1>", lambda e, w=word: self.delete_word(w))
        self._bind_wheel(row)
        for child in row.winfo_children():
            self._bind_wheel(child)

    def _bind_wheel(self, widget):
        widget.bind("<MouseWheel>", self._on_wheel)
        for child in widget.winfo_children():
            self._bind_wheel(child)

    def _bind_scroll(self, widget, canvas):
        widget.bind("<MouseWheel>",
                    lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))
        for child in widget.winfo_children():
            self._bind_scroll(child, canvas)

    def _on_wheel(self, event):
        try:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except tk.TclError:
            pass

    def _sync_scroll(self):
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            need = self.inner.winfo_reqheight() > self.canvas.winfo_height() + 1
            if need and not self.vsb.winfo_ismapped():
                self.vsb.pack(side="right", fill="y", padx=(4, 0))
            elif not need and self.vsb.winfo_ismapped():
                self.vsb.pack_forget()
        except tk.TclError:
            pass

    # -------------------------------------------------- 操作

    def change_goal(self, delta):
        if self.app.custom_mode():
            self.app.change_goal(delta)
        else:
            self.store["goal"] = max(1, min(500, int(self.store.get("goal") or 20) + delta))
            self.app.save()
        self.refresh()

    def toggle_mode(self):
        if self._busy:
            return
        if self.app.custom_mode():
            self.app.set_lib_mode("default")
        elif not (self.store.get("words") or []):
            self.set_hint("先导入一份词表，才能切到自定义词库")
            return
        else:
            self.app.set_lib_mode("custom")
        self.refresh()

    def delete_word(self, word):
        if self._busy:
            return
        cl.remove_word(self.store, word)
        self.app.save()
        if self.app.custom_mode():
            self.app.pool, self.app.pool_pos, self.app._pool_sig = [], 0, None
            self.app.load_word(first=True)
            self.app.refresh_progress()
            if not (self.store.get("words") or []):
                self.app.set_lib_mode("default")
        self.refresh()

    def clear_all(self):
        if self._busy:
            return
        now = time.time()
        if now < self._clear_ready:
            cl.clear_store(self.store)
            self.app.save()
            self._clear_ready = 0.0
            if self.app.custom_mode():
                self.app.set_lib_mode("default")
            self.refresh()
            return
        self._clear_ready = now + 3
        self.btn_clear.set_text("再点一次确认")

        def restore():
            try:
                if self.btn_clear is not None and self.btn_clear.winfo_exists():
                    self.btn_clear.set_text("清空词库")
            except tk.TclError:
                pass
        self.after(3000, restore)

    # -------------------------------------------------- 导入

    def choose_file(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择单词表",
            filetypes=[("Excel 词表", "*.xlsx *.xlsm"), ("CSV / 文本", "*.csv *.txt"),
                       ("所有文件", "*.*")])
        if path:
            self.start_import(path)

    def start_import(self, path):
        if self._busy:
            return
        try:
            info = cl.read_word_file(path)
        except Exception as exc:
            self.show_message("读不了这个文件", str(exc))
            return
        self._hint = ""
        self._import_info = info
        self._busy = True
        self.show_progress(info)
        self._queue = queue.Queue()
        threading.Thread(target=self._worker, args=(info,), daemon=True).start()
        self.after(100, self._poll)

    def _worker(self, info):
        try:
            result = cl.validate_words(
                info["words"], self.store,
                progress=lambda done, total, word: self._queue.put(
                    ("progress", done, total, word)))
            self._queue.put(("done", result))
        except Exception as exc:
            self._queue.put(("error", str(exc)))

    def _poll(self):
        if not self.winfo_exists():
            return
        try:
            while True:
                item = self._queue.get_nowait()
                if item[0] == "progress":
                    self._show_progress(*item[1:])
                elif item[0] == "done":
                    self._finish_import(item[1])
                    return
                elif item[0] == "error":
                    self._busy = False
                    self.show_message("导入失败", item[1])
                    return
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def show_progress(self, info):
        self._clear()
        self.lbl_title.config(text="正在校验词表")
        self.lbl_sub.config(text=f"{info['source']} · {len(info['words'])} 个单词")
        b = self.body
        tk.Label(b, text="逐个核对拼写与释义", bg=C_BG, fg=C_TEXT,
                 font=(FN_CN, 11, "bold")).pack(anchor="w", pady=(6, 2))
        tk.Label(b, text="本地词库已有的直接用；没有的联网补全音标和释义。",
                 bg=C_BG, fg=C_MUTED, font=(FN_CN, 8)).pack(anchor="w")
        self.lbl_imp_word = tk.Label(b, text="…", bg=C_BG, fg=C_ACCENT,
                                     font=(FN_EN, 18, "bold"), anchor="w")
        self.lbl_imp_word.pack(fill="x", pady=(18, 2))
        self.lbl_imp_count = tk.Label(b, text=f"0 / {len(info['words'])}", bg=C_BG,
                                      fg=C_MUTED, font=(FN_CN, 8), anchor="w")
        self.lbl_imp_count.pack(fill="x")
        self.bar_imp = ProgressBar(b, bg=C_BG, height=7)
        self.bar_imp.pack(fill="x", pady=(8, 0))
        tk.Label(b, text="校验期间请不要关闭窗口", bg=C_BG, fg=C_FAINT,
                 font=(FN_CN, 7)).pack(anchor="w", pady=(14, 0))

    def _show_progress(self, done, total, word):
        try:
            self.lbl_imp_word.config(text=word or "…")
            self.lbl_imp_count.config(text=f"{done} / {total}")
            self.bar_imp.set(done / max(1, total))
        except (tk.TclError, AttributeError):
            pass

    def _finish_import(self, result):
        self._busy = False
        errors = result.get("errors") or []
        added = 0
        if not errors:
            added = cl.add_entries(self.store, result.get("entries") or [])
            self.app.save()
            if added:
                if not self.app.custom_mode():
                    self.app.set_lib_mode("custom")
                else:
                    self.app.pool, self.app.pool_pos, self.app._pool_sig = [], 0, None
                    self.app.load_word(first=True)
                    self.app.refresh_progress()
        self.show_result(result, added)

    def show_result(self, result, added):
        self._clear()
        errors = result.get("errors") or []
        duplicates = result.get("duplicates") or []
        online = int(result.get("online_added") or 0)
        if errors:
            self.lbl_title.config(text=f"发现 {len(errors)} 个问题，未导入")
            self.lbl_sub.config(text="整批都没有写入，改好表格后重新导入")
        else:
            self.lbl_title.config(text="导入完成")
            no_ipa = sum(1 for e in result.get("entries") or []
                         if e.get("src") == "online" and not e.get("ipa"))
            extra = f"（{no_ipa} 个暂无音标）" if no_ipa else ""
            self.lbl_sub.config(text=f"新增 {added} 个 · 已存在 {len(duplicates)} 个 · "
                                     f"联网补全 {online} 个{extra}")

        b = self.body
        if not errors:
            tk.Label(b, text="✓", bg=C_BG, fg=C_SUCCESS,
                     font=(FN_CN, 26, "bold")).pack(anchor="w", pady=(10, 0))
            total = len(self.store.get("words") or [])
            if self.app.custom_mode():
                tip = f"自定义词库现在有 {total} 个单词，主窗口正在使用它。"
            else:
                tip = f"自定义词库现在有 {total} 个单词，点「开始背这些词」即可切换。"
            tk.Label(b, text=tip, bg=C_BG, fg=C_TEXT, font=(FN_CN, 10), anchor="w",
                     justify="left", wraplength=550).pack(fill="x", pady=(4, 0))
            if duplicates:
                tk.Label(b, text=f"其中 {len(duplicates)} 个词本来就在词库里，已自动跳过。",
                         bg=C_BG, fg=C_MUTED, font=(FN_CN, 8), anchor="w").pack(
                    fill="x", pady=(4, 0))
        else:
            tk.Label(b, text="下面这些词没能通过校验，整批单词都没有写入。\n"
                             "按建议改好 Excel，再重新导入即可。",
                     bg=C_BG, fg=C_TEXT, font=(FN_CN, 9), anchor="w", justify="left",
                     wraplength=550).pack(fill="x", pady=(8, 6))

            rows_h = min(300, max(56, len(errors) * 50 + 8))
            wrap = tk.Frame(b, bg=C_BG_ALT)
            wrap.pack(fill="x", pady=(0, 4))
            canvas = tk.Canvas(wrap, bg=C_BG_ALT, highlightthickness=0, bd=0,
                               height=rows_h)
            vsb = tk.Scrollbar(wrap, orient="vertical", command=canvas.yview,
                               bg=C_BG, troughcolor=C_BG_ALT, activebackground=C_HOVER,
                               highlightthickness=0, bd=0, elementborderwidth=0, width=8)
            canvas.configure(yscrollcommand=vsb.set)
            canvas.pack(side="left", fill="both", expand=True)
            inner = tk.Frame(canvas, bg=C_BG_ALT)
            canvas.create_window((0, 0), window=inner, anchor="nw", tags="err")
            inner.bind("<Configure>", lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")))
            canvas.bind("<Configure>", lambda e: canvas.itemconfigure("err", width=e.width))
            for item in errors:
                self._error_row(inner, item)
            self._bind_scroll(inner, canvas)
            self._bind_scroll(canvas, canvas)

        tk.Frame(b, bg=C_BG).pack(fill="both", expand=True)
        foot = tk.Frame(b, bg=C_BG)
        foot.pack(fill="x", side="bottom", pady=(12, 0))
        RoundButton(foot, "重新导入", self.choose_file, height=30,
                    fill=C_ACCENT, fill_hover=C_ACCENT_HOVER, fg=C_ON_ACCENT,
                    font=(FN_CN, 9, "bold"), bg=C_BG, radius=8).pack(
            side="left", fill="x", expand=True)
        RoundButton(foot, "查看词库", self.show_list, width=86, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))
        RoundButton(foot, "关闭", self.destroy, width=62, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))

    def _error_row(self, parent, item):
        row = tk.Frame(parent, bg=C_BG_ALT)
        row.pack(fill="x", padx=12, pady=(6, 2))
        top = tk.Frame(row, bg=C_BG_ALT)
        top.pack(fill="x")
        word = str(item.get("word") or "")
        reason = str(item.get("reason") or "")
        tk.Label(top, text=word, bg=C_BG_ALT, fg=C_WARN,
                 font=("Consolas", 10, "bold"), anchor="w").pack(side="left")
        tk.Label(top, text=reason, bg=C_BG_ALT, fg=C_MUTED, font=(FN_CN, 8),
                 anchor="w").pack(side="left", padx=(10, 0))
        suggest = item.get("suggest") or []
        if suggest:
            parts = []
            for s in suggest[:3]:
                name = s.get("w") or ""
                cn = (s.get("cn") or "").strip()
                if len(cn) > 16:
                    cn = cn[:15] + "…"
                parts.append(f"{name}（{cn}）" if cn else name)
            tk.Label(row, text="建议：" + " / ".join(parts), bg=C_BG_ALT, fg=C_ACCENT,
                     font=(FN_CN, 8), anchor="w", justify="left",
                     wraplength=520).pack(fill="x", pady=(1, 0))
        tk.Frame(row, bg=C_BORDER, height=1).pack(fill="x", pady=(5, 0))

    def show_message(self, title, text):
        self._clear()
        self.lbl_title.config(text=title)
        self.lbl_sub.config(text="")
        b = self.body
        tk.Label(b, text=text, bg=C_BG, fg=C_MUTED, font=(FN_CN, 9), anchor="w",
                 justify="left", wraplength=550).pack(fill="x", pady=(10, 0))
        foot = tk.Frame(b, bg=C_BG)
        foot.pack(fill="x", side="bottom")
        RoundButton(foot, "重新选择文件", self.choose_file, height=30,
                    fill=C_ACCENT, fill_hover=C_ACCENT_HOVER, fg=C_ON_ACCENT,
                    font=(FN_CN, 9, "bold"), bg=C_BG, radius=8).pack(
            side="left", fill="x", expand=True)
        RoundButton(foot, "返回词库", self.show_list, width=86, height=30,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="left", padx=(6, 0))


# ---------------------------------------------------------------- 词典窗口

class DictionaryWindow(tk.Toplevel):
    """词典查询：搜索、查看词条、加入学习词库、导入词表。"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self._selected = None
        self._search_job = None
        self._rows = []
        self.f_cat1 = "all"
        self.f_cat2 = "all"
        self.f_lv = "all"
        self.lv_btns = {}

        self.title("词典 · WordDeck")
        self.configure(bg=C_BG)
        self.withdraw()
        self.minsize(440, 460)
        self.attributes("-alpha", 1.0)

        self._build()

        # 先按内容算出需要的高度，再定位，避免底部按钮被切掉
        self.update_idletasks()
        left, top, right, bottom = app.work_area()
        width = 520
        height = max(600, self.winfo_reqheight() + 4)
        height = min(height, max(420, bottom - top - 92))
        ax, ay, _aw, ah = app._bounds()
        margin = 44                       # 带标题栏的窗口，底部要多留出装饰高度
        x = min(max(left + 16, ax - width - 12), right - width - margin)
        y = min(max(top + 16, ay + ah - height), bottom - height - margin)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.bind("<Escape>", self._on_escape)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Configure>", self._on_resize)
        self.after(20, self._show)

    # -------------------------------------------------- 布局

    def _show(self):
        self.deiconify()
        self.attributes("-alpha", 1.0)
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()
        self.ent_search.focus_set()

    def _build(self):
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=18, pady=(16, 4))
        tk.Label(head, text="词典", bg=C_BG, fg=C_TEXT,
                 font=(FN_CN, 14, "bold")).pack(side="left")
        self.lbl_count = tk.Label(head, text=f"{dic.total()} 条词条", bg=C_BG, fg=C_MUTED,
                                  font=(FN_CN, 9))
        self.lbl_count.pack(side="left", padx=(10, 0), pady=(5, 0))
        RoundButton(head, "导入词表", self.on_import, width=78, height=24,
                    fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_TEXT, font=(FN_CN, 8),
                    bg=C_BG, radius=8).pack(side="right", pady=(1, 0))

        # 搜索框
        box = tk.Frame(self, bg=C_BG_ALT, highlightthickness=1,
                       highlightbackground=C_BORDER, highlightcolor=C_ACCENT)
        box.pack(fill="x", padx=18, pady=(8, 8))
        tk.Label(box, text="🔍", bg=C_BG_ALT, fg=C_MUTED,
                 font=(FN_CN, 9)).pack(side="left", padx=(8, 4))
        self.ent_search = tk.Entry(box, bd=0, relief="flat", bg=C_BG_ALT, fg=C_TEXT,
                                   insertbackground=C_TEXT, font=(FN_CN, 10),
                                   highlightthickness=0)
        self.ent_search.pack(side="left", fill="x", expand=True, ipady=5, pady=3)
        self.ent_search.bind("<KeyRelease>", self._on_key)
        self.ent_search.bind("<Return>", self._on_enter)

        # 学科 / 难度筛选
        self._build_filters()

        # 底部详情
        det = tk.Frame(self, bg=C_BG_ALT)
        det.pack(fill="x", side="bottom", padx=18, pady=(8, 12))
        self.lbl_d_word = tk.Label(det, text="输入英文或中文开始查询", bg=C_BG_ALT, fg=C_TEXT,
                                   font=(FN_EN, 13, "bold"), anchor="w")
        self.lbl_d_word.pack(fill="x", padx=12, pady=(10, 0))
        self.lbl_d_ipa = tk.Label(det, text="", bg=C_BG_ALT, fg=C_ACCENT,
                                  font=(FN_EN, 9), anchor="w")
        self.lbl_d_ipa.pack(fill="x", padx=12, pady=(1, 0))
        self.lbl_d_cn = tk.Label(det, text="", bg=C_BG_ALT, fg=C_MUTED, font=(FN_CN, 9),
                                 anchor="w", justify="left", wraplength=440)
        self.lbl_d_cn.pack(fill="x", padx=12, pady=(5, 0))

        row = tk.Frame(det, bg=C_BG_ALT)
        row.pack(fill="x", padx=12, pady=(8, 10))
        self.btn_add = RoundButton(row, "加入学习词库", self.on_add, width=104, height=26,
                                   fill=C_ACCENT, fill_hover=C_ACCENT_HOVER,
                                   fg=C_ON_ACCENT, font=(FN_CN, 8, "bold"),
                                   bg=C_BG_ALT, radius=8)
        self.btn_add.pack(side="left")
        self.btn_add.set_enabled(False)
        self.lbl_status = tk.Label(row, text="", bg=C_BG_ALT, fg=C_MUTED,
                                   font=(FN_CN, 8), anchor="w", justify="left",
                                   wraplength=300)
        self.lbl_status.pack(side="left", padx=(10, 0))

        tk.Label(self, text="中英文均可查询 · 支持导入 .txt / .csv / .json 词表 · Esc 关闭",
                 bg=C_BG, fg=C_FAINT, font=(FN_CN, 7)).pack(side="bottom", pady=(0, 6))

        # 结果列表
        wrap = tk.Frame(self, bg=C_BG)
        wrap.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 4))
        self.canvas = tk.Canvas(wrap, bg=C_BG, highlightthickness=0, bd=0)
        vsb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview,
                           bg=C_BG_ALT, troughcolor=C_BG, activebackground=C_HOVER,
                           highlightthickness=0, bd=0, elementborderwidth=0, width=9)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y", padx=(6, 0))
        self.inner = tk.Frame(self.canvas, bg=C_BG)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw", tags="inner")
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfigure("inner", width=e.width))
        self._run_search()

    # -------------------------------------------------- 交互

    def _build_filters(self):
        row = tk.Frame(self, bg=C_BG)
        row.pack(fill="x", padx=18, pady=(0, 4))
        tk.Label(row, text="学科", bg=C_BG, fg=C_FAINT, font=(FN_CN, 7),
                 width=3, anchor="w").pack(side="left")
        self.btn_cat1 = RoundButton(row, "全部门类", lambda: self.open_cat_menu(1),
                                    width=84, height=20, fill=C_BG_ALT, fill_hover=C_HOVER,
                                    fg=C_TEXT, font=(FN_CN, 7), bg=C_BG, radius=6)
        self.btn_cat1.pack(side="left", padx=(0, 4))
        self.btn_cat2 = RoundButton(row, "全部", lambda: self.open_cat_menu(2),
                                    width=70, height=20, fill=C_BG_ALT, fill_hover=C_HOVER,
                                    fg=C_TEXT, font=(FN_CN, 7), bg=C_BG, radius=6)
        self.btn_cat2.pack(side="left")

        row2 = tk.Frame(self, bg=C_BG)
        row2.pack(fill="x", padx=18, pady=(0, 8))
        tk.Label(row2, text="难度", bg=C_BG, fg=C_FAINT, font=(FN_CN, 7),
                 width=3, anchor="w").pack(side="left")
        chips2 = tk.Frame(row2, bg=C_BG)
        chips2.pack(side="left")
        for value, name in [("all", "全部"), (1, "简单"), (2, "困难"), (3, "终极"), (0, "待确认")]:
            btn = RoundButton(chips2, name, lambda v=value: self.set_filter(lv=v), width=46,
                              height=20, fill=C_BG_ALT, fill_hover=C_HOVER, fg=C_MUTED,
                              font=(FN_CN, 7), bg=C_BG, radius=6)
            btn.pack(side="left", padx=(0, 3))
            self.lv_btns[value] = btn
        self._paint_filters()

    def open_cat_menu(self, level):
        """弹窗选择门类 / 子类；没有词的分类不列出。"""
        if getattr(self.app, "_modal", None) is not None:
            return
        st = dic.stats()
        if level == 1:
            items = [("all", "全部门类", st["total"])]
            for code, name in dic.CAT1_ORDER:
                n = st["by_cat1"].get(code, 0)
                if n:
                    items.append((code, name, n))
            self.app._modal = ChoiceOverlay(
                self, "选择学科门类", items, self.f_cat1,
                lambda c: self.set_filter(cat1=c),
                hint=f"词典共 {st['total']:,} 条，空分类已隐藏", owner=self.app)
        else:
            items = [("all", "全部子类", st["total"])]
            if self.f_cat1 == "all":
                for parent, subs in dic.CAT2_ORDER.items():
                    for code, name in subs:
                        n = st["by_cat2"].get(code, 0)
                        if n:
                            label = name if parent in ("general", "name", "pending") \
                                else f"{name} · {dic.CAT1_NAME.get(parent, parent)}"
                            items.append((code, label, n))
            else:
                for code, name in dic.CAT2_ORDER.get(self.f_cat1, []):
                    n = st["by_cat2"].get(code, 0)
                    if n:
                        items.append((code, name, n))
            title = "选择子类" if self.f_cat1 == "all" else \
                f"选择子类 · {dic.CAT1_NAME.get(self.f_cat1, '')}"
            self.app._modal = ChoiceOverlay(
                self, title, items, self.f_cat2,
                lambda c: self.set_filter(cat2=c), owner=self.app)

    def _paint_filters(self):
        for value, btn in self.lv_btns.items():
            active = value == self.f_lv
            btn.set_style(C_ACCENT if active else C_BG_ALT,
                          C_ON_ACCENT if active else C_MUTED,
                          C_ACCENT_HOVER if active else C_HOVER)
        self.btn_cat1.set_text(dic.CAT1_NAME.get(self.f_cat1, "全部门类"))
        self.btn_cat1.set_style(C_ACCENT if self.f_cat1 != "all" else C_BG_ALT,
                                C_ON_ACCENT if self.f_cat1 != "all" else C_TEXT,
                                C_ACCENT_HOVER if self.f_cat1 != "all" else C_HOVER)
        self.btn_cat2.set_text(dic.CAT2_NAME.get(self.f_cat2, "全部"))
        self.btn_cat2.set_style(C_ACCENT if self.f_cat2 != "all" else C_BG_ALT,
                                C_ON_ACCENT if self.f_cat2 != "all" else C_TEXT,
                                C_ACCENT_HOVER if self.f_cat2 != "all" else C_HOVER)

    def set_filter(self, cat1=None, cat2=None, lv=None):
        if cat1 is not None:
            self.f_cat1 = cat1
            self.f_cat2 = "all"          # 换门类时重置子类
        if cat2 is not None:
            self.f_cat2 = cat2
        if lv is not None:
            self.f_lv = lv
        self._paint_filters()
        self._run_search()

    def _on_escape(self, _event=None):
        modal = getattr(self.app, "_modal", None)
        if modal is not None and modal.winfo_exists():
            modal.close()
            return "break"
        self.destroy()

    def _on_resize(self, event):
        if event.widget is not self:
            return
        wrap = max(200, self.winfo_width() - 190)
        try:
            self.lbl_d_cn.configure(wraplength=wrap)
            self.lbl_status.configure(wraplength=max(120, wrap - 120))
        except tk.TclError:
            pass

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _on_key(self, event):
        if event.keysym in ("Return", "Escape", "Up", "Down"):
            return
        if self._search_job:
            self.after_cancel(self._search_job)
        self._search_job = self.after(130, self._run_search)

    def _on_enter(self, _event=None):
        if self._rows:
            self._pick(self._rows[0][1], self._rows[0][0])

    def _run_search(self):
        keyword = self.ent_search.get().strip()
        chinese = dic.has_chinese(keyword)
        results = dic.search(keyword, cat1=self.f_cat1, cat2=self.f_cat2,
                             lv=self.f_lv, limit=60)
        self._render(results, empty_hint=not keyword, keyword=keyword)
        scope = []
        if self.f_cat1 != "all":
            scope.append(dic.CAT1_NAME.get(self.f_cat1, self.f_cat1))
        if self.f_cat2 != "all":
            scope.append(dic.CAT2_NAME.get(self.f_cat2, self.f_cat2))
        if self.f_lv != "all":
            scope.append(dic.LEVEL_NAME.get(self.f_lv, str(self.f_lv)))
        tail = ("· " + " / ".join(scope)) if scope else ""
        if keyword:
            prefix = "中文匹配" if chinese else "匹配"
            self.lbl_count.config(text=f"{prefix} {len(results)} 条 / 共 {dic.total()} 条 {tail}")
        else:
            self.lbl_count.config(text=f"共 {dic.total()} 条 {tail}")

    def _clear_detail(self):
        """当前选中的词不在新结果里时，清空底部详情，避免显示上一个词。"""
        self._selected = None
        self.btn_add.set_enabled(False)
        self.lbl_d_word.config(text="输入英文或中文开始查询")
        self.lbl_d_ipa.config(text="")
        self.lbl_d_cn.config(text="")
        self.lbl_status.config(text="")

    def _render(self, results, empty_hint=False, keyword=""):
        for child in self.inner.winfo_children():
            child.destroy()
        self._rows = []
        self.canvas.yview_moveto(0)
        if self._selected and not any(e.get("w") == self._selected.get("w") for e in results):
            self._clear_detail()

        if not results:
            if empty_hint:
                text = "输入英文或中文开始查询，例如 abandon / 放弃"
            elif dic.has_chinese(keyword):
                text = "没有找到包含该中文释义的词条，换个说法或放宽筛选"
            else:
                text = "没有找到匹配的词条，换个词根或放宽筛选"
            tk.Label(self.inner, text=text, bg=C_BG, fg=C_FAINT,
                     font=(FN_CN, 9)).pack(anchor="w", pady=14)
            return

        for entry in results:
            row = tk.Frame(self.inner, bg=C_BG, cursor="hand2")
            row.pack(fill="x", pady=1)
            top = tk.Frame(row, bg=C_BG)
            top.pack(fill="x", padx=2)
            word = tk.Label(top, text=entry["w"], bg=C_BG, fg=C_TEXT,
                            font=(FN_EN, 10, "bold"), anchor="w")
            word.pack(side="left")
            badge = (f'{dic.CAT2_NAME.get(entry.get("cat2"), "")} · '
                     f'{dic.LEVEL_NAME.get(int(entry.get("lv", 0) or 0), "待确认")}')
            tk.Label(top, text=badge, bg=C_BG, fg=C_FAINT,
                     font=(FN_CN, 7)).pack(side="right", padx=(0, 4))
            cn = tk.Label(row, text=(entry["cn"] or "—")[:70], bg=C_BG, fg=C_MUTED,
                          font=(FN_CN, 8), anchor="w", justify="left")
            cn.pack(fill="x", padx=2, pady=(0, 2))
            for widget in (row, top, word, cn):
                widget.bind("<Button-1>", lambda e, it=entry, f=row: self._pick(it, f))
            self._rows.append((row, entry))

    def _pick(self, entry, row_frame=None):
        if not entry:
            return
        self._selected = entry
        for frame, _item in self._rows:
            color = C_HOVER if frame is row_frame else C_BG
            frame.configure(bg=color)
            for child in frame.winfo_children():
                child.configure(bg=color)
                for sub in child.winfo_children():
                    if isinstance(sub, tk.Label):
                        sub.configure(bg=color)
        self.lbl_d_word.config(text=entry["w"])
        self.lbl_d_ipa.config(text=entry.get("ipa", "") or "—")
        self.lbl_d_cn.config(text=entry.get("cn", "") or "（无释义）")
        self.btn_add.set_enabled(True)
        cat1 = entry.get("cat1", "general")
        cat2 = entry.get("cat2", "gen")
        lv = int(entry.get("lv", 0) or 0)
        tag = entry.get("tag", "") or "未标注考纲"
        note = entry.get("note", "")
        path = f"{dic.CAT1_NAME.get(cat1, cat1)} / {dic.CAT2_NAME.get(cat2, cat2)}"
        self.lbl_status.config(
            text=f"{path} · {dic.LEVEL_NAME.get(lv, '待确认')} · {tag}"
                 + (f" · {note}" if note else ""), fg=C_MUTED)

    def on_add(self):
        if not self._selected:
            return
        ok, msg = dic.add_to_learning(self._selected["w"])
        self.lbl_status.config(text=msg, fg=C_SUCCESS if ok else C_MUTED)
        if ok:
            self.app.pool, self.app.pool_pos = [], 0
            self.app.refresh_filter_ui()
            self.app.refresh_update_status()
            self.app.save()

    def on_import(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择词表文件",
            filetypes=[("词表文件", "*.txt *.csv *.json"), ("全部文件", "*.*")])
        if not path:
            return
        added, skipped, msg = dic.import_file(path)
        self.lbl_count.config(text=f"{dic.total()} 条词条")
        self.lbl_status.config(text=f"{msg}，跳过 {skipped} 条",
                               fg=C_SUCCESS if added else C_MUTED)
        self._run_search()


# ---------------------------------------------------------------- 历史窗口

class HistoryWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("学习记录 · 自定义 · WordDeck" if app.custom_mode()
                   else "学习记录 · WordDeck")
        self.configure(bg=C_BG)
        self.minsize(430, 430)
        # 主窗是分层窗口（-alpha），子窗可能继承透明度：
        # 先隐藏创建，映射后再显式设为不透明，避免继承主窗的 alpha
        self.withdraw()
        self.attributes("-alpha", 1.0)

        left, top, right, bottom = app.work_area()
        w, h = 480, 580
        h = min(h, max(420, bottom - top - 92))
        ax, ay, aw, ah = app._bounds()
        margin = 44
        x = min(max(left + 20, ax - w - 18), right - w - margin)
        y = min(max(top + 20, ay + ah - h), bottom - h - margin)
        self.geometry(f"{w}x{h}+{x}+{y}")

        self.expanded = set()
        self._build()
        self.refresh()
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(20, self._show)

    def _show(self):
        self.deiconify()
        self.attributes("-alpha", 1.0)
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()
        self.after(80, self._sync_scroll)

    def _build(self):
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=22, pady=(20, 4))
        title = "学习记录 · 自定义" if self.app.custom_mode() else "学习记录"
        tk.Label(head, text=title, bg=C_BG, fg=C_TEXT,
                 font=(FN_CN, 15, "bold")).pack(side="left")
        self.lbl_today = tk.Label(head, text="", bg=C_BG, fg=C_MUTED, font=(FN_CN, 9))
        self.lbl_today.pack(side="right", pady=(6, 0))

        self.stats = tk.Frame(self, bg=C_BG)
        self.stats.pack(fill="x", padx=18, pady=(10, 6))

        tk.Frame(self, bg=C_BORDER, height=1).pack(fill="x", padx=22, pady=(6, 12))

        wrap = tk.Frame(self, bg=C_BG)
        wrap.pack(fill="both", expand=True, padx=(22, 10), pady=(0, 16))
        self.canvas = tk.Canvas(wrap, bg=C_BG, highlightthickness=0, bd=0)
        self.vsb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview,
                                bg=C_BG_ALT, troughcolor=C_BG, activebackground=C_HOVER,
                                highlightthickness=0, bd=0, elementborderwidth=0, width=9)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.wrap = wrap
        self.inner = tk.Frame(self.canvas, bg=C_BG)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw", tags="inner")
        self.inner.bind("<Configure>", lambda e: self._sync_scroll())
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfigure("inner", width=e.width))

    def _sync_scroll(self):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        need = self.inner.winfo_reqheight() > self.canvas.winfo_height() + 1
        if need and not self.vsb.winfo_ismapped():
            self.vsb.pack(side="right", fill="y", padx=(6, 0))
        elif not need and self.vsb.winfo_ismapped():
            self.vsb.pack_forget()

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _stat_card(self, parent, col, title, value, color=None):
        color = color or C_TEXT          # 默认色要在运行时取，模块常量导入时还是空串
        card = tk.Frame(parent, bg=C_BG_ALT)
        card.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
        parent.columnconfigure(col, weight=1)
        tk.Label(card, text=value, bg=C_BG_ALT, fg=color,
                 font=(FN_EN, 17, "bold")).pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(card, text=title, bg=C_BG_ALT, fg=C_MUTED,
                 font=(FN_CN, 8)).pack(anchor="w", padx=14, pady=(0, 10))

    def refresh(self):
        app = self.app
        days = app.days_store()
        today = date.today()

        for child in self.stats.winfo_children():
            child.destroy()
        for child in self.inner.winfo_children():
            child.destroy()

        rec = app.today_record()
        total = sum(int((v or {}).get("count", 0)) for v in days.values() if isinstance(v, dict))
        achieved = sum(1 for v in days.values()
                       if isinstance(v, dict) and int(v.get("count", 0)) >= max(1, int(v.get("goal", 1))))

        # 连续达标天数
        streak = 0
        cursor = today
        if int(rec.get("count", 0)) < max(1, int(rec.get("goal", app.lib_goal()))):
            cursor = today - timedelta(days=1)
        while True:
            item = days.get(cursor.isoformat())
            if not isinstance(item, dict):
                break
            if int(item.get("count", 0)) >= max(1, int(item.get("goal", 1))):
                streak += 1
                cursor -= timedelta(days=1)
            else:
                break

        self.lbl_today.config(text=f"{today.isoformat()}  {WEEKDAYS[today.weekday()]}")
        self._stat_card(self.stats, 0, "今日记录", f"{rec['count']}/{app.lib_goal()}", C_ACCENT)
        self._stat_card(self.stats, 1, "连续达标(天)", str(streak), C_SUCCESS)
        self._stat_card(self.stats, 2, "达标天数", str(achieved))
        self._stat_card(self.stats, 3, "累计记录", str(total))

        tk.Label(self.inner, text="最近 30 天", bg=C_BG, fg=C_MUTED,
                 font=(FN_CN, 9, "bold")).pack(anchor="w", pady=(2, 8))

        shown = False
        for i in range(30):
            day = today - timedelta(days=i)
            item = days.get(day.isoformat())
            if not isinstance(item, dict) or (i > 0 and not item.get("count")):
                continue
            shown = True
            self._day_row(day, item, i)

        if not shown:
            tk.Label(self.inner, text="还没有记录，先记下今天的第一个词吧。", bg=C_BG,
                     fg=C_FAINT, font=(FN_CN, 9)).pack(anchor="w", pady=12)

        self.canvas.yview_moveto(0)
        self.after(30, self._sync_scroll)

    def _toggle_day(self, key):
        if key in self.expanded:
            self.expanded.discard(key)
        else:
            self.expanded.add(key)
        self.refresh()

    def _day_row(self, day, item, offset):
        key = day.isoformat()
        count = int(item.get("count", 0))
        goal = max(1, int(item.get("goal", self.app.lib_goal())))
        pct = min(1.0, count / goal)
        ok = count >= goal
        opened = key in self.expanded
        words = [str(w) for w in (item.get("words") or []) if str(w).strip()]

        row = tk.Frame(self.inner, bg=C_BG, cursor="hand2" if words else "")
        row.pack(fill="x", pady=3)

        if offset == 0:
            label = "今天"
        elif offset == 1:
            label = "昨天"
        else:
            label = f"{cmp_date(day)} {WEEKDAYS[day.weekday()]}"
        if words:
            label = ("▾ " if opened else "▸ ") + label

        date_lbl = tk.Label(row, text=label, bg=C_BG,
                            fg=C_TEXT if offset == 0 else C_MUTED,
                            font=(FN_CN, 9), width=12, anchor="w")
        date_lbl.pack(side="left")

        track = tk.Frame(row, bg=C_TRACK, height=6)
        track.pack(side="left", fill="x", expand=True, padx=(0, 10))
        track.pack_propagate(False)
        if pct > 0:
            fill = tk.Frame(track, bg=C_SUCCESS if ok else C_ACCENT)
            fill.place(x=0, y=0, relheight=1, relwidth=pct)

        cnt_lbl = tk.Label(row, text=f"{count}/{goal}" + ("  ✓" if ok else ""), bg=C_BG,
                           fg=C_SUCCESS if ok else C_FAINT, font=(FN_EN, 8), width=8,
                           anchor="e")
        cnt_lbl.pack(side="right")

        if words:
            for widget in (row, date_lbl, cnt_lbl, track):
                widget.bind("<Button-1>", lambda e, k=key: self._toggle_day(k))

        if opened and words:
            self._day_words(words)

    def _day_words(self, words):
        """展开当天记下的单词：拼写 + 中文释义。"""
        box = tk.Frame(self.inner, bg=C_BG_ALT)
        box.pack(fill="x", pady=(0, 6))
        tk.Label(box, text=f"共 {len(words)} 个", bg=C_BG_ALT, fg=C_FAINT,
                 font=(FN_CN, 7)).pack(anchor="w", padx=10, pady=(6, 2))

        limit = 80
        for word in words[:limit]:
            item = self.app.lookup(word) or {}
            cn = (item.get("cn") or "").strip()
            if len(cn) > 34:
                cn = cn[:33].rstrip("，,；;、 ") + "…"
            line = tk.Frame(box, bg=C_BG_ALT)
            line.pack(fill="x", padx=10, pady=1)
            tk.Label(line, text=word, bg=C_BG_ALT, fg=C_TEXT, font=(FN_EN, 8, "bold"),
                     width=16, anchor="w").pack(side="left")
            tk.Label(line, text=cn or "（无释义）", bg=C_BG_ALT,
                     fg=C_MUTED if cn else C_FAINT, font=(FN_CN, 8), anchor="w",
                     justify="left").pack(side="left", fill="x", expand=True)

        if len(words) > limit:
            tk.Label(box, text=f"还有 {len(words) - limit} 个未显示", bg=C_BG_ALT,
                     fg=C_FAINT, font=(FN_CN, 7)).pack(anchor="w", padx=10)
        tk.Frame(box, bg=C_BG_ALT, height=6).pack(fill="x")


# ---------------------------------------------------------------- 入口

def _acquire_single_instance():
    """用本地端口占位做单实例保护，避免两个进程同时写同一份数据。"""
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            lock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        lock.bind(("127.0.0.1", 47826))
        lock.listen(1)
    except OSError:
        return None
    return lock


def main():
    lock = _acquire_single_instance()
    if lock is None:
        return                      # 已有一个实例在运行
    app = WordDeck()
    if "--selftest" in os.sys.argv:
        app.after(1500, app.on_close)
    app.mainloop()


if __name__ == "__main__":
    main()
