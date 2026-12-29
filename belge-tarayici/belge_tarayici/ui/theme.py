"""Koyu tema: renkler, yazı tipleri ve ttk stilleri."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#17191e"
PANEL = "#1f2229"
RAISED = "#2b2f38"
HOVER = "#383d48"
LINE = "#343944"
CANVAS = "#101216"
TEXT = "#e8eaed"
MUTED = "#9aa1ad"
DISABLED = "#5c626d"
ACCENT = "#2f7bf6"
ACCENT_HOVER = "#4b8ff9"
WARNING = "#f0b13c"
DANGER = "#ef5b5b"
SUCCESS = "#46c08a"


def enable_high_dpi() -> None:
    """Windows'ta bulanık ölçeklemeyi kapatır; ``Tk()`` öncesinde çağrılmalı."""
    if sys.platform == "win32":
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


class Theme:
    def __init__(self, root: tk.Tk):
        # 96 dpi = 1.0; bütün piksel ölçüleri px() ile ekrana uyarlanır.
        self.scale = max(1.0, min(3.0, root.winfo_fpixels("1i") / 96.0))
        families = set(tkfont.families(root))
        preferred = ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans")
        family = next((f for f in preferred if f in families), "TkDefaultFont")
        self.font = tkfont.Font(root, family=family, size=-self.px(13))
        self.small = tkfont.Font(root, family=family, size=-self.px(12))
        self.bold = tkfont.Font(root, family=family, size=-self.px(13), weight="bold")
        self.title = tkfont.Font(root, family=family, size=-self.px(20), weight="bold")
        root.configure(bg=BG)
        root.option_add("*TCombobox*Listbox.background", RAISED)
        root.option_add("*TCombobox*Listbox.foreground", TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        root.option_add("*TCombobox*Listbox.selectForeground", "white")
        root.option_add("*TCombobox*Listbox.font", self.font)
        self._configure_styles(ttk.Style(root))

    def px(self, value: float) -> int:
        return round(value * self.scale)

    def _configure_styles(self, style: ttk.Style) -> None:
        px = self.px
        style.theme_use("clam")
        style.configure(".", background=PANEL, foreground=TEXT, font=self.font, bordercolor=LINE,
                        lightcolor=PANEL, darkcolor=PANEL, troughcolor=RAISED, focuscolor=ACCENT)
        style.configure("Bar.TFrame", background=PANEL)
        style.configure("Page.TFrame", background=BG)
        style.configure("Line.TFrame", background=LINE)
        style.configure("TLabel", background=PANEL, foreground=TEXT)
        style.configure("Muted.TLabel", foreground=MUTED, font=self.small)
        style.configure("Heading.TLabel", font=self.bold)

        def button(name, background, hover, foreground=TEXT, padding=(12, 7)):
            style.configure(name, background=background, foreground=foreground, borderwidth=0, relief="flat",
                            lightcolor=background, darkcolor=background, bordercolor=background,
                            padding=(px(padding[0]), px(padding[1])), anchor="center", width=0)
            style.map(name,
                      background=[("disabled", PANEL), ("pressed", ACCENT), ("active", hover)],
                      foreground=[("disabled", DISABLED)],
                      bordercolor=[("disabled", LINE), ("focus", ACCENT)],
                      lightcolor=[("active", hover)], darkcolor=[("active", hover)])

        button("TButton", RAISED, HOVER)
        button("Primary.TButton", ACCENT, ACCENT_HOVER, "white")
        style.configure("Primary.TButton", font=self.bold)
        button("Small.TButton", RAISED, HOVER, padding=(6, 4))
        style.configure("Small.TButton", font=self.small)

        style.configure("Segment.TRadiobutton", background=RAISED, foreground=MUTED, borderwidth=0,
                        relief="flat", padding=(px(10), px(6)), anchor="center",
                        lightcolor=RAISED, darkcolor=RAISED, bordercolor=RAISED)
        style.layout("Segment.TRadiobutton", [("Button.border", {"sticky": "nswe", "children": [
            ("Radiobutton.padding", {"sticky": "nswe", "children": [
                ("Radiobutton.label", {"sticky": "nswe"})]})]})])
        style.map("Segment.TRadiobutton",
                  background=[("disabled", PANEL), ("selected", ACCENT), ("active", HOVER)],
                  foreground=[("disabled", DISABLED), ("selected", "white"), ("active", TEXT)],
                  bordercolor=[("disabled", LINE), ("focus", TEXT), ("selected", ACCENT)])
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT, indicatorbackground=RAISED,
                        indicatorforeground="white", indicatormargin=px(4), indicatorsize=px(14),
                        upperbordercolor=LINE, lowerbordercolor=LINE)
        style.map("TCheckbutton", background=[("active", PANEL)], foreground=[("disabled", DISABLED)],
                  indicatorbackground=[("selected", ACCENT), ("active", HOVER)])
        style.configure("Horizontal.TScale", background=MUTED, troughcolor=RAISED, borderwidth=0,
                        bordercolor=RAISED, lightcolor=MUTED, darkcolor=MUTED,
                        sliderlength=px(14), sliderthickness=px(14))
        style.map("Horizontal.TScale", background=[("disabled", RAISED), ("active", ACCENT_HOVER)],
                  lightcolor=[("disabled", RAISED)], darkcolor=[("disabled", RAISED)])
        style.configure("TCombobox", fieldbackground=RAISED, background=RAISED, foreground=TEXT,
                        arrowcolor=TEXT, bordercolor=LINE, lightcolor=RAISED, darkcolor=RAISED,
                        padding=px(4), arrowsize=px(12))
        style.map("TCombobox", fieldbackground=[("readonly", RAISED)], foreground=[("disabled", DISABLED)],
                  selectbackground=[("readonly", RAISED)], selectforeground=[("readonly", TEXT)],
                  background=[("active", HOVER)], bordercolor=[("focus", ACCENT)])
        style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=RAISED, borderwidth=0,
                        lightcolor=ACCENT, darkcolor=ACCENT, bordercolor=RAISED, thickness=px(6))
        style.configure("Vertical.TScrollbar", background=RAISED, troughcolor=PANEL, borderwidth=0,
                        arrowcolor=MUTED, bordercolor=PANEL, lightcolor=RAISED, darkcolor=RAISED)
        style.map("Vertical.TScrollbar", background=[("disabled", PANEL), ("active", HOVER)])


