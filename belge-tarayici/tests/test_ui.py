"""Arayüz testleri: gerçek pencere, gerçek fare ve klavye olayları.

Ekran yoksa atlanır. Linux sunucuda:  xvfb-run -a python -m pytest
"""

import gc
import time
import tkinter as tk

import numpy as np
import pypdfium2
import pytest
from PIL import Image

from belge_tarayici import app as app_module
from belge_tarayici.app import DocumentScannerApp
from synth import corner_error, make_page, make_photo, make_qr_page


def save(folder, name, photo):
    path = folder / name
    Image.fromarray(photo[:, :, ::-1]).save(path, quality=95)
    return path


@pytest.fixture(scope="module")
def photos(tmp_path_factory):
    """Kullanıcının istediği beş belge türü: (dosya, gerçek köşeler)."""
    folder = tmp_path_factory.mktemp("fotoğraflar")
    dense = make_page(1240, 1754)
    dense[1300:1600] = dense[300:600]
    scenes = {
        "qr": dict(page=make_qr_page(300, (620, 70)), angle=5, tilt=0.1),
        "qrsız": dict(kind="wood", angle=-6, tilt=0.1),
        "yoğun": dict(page=dense, angle=2, tilt=0.03, fill=0.9),
        "gölgeli": dict(kind="gray", light="shadow", angle=3, tilt=0.08),
        "eğik": dict(kind="green", angle=24, tilt=0.25),
    }
    result = {}
    for name, options in scenes.items():
        photo, truth = make_photo(size=(1050, 1400), **options)
        result[name] = save(folder, f"{name}.jpg", photo), truth
    return result


