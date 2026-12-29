"""Yakınlaştırılabilir görsel alanı ve sürüklenebilir belge köşeleri.

Köşeler her zaman *görsel* koordinatında tutulur; ekran konumu her çizimde tek
bir dönüşümden (ölçek + kaydırma) hesaplanır. Bu yüzden yakınlaştırma, kaydırma
veya pencere boyutu köşeleri asla değiştirmez.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

import cv2
import numpy as np
from PIL import ImageTk

from ..geometry import clamp_point, is_valid_quad
from ..imaging import to_pil
from . import theme as t

MAX_ZOOM = 8.0  # ekran pikseli / görsel pikseli
WHEEL_STEP = 1.2


class Viewer(tk.Canvas):
    def __init__(self, parent, theme: t.Theme, on_quad_change: Callable[[np.ndarray], None],
                 on_message: Callable[[str], None], on_zoom: Callable[[float], None]):
        super().__init__(parent, bg=t.CANVAS, highlightthickness=0, takefocus=True)
        self._theme = theme
        self._on_quad_change = on_quad_change
        self._on_message = on_message
        self._on_zoom = on_zoom

        self.image: np.ndarray | None = None
        self.quad: np.ndarray | None = None
        self.placeholder = ""
        self.scale_factor = 1.0
        self.offset_x = self.offset_y = 0.0
        self._fit = True
        self._photo = self._loupe_photo = None
        self._redraw_pending: str | None = None

        self.active_corner: int | None = None  # klavyeyle de taşınabilen köşe
        self._dragging = False
        self._quad_before_drag: np.ndarray | None = None
        self._grab = (0.0, 0.0)
        self._pan_from: tuple[int, int] | None = None

        self.bind("<Configure>", self._on_resize)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_motion)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Double-Button-1>", self._on_double_click)
        for button in (2, 3):
            self.bind(f"<ButtonPress-{button}>", self._start_pan)
            self.bind(f"<B{button}-Motion>", self._pan)
        self.bind("<Motion>", self._on_hover)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda e: self.zoom_by(WHEEL_STEP, e.x, e.y))  # X11
        self.bind("<Button-5>", lambda e: self.zoom_by(1 / WHEEL_STEP, e.x, e.y))
        for key, step in {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}.items():
            self.bind(f"<{key}>", lambda e, s=step: self._nudge(s, 1))
            self.bind(f"<Shift-{key}>", lambda e, s=step: self._nudge(s, 10))

    # --- İçerik ---

    def show(self, image: np.ndarray | None, quad: np.ndarray | None = None, keep_view: bool = False) -> None:
        """Görseli gösterir. ``quad`` verilirse köşeler düzenlenebilir olur."""
        same_size = (image is not None and self.image is not None
                     and image.shape[:2] == self.image.shape[:2])
        self.image = image
        self.quad = None if quad is None else np.array(quad, np.float32)
        self._dragging = False
        if self.quad is None:
            self.active_corner = None
        if not (keep_view and same_size):
            self._fit = True
        self._apply_fit()
        self.redraw()

    def set_placeholder(self, text: str) -> None:
        self.placeholder = text
        self.show(None)

    # --- Koordinat dönüşümü ---

    def to_screen(self, x: float, y: float) -> tuple[float, float]:
        return x * self.scale_factor + self.offset_x, y * self.scale_factor + self.offset_y

    def to_image(self, x: float, y: float) -> tuple[float, float]:
        return (x - self.offset_x) / self.scale_factor, (y - self.offset_y) / self.scale_factor

    def _fit_scale(self) -> float:
        h, w = self.image.shape[:2]
        margin = 2 * self._theme.px(24)
        scale = min((self.winfo_width() - margin) / w, (self.winfo_height() - margin) / h)
        return max(1e-3, min(scale, MAX_ZOOM))

    def _apply_fit(self) -> None:
        if self.image is None:
            return
        if self._fit:
            self.scale_factor = self._fit_scale()
        self._constrain()
        self._on_zoom(self.scale_factor)

    def _constrain(self) -> None:
        """Görsel ekrandan küçükse ortalar, büyükse boşluğa kaçmasını önler."""
        h, w = self.image.shape[:2]
        margin = self._theme.px(24)

        def limit(offset, content, view):
            if content <= view - 2 * margin:
                return (view - content) / 2
            return min(margin, max(offset, view - content - margin))

        self.offset_x = limit(self.offset_x, w * self.scale_factor, self.winfo_width())
        self.offset_y = limit(self.offset_y, h * self.scale_factor, self.winfo_height())

    # --- Yakınlaştırma ve kaydırma ---

    def fit(self) -> None:
        self._fit = True
        self._apply_fit()
        self.redraw()

    def zoom_by(self, factor: float, x: float | None = None, y: float | None = None) -> None:
        """İmlecin altındaki nokta sabit kalacak şekilde yakınlaştırır."""
        if self.image is None:
            return
        x = self.winfo_width() / 2 if x is None else x
        y = self.winfo_height() / 2 if y is None else y
        image_x, image_y = self.to_image(x, y)
        lowest = self._fit_scale()
        self.scale_factor = min(MAX_ZOOM, max(lowest, self.scale_factor * factor))
        self._fit = self.scale_factor <= lowest * 1.0001
        self.offset_x = x - image_x * self.scale_factor
        self.offset_y = y - image_y * self.scale_factor
        self._constrain()
        self._on_zoom(self.scale_factor)
        self.redraw()

    def _on_wheel(self, event) -> None:
        if event.delta:
            self.zoom_by(WHEEL_STEP if event.delta > 0 else 1 / WHEEL_STEP, event.x, event.y)

    def _start_pan(self, event) -> None:
        self._pan_from = (event.x, event.y)

    def _pan(self, event) -> None:
        if self.image is None or self._pan_from is None:
            return
        self.offset_x += event.x - self._pan_from[0]
        self.offset_y += event.y - self._pan_from[1]
        self._pan_from = (event.x, event.y)
        self._constrain()
        self.redraw()

    def _on_double_click(self, event) -> None:
        if self.image is not None and self._corner_at(event.x, event.y) is None:
            self.zoom_by(3) if self._fit else self.fit()

    def _on_resize(self, _event) -> None:
        self._apply_fit()
        self.redraw()

    # --- Köşe düzenleme ---

    def _corner_at(self, x: float, y: float) -> int | None:
        if self.quad is None:
            return None
        points = np.array([self.to_screen(*p) for p in self.quad])
        distance = np.hypot(points[:, 0] - x, points[:, 1] - y)
        nearest = int(distance.argmin())
        return nearest if distance[nearest] <= self._theme.px(22) else None

    def _on_press(self, event) -> None:
        self.focus_set()
        corner = self._corner_at(event.x, event.y)
        if corner is None:
            self._start_pan(event)
            return
        self._pan_from = None
        self.active_corner = corner
        self._dragging = True
        self._quad_before_drag = self.quad.copy()
        # Noktanın merkezinden tutulmadıysa ilk harekette zıplamasın.
        sx, sy = self.to_screen(*self.quad[corner])
        self._grab = (sx - event.x, sy - event.y)
        self._draw_overlay()

    def _on_motion(self, event) -> None:
        if not self._dragging:
            self._pan(event)
            return
        self._move_corner(*self.to_image(event.x + self._grab[0], event.y + self._grab[1]))

    def _move_corner(self, x: float, y: float) -> None:
        h, w = self.image.shape[:2]
        self.quad[self.active_corner] = clamp_point(x, y, w, h)
        self._draw_overlay()

    def _on_release(self, _event) -> None:
        self._pan_from = None
        if self._dragging:
            self._dragging = False
            self._commit(self._quad_before_drag)

    def _nudge(self, step: tuple[int, int], amount: int) -> str | None:
        if self.quad is None or self.active_corner is None:
            return None
        before = self.quad.copy()
        x, y = self.quad[self.active_corner]
        self._move_corner(x + step[0] * amount, y + step[1] * amount)
        self._commit(before)
        return "break"

    def _commit(self, before: np.ndarray) -> None:
        if np.array_equal(before, self.quad):
            self._draw_overlay()
            return
        if is_valid_quad(self.quad):
            self._on_quad_change(self.quad.copy())
        else:
            self.quad = before
            self._on_message("Köşeler birbirini geçemez; son geçerli konuma dönüldü.")
        self._draw_overlay()

    def _on_hover(self, event) -> None:
        over = self._corner_at(event.x, event.y) is not None
        self.configure(cursor="hand2" if over else "")

    # --- Çizim ---

    def redraw(self) -> None:
        """Art arda gelen istekleri tek çizimde birleştirir."""
        if self._redraw_pending is None:
            self._redraw_pending = self.after_idle(self._draw)

    def _draw(self) -> None:
        self._redraw_pending = None
        self.delete("all")
        view_w, view_h = self.winfo_width(), self.winfo_height()
        if self.image is None:
            self.create_text(view_w / 2, view_h / 2, text=self.placeholder, fill=t.MUTED,
                             font=self._theme.font, justify="center", width=max(200, view_w - 80))
            return

        # Yalnızca görünen bölgeyi ölçekle: 8x yakınlaştırmada bile sabit maliyet.
        h, w = self.image.shape[:2]
        left, top = self.to_image(0, 0)
        right, bottom = self.to_image(view_w, view_h)
        x0, y0 = max(0, int(left)), max(0, int(top))
        x1, y1 = min(w, int(right) + 2), min(h, int(bottom) + 2)
        if x1 <= x0 or y1 <= y0:
            return
        size = (max(1, round((x1 - x0) * self.scale_factor)), max(1, round((y1 - y0) * self.scale_factor)))
        if self.scale_factor < 1:
            method = cv2.INTER_AREA
        else:
            method = cv2.INTER_NEAREST if self.scale_factor >= 4 else cv2.INTER_LINEAR
        self._photo = ImageTk.PhotoImage(to_pil(cv2.resize(self.image[y0:y1, x0:x1], size, interpolation=method)),
                                         master=self)
        self.create_image(*self.to_screen(x0, y0), image=self._photo, anchor="nw")
        self._draw_overlay()

    def _draw_overlay(self) -> None:
        self.delete("overlay")
        if self.quad is None or self.image is None:
            return
        px = self._theme.px
        points = [self.to_screen(*p) for p in self.quad]
        color = t.ACCENT if is_valid_quad(self.quad) else t.DANGER
        flat = [value for point in points for value in point]
        self.create_polygon(*flat, outline="#0b1f44", fill="", width=px(4), tags="overlay")
        self.create_polygon(*flat, outline=color, fill="", width=px(2), tags="overlay")
        for i, (x, y) in enumerate(points):
            active = i == self.active_corner
            r = px(10 if active else 8)
            self.create_oval(x - r, y - r, x + r, y + r, outline="white", width=px(2), tags="overlay",
                             fill="" if active and self._dragging else color)
        if self._dragging:
            self._draw_loupe()

    def _draw_loupe(self) -> None:
        """Parmağın/imlecin kapattığı köşeyi 3x büyüteçte gösterir."""
        px = self._theme.px
        x, y = self.quad[self.active_corner]
        zoom = max(1.0, self.scale_factor * 3)
        box = px(150)
        half = box / 2 / zoom
        matrix = np.float32([[1 / zoom, 0, x - half - 0.5 + 0.5 / zoom], [0, 1 / zoom, y - half - 0.5 + 0.5 / zoom]])
        border = (22, 18, 16) if self.image.ndim == 3 else 18
        patch = cv2.warpAffine(self.image, matrix, (box, box), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=border)
        self._loupe_photo = ImageTk.PhotoImage(to_pil(patch), master=self)
        # Büyüteç, köşenin bulunmadığı tarafta durur.
        margin = px(14)
        on_left = self.to_screen(x, y)[0] > self.winfo_width() / 2
        lx = margin if on_left else self.winfo_width() - box - margin
        ly = margin
        self.create_image(lx, ly, image=self._loupe_photo, anchor="nw", tags="overlay")
        for i in (self.active_corner - 1, (self.active_corner + 1) % 4):
            dx, dy = (self.quad[i] - self.quad[self.active_corner]) * zoom
            reach = max(abs(dx), abs(dy), 1e-6)
            f = min(1.0, box / 2 / reach)
            self.create_line(lx + box / 2, ly + box / 2, lx + box / 2 + dx * f, ly + box / 2 + dy * f,
                             fill=t.ACCENT_HOVER, width=px(2), tags="overlay")
        self.create_rectangle(lx, ly, lx + box, ly + box, outline="white", width=px(2), tags="overlay")
