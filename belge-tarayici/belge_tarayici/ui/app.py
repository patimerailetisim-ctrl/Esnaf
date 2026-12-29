"""Ana pencere: kullanıcı eylemlerini belge modeli ve arka plan işlerine bağlar."""

from __future__ import annotations

import logging
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np

from .. import pdf
from ..detection import detect_document
from ..document import Document, Page, make_thumbnail
from ..enhance import EnhanceSettings
from ..geometry import GeometryError
from ..imaging import INPUT_EXTENSIONS, ImageReadError, read_file, write_image
from ..worker import Job, Worker
from . import theme as t
from .page_list import PageList
from .settings_panel import SettingsPanel
from .viewer import Viewer

log = logging.getLogger(__name__)

CORNERS, RESULT = "corners", "result"
RENDER_DELAY_MS = 120  # kaydırıcı sürüklenirken her adımda işlem başlatma
TITLE = "Belge Tarayıcı"


class ScannerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.document = Document()
        self.worker = Worker(root)
        self.view_mode = CORNERS
        self.dirty = False
        self._batch: Job | None = None
        self._preview: Job | None = None
        self._render_timer: str | None = None
        self._result: tuple | None = None  # (sayfa imzası, görsel)
        self._last_folder: str | None = None

        self.theme = t.Theme(root)
        root.title(TITLE)
        px = self.theme.px
        width = min(px(1280), root.winfo_screenwidth() - 40)
        height = min(px(820), root.winfo_screenheight() - 80)
        root.geometry(f"{width}x{height}")
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = self._on_unexpected_error

        self._build()
        root.update_idletasks()  # en küçük boyut: hiçbir düğme kırpılmasın
        root.minsize(min(max(px(900), root.winfo_reqwidth()), width), min(px(640), height))
        self._bind_shortcuts()
        self._show_current()
        self.set_status("Hazır")

    # --- Arayüz kurulumu ---

    def _build(self) -> None:
        px = self.theme.px
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        self._build_toolbar().grid(row=0, column=0, sticky="ew")

        body = ttk.Frame(self.root, style="Page.TFrame")
        body.grid(row=1, column=0, sticky="nsew", pady=(1, 1))
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self._build_pages(body).grid(row=0, column=0, sticky="ns")
        self._build_viewer(body).grid(row=0, column=1, sticky="nsew", padx=1)
        self.settings = SettingsPanel(body, self.theme, self._on_settings, self.apply_settings_to_all)
        self.settings.grid(row=0, column=2, sticky="ns")

        status = ttk.Frame(self.root, style="Bar.TFrame", padding=(px(14), px(6)))
        status.grid(row=2, column=0, sticky="ew")
        status.columnconfigure(0, weight=1)
        self.status = ttk.Label(status, style="Muted.TLabel")
        self.status.grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(status, length=px(180))
        self.cancel_button = ttk.Button(status, text="İptal", style="Small.TButton", command=self.cancel_batch,
                                        takefocus=False)
        self.page_count = ttk.Label(status, style="Muted.TLabel")
        self.page_count.grid(row=0, column=3, sticky="e", padx=(px(14), 0))

    def _button(self, parent, text, command, tooltip, style="TButton") -> ttk.Button:
        button = ttk.Button(parent, text=text, command=command, style=style, takefocus=False)
        t.Tooltip(button, tooltip, self.theme)
        return button

    def _build_toolbar(self) -> ttk.Frame:
        px = self.theme.px
        bar = ttk.Frame(self.root, style="Bar.TFrame", padding=(px(14), px(10)))
        self.add_button = self._button(bar, "Görsel Ekle", self.open_files,
                                       "Bir veya birden çok fotoğrafı sayfa olarak ekle  (Ctrl+O)")
        self.left_button = self._button(bar, "Sola Döndür", lambda: self.rotate(3), "90° sola  (Ctrl+Shift+R)")
        self.right_button = self._button(bar, "Sağa Döndür", lambda: self.rotate(1), "90° sağa  (Ctrl+R)")
        self.detect_button = self._button(bar, "Otomatik Tara", self.auto_scan,
                                          "Köşeleri yeniden bul ve sonucu göster  (Ctrl+D)")
        self.warp_button = self._button(bar, "Perspektifi Uygula", self.apply_corners,
                                        "Ekrandaki köşelerle sonucu göster  (Enter)")
        self.pdf_button = self._button(bar, "PDF Kaydet", self.save_pdf,
                                       "Bütün sayfaları sırayla tek PDF yap  (Ctrl+S)", "Primary.TButton")
        self.image_button = self._button(bar, "Görsel Kaydet", self.save_image,
                                         "Bu sayfayı JPEG, PNG veya TIFF kaydet  (Ctrl+E)")
        gaps = {self.left_button: px(18), self.detect_button: px(18)}
        for button in (self.add_button, self.left_button, self.right_button, self.detect_button, self.warp_button):
            button.pack(side="left", padx=(gaps.get(button, 0), px(6)))
        self.pdf_button.pack(side="right")
        self.image_button.pack(side="right", padx=px(6))
        return bar

    def _build_pages(self, parent) -> ttk.Frame:
        px = self.theme.px
        panel = ttk.Frame(parent, style="Bar.TFrame")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)
        ttk.Label(panel, text="Sayfalar", style="Heading.TLabel").grid(
            row=0, column=0, sticky="w", padx=px(12), pady=(px(12), px(4)))
        self.page_list = PageList(panel, self.theme, self.document, self.select_page, self.move_page)
        self.page_list.grid(row=1, column=0, sticky="nsew")
        tools = ttk.Frame(panel, style="Bar.TFrame", padding=px(8))
        tools.grid(row=2, column=0, sticky="ew")
        tools.columnconfigure((0, 1), weight=1, uniform="tools")
        self.up_button = self._button(tools, "Yukarı", lambda: self.shift_page(-1), "Sayfayı öne al  (Ctrl+↑)",
                                      "Small.TButton")
        self.down_button = self._button(tools, "Aşağı", lambda: self.shift_page(1), "Sayfayı sona al  (Ctrl+↓)",
                                        "Small.TButton")
        self.duplicate_button = self._button(
            tools, "Çoğalt", self.duplicate_page,
            "Aynı fotoğraftan ikinci sayfa üret\n(ör. açık kitabın iki sayfası)", "Small.TButton")
        self.delete_button = self._button(tools, "Sil", self.delete_page, "Sayfayı sil  (Delete)", "Small.TButton")
        self.clear_button = self._button(tools, "Tümünü Temizle", self.clear_pages, "Yeni belgeye başla  (Ctrl+N)",
                                         "Small.TButton")
        for i, button in enumerate((self.up_button, self.down_button, self.duplicate_button, self.delete_button)):
            button.grid(row=i // 2, column=i % 2, sticky="ew", padx=px(2), pady=px(2))
        self.clear_button.grid(row=2, column=0, columnspan=2, sticky="ew", padx=px(2), pady=px(2))
        return panel

    def _build_viewer(self, parent) -> ttk.Frame:
        px = self.theme.px
        frame = ttk.Frame(parent, style="Page.TFrame")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        strip = ttk.Frame(frame, style="Bar.TFrame", padding=(px(10), px(8)))
        strip.grid(row=0, column=0, sticky="ew", pady=(0, 1))
        self.view_var = tk.StringVar(self.root, CORNERS)
        self.view_buttons = []
        for text, value in (("Köşeler", CORNERS), ("Sonuç", RESULT)):
            button = ttk.Radiobutton(strip, text=text, value=value, variable=self.view_var, takefocus=False,
                                     style="Segment.TRadiobutton", command=lambda: self.set_view(self.view_var.get()))
            t.Tooltip(button, "Özgün fotoğraf / taranmış sayfa  (Boşluk)", self.theme)
            button.pack(side="left")
            self.view_buttons.append(button)
        self.full_button = self._button(strip, "Tüm Görsel", self.reset_corners,
                                        "Köşeleri görselin kenarlarına taşı", "Small.TButton")
        self.full_button.pack(side="left", padx=px(10))
        self.fit_button = self._button(strip, "Sığdır", lambda: self.viewer.fit(), "Pencereye sığdır  (Ctrl+0)",
                                       "Small.TButton")
        self.zoom_in = self._button(strip, "+", lambda: self.viewer.zoom_by(1.25), "Yakınlaştır  (Ctrl++)",
                                    "Small.TButton")
        self.zoom_out = self._button(strip, "−", lambda: self.viewer.zoom_by(0.8), "Uzaklaştır  (Ctrl+-)",
                                     "Small.TButton")
        for button in (self.zoom_in, self.zoom_out):
            button.configure(width=3)
        self.zoom_label = ttk.Label(strip, style="Muted.TLabel", width=6, anchor="center")
        self.fit_button.pack(side="right", padx=(px(6), 0))
        self.zoom_in.pack(side="right")
        self.zoom_label.pack(side="right")
        self.zoom_out.pack(side="right")

        self.viewer = Viewer(frame, self.theme, self._on_corners_moved, lambda m: self.set_status(m, "warning"),
                             lambda s: self.zoom_label.configure(text=f"%{s * 100:.0f}"))
        self.viewer.grid(row=1, column=0, sticky="nsew")
        return frame

    def _bind_shortcuts(self) -> None:
        def bind(keys: tuple[str, ...], action) -> None:
            for key in keys:
                self.root.bind(f"<{key}>", lambda _e, run=action: (run(), "break")[1])

        # Büyük harfli karşılıklar Caps Lock açıkken de çalışması için.
        bind(("Control-o", "Control-O"), self.open_files)
        bind(("Control-s", "Control-S"), self.save_pdf)
        bind(("Control-e", "Control-E"), self.save_image)
        bind(("Control-d", "Control-D"), self.auto_scan)
        bind(("Control-n", "Control-N"), self.clear_pages)
        bind(("Control-r",), lambda: self.rotate(1))
        bind(("Control-Shift-R", "Control-Shift-r"), lambda: self.rotate(3))
        bind(("Return", "KP_Enter"), self.apply_corners)
        bind(("space",), lambda: self.set_view(CORNERS if self.view_mode == RESULT else RESULT))
        bind(("Delete",), self.delete_page)
        bind(("Control-Up",), lambda: self.shift_page(-1))
        bind(("Control-Down",), lambda: self.shift_page(1))
        bind(("Prior",), lambda: self._step_page(-1))
        bind(("Next",), lambda: self._step_page(1))
        bind(("Control-plus", "Control-equal", "Control-KP_Add"), lambda: self.viewer.zoom_by(1.25))
        bind(("Control-minus", "Control-KP_Subtract"), lambda: self.viewer.zoom_by(0.8))
        bind(("Control-0", "Control-KP_0"), lambda: self.viewer.fit())
        bind(("Escape",), self.cancel_batch)

    # --- Durum ---

    def set_status(self, text: str, kind: str = "info") -> None:
        colors = {"info": t.MUTED, "success": t.SUCCESS, "warning": t.WARNING, "error": t.DANGER}
        self.status.configure(text=text, foreground=colors[kind])

    def _refresh_controls(self) -> None:
        def enable(condition: bool, *widgets) -> None:
            for widget in widgets:
                widget.state(["!disabled" if condition else "disabled"])

        count, index = len(self.document), self.document.current_index
        has_page, busy = count > 0, self._batch is not None
        enable(not busy, self.add_button)
        enable(has_page and not busy, self.pdf_button, self.image_button)
        enable(has_page, self.left_button, self.right_button, self.detect_button, self.warp_button, self.full_button,
               self.duplicate_button, self.delete_button, self.clear_button, self.fit_button,
               self.zoom_in, self.zoom_out, *self.view_buttons)
        enable(count > 1, self.settings.apply_all)
        enable(has_page and index > 0, self.up_button)
        enable(has_page and index < count - 1, self.down_button)
        self.page_count.configure(text=f"Sayfa {index + 1} / {count}" if has_page else "Sayfa yok")

    def _document_changed(self) -> None:
        self.dirty = len(self.document) > 0
        self.page_list.refresh()
        self._refresh_controls()

    # --- Görüntüleme ---

    @staticmethod
    def _signature(page: Page) -> tuple:
        return id(page.data), page.turns, page.quad.tobytes(), page.settings

    def _show_current(self, keep_view: bool = False) -> None:
        """Seçili sayfayı, etkin görünümde (köşeler veya sonuç) gösterir."""
        page = self.document.current
        self.view_var.set(self.view_mode)
        self._refresh_controls()
        if page is None:
            self._cancel_preview()
            self._result = None
            self.viewer.set_placeholder(
                "Belge fotoğrafı eklemek için “Görsel Ekle” düğmesine basın\nveya Ctrl+O kullanın.")
            return
        source = page.source_if_cached()
        if self.view_mode == CORNERS and source is not None:
            self.viewer.show(source, page.quad, keep_view or self.viewer.image is source)
        elif self._has_result(page) and self.view_mode == RESULT:
            self.viewer.show(self._result[1], None, keep_view)
            self._describe_result()
        elif not keep_view:
            self.viewer.set_placeholder("Hazırlanıyor…")
        self._start_preview(page)

    def _has_result(self, page: Page) -> bool:
        return self._result is not None and self._result[0] == self._signature(page)

    def _cancel_preview(self) -> None:
        if self._render_timer:
            self.root.after_cancel(self._render_timer)
            self._render_timer = None
        if self._preview:
            self._preview.cancel()
            self._preview = None

    def _schedule_preview(self) -> None:
        """Hızlı art arda değişikliklerde yalnızca sonuncusunu işler."""
        self._cancel_preview()

        def start():
            self._render_timer = None
            if self.document.current is not None:
                self._start_preview(self.document.current)

        self._render_timer = self.root.after(RENDER_DELAY_MS, start)

    def _start_preview(self, page: Page) -> None:
        self._cancel_preview()
        source_ready = page.source_if_cached() is not None
        if self._has_result(page) and source_ready:
            return
        snapshot, signature = page.snapshot(), self._signature(page)
        cached = self._result[1] if self._has_result(page) else None
        if self.view_mode == RESULT and cached is None:
            self.set_status("Sayfa işleniyor…")

        def task(job: Job):
            if job.is_cancelled():
                return None
            source = snapshot.source()
            job.report(self._source_ready, job, page.id, source)
            if cached is not None:
                return cached, None
            image = snapshot.render()
            return image, make_thumbnail(image)

        def done(output):
            # Bu arada sayfa değiştiyse eski sonuç ekrana gelmesin.
            if output is None or self._preview is not job:
                return
            self._preview = None
            image, thumbnail = output
            self._result = (signature, image)
            if thumbnail is not None:
                page.thumbnail = thumbnail
                self.page_list.refresh()
            if self.view_mode == RESULT:
                self.viewer.show(image, None, keep_view=True)
                self._describe_result()

        def failed(error):
            if self._preview is job:
                self._preview = None
                self._report_failure("Sayfa işlenemedi", error)

        job = self._preview = self.worker.submit(task, done, failed, lane="preview")

    def _source_ready(self, job: Job, page_id: int, source: np.ndarray) -> None:
        page = self.document.current
        if self._preview is not job or page is None or page.id != page_id or self.view_mode != CORNERS:
            return
        if self.viewer.image is not source:
            self.viewer.show(source, page.quad)

    def set_view(self, mode: str) -> None:
        if self.document.current is None:
            return
        self.view_mode = mode
        self._show_current()
        if mode == CORNERS:
            self._describe_corners()

    def _describe_result(self) -> None:
        height, width = self._result[1].shape[:2]
        self.set_status(f"Sonuç hazır: {width} × {height} piksel", "success")

    def _describe_corners(self) -> None:
        page = self.document.current
        if page is None:
            return
        if page.detected:
            self.set_status("Köşeleri sürükleyerek düzeltin, sonra Enter'a basın.")
        else:
            self.set_status("Belge kenarları güvenle bulunamadı; köşeleri elle yerleştirin.", "warning")

    # --- Düzenleme ---

    def _on_corners_moved(self, quad: np.ndarray) -> None:
        page = self.document.current
        if page is None:
            return
        page.set_quad(quad)
        page.detected = True  # kullanıcı onayladı
        self._document_changed()
        self._schedule_preview()
        self.set_status("Köşeler güncellendi. Sonucu görmek için Enter'a basın.")

    def reset_corners(self) -> None:
        page = self.document.current
        if page is not None:
            page.reset_quad()
            page.detected = True
            self._document_changed()
            self.set_view(CORNERS)

    def apply_corners(self) -> None:
        """Ekrandaki köşelerle perspektif düzeltip sonucu gösterir."""
        if self.document.current is None:
            self.set_status("Önce bir görsel ekleyin (Ctrl+O).", "warning")
            return
        self.set_view(RESULT)

    def auto_scan(self) -> None:
        """Köşeleri baştan arar ve sonucu gösterir."""
        page = self.document.current
        if page is None:
            self.set_status("Önce bir görsel ekleyin (Ctrl+O).", "warning")
            return
        self._cancel_preview()
        self.set_status("Belge kenarları aranıyor…")
        snapshot = page.snapshot()

        def done(detection):
            if self._preview is not job:
                return
            self._preview = None
            if detection.found:
                page.set_quad(detection.quad)
            page.detected, page.confidence = detection.found, detection.confidence
            self._document_changed()
            # Bulunamadıysa mevcut köşeleri bozmadan kullanıcıyı düzeltmeye yönlendir.
            self.set_view(RESULT if detection.found else CORNERS)

        def failed(error):
            if self._preview is job:
                self._preview = None
                self._report_failure("Köşe algılama başarısız", error)

        job = self._preview = self.worker.submit(
            lambda _job: detect_document(snapshot.source()), done, failed, lane="preview")

    def rotate(self, quarter_turns: int) -> None:
        page = self.document.current
        if page is None:
            return
        page.rotate(quarter_turns)
        page.thumbnail = np.ascontiguousarray(np.rot90(page.thumbnail, -quarter_turns))
        self._document_changed()
        self._show_current()

    def _on_settings(self, settings: EnhanceSettings) -> None:
        page = self.document.current
        if page is None or page.settings == settings:
            return
        page.settings = settings
        self._document_changed()
        if self.view_mode != RESULT:
            self.view_mode = RESULT
            self.view_var.set(RESULT)
            self.viewer.set_placeholder("Hazırlanıyor…")
        self.set_status("Sayfa işleniyor…")
        self._schedule_preview()

    def apply_settings_to_all(self) -> None:
        """Geçerli ayarları her sayfaya yayar ve küçük resimleri yeniler."""
        if len(self.document) < 2 or self._batch is not None:
            return
        settings = self.settings.current()
        for page in self.document.pages:
            page.settings = settings
        self._document_changed()
        self._show_current(keep_view=True)
        pages = [(page, page.snapshot(), self._signature(page)) for page in self.document.pages]

        def task(job: Job):
            for number, (page, snapshot, signature) in enumerate(pages, 1):
                if job.is_cancelled():
                    break
                job.report(self._update_thumbnail, page, signature, make_thumbnail(snapshot.render()))
                job.report(self._set_progress, number, len(pages))

        self._start_batch(task, len(pages), "Ayarlar bütün sayfalara uygulanıyor…",
                          lambda _r: self.set_status("Ayarlar bütün sayfalara uygulandı.", "success"),
                          "Ayarlar uygulanamadı")

    def _update_thumbnail(self, page: Page, signature: tuple, thumbnail: np.ndarray) -> None:
        if self._signature(page) == signature:
            page.thumbnail = thumbnail
            self.page_list.refresh()

    # --- Sayfalar ---

    def select_page(self, index: int) -> None:
        if index == self.document.current_index:
            return
        self.document.select(index)
        self.settings.load(self.document.current.settings)
        self._page_selected()

    def _page_selected(self) -> None:
        self.page_list.refresh()
        if self.document.current is not None:
            self.page_list.reveal(self.document.current_index)
        self._show_current()
        if self.view_mode == CORNERS:
            self._describe_corners()

    def _step_page(self, step: int) -> None:
        index = self.document.current_index + step
        if 0 <= index < len(self.document):
            self.select_page(index)

    def move_page(self, source: int, target: int) -> None:
        self.document.move(source, target)
        self._document_changed()
        self.page_list.reveal(self.document.current_index)
        self.set_status(f"Sayfa {source + 1}, {target + 1}. sıraya taşındı.")

    def shift_page(self, step: int) -> None:
        index = self.document.current_index
        if self.document.current is not None and 0 <= index + step < len(self.document):
            self.move_page(index, index + step)

    def duplicate_page(self) -> None:
        if self.document.current is not None:
            self.document.duplicate(self.document.current_index)
            self._document_changed()
            self._page_selected()

    def delete_page(self) -> None:
        index = self.document.current_index
        if self.document.current is None or not messagebox.askyesno(
                TITLE, f"Sayfa {index + 1} silinsin mi?", parent=self.root):
            return
        self.document.remove(index)
        self._document_changed()
        if self.document.current is not None:
            self.settings.load(self.document.current.settings)
        self._page_selected()
        self.set_status(f"Sayfa {index + 1} silindi.")

    def clear_pages(self) -> None:
        if not len(self.document) or self._batch is not None:
            return
        if self.dirty and not messagebox.askyesno(
                TITLE, "Kaydedilmemiş sayfalar silinecek. Devam edilsin mi?", parent=self.root):
            return
        self.document.clear()
        self.view_mode = CORNERS
        self._document_changed()
        self._show_current()
        self.set_status("Yeni belge")

    # --- Toplu işler ---

    def _start_batch(self, task, total: int, message: str, done, error_title: str) -> None:
        self.set_status(message)
        self.progress.configure(maximum=total, value=0)
        self.progress.grid(row=0, column=1, padx=self.theme.px(10))
        self.cancel_button.state(["!disabled"])
        self.cancel_button.grid(row=0, column=2)

        def finish() -> None:
            self._batch = None
            self.progress.grid_remove()
            self.cancel_button.grid_remove()
            self._refresh_controls()

        def succeeded(result):
            cancelled = job.is_cancelled()
            finish()
            if cancelled:
                self.set_status("İşlem iptal edildi.", "warning")
            done(result)

        def failed(error):
            finish()
            if isinstance(error, pdf.ExportCancelled):
                self.set_status("İşlem iptal edildi; dosya yazılmadı.", "warning")
            else:
                self._report_failure(error_title, error)

        job = self._batch = self.worker.submit(task, succeeded, failed)
        self._refresh_controls()

    def _set_progress(self, value: int, total: int) -> None:
        if self._batch is not None:
            self.progress.configure(value=value)
            self.page_count.configure(text=f"{value} / {total}")

    def cancel_batch(self) -> None:
        if self._batch is not None:
            self._batch.cancel()
            self.cancel_button.state(["disabled"])
            self.set_status("İptal ediliyor…", "warning")

    def open_files(self) -> None:
        if self._batch is not None:
            return
        patterns = [p for ext in INPUT_EXTENSIONS for p in (f"*{ext}", f"*{ext.upper()}")]
        paths = filedialog.askopenfilenames(
            parent=self.root, title="Belge fotoğraflarını seçin", initialdir=self._last_folder,
            filetypes=[("Görseller", patterns), ("Tüm dosyalar", "*.*")])
        if paths:
            self.import_files(self.root.tk.splitlist(paths))

    def import_files(self, paths) -> None:
        """Dosyaları seçim sırasıyla sayfa yapar; bozuk dosya diğerlerini durdurmaz."""
        paths = [Path(p) for p in paths]
        if not paths or self._batch is not None:
            return
        self._last_folder = str(paths[0].parent)
        settings, first_new = self.settings.current(), len(self.document)
        added, problems = [], []

        def task(job: Job):
            for number, path in enumerate(paths, 1):
                if job.is_cancelled():
                    break
                try:
                    page = Page.from_bytes(path.name, read_file(path), settings)
                    page.thumbnail = make_thumbnail(page.render())
                except (ImageReadError, GeometryError) as error:
                    text = str(error)
                    problems.append(text if path.name in text else f"{path.name}: {text}")
                except MemoryError:
                    problems.append(f"{path.name}: bellek yetersiz")
                else:
                    job.report(self._add_page, page, added)
                job.report(self._set_progress, number, len(paths))

        def done(_result):
            if added:
                if len(self.document) > first_new:
                    self.document.select(first_new)
                    self.settings.load(self.document.current.settings)
                self.view_mode = CORNERS
                self._page_selected()
                weak = sum(not page.detected for page in added)
                if len(added) > 1:
                    text = f"{len(added)} sayfa eklendi."
                    if weak:
                        text += f" {weak} sayfada köşeler bulunamadı (! işaretli); elle düzeltin."
                    self.set_status(text, "warning" if weak else "success")
            if problems:
                if not added:
                    self.set_status("Hiçbir görsel eklenemedi.", "error")
                messagebox.showerror(TITLE, "Bazı dosyalar açılamadı:\n\n" + "\n".join(problems[:12]),
                                     parent=self.root)

        self._start_batch(task, len(paths), "Görseller açılıyor ve belge kenarları aranıyor…", done,
                          "Görseller eklenemedi")

    def _add_page(self, page: Page, added: list) -> None:
        first = not len(self.document)
        self.document.add(page)
        added.append(page)
        self._document_changed()
        if first:
            self.view_mode = CORNERS
            self._show_current()

    def save_pdf(self) -> None:
        if not len(self.document):
            self.set_status("Kaydedilecek sayfa yok.", "warning")
            return
        if self._batch is not None:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="PDF kaydet", initialdir=self._last_folder, defaultextension=".pdf",
            initialfile=Path(self.document.pages[0].name).stem + ".pdf", filetypes=[("PDF dosyası", "*.pdf")])
        if path:
            self.export_pdf(path)

    def export_pdf(self, path) -> None:
        pages = [page.snapshot() for page in self.document.pages]
        paper, quality = self.settings.paper.get(), pdf.QUALITIES[self.settings.quality.get()]
        # Kayıt sürerken yapılan değişiklikler "kaydedilmemiş" sayılmalı.
        saved_state = self._state()

        def task(job: Job):
            renders = [lambda p=page: (p.render(), p.is_bilevel) for page in pages]
            return pdf.write_pdf(path, renders, paper, quality, cancelled=job.is_cancelled,
                                 progress=lambda n: job.report(self._set_progress, n, len(pages)))

        def done(count):
            self.dirty = self._state() != saved_state
            self.set_status(f"{count} sayfalık PDF kaydedildi: {path}", "success")
            messagebox.showinfo(TITLE, f"{count} sayfalık PDF kaydedildi:\n{path}", parent=self.root)

        self._start_batch(task, len(pages), "PDF hazırlanıyor…", done, "PDF kaydedilemedi")

    def _state(self) -> list[tuple]:
        return [self._signature(page) for page in self.document.pages]

    def save_image(self) -> None:
        page = self.document.current
        if page is None:
            self.set_status("Kaydedilecek sayfa yok.", "warning")
            return
        if self._batch is not None:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Görseli kaydet", initialdir=self._last_folder, defaultextension=".jpg",
            initialfile=f"{Path(page.name).stem}_tarama.jpg",
            filetypes=[("JPEG", "*.jpg"), ("PNG (kayıpsız)", "*.png"), ("TIFF (kayıpsız)", "*.tif")])
        if path:
            self.export_image(path)

    def export_image(self, path) -> None:
        page = self.document.current.snapshot()

        def task(_job: Job):
            image = page.render()
            dpi = round(max(image.shape[:2]) / 11.69)  # uzun kenar A4 kabulüyle
            write_image(path, image, page.is_bilevel, max(72, dpi))

        self._start_batch(task, 1, "Görsel kaydediliyor…",
                          lambda _r: self.set_status(f"Görsel kaydedildi: {path}", "success"),
                          "Görsel kaydedilemedi")

    # --- Hatalar ve kapanış ---

    def _report_failure(self, title: str, error: BaseException) -> None:
        if isinstance(error, PermissionError):
            detail = "Dosyaya yazılamadı. Dosya başka bir programda açık olabilir ya da klasöre yazma izniniz yok."
        elif isinstance(error, OSError):
            detail = f"Dosya işlemi başarısız: {error.strerror or error}"
        elif isinstance(error, MemoryError):
            detail = "Bellek yetersiz. Diğer programları kapatıp yeniden deneyin."
        else:
            detail = str(error) or type(error).__name__
        log.error("%s", title, exc_info=error)
        self.set_status(f"{title}.", "error")
        messagebox.showerror(TITLE, f"{title}.\n\n{detail}", parent=self.root)

    def _on_unexpected_error(self, _kind, error, _trace) -> None:
        self._report_failure("Beklenmeyen hata", error)

    def quit(self) -> None:
        if self._batch is not None:
            question = "Süren işlem iptal edilip uygulama kapatılsın mı?"
        elif self.dirty:
            question = "PDF olarak kaydedilmemiş sayfalar var. Yine de çıkılsın mı?"
        else:
            question = None
        if question and not messagebox.askyesno(TITLE, question, parent=self.root):
            return
        self.worker.close()
        self.root.destroy()


def main(paths=()) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    t.enable_high_dpi()
    root = tk.Tk()
    app = ScannerApp(root)
    if paths:
        root.after(100, lambda: app.import_files(paths))
    root.mainloop()
