"""Ana pencere.

Görünüm (boyut, renkler, yazı tipleri, düğmelerin yeri, sırası ve adı) özgün
uygulamanın aynısıdır; algılama ve görüntü işleme diğer modüllerdedir.
"""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import filedialog, messagebox

import cv2
import numpy as np
from PIL import ImageTk

from . import pdf
from .document import Photo, StoredPage
from .geometry import clamp_point
from .imaging import INPUT_EXTENSIONS, decode_image, read_file, to_pil, write_image
from .worker import Worker

log = logging.getLogger(__name__)

POINT_RADIUS = 8
GRAB_DISTANCE = 15
ZOOM_STEP = 1.15
MIN_ZOOM, MAX_ZOOM = 0.4, 4.0


class DocumentScannerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gelişmiş Belge Tarayıcı & Akıllı Kenar Temizleme Stüdyosu")
        self.root.geometry("1100x750")
        self.root.config(bg="#1e1e1e")
        self.root.report_callback_exception = self._on_unexpected_error
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.photo: Photo | None = None
        self.processed_image: np.ndarray | None = None
        self.processed_mode = ""
        self.scanned_pages: list[StoredPage] = []
        self.showing_result = False  # tuvalde sonuç mu, köşeli fotoğraf mı var

        self.zoom_scale = 1.0
        self.pan = [0.0, 0.0]
        self.scale_factor = 1.0
        self.dragging_point: int | None = None
        self.draft_quad: np.ndarray | None = None  # sürükleme sırasındaki köşeler
        self._pan_from: tuple[int, int] | None = None
        self._redraw_id: str | None = None
        self.worker = Worker(root)

        self._build_controls()
        self._build_canvas()
        self._bind_shortcuts()

    # --- Arayüz kurulumu (özgün düzen) ---

    def _build_controls(self):
        control_frame = tk.Frame(self.root, bg="#252526", pady=8, padx=10)
        control_frame.pack(side=tk.TOP, fill=tk.X)

        def button(text, command, bg="#334155", active="#dc2626"):
            tk.Button(control_frame, text=text, command=command, bg=bg, fg="white", activebackground=active,
                      font=("Segoe UI", 9, "bold"), relief="flat", padx=6, pady=5,
                      cursor="hand2").pack(side=tk.LEFT, padx=2)

        button("📁 Seç [Ctrl+O]", self.load_image)
        button("🔄 Döndür", self.rotate_image)
        button("⚙️ Otomatik Tara [Enter]", self.process_document)
        button("📐 Manuel Perspektif", self.apply_manual_warp, bg="#d97706")

        mode_frame = tk.Frame(control_frame, bg="#252526")
        mode_frame.pack(side=tk.LEFT, padx=6)
        self.color_mode = tk.StringVar(self.root, value="bw")
        for text, value in (("S/B", "bw"), ("Gri", "gray"), ("Renk", "color")):
            tk.Radiobutton(mode_frame, text=text, variable=self.color_mode, value=value, command=self.on_mode_change,
                           bg="#252526", fg="white", selectcolor="#1e1e1e", font=("Segoe UI", 8)).pack(side=tk.LEFT)

        button("➕ Sayfa Ekle", self.add_page_to_batch, bg="#047857")
        button("💾 Görsel", self.save_image)
        button("📄 PDF [Ctrl+S]", self.save_smart_pdf, bg="#b91c1c", active="#991b1b")

    def _build_canvas(self):
        self.canvas_frame = tk.Frame(self.root, bg="#111827", bd=2, relief="groove")
        self.canvas_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
        self.canvas = tk.Canvas(self.canvas_frame, bg="#111827", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<MouseWheel>", self.zoom_image)
        self.canvas.bind("<Button-4>", self.zoom_image)  # Linux tekerleği
        self.canvas.bind("<Button-5>", self.zoom_image)
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<Configure>", lambda _e: self.redraw())

        self.status_label = tk.Label(self.root, text="Durum: Hazır | Hafızadaki Sayfa: 0", bg="#1e1e1e",
                                     fg="#38bdf8", font=("Segoe UI", 9, "bold"), anchor="w", padx=15)
        self.status_label.pack(side=tk.BOTTOM, fill=tk.X, pady=4)

    def _bind_shortcuts(self):
        for keys, action in ((("Control-o", "Control-O"), self.load_image),
                             (("Return", "KP_Enter"), self.process_document),
                             (("Control-s", "Control-S"), self.save_smart_pdf),
                             (("Control-r", "Control-R"), self.rotate_image)):
            for key in keys:
                self.root.bind(f"<{key}>", lambda _e, run=action: run())

    # --- Durum ve arka plan işleri ---

    def update_status(self, text):
        self.status_label.config(text=f"Durum: {text} | Hafızadaki Sayfa: {len(self.scanned_pages)}")

    def _start(self, message, task, done, error_title) -> None:
        """Uzun işi arka planda çalıştırır; sürerken pencere donmaz."""
        self.update_status(message)
        self.dragging_point = self.draft_quad = None
        self.worker.run(task, done, lambda error: self._show_error(error_title, error))

    def _show_error(self, title, error):
        if isinstance(error, PermissionError):
            detail = "Dosya başka bir programda açık olabilir ya da klasöre yazma izniniz yok."
        elif isinstance(error, MemoryError):
            detail = "Bellek yetersiz. Diğer programları kapatıp yeniden deneyin."
        elif isinstance(error, OSError):
            detail = error.strerror or str(error)
        else:
            detail = str(error) or type(error).__name__
        log.error("%s", title, exc_info=error)
        self.update_status(title)
        messagebox.showerror("Hata", f"{title}!\n\n{detail}", parent=self.root)

    def _on_unexpected_error(self, _kind, error, _trace):
        self._show_error("Beklenmeyen hata", error)

    # --- Görsel seçme ve döndürme ---

    def load_image(self):
        if self.worker.busy:
            return
        patterns = [p for ext in INPUT_EXTENSIONS for p in (f"*{ext}", f"*{ext.upper()}")]
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Image Files", patterns)])
        if path:
            self.open_path(path)

    def open_path(self, path):
        def done(image):
            self.photo = Photo(image)
            self.processed_image = None  # önceki belgenin sonucu yeni belgeye karışmasın
            self._show(result=False)
            self.update_status("Görsel yüklendi. Köşeleri ayarlamak için 'Otomatik Tara'ya basın.")

        self._start("Görsel açılıyor...", lambda: decode_image(read_file(path)), done, "Seçilen görsel okunamadı")

    def rotate_image(self):
        if self.photo is None or self.worker.busy:
            return
        self.photo.rotate()
        if self.showing_result:
            self.processed_image = cv2.rotate(self.processed_image, cv2.ROTATE_90_CLOCKWISE)
        else:
            self.processed_image = None
        self._show(result=self.showing_result)
        self.update_status("Görsel 90 derece sağa döndürüldü.")

    # --- Tarama ---

    def process_document(self):
        """Köşeleri bulur ve tarar; emin olamazsa köşeleri kullanıcıya bırakır."""
        if self.worker.busy:
            return
        if self.photo is None:
            messagebox.showerror("Hata", "Lütfen önce bir görsel seçin!", parent=self.root)
            return
        photo, mode = self.photo, self.color_mode.get()

        def task():
            quad, found = photo.detect()
            return quad, photo.render(quad, mode) if found else None

        def done(output):
            quad, image = output
            photo.set_quad(quad)
            if image is None:
                self.processed_image = None
                self._show(result=False)
                self.update_status("Belge kenarları bulunamadı. Mavi köşeleri sürükleyip 'Manuel Perspektif'e basın.")
                return
            self._finish_scan(image, mode)

        self._start("Otomatik köşe ve ışık tespiti yapılıyor", task, done, "Tarama başarısız")

    def apply_manual_warp(self):
        """Sonuç ekrandaysa köşeleri düzenlemeye açar; köşeler ekrandaysa uygular."""
        if self.worker.busy:
            return
        if self.photo is None:
            messagebox.showwarning("Uyarı", "Önce görsel yükleyin ve tarama başlatın!", parent=self.root)
            return
        if self.showing_result or self.photo.quad is None:
            if self.photo.quad is None:
                self.photo.set_quad(self.photo.full_quad())
            self._show(result=False)
            self.update_status("Mavi köşeleri sürükleyin, sonra yeniden 'Manuel Perspektif'e basın.")
            return
        self._render_current()

    def on_mode_change(self):
        """Ekrandaki sonucu, köşeleri yeniden aramadan yeni modda üretir."""
        if self.showing_result and not self.worker.busy and self.color_mode.get() != self.processed_mode:
            self._render_current()

    def _render_current(self):
        photo, quad, mode = self.photo, self.photo.quad.copy(), self.color_mode.get()
        self._start("Sayfa işleniyor...", lambda: photo.render(quad, mode),
                    lambda image: self._finish_scan(image, mode), "Tarama başarısız")

    def _finish_scan(self, image, mode):
        self.processed_image, self.processed_mode = image, mode
        self._show(result=True)
        self.update_status(f"Tarama & Akıllı Kenar Temizleme Tamamlandı ({mode.upper()}).")
        self.on_mode_change()  # işlem sürerken mod değiştirildiyse

    # --- Tuval ---

    def _show(self, result: bool):
        self.showing_result = result
        self.zoom_scale = 1.0
        self.pan = [0.0, 0.0]
        self.redraw()

    def _visible_image(self):
        if self.showing_result:
            return self.processed_image
        return self.photo.image if self.photo else None

    def _update_geometry(self) -> tuple[float, float]:
        """Ölçeği hesaplar, görselin tuvaldeki sol üst köşesini döndürür.

        Çizim, tıklama ve sürükleme hep bu tek dönüşümü kullanır; bu yüzden
        yakınlaştırma veya pencere boyutu köşeleri kaydıramaz.
        """
        h, w = self._visible_image().shape[:2]
        view_w, view_h = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        self.scale_factor = min(view_w / w, view_h / h) * self.zoom_scale
        offsets = []
        for axis, (content, view) in enumerate(((w * self.scale_factor, view_w), (h * self.scale_factor, view_h))):
            limit = max(0.0, (content - view) / 2)
            self.pan[axis] = min(limit, max(-limit, self.pan[axis]))
            offsets.append((view - content) / 2 + self.pan[axis])
        return offsets[0], offsets[1]

    def redraw(self):
        """Art arda gelen istekleri tek çizimde birleştirir."""
        if self._redraw_id is None:
            self._redraw_id = self.canvas.after_idle(self._draw)

    def _draw(self):
        self._redraw_id = None
        self.canvas.delete("all")
        image = self._visible_image()
        if image is None:
            return
        left, top = self._update_geometry()
        scale = self.scale_factor
        h, w = image.shape[:2]
        # Yalnızca görünen bölge ölçeklenir: 4x yakınlaştırma da hızlı kalır.
        x0, y0 = max(0, int(-left / scale)), max(0, int(-top / scale))
        x1 = min(w, int((self.canvas.winfo_width() - left) / scale) + 2)
        y1 = min(h, int((self.canvas.winfo_height() - top) / scale) + 2)
        size = max(1, round((x1 - x0) * scale)), max(1, round((y1 - y0) * scale))
        method = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
        part = to_pil(cv2.resize(image[y0:y1, x0:x1], size, interpolation=method))
        self.img_tk = ImageTk.PhotoImage(part, master=self.canvas)
        self.canvas.create_image(left + x0 * scale, top + y0 * scale, image=self.img_tk, anchor=tk.NW)
        self.draw_interactive_points()

    def _screen_points(self):
        quad = self.draft_quad if self.draft_quad is not None else self.photo.quad
        left, top = self._update_geometry()
        return [(left + x * self.scale_factor, top + y * self.scale_factor) for x, y in quad.tolist()]

    def _editing_corners(self) -> bool:
        return self.photo is not None and self.photo.quad is not None and not self.showing_result

    def draw_interactive_points(self):
        self.canvas.delete("point_tag")
        self.canvas.delete("line_tag")
        if not self._editing_corners():
            return
        points = self._screen_points()
        for i in range(4):
            self.canvas.create_line(*points[i], *points[(i + 1) % 4], fill="#0066ff", width=2, tags="line_tag")
        r = POINT_RADIUS
        for x, y in points:
            self.canvas.create_oval(x - r, y - r, x + r, y + r, fill="#0066ff", outline="white", width=2,
                                    tags="point_tag")

    def zoom_image(self, event):
        """İmlecin altındaki nokta yerinde kalacak şekilde yakınlaştırır."""
        if self._visible_image() is None:
            return
        left, top = self._update_geometry()
        image_x, image_y = (event.x - left) / self.scale_factor, (event.y - top) / self.scale_factor
        closer = event.num == 4 or event.delta > 0
        self.zoom_scale *= ZOOM_STEP if closer else 1 / ZOOM_STEP
        self.zoom_scale = max(MIN_ZOOM, min(self.zoom_scale, MAX_ZOOM))
        left, top = self._update_geometry()
        self.pan[0] += event.x - (left + image_x * self.scale_factor)
        self.pan[1] += event.y - (top + image_y * self.scale_factor)
        self.redraw()

    def on_canvas_click(self, event):
        self.dragging_point = self._pan_from = None
        if self._visible_image() is None or self.worker.busy:
            return
        if self._editing_corners():
            points = np.array(self._screen_points()) - (event.x, event.y)
            nearest = int(np.hypot(*points.T).argmin())
            if np.abs(points[nearest]).max() < GRAB_DISTANCE:
                self.dragging_point = nearest
                self.draft_quad = self.photo.quad.copy()
                # Nokta tam ortasından tutulmadıysa ilk harekette zıplamasın.
                self._grab_offset = points[nearest]
                return
        self._pan_from = (event.x, event.y)

    def on_canvas_drag(self, event):
        if self.dragging_point is not None and self.draft_quad is not None:
            left, top = self._update_geometry()
            x = (event.x + self._grab_offset[0] - left) / self.scale_factor
            y = (event.y + self._grab_offset[1] - top) / self.scale_factor
            self.draft_quad[self.dragging_point] = clamp_point(x, y, *self.photo.size)
            self.draw_interactive_points()
        elif self._pan_from is not None:  # yakınlaştırılmış görseli kaydır
            self.pan[0] += event.x - self._pan_from[0]
            self.pan[1] += event.y - self._pan_from[1]
            self._pan_from = (event.x, event.y)
            self.redraw()

    def on_canvas_release(self, _event):
        self._pan_from = None
        if self.dragging_point is None or self.draft_quad is None:
            return
        moved = not np.array_equal(self.draft_quad, self.photo.quad)
        accepted = self.photo.set_quad(self.draft_quad)
        self.dragging_point = self.draft_quad = None
        if not accepted:
            self.update_status("Köşeler birbirini geçemez; önceki konuma dönüldü.")
        elif moved:
            self.processed_image = None  # eski köşelerle üretilen sonuç artık geçersiz
            self.update_status("Köşe taşındı. Uygulamak için 'Manuel Perspektif'e basın.")
        self.draw_interactive_points()

    # --- Sayfalar ve kaydetme ---

    def add_page_to_batch(self):
        if self.worker.busy:
            return
        if self.processed_image is None:
            messagebox.showwarning("Uyarı", "Önce belgeyi taramalısınız!", parent=self.root)
            return
        image, mode = self.processed_image, self.processed_mode

        def done(page):
            self.scanned_pages.append(page)
            self.update_status("Sayfa hafızaya eklendi.")
            messagebox.showinfo("Sayfa Eklendi", f"Toplam biriken sayfa: {len(self.scanned_pages)}", parent=self.root)

        self._start("Sayfa ekleniyor...", lambda: StoredPage.from_image(image, mode), done, "Sayfa eklenemedi")

    def save_image(self):
        if self.worker.busy:
            return
        if self.processed_image is None:
            messagebox.showwarning("Uyarı", "Önce belgeyi taramalısınız!", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".jpg",
                                            filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")])
        if not path:
            return
        image, bilevel = self.processed_image, self.processed_mode == "bw"
        dpi = max(72, round(max(image.shape[:2]) / 11.69))  # uzun kenar A4 kabulüyle

        def done(_result):
            self.update_status("Görsel kaydedildi.")
            messagebox.showinfo("Başarılı", "Görsel kaydedildi.", parent=self.root)

        self._start("Görsel kaydediliyor...", lambda: write_image(path, image, bilevel, dpi), done,
                    "Görsel kaydedilemedi")

    def save_smart_pdf(self):
        if self.worker.busy:
            return
        if self.scanned_pages:
            renders = [lambda p=page: (p.image(), p.bilevel) for page in self.scanned_pages]
        elif self.processed_image is not None:
            image, bilevel = self.processed_image, self.processed_mode == "bw"
            renders = [lambda: (image, bilevel)]
        else:
            messagebox.showwarning("Uyarı", "Kaydedilecek belge yok!", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".pdf",
                                            filetypes=[("PDF Dosyası", "*.pdf")])
        if not path:
            return
        total = len(renders)

        def progress(number):
            self.worker.report(self.update_status, f"PDF kaydediliyor... {number}/{total}")

        def done(count):
            self.scanned_pages.clear()
            self.update_status("Hazır")
            messagebox.showinfo("Başarılı", f"Toplam {count} sayfalı temiz PDF kaydedildi!", parent=self.root)

        # Hata olursa sayfalar hafızada kalır; kullanıcı yeniden deneyebilir.
        self._start("PDF kaydediliyor...", lambda: pdf.write_pdf(path, renders, progress=progress), done,
                    "PDF kaydedilemedi")

    def close(self):
        if self.scanned_pages and not messagebox.askyesno(
                "Çıkış", "Hafızada PDF olarak kaydedilmemiş sayfalar var. Yine de çıkılsın mı?", parent=self.root):
            return
        self.worker.close()
        self.root.destroy()


def main(paths=()):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    root = tk.Tk()
    app = DocumentScannerApp(root)
    if paths:
        root.after(100, lambda: app.open_path(paths[0]))
    root.mainloop()