class Tooltip:
    """Fare üzerinde bekleyince görünen kısa açıklama."""

    def __init__(self, widget: tk.Widget, text: str, theme: Theme):
        self._widget, self._text, self._theme = widget, text, theme
        self._window: tk.Toplevel | None = None
        self._timer: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        for sequence in ("<Leave>", "<ButtonPress>", "<Destroy>"):
            widget.bind(sequence, self._hide, add="+")

    def _schedule(self, _event) -> None:
        self._hide()
        self._timer = self._widget.after(550, self._show)

    def _show(self) -> None:
        self._timer = None
        x = self._widget.winfo_rootx()
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + self._theme.px(4)
        self._window = window = tk.Toplevel(self._widget)
        window.wm_overrideredirect(True)
        tk.Label(window, text=self._text, bg=RAISED, fg=TEXT, font=self._theme.small, justify="left",
                 padx=self._theme.px(8), pady=self._theme.px(4),
                 highlightthickness=1, highlightbackground=LINE).pack()
        window.update_idletasks()
        x = min(x, window.winfo_screenwidth() - window.winfo_reqwidth() - 4)
        window.wm_geometry(f"+{max(0, x)}+{y}")

    def _hide(self, _event=None) -> None:
        if self._timer:
            self._widget.after_cancel(self._timer)
            self._timer = None
        if self._window:
            self._window.destroy()
            self._window = None
