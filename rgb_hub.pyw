"""RGB Hub: one window for all the RGB lighting in a PC, built on OpenRGB.

Run this file; it starts the OpenRGB server in the openrgb folder by itself.
--minimized starts it hidden (used when starting with Windows).
"""
import copy
import ctypes
import os
import queue
import random
import socket
import sys
import threading
import time
import tkinter as tk
from tkinter import colorchooser, messagebox

import customtkinter as ctk

import engine as eng
import i18n
from effects import (CATEGORIES, COLOR_MODES, EFFECTS, compute_colors, hsv, random_fx, resolve_color, rgb_to_hex)
from engine import SHUFFLE_INTERVALS, THEMES
from i18n import effect_desc, effect_name, t
from tray import TrayIcon

APP_VERSION = "1.1.0"
INSTANCE_PORT = 47321  # a second launch connects here to bring the first one to the front
ICON_PATH = os.path.join(eng.APP_DIR, "rgbhub.ico")
WINDOW_SIZE = (1200, 880)
PREVIEW_LEDS = 48


# A scene replaces the effect of all devices
SCENES = {
    "game": ("🎮", {"effect": "rainbow", "brightness": 100, "speed": 60}),
    "work": ("💼", {"effect": "static", "color1": "#fff1e0", "brightness": 70}),
    "relax": ("🌿", {"effect": "aurora", "brightness": 75, "speed": 25}),
    "night": ("🌙", {"effect": "breathing", "color1": "#ff6a00", "brightness": 25, "speed": 20}),
    "party": ("🎉", {"effect": "sparkle", "color1": "#ff00c8", "color2": "#00ffd0", "brightness": 100, "speed": 75}),
}

SWATCHES = ["#ffffff", "#ff0000", "#ff6a00", "#ffd000", "#00ff40", "#00aaff", "#8a00ff", "#ff00c8"]

BADGE_COLORS = {
    "GPU": "#86efac", "MOTHERBOARD": "#93c5fd", "DRAM": "#fcd34d", "LEDSTRIP": "#c4b5fd", "COOLER": "#67e8f9",
    "KEYBOARD": "#fda4af", "MOUSE": "#f9a8d4", "MOUSEMAT": "#f9a8d4", "HEADSET": "#fdba74", "LIGHT": "#fde68a",
}

# (light, dark); customtkinter picks the right one when the appearance changes
C = {
    "bg": ("#eef0f5", "#0d0e12"),
    "card": ("#ffffff", "#16181f"),
    "row": ("#f1f3f8", "#1e2029"),
    "row_hover": ("#e2e6ef", "#272a36"),
    "border": ("#cfd4e0", "#2b2f3c"),
    "text": ("#1b1d26", "#eceef4"),
    "muted": ("#5b6275", "#8b90a0"),
    "faint": ("#a3a9b8", "#4a4f5e"),
    "accent": ("#6d4bff", "#7c5cff"),
    "accent_hover": ("#5a39e6", "#6847f0"),
    "accent_text": ("#5a39e6", "#a08aff"),
    "selected": ("#cdc2ff", "#7c5cff"),  # tabs share one text color, so light mode needs a pale one
    "selected_hover": ("#bdaeff", "#6847f0"),
    "knob": ("#6d4bff", "#ffffff"),
    "knob_hover": ("#5a39e6", "#dcd6ff"),
    "switch": ("#858ba0", "#d5d9de"),
    "switch_hover": ("#6b7188", "#ffffff"),
    "danger_hover": ("#fde4e4", "#3a2228"),
    "ok": ("#059669", "#34d399"),
    "busy": ("#b45309", "#fbbf24"),
    "error": ("#dc2626", "#f87171"),
}
WHITE = "#ffffff"


def update_widget(widget, **options):
    """configure(), but only for values that changed. Redrawing customtkinter widgets is slow,
    and dragging a slider would otherwise redraw about 70 of them for every step."""
    last = widget.__dict__.setdefault("_last_options", {})
    changed = {k: v for k, v in options.items() if last.get(k) != v}
    if changed:
        widget.configure(**changed)
        last.update(changed)


class Tabs(ctk.CTkSegmentedButton):
    """Segmented button that works with ids instead of the translated labels."""

    def __init__(self, parent, options, command, font, back="row", **kw):
        self.labels = dict(options)
        ids = {label: key for key, label in self.labels.items()}
        super().__init__(parent, values=list(ids), command=lambda label: command(ids[label]), font=font,
                         fg_color=C[back], unselected_color=C[back], unselected_hover_color=C["row_hover"],
                         selected_color=C["selected"], selected_hover_color=C["selected_hover"],
                         text_color=C["text"], text_color_disabled=C["faint"], **kw)

    def select(self, key):
        if self.get() != self.labels[key]:
            self.set(self.labels[key])


