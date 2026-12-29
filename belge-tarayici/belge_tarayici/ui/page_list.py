"""Sayfa küçük resimleri: seçme ve sürükleyerek sıralama."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from PIL import ImageTk

from ..document import Document
from ..imaging import to_pil
from . import theme as t


class PageList(ttk.Frame):
    def __init__(self, parent, theme: t.Theme, document: Document,
                 on_select: Callable[[int], None], on_move: Callable[[int, int], None]):
        super().__init__(parent, style="Bar.TFrame")
        self._theme = theme
        self._document = document
        self._on_select, self._on_move = on_select, on_move
        self._photos: dict[int, tuple] = {}
        self._drag_from: int | None = None
        self._drop_slot: int | None = None
        self._press_y = 0
        self.card = theme.px(168)

        self.canvas = tk.Canvas(self, bg=t.PANEL, highlightthickness=0, width=theme.px(166),
                                yscrollincrement=theme.px(12))
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.canvas.bind("<Configure>", lambda _e: self.refresh())
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._motion)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<MouseWheel>", lambda e: self._scroll(-3 if e.delta > 0 else 3))
        self.canvas.bind("<Button-4>", lambda _e: self._scroll(-3))
        self.canvas.bind("<Button-5>", lambda _e: self._scroll(3))

    def _scroll(self, units: int) -> None:
        if len(self._document) * self.card > self.canvas.winfo_height():
            self.canvas.yview_scroll(units, "units")

    def refresh(self) -> None:
        canvas, px = self.canvas, self._theme.px
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        pages = self._document.pages
        alive = {page.id for page in pages}
        self._photos = {k: v for k, v in self._photos.items() if k in alive}
        for i, page in enumerate(pages):
            top = i * self.card
            selected = i == self._document.current_index
            canvas.create_rectangle(px(6), top + px(4), width - px(6), top + self.card - px(4),
                                    fill=t.RAISED if selected else t.PANEL,
                                    outline=t.ACCENT if selected else t.PANEL, width=px(2))
            if page.thumbnail is not None:
                cached = self._photos.get(page.id)
                if cached is None or cached[0] is not page.thumbnail:
                    pil = to_pil(page.thumbnail)
                    pil.thumbnail((px(134), px(122)))
                    cached = (page.thumbnail, ImageTk.PhotoImage(pil, master=canvas))
                    self._photos[page.id] = cached
                canvas.create_image(width / 2, top + px(74), image=cached[1])
            canvas.create_text(width / 2, top + self.card - px(18), text=f"Sayfa {i + 1}",
                               fill=t.TEXT if selected else t.MUTED, font=self._theme.small)
            if not page.detected:  # köşesi doğrulanmamış sayfayı işaretle
                x, y = width - px(20), top + px(18)
                canvas.create_oval(x - px(8), y - px(8), x + px(8), y + px(8), fill=t.WARNING, outline="")
                canvas.create_text(x, y, text="!", fill="#1b1b1b", font=self._theme.bold)
        if not pages:
            canvas.create_text(width / 2, px(60), text="Henüz sayfa yok", fill=t.MUTED, font=self._theme.small)
        if self._drop_slot is not None:
            y = min(max(self._drop_slot * self.card, px(2)), max(px(2), len(pages) * self.card - px(2)))
            canvas.create_line(px(8), y, width - px(8), y, fill=t.ACCENT_HOVER, width=px(4))
        canvas.configure(scrollregion=(0, 0, width, max(len(pages) * self.card, canvas.winfo_height())))

    def reveal(self, index: int) -> None:
        """Seçili sayfayı görünür alana kaydırır."""
        self.update_idletasks()
        total = max(len(self._document) * self.card, self.canvas.winfo_height())
        top, bottom = index * self.card, (index + 1) * self.card
        view_top = self.canvas.canvasy(0)
        if top < view_top:
            self.canvas.yview_moveto(top / total)
        elif bottom > view_top + self.canvas.winfo_height():
            self.canvas.yview_moveto((bottom - self.canvas.winfo_height()) / total)

    def _press(self, event) -> None:
        index = int(self.canvas.canvasy(event.y) // self.card)
        self._drag_from = None
        if 0 <= index < len(self._document):
            self._drag_from, self._press_y = index, event.y
            self._on_select(index)

    def _motion(self, event) -> None:
        if self._drag_from is None or abs(event.y - self._press_y) < self._theme.px(8):
            return
        if event.y < 0 or event.y > self.canvas.winfo_height():
            self._scroll(-1 if event.y < 0 else 1)
        slot = round(self.canvas.canvasy(event.y) / self.card)
        self._drop_slot = max(0, min(slot, len(self._document)))
        self.refresh()

    def _release(self, _event) -> None:
        source, slot = self._drag_from, self._drop_slot
        self._drag_from = self._drop_slot = None
        if source is None or slot is None:
            return
        target = slot - 1 if slot > source else slot
        if target != source:
            self._on_move(source, target)
        else:
            self.refresh()