@pytest.fixture
def ui(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Ekran yok: {error}")
    app = DocumentScannerApp(root)
    app.shown, app.answer, app.path = [], True, ""

    def record(kind, value=lambda: None):
        def show(_title, message, **_options):
            app.shown.append((kind, message))
            return value()
        return show

    for name, kind in (("showerror", "error"), ("showwarning", "warning"), ("showinfo", "info")):
        monkeypatch.setattr(app_module.messagebox, name, record(kind))
    monkeypatch.setattr(app_module.messagebox, "askyesno", record("ask", lambda: app.answer))
    monkeypatch.setattr(app_module.filedialog, "asksaveasfilename", lambda **_k: str(app.path))
    monkeypatch.setattr(app_module.filedialog, "askopenfilename", lambda **_k: str(app.path))
    settle(app)
    yield app
    unexpected = [message for kind, message in app.shown if "Beklenmeyen" in message]
    if alive(root):
        app.scanned_pages.clear()
        app.close()
    gc.collect()  # Tk nesneleri başka iş parçacığında toplanmasın
    assert not unexpected


def alive(root):
    try:
        return bool(root.winfo_exists())
    except tk.TclError:
        return False


def settle(app, timeout=20):
    end = time.monotonic() + timeout
    app.root.update()
    while app.worker.busy:
        assert time.monotonic() < end, "zaman aşımı"
        app.root.update()
        time.sleep(0.002)
    app.root.update()


def buttons(app):
    def walk(widget):
        for child in widget.winfo_children():
            if child.winfo_class() in ("Button", "Radiobutton"):
                yield child
            yield from walk(child)
    return {child.cget("text"): child for child in walk(app.root)}


def click(app, text):
    buttons(app)[text].invoke()
    settle(app)


def press(app, key):
    app.canvas.focus_force()
    app.root.update()
    app.canvas.event_generate(f"<{key}>")
    settle(app)


def load(app, path):
    app.path = path
    press(app, "Control-o")


def drag(app, start, end, steps=6):
    canvas = app.canvas
    canvas.event_generate("<Button-1>", x=round(start[0]), y=round(start[1]))
    for k in range(1, steps + 1):
        x, y = np.add(start, np.subtract(end, start) * k / steps)
        canvas.event_generate("<B1-Motion>", x=round(x), y=round(y))
        app.root.update()
    canvas.event_generate("<ButtonRelease-1>", x=round(end[0]), y=round(end[1]))
    app.root.update()


def edit_corners(app, path):
    load(app, path)
    press(app, "Return")
    click(app, "📐 Manuel Perspektif")
    assert not app.showing_result


# --- Testler ---


def test_interface_is_the_original_one(ui):
    """Düğmelerin adı, sırası, rengi ve pencere boyutu değişmemeli."""
    expected = [("📁 Seç [Ctrl+O]", "#334155"), ("🔄 Döndür", "#334155"), ("⚙️ Otomatik Tara [Enter]", "#334155"),
                ("📐 Manuel Perspektif", "#d97706"), ("S/B", "#252526"), ("Gri", "#252526"), ("Renk", "#252526"),
                ("➕ Sayfa Ekle", "#047857"), ("💾 Görsel", "#334155"), ("📄 PDF [Ctrl+S]", "#b91c1c")]
    found = sorted(buttons(ui).values(), key=lambda b: b.winfo_rootx())
    assert [(b.cget("text"), b.cget("bg")) for b in found] == expected
    assert (ui.root.winfo_width(), ui.root.winfo_height()) == (1100, 750)
    assert ui.root.title() == "Gelişmiş Belge Tarayıcı & Akıllı Kenar Temizleme Stüdyosu"
    assert ui.color_mode.get() == "bw"
    assert ui.status_label.cget("text") == "Durum: Hazır | Hafızadaki Sayfa: 0"


@pytest.mark.parametrize("name", ["qr", "qrsız", "yoğun", "gölgeli", "eğik"])
def test_whole_page_is_scanned(ui, photos, name):
    path, truth = photos[name]
    load(ui, path)
    press(ui, "Return")
    assert ui.showing_result and not ui.shown
    assert corner_error(ui.photo.quad, truth) < 1.5
    result = ui.processed_image
    assert set(np.unique(result)) == {0, 255}
    assert result.shape[1] / result.shape[0] == pytest.approx(1 / np.sqrt(2), rel=0.02)
    border = np.concatenate([np.rot90(result, k)[:12].ravel() for k in range(4)])
    assert border.mean() > 250  # masa zemini kalmadı
    assert 0.02 < (result == 0).mean() < 0.35  # yazı var, sayfa beyaz


def test_actions_without_an_image_only_warn(ui):
    for text in buttons(ui):
        if "Seç" not in text:
            click(ui, text)
    for key in ("Control-r", "Button-4", "Control-s"):
        press(ui, key)
    drag(ui, (100, 100), (200, 200))
    assert {kind for kind, _ in ui.shown} == {"error", "warning"}


def test_manual_correction_flow(ui, photos):
    path, _ = photos["qrsız"]
    edit_corners(ui, path)
    before = ui.photo.quad.copy()
    drag(ui, ui._screen_points()[2], np.subtract(ui._screen_points()[2], (60, 80)))
    expected = before[2] - np.array([60, 80]) / ui.scale_factor
    assert np.allclose(ui.photo.quad[2], expected, atol=1.5 / ui.scale_factor)
    assert np.array_equal(ui.photo.quad[[0, 1, 3]], before[[0, 1, 3]])
    manual = ui.photo.quad.copy()
    click(ui, "📐 Manuel Perspektif")
    assert ui.showing_result and np.array_equal(ui.photo.quad, manual)
    assert np.array_equal(ui.processed_image, ui.photo.render(manual, "bw"))


def test_manual_correction_works_before_any_scan(ui, photos):
    load(ui, photos["qr"][0])
    click(ui, "📐 Manuel Perspektif")
    assert np.array_equal(ui.photo.quad, ui.photo.full_quad()) and not ui.showing_result
    click(ui, "📐 Manuel Perspektif")
    assert ui.showing_result


def test_zoom_pan_and_resize_never_move_corners(ui, photos):
    edit_corners(ui, photos["eğik"][0])
    before = ui.photo.quad.copy()
    for corner in range(4):
        ui.zoom_scale, ui.pan = 1.0, [0.0, 0.0]
        for _ in range(6):
            x, y = ui._screen_points()[corner]
            ui.canvas.event_generate("<Button-4>", x=round(x), y=round(y))
            ui.root.update()
        assert ui.zoom_scale > 2 and np.array_equal(ui.photo.quad, before)
        x, y = ui._screen_points()[corner]
        assert 0 <= x <= ui.canvas.winfo_width() and 0 <= y <= ui.canvas.winfo_height()
        inward = np.sign(before.mean(axis=0) - before[corner])
        drag(ui, (x, y), (x, y) + inward * 30)  # yakınken de tam yerine taşınır
        moved = ui.photo.quad[corner] - before[corner]
        assert np.allclose(moved, inward * 30 / ui.scale_factor, atol=1.5 / ui.scale_factor)
        ui.photo.set_quad(before)
    middle = ui.canvas.winfo_width() // 2, ui.canvas.winfo_height() // 2
    drag(ui, middle, np.add(middle, (50, 40)))
    ui.root.geometry("800x600")
    settle(ui)
    ui.root.geometry("1200x850")
    settle(ui)
    assert np.array_equal(ui.photo.quad, before)


def test_corners_stay_inside_and_cannot_cross(ui, photos):
    edit_corners(ui, photos["qrsız"][0])
    drag(ui, ui._screen_points()[0], (-400, -400))
    assert ui.photo.quad[0].tolist() == [0, 0]
    before = ui.photo.quad.copy()
    drag(ui, ui._screen_points()[0], np.add(ui._screen_points()[2], (15, 15)))
    assert np.array_equal(ui.photo.quad, before)


def test_unfound_document_opens_manual_correction(ui, tmp_path):
    blank = np.full((900, 700, 3), 128, np.uint8)
    load(ui, save(tmp_path, "boş.png", blank))
    press(ui, "Return")
    assert not ui.showing_result and np.array_equal(ui.photo.quad, ui.photo.full_quad())
    assert "bulunamadı" in ui.status_label.cget("text")


def test_mode_change_rotation_and_new_image(ui, photos):
    load(ui, photos["qr"][0])
    press(ui, "Return")
    quad = ui.photo.quad.copy()
    click(ui, "Renk")
    assert ui.processed_image.ndim == 3 and np.array_equal(ui.photo.quad, quad)
    click(ui, "Gri")
    assert ui.processed_image.ndim == 2 and len(np.unique(ui.processed_image)) > 10
    shape = ui.processed_image.shape
    press(ui, "Control-r")
    assert ui.processed_image.shape == shape[::-1] and ui.showing_result
    click(ui, "📐 Manuel Perspektif")
    click(ui, "📐 Manuel Perspektif")
    assert ui.processed_image.shape == pytest.approx(shape[::-1], abs=2)
    load(ui, photos["eğik"][0])
    assert ui.processed_image is None  # eski belge yeni belge gibi kaydedilemez
    click(ui, "➕ Sayfa Ekle")
    assert not ui.scanned_pages and ui.shown[-1][0] == "warning"


def test_multi_page_pdf_keeps_order_and_colors(ui, photos, tmp_path):
    expected = []
    for name, mode in (("eğik", "Renk"), ("qr", "S/B"), ("gölgeli", "Gri")):
        load(ui, photos[name][0])
        click(ui, mode)
        press(ui, "Return")
        click(ui, "➕ Sayfa Ekle")
        expected.append(Image.fromarray(ui.processed_image[..., ::-1] if mode == "Renk" else ui.processed_image))
    assert "Hafızadaki Sayfa: 3" in ui.status_label.cget("text")
    ui.path = tmp_path / "olmayan klasör" / "a.pdf"
    press(ui, "Control-s")
    assert ui.shown[-1][0] == "error" and len(ui.scanned_pages) == 3  # hata sayfaları silmez
    ui.path = tmp_path / "çıktı ğüş.pdf"
    press(ui, "Control-s")
    assert ui.shown[-1] == ("info", "Toplam 3 sayfalı temiz PDF kaydedildi!") and not ui.scanned_pages
    document = pypdfium2.PdfDocument(ui.path)
    assert len(document) == 3
    for pdf_page, image in zip(document, expected):
        a, b = (np.asarray(i.convert("RGB").resize((59, 84), Image.Resampling.BOX), float).ravel()
                for i in (image, pdf_page.render(scale=2).to_pil()))
        assert np.corrcoef(a, b)[0, 1] > 0.97


def test_image_export_and_bad_input(ui, photos, tmp_path):
    load(ui, photos["qr"][0])
    press(ui, "Return")
    for name in ("şık.jpg", "şık.png"):
        ui.path = tmp_path / name
        click(ui, "💾 Görsel")
        assert Image.open(ui.path).size == ui.processed_image.shape[::-1]
    broken = tmp_path / "bozuk.jpg"
    broken.write_bytes(b"\xff\xd8\xff gorsel degil")
    current = ui.photo
    load(ui, broken)
    assert ui.shown[-1][0] == "error" and ui.photo is current


def test_window_does_not_freeze_during_scan(ui, tmp_path):
    photo, _ = make_photo(size=(3000, 4000))
    load(ui, save(tmp_path, "büyük.jpg", photo))
    ui.canvas.focus_force()
    ui.root.update()
    ui.canvas.event_generate("<Return>")
    longest, last = 0.0, time.monotonic()
    for _ in range(5):
        ui.canvas.event_generate("<Return>")  # sabırsız kullanıcı
    while ui.worker.busy:
        ui.root.update()
        now = time.monotonic()
        longest, last = max(longest, now - last), now
        time.sleep(0.001)
    assert longest < 0.4 and ui.showing_result


def test_close_asks_about_unsaved_pages(ui, photos):
    load(ui, photos["qr"][0])
    press(ui, "Return")
    click(ui, "➕ Sayfa Ekle")
    ui.answer = False
    ui.close()
    assert alive(ui.root)
    ui.answer = True
    ui.close()
    assert not alive(ui.root)