class App(ctk.CTk):
    def __init__(self, start_hidden=False, listener=None, engine_class=eng.Engine):
        self.cfg = eng.load_config()
        i18n.set_language(self.cfg["language"] or i18n.system_language())
        ctk.set_appearance_mode(self.cfg["theme"])
        super().__init__(fg_color=C["bg"])
        self.title("RGB Hub")
        if os.path.exists(ICON_PATH):
            self.iconbitmap(ICON_PATH)
        self._fit_to_screen()

        self.target = None  # device being edited; None = all devices
        self.devices = None  # None until OpenRGB has answered
        self.device_vars = {}
        self.dev_rows = {}
        self.autostart = None  # program the startup task runs
        self.events = queue.Queue()
        self.engine = engine_class(self._engine_state(), self.events)
        self._status = ("busy", "st.starting", {})
        self._scanning = False
        self._category = "basic"
        self._save_job = None
        self._shuffle_next = time.monotonic() + self.cfg["shuffle"]["interval"]

        self._build()
        self.engine.start()
        self._query_autostart()
        self.tray = TrayIcon(ICON_PATH, "RGB Hub", self._tray_menu, lambda action: self.events.put((action, None)))
        self.tray.start()
        if listener:
            threading.Thread(target=self._accept_show_requests, args=(listener,), daemon=True).start()
        self.after(100, self._poll_events)
        self.after(50, self._draw_preview)
        self.after(1000, self._shuffle_tick)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        if start_hidden:
            self.after(300, self._hide)

    def readprofile(self, baseName, className):
        """Tkinter would run scripts from the user's home folder here, possibly as administrator."""

    def _fit_to_screen(self):
        """On small or strongly scaled screens, shrink everything so the window still fits."""
        dpi = ctypes.windll.user32.GetDpiForSystem() / 96
        width, height = WINDOW_SIZE
        k = min(1.0, (self.winfo_screenwidth() / dpi - 20) / width, (self.winfo_screenheight() / dpi - 90) / height)
        if k < 1:
            ctk.set_widget_scaling(k)
            ctk.set_window_scaling(k)
        self.geometry(f"{width}x{height}")
        self.minsize(1100, 850)

    # --- Helpers ---
    def font(self, size=13, weight="normal"):
        return ctk.CTkFont(family=i18n.ui_font(), size=size, weight=weight)

    def _px(self, size):
        """Plain Tk canvases are not scaled by customtkinter."""
        return round(size * self._get_widget_scaling())

    def _label(self, parent, text="", size=13, color="text", weight="normal", **kw):
        return ctk.CTkLabel(parent, text=text, font=self.font(size, weight), text_color=C[color], **kw)

    def _button(self, parent, text, command, style="plain", size=13, **kw):
        fg, hover, color = {
            "plain": (C["row"], C["row_hover"], C["text"]),
            "accent": (C["accent"], C["accent_hover"], WHITE),
            "danger": (C["row"], C["danger_hover"], C["error"]),
        }[style]
        options = {"width": 72, "height": 32, "corner_radius": 8, "fg_color": fg, "hover_color": hover,
                   "text_color": color, "font": self.font(size)}
        return ctk.CTkButton(parent, text=text, command=command, **{**options, **kw})

    def _switch(self, parent, text, variable, command, weight="normal", **kw):
        return ctk.CTkSwitch(parent, text=text, variable=variable, command=command, progress_color=C["accent"],
                             fg_color=C["border"], button_color=C["switch"], button_hover_color=C["switch_hover"],
                             font=self.font(13, weight), text_color=C["text"], **kw)

    def _card(self, parent, title):
        card = ctk.CTkFrame(parent, fg_color=C["card"], corner_radius=16)
        card.head = ctk.CTkFrame(card, fg_color="transparent")
        card.head.pack(fill="x", padx=20, pady=(16, 8))
        card.title_label = self._label(card.head, title, 16, weight="bold")
        card.title_label.pack(side="left")
        return card

    def _dialog(self, title):
        win = ctk.CTkToplevel(self, fg_color=C["card"])
        win.title(title)
        win.resizable(False, False)
        win.transient(self)
        if os.path.exists(ICON_PATH):
            win.after(250, lambda: win.winfo_exists() and win.iconbitmap(ICON_PATH))  # customtkinter sets its own at 200 ms
        win.bind("<Escape>", lambda e: win.destroy())

        def focus():
            if win.winfo_exists():
                win.lift()
                win.focus_force()
                win.grab_set()
        win.after(150, focus)
        x, y = self.winfo_rootx() + self.winfo_width() // 3, self.winfo_rooty() + self.winfo_height() // 5
        win.geometry(f"+{x}+{y}")
        return win

    def _engine_state(self):
        return {k: self.cfg[k] for k in ("global", "overrides", "disabled", "power", "zone_sizes", "ignore_nzxt")}

    def _fx(self):
        """Settings in use by the target being edited."""
        return self.cfg["overrides"].get(self.target, self.cfg["global"])

    # --- Layout ---
    def _build(self):
        # Fixed 2:3 columns, so that long text cannot push one of them wider
        self.grid_columnconfigure(0, weight=2, uniform="cols")
        self.grid_columnconfigure(1, weight=3, uniform="cols")
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(24, 8), pady=(0, 24))
        self._build_scenes(left)
        self._build_devices(left)
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew", padx=(8, 24), pady=(0, 24))
        self._build_effects(right)
        self._build_profiles(right)
        self._render_devices()
        self._show_status()
        self._update_shuffle_info()

    def _rebuild(self):
        """Draw the whole window again, after a language change."""
        for child in self.winfo_children():
            child.destroy()
        self._build()

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=24, pady=(18, 14))

        px = self._px
        self.logo = tk.Canvas(header, width=px(38), height=px(38), highlightthickness=0,
                              bg=self._apply_appearance_mode(C["bg"]))
        self.logo.pack(side="left")
        for i in range(24):
            self.logo.create_arc(px(5), px(5), px(33), px(33), start=i * 15, extent=16, style="arc", width=px(6),
                                 outline=rgb_to_hex(hsv(i / 24)))
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left", padx=(12, 0))
        self._label(titles, "RGB Hub", 22, weight="bold", height=26).pack(anchor="w")
        self._label(titles, t("subtitle", version=APP_VERSION), 12, "muted", height=16).pack(anchor="w")

        big = {"height": 38, "corner_radius": 10, "fg_color": C["card"]}
        self._button(header, "⚙", self._settings_dialog, size=17, width=42, **big).pack(side="right")
        self.theme_btn = self._button(header, "", self._toggle_theme, size=16, width=42, **big)
        self.theme_btn.pack(side="right", padx=(0, 8))
        self._paint_theme()
        self.scan_btn = self._button(header, "", self._rescan, width=120, **big)
        self.scan_btn.pack(side="right", padx=(0, 8))
        self._paint_scan()
        self.power_btn = ctk.CTkButton(header, text="", command=self._toggle_power, width=132, height=38,
                                       corner_radius=10, font=self.font(14, "bold"))
        self.power_btn.pack(side="right", padx=(0, 8))
        pill = ctk.CTkFrame(header, fg_color=C["card"], corner_radius=19, height=38)
        pill.pack(side="right", padx=(0, 8))
        self.status_dot = self._label(pill, "●", 14)
        self.status_dot.pack(side="left", padx=(16, 6), pady=6)
        self.status_text = self._label(pill)
        self.status_text.pack(side="left", padx=(0, 18), pady=6)
        self._paint_power()

    def _build_scenes(self, parent):
        card = self._card(parent, t("scenes"))
        card.pack(fill="x")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 16))
        for i, (key, (icon, _)) in enumerate(SCENES.items()):
            self._button(row, f"{icon}\n{t('scene.' + key)}", lambda key=key: self._apply_scene(key),
                         width=60, height=58, corner_radius=12).grid(row=0, column=i, sticky="ew", padx=4)
            row.grid_columnconfigure(i, weight=1, uniform="scene")

        box = ctk.CTkFrame(card, fg_color=C["row"], corner_radius=12)
        box.pack(fill="x", padx=20, pady=(0, 16))
        top = ctk.CTkFrame(box, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))
        self.shuffle_var = tk.BooleanVar(value=self.cfg["shuffle"]["enabled"])
        self._switch(top, t("shuffle"), self.shuffle_var, self._toggle_shuffle, weight="bold").pack(side="left")
        self.shuffle_info = self._label(top, "", 12, "muted")
        self.shuffle_info.pack(side="right")
        tabs = Tabs(box, [(s, t(f"interval.{s}")) for s in SHUFFLE_INTERVALS], self._set_shuffle_interval,
                    self.font(12), back="card", height=30)
        tabs.pack(fill="x", padx=12, pady=(4, 12))
        if self.cfg["shuffle"]["interval"] in SHUFFLE_INTERVALS:
            tabs.select(self.cfg["shuffle"]["interval"])

    def _build_devices(self, parent):
        card = self._card(parent, t("devices"))
        card.pack(fill="both", expand=True, pady=(16, 0))
        self.dev_count = self._label(card.head, "", 12, "muted")
        self.dev_count.pack(side="right")
        self._label(card, t("devices.hint"), 12, "muted").pack(anchor="w", padx=20, pady=(0, 6))
        self.dev_scroll = ctk.CTkScrollableFrame(card, fg_color="transparent", scrollbar_button_color=C["border"],
                                                 scrollbar_button_hover_color=C["faint"])
        self.dev_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 12))

    def _build_effects(self, parent):
        card = self.fx_card = self._card(parent, "")
        card.pack(fill="x")
        self._button(card.head, t("fx.random_once"), self._randomize, "accent", 12, width=110, height=30).pack(side="right")
        self.follow_btn = self._button(card.head, t("fx.follow_all"), self._reset_override, size=12, width=120, height=30)
        self.target_hint = self._label(card, "", 12, "muted", anchor="w")
        self.target_hint.pack(fill="x", padx=20, pady=(0, 8))

        self.category_tabs = Tabs(card, [(c, t("cat." + c)) for c in CATEGORIES], self._show_category,
                                  self.font(13), height=34)
        self.category_tabs.pack(fill="x", padx=20, pady=(0, 8))

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=16)
        for col in range(4):
            grid.grid_columnconfigure(col, weight=1, uniform="fx")
        self.effect_btns = {
            key: self._button(grid, f"{icon}  {effect_name(key)}", lambda key=key: self._edit(effect=key),
                              width=60, height=40, corner_radius=10, anchor="w")
            for key, (icon, _) in EFFECTS.items()}
        self._show_category(self._category)
        self.effect_desc = self._label(card, anchor="w")
        self.effect_desc.pack(fill="x", padx=20, pady=(10, 4))

        self.color_rows = {key: self._build_color_row(card, key) for key in ("color1", "color2")}

        self.sliders = {}
        for key in ("brightness", "speed", "color_speed"):
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=(8, 0))
            name = self._label(row, t(key), width=76, anchor="w")
            name.pack(side="left")
            slider = ctk.CTkSlider(row, from_=0, to=100, number_of_steps=100, height=18, fg_color=C["border"],
                                   button_hover_color=C["knob_hover"],
                                   command=lambda v, key=key: self._edit(from_slider=True, **{key: round(v)}))
            slider.pack(side="left", fill="x", expand=True, padx=(4, 10))
            value = self._label(row, "", color="muted", width=46, anchor="e")
            value.pack(side="left")
            self.sliders[key] = (name, slider, value)

        self.reverse_var = tk.BooleanVar()
        self.reverse_sw = self._switch(card, t("reverse"), self.reverse_var,
                                       lambda: self._edit(reverse=self.reverse_var.get()))
        self.reverse_sw.pack(anchor="w", padx=20, pady=(10, 0))

        self._label(card, t("preview"), 12, "muted").pack(anchor="w", padx=20, pady=(10, 4))
        wrap = ctk.CTkFrame(card, fg_color=C["row"], corner_radius=10)
        wrap.pack(fill="x", padx=20, pady=(0, 18))
        self.preview = tk.Canvas(wrap, height=self._px(28), highlightthickness=0, bg=self._apply_appearance_mode(C["row"]))
        self.preview.pack(fill="x", padx=8, pady=8)
        self.preview_items = [self.preview.create_rectangle(0, 0, 0, 0, width=0) for _ in range(PREVIEW_LEDS)]
        self.preview_colors = [None] * PREVIEW_LEDS
        self.preview.bind("<Configure>", self._layout_preview)

    def _build_color_row(self, card, key):
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=3)
        name = self._label(row, t(key), width=50, anchor="w")
        name.pack(side="left")
        chip = ctk.CTkButton(row, text="", width=52, height=30, corner_radius=8, border_width=2,
                             border_color=C["border"], command=lambda: self._pick_color(key))
        chip.pack(side="left", padx=(4, 8))
        value = ctk.CTkLabel(row, text="", width=62, anchor="w", font=ctk.CTkFont("Consolas", 12))
        value.pack(side="left")
        dice = self._button(row, "🎲", lambda: self._random_color(key), width=30, height=28)
        dice.pack(side="left", padx=(0, 6))
        swatches = []
        for c in SWATCHES:
            # A thin outline keeps the white swatch visible on a white card
            b = ctk.CTkButton(row, text="", width=22, height=22, corner_radius=11, border_width=1,
                              border_color=C["border"], command=lambda c=c: self._edit(**{key: c}))
            b.pack(side="left", padx=3)
            swatches.append(b)
        mode = Tabs(row, [(m, t("mode." + m)) for m in COLOR_MODES], lambda m: self._edit(**{f"{key}_mode": m}),
                    self.font(12), width=150, height=28)
        mode.pack(side="right")
        return name, chip, value, swatches, dice, mode

    def _show_category(self, cat):
        self._category = cat
        self.category_tabs.select(cat)
        for b in self.effect_btns.values():
            b.grid_forget()
        for i, key in enumerate(CATEGORIES[cat]):
            self.effect_btns[key].grid(row=i // 4, column=i % 4, sticky="ew", padx=4, pady=4)

    def _build_profiles(self, parent):
        card = self._card(parent, t("profiles"))
        card.pack(fill="x", pady=(16, 0))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20)
        self.profile_var = tk.StringVar()
        self.profile_menu = ctk.CTkOptionMenu(
            row, variable=self.profile_var, values=[""], width=200, height=32, corner_radius=8, fg_color=C["row"],
            button_color=C["row_hover"], button_hover_color=C["border"], text_color=C["text"],
            dropdown_fg_color=C["card"], dropdown_hover_color=C["row_hover"], dropdown_text_color=C["text"],
            font=self.font(13), dropdown_font=self.font(13))
        self.profile_menu.pack(side="left")
        self._button(row, t("profiles.delete"), self._delete_profile, "danger").pack(side="right")
        self._button(row, t("profiles.save"), self._save_profile, "accent").pack(side="right", padx=8)
        self._button(row, t("profiles.load"), self._load_profile).pack(side="right")
        self._refresh_profiles()

        self.autostart_var = tk.BooleanVar()
        self._switch(card, t("autostart"), self.autostart_var, self._toggle_autostart).pack(anchor="w", padx=20, pady=(14, 4))
        self.autostart_hint = self._label(card, "", 12, "busy", anchor="w")
        self.autostart_hint.pack(fill="x", padx=20, pady=(0, 10))
        self._paint_autostart()

    # --- Settings window ---
    def _settings_dialog(self):
        win = self._dialog(t("settings"))

        def section(title):
            self._label(win, title, 13, weight="bold").pack(anchor="w", padx=24, pady=(18, 6))

        section(t("settings.language"))
        lang = Tabs(win, list(i18n.LANGUAGES.items()), lambda k: self.after(10, self._set_language, k), self.font(13),
                    width=380, height=34)
        lang.pack(fill="x", padx=24)
        lang.select(self.cfg["language"] or i18n.system_language())

        section(t("settings.theme"))
        theme = Tabs(win, [(k, t("theme." + k)) for k in THEMES], self._set_theme, self.font(13), height=34)
        theme.pack(fill="x", padx=24)
        theme.select(self.cfg["theme"])

        for key, hint, command in (("close_to_tray", "settings.tray", self._persist_soon),
                                   ("ignore_nzxt", "settings.nzxt", self._nzxt_changed)):
            var = tk.BooleanVar(value=self.cfg[key])

            def changed(key=key, var=var, command=command):
                self.cfg[key] = var.get()
                command()
            self._switch(win, t(hint), var, changed).pack(anchor="w", padx=24, pady=(18, 0))
            self._label(win, t(hint + "_hint"), 12, "muted", height=18).pack(anchor="w", padx=(68, 24))

        foot = ctk.CTkFrame(win, fg_color="transparent")
        foot.pack(fill="x", padx=24, pady=(24, 20))
        self._label(foot, t("settings.about", version=APP_VERSION), 11, "muted").pack(side="left")
        self._button(foot, t("close"), win.destroy, "accent", width=84).pack(side="right", padx=(20, 0))

    def _set_language(self, lang):
        self.cfg["language"] = lang
        i18n.set_language(lang)
        self._persist_soon()
        self._rebuild()
        self._settings_dialog()

    def _set_theme(self, theme):
        self.cfg["theme"] = theme
        ctk.set_appearance_mode(theme)
        self._persist_soon()

    def _toggle_theme(self):
        self._set_theme("light" if ctk.get_appearance_mode() == "Dark" else "dark")

    def _paint_theme(self):
        self.theme_btn.configure(text="☀" if ctk.get_appearance_mode() == "Dark" else "🌙")

    def _set_appearance_mode(self, mode_string):
        """Called by customtkinter for every change, including when Windows itself switches."""
        super()._set_appearance_mode(mode_string)
        if hasattr(self, "preview"):
            self.logo.configure(bg=self._apply_appearance_mode(C["bg"]))
            self.preview.configure(bg=self._apply_appearance_mode(C["row"]))
            self._paint_theme()

    def _nzxt_changed(self):
        self._push()
        self._set_status("busy", "st.nzxt")
        self._rescan()

    # --- Device list ---
    def _render_devices(self):
        for w in self.dev_scroll.winfo_children():
            w.destroy()
        self.device_vars, self.dev_rows = {}, {}
        if self.devices is None:
            self._label(self.dev_scroll, t("devices.waiting"), color="muted").pack(pady=30)
            self._refresh()
            return
        if self.target not in {d["key"] for d in self.devices}:
            self.target = None

        row = ctk.CTkFrame(self.dev_scroll, fg_color=C["row"], corner_radius=12, border_color=C["accent"])
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(row, text=t("devices.all_badge"), width=58, height=24, corner_radius=8, fg_color=C["accent"],
                     text_color=WHITE, font=self.font(11, "bold")).pack(side="left", padx=(12, 10), pady=14)
        self._label(row, t("devices.all"), 14, weight="bold").pack(side="left")
        sub = self._label(row, "", 11, "muted")
        sub.pack(side="right", padx=14)
        self._make_clickable(row, None)
        self.dev_rows[None] = (row, sub)

        for d in self.devices:
            key, kind = d["key"], d["type"] if d["type"] in BADGE_COLORS else "other"
            row = ctk.CTkFrame(self.dev_scroll, fg_color=C["row"], corner_radius=12, border_color=C["accent"])
            row.pack(fill="x", pady=4)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text=t("type." + kind), width=58, height=24, corner_radius=8,
                         fg_color=BADGE_COLORS.get(kind, "#cbd5e1"), text_color="#0d0e12",
                         font=self.font(11, "bold")).grid(row=0, column=0, rowspan=2, padx=(12, 10), pady=12)
            self._label(row, key, 13, weight="bold", anchor="w", justify="left",
                        wraplength=180).grid(row=0, column=1, sticky="sw", pady=(10, 0))
            sub = self._label(row, "", 11, "muted", anchor="w")
            sub.grid(row=1, column=1, sticky="nw", pady=(0, 10))
            if d["zones"]:
                self._button(row, t("device.led_button"), lambda d=d: self._zone_dialog(d), size=12, width=50, height=28,
                             fg_color=C["row_hover"], hover_color=C["border"]).grid(row=0, column=2, rowspan=2, padx=(6, 0))
            var = self.device_vars[key] = tk.BooleanVar(value=key not in self.cfg["disabled"])
            self._switch(row, "", var, self._on_device_toggle, width=46).grid(row=0, column=3, rowspan=2, padx=(10, 6))
            self._make_clickable(row, key)
            self.dev_rows[key] = (row, sub)
        self._refresh()

    def _remember_zone_sizes(self):
        """Keep LED counts that only OpenRGB knew, so they survive a reset of its settings."""
        sizes = {f"{d['name']}|{zone}": n for d in self.devices for zone, n, _ in d["zones"] if n}
        if sizes.keys() - self.cfg["zone_sizes"].keys():
            self.cfg["zone_sizes"] = {**sizes, **self.cfg["zone_sizes"]}
            self._push()

    def _make_clickable(self, row, key):
        for w in [row] + [c for c in row.winfo_children() if isinstance(c, ctk.CTkLabel)]:
            w.bind("<Button-1>", lambda e: self._select_target(key))
            try:
                w.configure(cursor="hand2")
            except (ValueError, tk.TclError):
                pass

    def _refresh_device_rows(self):
        devices = self.devices or []
        self.dev_count.configure(text=t("devices.count", count=len(devices), leds=sum(d["leds"] for d in devices))
                                 if devices else "")
        for key, (row, _) in self.dev_rows.items():
            update_widget(row, border_width=2 if key == self.target else 0)
        if None in self.dev_rows:
            update_widget(self.dev_rows[None][1], text=effect_name(self.cfg["global"]["effect"]))
        for d in devices:
            key = d["key"]
            if key in self.cfg["disabled"]:
                mode, color = t("device.ignored"), "faint"
            elif key in self.cfg["overrides"]:
                mode, color = t("device.own", name=effect_name(self.cfg["overrides"][key]["effect"])), "accent_text"
            else:
                mode, color = t("device.follow"), "muted"
            update_widget(self.dev_rows[key][1], text=t("device.leds", leds=d["leds"], mode=mode), text_color=C[color])

    def _select_target(self, key):
        self.target = key
        self._refresh()

    def _on_device_toggle(self):
        absent = [k for k in self.cfg["disabled"] if k not in self.device_vars]  # unplugged devices stay remembered
        self.cfg["disabled"] = absent + [k for k, v in self.device_vars.items() if not v.get()]
        self._refresh_device_rows()
        self._push()

    def _zone_dialog(self, dev):
        win = self._dialog(t("zones.title"))
        self._label(win, dev["key"], 15, weight="bold").pack(anchor="w", padx=22, pady=(18, 2))
        self._label(win, t("zones.hint"), 12, "muted").pack(anchor="w", padx=22, pady=(0, 10))
        entries = {}
        for zone, n, most in dev["zones"]:
            row = ctk.CTkFrame(win, fg_color=C["row"], corner_radius=10)
            row.pack(fill="x", padx=22, pady=3)
            self._label(row, zone).pack(side="left", padx=12, pady=8)
            self._label(row, t("zones.max", max=most), 11, "muted").pack(side="right", padx=(6, 12))
            entry = ctk.CTkEntry(row, width=70, height=30, justify="center", fg_color=C["card"],
                                 border_color=C["border"], text_color=C["text"], font=self.font(13))
            entry.insert(0, str(n))
            entry.pack(side="right")
            entries[zone] = (entry, n, most)

        def apply():
            sizes = {}
            for zone, (entry, old, most) in entries.items():
                try:
                    n = max(0, min(most, int(entry.get())))
                except ValueError:
                    continue
                if n != old:
                    sizes[zone] = n
                    self.cfg["zone_sizes"][f"{dev['name']}|{zone}"] = n
            win.destroy()
            if sizes:
                self._push()
                threading.Thread(target=self.engine.resize_zones, args=(dev["name"], sizes), daemon=True).start()

        win.bind("<Return>", lambda e: apply())
        btns = ctk.CTkFrame(win, fg_color="transparent")
        btns.pack(fill="x", padx=22, pady=(14, 18))
        self._button(btns, t("apply"), apply, "accent", width=90, height=34).pack(side="right")
        self._button(btns, t("cancel"), win.destroy, width=90, height=34).pack(side="right", padx=8)

    # --- Editing effects ---
    def _edit(self, from_slider=False, **changes):
        if self.target is None:
            fx = self.cfg["global"]
        else:
            fx = self.cfg["overrides"].setdefault(self.target, dict(self.cfg["global"]))
        if all(fx.get(k) == v for k, v in changes.items()) and self.cfg["power"]:
            return
        fx.update(changes)
        if "effect" in changes:
            self.cfg["power"] = True  # choosing an effect means wanting light
            self._paint_power()
        self._refresh_fx_ui(sliders=not from_slider, jump=False)
        self._refresh_device_rows()
        self._push()

    def _replace_fx(self, fx, overrides):
        """Used by scenes and profiles."""
        self.cfg["global"], self.cfg["overrides"], self.cfg["power"] = fx, overrides, True
        self._paint_power()
        self._refresh()
        self._push()

    def _apply_scene(self, key):
        self.target = None
        self._replace_fx({**self.cfg["global"], "color1_mode": "fixed", "color2_mode": "fixed", **SCENES[key][1]}, {})
        self._set_status("ok", "st.scene", scene=key)

    def _random_color(self, key):
        """Picks one color. Leaves random mode, where the picked color would not be visible."""
        changes = {key: rgb_to_hex(hsv(random.random()))}
        if self._fx()[f"{key}_mode"] == "random":
            changes[f"{key}_mode"] = "fixed"
        self._edit(**changes)

    def _randomize(self):
        fx = random_fx(self._fx()["effect"])
        self._edit(**fx)
        self._refresh_fx_ui()  # jump to the tab of the new effect
        self._set_status("ok", "st.random", effect=fx["effect"])

    def _reset_override(self):
        self.cfg["overrides"].pop(self.target, None)
        self._refresh()
        self._push()

    def _pick_color(self, key):
        c = colorchooser.askcolor(color=self._fx()[key], title=t("color.pick"), parent=self)
        if c and c[1]:
            self._edit(**{key: c[1]})

    def _refresh(self):
        self._refresh_device_rows()
        self._refresh_fx_ui()

    def _refresh_fx_ui(self, sliders=True, jump=True):
        fx = self._fx()
        effect = fx["effect"]
        uses = EFFECTS[effect][1]
        own = self.target in self.cfg["overrides"]
        hint = "fx.hint_all" if self.target is None else "fx.hint_own" if own else "fx.hint_follow"
        update_widget(self.fx_card.title_label, text=t("fx.title", target=self.target or t("devices.all")))
        update_widget(self.target_hint, text=t(hint))
        if own:
            self.follow_btn.pack(side="right", padx=(0, 8))
        else:
            self.follow_btn.pack_forget()

        category = next(c for c, keys in CATEGORIES.items() if effect in keys)
        if jump and category != self._category:
            self._show_category(category)
        for key, b in self.effect_btns.items():
            on = key == effect
            update_widget(b, fg_color=C["accent" if on else "row"], text_color=WHITE if on else C["text"],
                          hover_color=C["accent_hover" if on else "row_hover"])
        update_widget(self.effect_desc, text=t("fx.desc", name=effect_name(effect), desc=effect_desc(effect)))

        color_moves = False
        for key, flag in (("color1", "c1"), ("color2", "c2")):
            name, chip, value, swatches, dice, tabs = self.color_rows[key]
            used, mode = flag in uses, fx[f"{key}_mode"]
            color_moves |= used and mode != "fixed"
            pickable = used and mode != "random"  # a chosen color has no effect in random mode
            update_widget(name, text_color=C["text" if used else "faint"])
            chip_color = fx[key] if used else C["row"]
            update_widget(chip, state="normal" if pickable else "disabled", fg_color=chip_color, hover_color=chip_color)
            text = {"fixed": fx[key].upper(), "cycle": t("color.cycling"), "random": t("color.random")}[mode]
            update_widget(value, text=text if used else t("color.unused"), text_color=C["muted" if used else "faint"])
            update_widget(dice, state="normal" if used else "disabled")
            tabs.select(mode)
            update_widget(tabs, state="normal" if used else "disabled")
            for b, c in zip(swatches, SWATCHES):
                c = c if pickable else C["border"]
                update_widget(b, state="normal" if pickable else "disabled", fg_color=c, hover_color=c)

        for key, (name, slider, value) in self.sliders.items():
            used = {"brightness": True, "speed": "speed" in uses, "color_speed": color_moves}[key]
            update_widget(name, text_color=C["text" if used else "faint"])
            update_widget(slider, state="normal" if used else "disabled", button_color=C["knob" if used else "faint"],
                          progress_color=C["accent" if used else "border"])
            if sliders:
                slider.set(fx[key])
            update_widget(value, text=f"{fx[key]}%")

        self.reverse_var.set(fx["reverse"])
        update_widget(self.reverse_sw, state="normal" if "dir" in uses else "disabled",
                      text_color=C["text" if "dir" in uses else "faint"])

    # --- Shuffle ---
    def _toggle_shuffle(self):
        self.cfg["shuffle"]["enabled"] = self.shuffle_var.get()
        self._restart_shuffle()

    def _set_shuffle_interval(self, seconds):
        self.cfg["shuffle"]["interval"] = seconds
        self._restart_shuffle()

    def _restart_shuffle(self):
        self._shuffle_next = time.monotonic() + self.cfg["shuffle"]["interval"]
        self._persist_soon()
        self._update_shuffle_info()

    def _shuffle_tick(self):
        """Only changes the effect of all devices; devices with their own effect keep it."""
        if self.cfg["shuffle"]["enabled"] and self.cfg["power"] and time.monotonic() >= self._shuffle_next:
            fx = random_fx(self.cfg["global"]["effect"])
            self.cfg["global"].update(fx)
            self._shuffle_next = time.monotonic() + self.cfg["shuffle"]["interval"]
            self._refresh_fx_ui(jump=self.target is None)
            self._refresh_device_rows()
            self._push()
            self._set_status("ok", "st.shuffled", effect=fx["effect"])
        self._update_shuffle_info()
        self.after(1000, self._shuffle_tick)

    def _update_shuffle_info(self):
        if not self.cfg["shuffle"]["enabled"]:
            text = t("shuffle.off")
        elif not self.cfg["power"]:
            text = t("shuffle.paused")
        else:
            left = max(0, int(self._shuffle_next - time.monotonic()))
            text = t("shuffle.next", time=f"{left // 60}:{left % 60:02d}")
        update_widget(self.shuffle_info, text=text)

    # --- Power, status, saving ---
    def _toggle_power(self):
        self.cfg["power"] = not self.cfg["power"]
        self._paint_power()
        self._push()

    def _paint_power(self):
        on = self.cfg["power"]
        update_widget(self.power_btn, text=t("power_on" if on else "power_off"), fg_color=C["accent" if on else "card"],
                      hover_color=C["accent_hover" if on else "row_hover"], text_color=WHITE if on else C["muted"])

    def _set_status(self, level, key, **values):
        self._status = (level, key, values)
        self._show_status()

    def _show_status(self):
        level, key, values = self._status
        values = dict(values)
        if "effect" in values:
            values["name"] = effect_name(values["effect"])
        if "scene" in values:
            values["name"] = t("scene." + values["scene"])
        if "error" in values:
            error = str(values["error"])
            values["error"] = t(error) if error in i18n.STRINGS else error[:50]
        self.status_dot.configure(text_color=C[level])
        self.status_text.configure(text=t(key, **values))

    def _push(self):
        self.engine.set_state(self._engine_state())
        self._persist_soon()

    def _persist_soon(self):
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(400, self._persist)

    def _persist(self):
        if self._save_job:
            self.after_cancel(self._save_job)
            self._save_job = None
        try:
            eng.save_config(self.cfg)
        except OSError as e:
            self._set_status("error", "st.save_failed", error=e)

    def _rescan(self):
        if not self._scanning:
            self._scanning = True
            self._paint_scan()
            threading.Thread(target=self.engine.rescan, daemon=True).start()

    def _paint_scan(self):
        self.scan_btn.configure(state="disabled" if self._scanning else "normal",
                                text=t("scanning" if self._scanning else "rescan"))

    # --- Profiles ---
    def _refresh_profiles(self, selected=None):
        names = sorted(self.cfg["profiles"])
        self.profile_menu.configure(values=names or [t("profiles.none")])
        self.profile_var.set(selected or (names[0] if names else t("profiles.none")))

    def _save_profile(self):
        name = ctk.CTkInputDialog(text=t("profiles.name"), title=t("profiles.save_title"), fg_color=C["card"],
                                  text_color=C["text"], button_fg_color=C["accent"], button_text_color=WHITE,
                                  button_hover_color=C["accent_hover"], font=self.font(13)).get_input()
        name = (name or "").strip()
        if name:
            self.cfg["profiles"][name] = copy.deepcopy({k: self.cfg[k] for k in ("global", "overrides")})
            self._persist()
            self._refresh_profiles(name)
            self._set_status("ok", "st.profile_saved", name=name)

    def _load_profile(self):
        name = self.profile_var.get()
        p = self.cfg["profiles"].get(name)
        if p:
            self._replace_fx(eng.clean_fx(p["global"]), {k: eng.clean_fx(v) for k, v in p["overrides"].items()})
            self._set_status("ok", "st.profile_loaded", name=name)

    def _delete_profile(self):
        name = self.profile_var.get()
        if name in self.cfg["profiles"] and messagebox.askyesno(
                t("profiles.delete_title"), t("profiles.delete_ask", name=name), parent=self):
            del self.cfg["profiles"][name]
            self._persist()
            self._refresh_profiles()

    # --- Start with Windows ---
    def _query_autostart(self, announce=False):
        def work():
            self.events.put(("autostart", (eng.autostart_command(), announce)))
        threading.Thread(target=work, daemon=True).start()

    def _paint_autostart(self):
        self.autostart_var.set(self.autostart is not None)
        stale = self.autostart and os.path.normcase(self.autostart) != os.path.normcase(eng.launch_command()[0])
        self.autostart_hint.configure(text=t("autostart.stale") if stale else "")

    def _toggle_autostart(self):
        if eng.set_autostart(self.autostart_var.get()):
            self._set_status("busy", "st.autostart_busy")
            self.after(4000, self._query_autostart, True)
        else:
            self._paint_autostart()
            messagebox.showwarning("RGB Hub", t("autostart.need_admin"), parent=self)

    # --- Events from other threads ---
    def _poll_events(self):
        try:
            while True:
                self._handle_event(*self.events.get_nowait())
        except queue.Empty:
            pass
        finally:  # also after an error, or the window would never hear from the engine again
            self.after(100, self._poll_events)

    def _handle_event(self, kind, payload):
        if kind == "status":
            level, key, values = payload
            self._set_status(level, key, **values)
        elif kind == "devices":
            self.devices = payload
            self._remember_zone_sizes()
            self._render_devices()
        elif kind == "scan_done":
            self._scanning = False
            self._paint_scan()
        elif kind == "autostart":
            self.autostart, announce = payload
            self._paint_autostart()
            if announce:
                self._set_status("ok", "st.autostart_off" if self.autostart is None else "st.autostart_on")
        elif kind == "show":
            self._bring_to_front()
        elif kind == "power":
            self._toggle_power()
        elif kind == "random":
            self.target = None
            self._randomize()
            self._refresh_device_rows()
        elif kind == "quit":
            self.after_idle(self._quit)

    def _accept_show_requests(self, listener):
        while True:
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            conn.close()
            self.events.put(("show", None))

    # --- Window and tray ---
    def _tray_menu(self):
        return [("show", t("tray.show")), ("power", t("tray.power")), ("random", t("tray.random")), None,
                ("quit", t("tray.quit"))]

    def _bring_to_front(self):
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(300, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def _hide(self):
        if self.cfg["close_to_tray"] and self.tray.visible:
            self.withdraw()
        else:
            self.iconify()

    def _on_close(self):
        if self.cfg["close_to_tray"]:
            self._hide()
        else:
            self._quit()

    def _quit(self):
        if self._save_job:
            self._persist()
        self.tray.stop()
        self.engine.stop()
        self.destroy()

    # --- Preview ---
    def _layout_preview(self, event):
        for i, item in enumerate(self.preview_items):
            self.preview.coords(item, i * event.width / PREVIEW_LEDS, 0, (i + 1) * event.width / PREVIEW_LEDS + 1, event.height)

    def _draw_preview(self):
        if not self.winfo_viewable():  # hidden or minimized: nothing to draw
            self.after(300, self._draw_preview)
            return
        fx, now = self._fx(), time.monotonic()
        colors = compute_colors(fx, PREVIEW_LEDS, now) if self.cfg["power"] else [(0, 0, 0)] * PREVIEW_LEDS
        for i, c in enumerate(colors):
            if c != self.preview_colors[i]:
                self.preview.itemconfigure(self.preview_items[i], fill=rgb_to_hex(c))
        self.preview_colors = colors
        # A cycling or random color is shown live in its chip
        for key, flag in (("color1", "c1"), ("color2", "c2")):
            if flag in EFFECTS[fx["effect"]][1] and fx[f"{key}_mode"] != "fixed":
                c = rgb_to_hex(resolve_color(fx, key, now))
                update_widget(self.color_rows[key][1], fg_color=c, hover_color=c)
        self.after(50, self._draw_preview)


def claim_single_instance():
    """Returns a listening socket for the first instance. A later one gets None, after asking the
    first to show its window (a socket, because an elevated window ignores normal programs)."""
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        s.bind(("127.0.0.1", INSTANCE_PORT))
        s.listen(4)
        return s
    except OSError:
        s.close()
        try:
            socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2).close()
        except OSError:
            pass
        return None


if __name__ == "__main__":
    if eng.START_OPENRGB in sys.argv:  # the elevated helper, see engine.start_openrgb
        eng.start_openrgb(eng.DETECT_NZXT in sys.argv, elevated=True)
        sys.exit(0)
    listener = claim_single_instance()
    if listener is None:
        sys.exit(0)
    App(start_hidden="--minimized" in sys.argv, listener=listener).mainloop()
