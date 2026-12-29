"""Sağ panel: tarama modu, görüntü ayarları ve PDF seçenekleri."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from .. import pdf
from ..enhance import MODES, EnhanceSettings
from . import theme as t

DENOISE_LABELS = ("Kapalı", "Hafif", "Güçlü")


class SettingsPanel(ttk.Frame):
    def __init__(self, parent, theme: t.Theme, on_change: Callable[[EnhanceSettings], None],
                 on_apply_all: Callable[[], None]):
        super().__init__(parent, style="Bar.TFrame", padding=theme.px(14))
        self._theme = theme
        self._on_change = on_change
        self._loading = False
        self.columnconfigure(0, weight=1)

        defaults = EnhanceSettings()
        self.mode = tk.StringVar(self, defaults.mode)
        self.denoise = tk.StringVar(self, DENOISE_LABELS[defaults.denoise])
        self.clean_edges = tk.BooleanVar(self, defaults.clean_edges)
        self.sliders: dict[str, ttk.Scale] = {}
        self._values: dict[str, ttk.Label] = {}

        self._heading("Tarama modu")
        modes = ttk.Frame(self, style="Bar.TFrame")
        modes.grid(sticky="ew")
        for i, (key, label) in enumerate(MODES.items()):
            modes.columnconfigure(i % 2, weight=1, uniform="mode")
            ttk.Radiobutton(modes, text=label, value=key, variable=self.mode, command=self._changed,
                            style="Segment.TRadiobutton", takefocus=False).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=theme.px(1), pady=theme.px(1))

        self._heading("Görüntü")
        self._slider("brightness", "Parlaklık", -100, 100)
        self._slider("contrast", "Kontrast", -100, 100)
        self._slider("sharpness", "Keskinlik", 0, 100)
        self._choice("Gürültü azaltma", self.denoise, DENOISE_LABELS, self._changed)
        ttk.Checkbutton(self, text="Akıllı kenar temizleme", variable=self.clean_edges,
                        command=self._changed, takefocus=False).grid(sticky="w", pady=(theme.px(8), 0))

        buttons = ttk.Frame(self, style="Bar.TFrame")
        buttons.grid(sticky="ew", pady=(theme.px(12), 0))
        buttons.columnconfigure((0, 1), weight=1, uniform="b")
        ttk.Button(buttons, text="Sıfırla", style="Small.TButton", command=self._reset, takefocus=False).grid(
            row=0, column=0, sticky="ew", padx=(0, theme.px(2)))
        self.apply_all = ttk.Button(buttons, text="Tümüne uygula", style="Small.TButton",
                                    command=on_apply_all, takefocus=False)
        self.apply_all.grid(row=0, column=1, sticky="ew", padx=(theme.px(2), 0))

        self._heading("PDF")
        self.paper = tk.StringVar(self, "A4")
        self.quality = tk.StringVar(self, "Yüksek")
        self._choice("Kâğıt", self.paper, tuple(pdf.PAPER_SIZES))
        self._choice("Kalite", self.quality, tuple(pdf.QUALITIES))
        self.load(defaults)

    def _heading(self, text: str) -> None:
        first = not self.winfo_children()
        ttk.Label(self, text=text, style="Heading.TLabel").grid(
            sticky="w", pady=(0 if first else self._theme.px(18), self._theme.px(6)))

    def _slider(self, key: str, label: str, low: int, high: int) -> None:
        row = ttk.Frame(self, style="Bar.TFrame")
        row.grid(sticky="ew", pady=(self._theme.px(4), 0))
        row.columnconfigure(0, weight=1)
        ttk.Label(row, text=label, style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        self._values[key] = ttk.Label(row, style="Muted.TLabel")
        self._values[key].grid(row=0, column=1, sticky="e")
        scale = ttk.Scale(row, from_=low, to=high, orient="horizontal", takefocus=False,
                          command=lambda _v: self._changed())
        scale.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(self._theme.px(3), 0))
        scale.bind("<Button-1>", self._jump_to_click)
        self.sliders[key] = scale

    @staticmethod
    def _jump_to_click(event):
        """ttk çubuğunda boşluğa tıklamak tek adım gider; tıklanan yere götür."""
        scale = event.widget
        if "slider" not in scale.identify(event.x, event.y):
            scale.set(scale.get(event.x, event.y))
        return None

    def _choice(self, label: str, variable: tk.StringVar, values: tuple, command=None) -> None:
        row = ttk.Frame(self, style="Bar.TFrame")
        row.grid(sticky="ew", pady=(self._theme.px(6), 0))
        row.columnconfigure(0, weight=1)
        ttk.Label(row, text=label, style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        box = ttk.Combobox(row, textvariable=variable, values=values, state="readonly", width=12,
                           font=self._theme.small, takefocus=False)
        box.grid(row=0, column=1, sticky="e")

        def selected(_event):
            box.selection_clear()
            self.focus_set()
            if command:
                command()

        box.bind("<<ComboboxSelected>>", selected)
        # Tekerlek, fareyle üzerinden geçerken değeri yanlışlıkla değiştirmesin.
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            box.bind(sequence, lambda _e: "break")

    def current(self) -> EnhanceSettings:
        values = {key: round(float(scale.get())) for key, scale in self.sliders.items()}
        return EnhanceSettings(mode=self.mode.get(), denoise=DENOISE_LABELS.index(self.denoise.get()),
                               clean_edges=self.clean_edges.get(), **values)

    def load(self, settings: EnhanceSettings) -> None:
        """Ayarları denetimlere yazar; değişiklik bildirimi göndermez."""
        self._loading = True
        try:
            self.mode.set(settings.mode)
            self.denoise.set(DENOISE_LABELS[settings.denoise])
            self.clean_edges.set(settings.clean_edges)
            for key, scale in self.sliders.items():
                scale.set(getattr(settings, key))
        finally:
            self._loading = False
        self._show_values(settings)

    def _show_values(self, settings: EnhanceSettings) -> None:
        for key, label in self._values.items():
            label.configure(text=str(getattr(settings, key)))

    def _changed(self) -> None:
        if self._loading:
            return
        settings = self.current()
        self._show_values(settings)
        self._on_change(settings)

    def _reset(self) -> None:
        settings = self.current().with_defaults()
        self.load(settings)
        self._on_change(settings)
