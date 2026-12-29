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

from belge_tarayici.ui import app as app_module
from belge_tarayici.ui.app import CORNERS, RESULT, ScannerApp
from synth import corner_error, make_photo


@pytest.fixture(scope="module")
def photos(tmp_path_factory):
    folder = tmp_path_factory.mktemp("fotoğraflar")
    result = []
    for i, kind in enumerate(["dark", "wood", "green"]):
        photo, truth = make_photo(kind, angle=4 + 5 * i, tilt=0.1, seed=i, size=(900, 1200))
        path = folder / f"şekil {i}.jpg"
        Image.fromarray(photo[:, :, ::-1]).save(path, quality=95)
        result.append((path, truth))
    return result


class Dialogs:
    """İletişim kutularını yanıtlar ve gösterilenleri kaydeder."""

    def __init__(self):
        self.shown, self.answer, self.path = [], True, ""


@pytest.fixture
def ui(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Ekran yok: {error}")
    dialogs = Dialogs()

    def record(kind, value):
        def show(_title, message, **_options):
            dialogs.shown.append((kind, message))
            return value() if callable(value) else value
        return show

    monkeypatch.setattr(app_module.messagebox, "showerror", record("error", None))
    monkeypatch.setattr(app_module.messagebox, "showinfo", record("info", None))
    monkeypatch.setattr(app_module.messagebox, "askyesno", record("ask", lambda: dialogs.answer))
    monkeypatch.setattr(app_module.filedialog, "asksaveasfilename", lambda **_k: dialogs.path)
    app = ScannerApp(root)
    app.dialogs = dialogs
    root.geometry("1200x800+0+0")
    settle(app)
    yield app
    unexpected = [m for kind, m in dialogs.shown if kind == "error" and "Beklenmeyen" in m]
    if root_alive(root):
        app.dirty = False
        app._batch = None
        app.quit()
    del app, root
    gc.collect()  # Tk nesneleri başka iş parçacığında toplanmasın
    assert not unexpected


def root_alive(root):
    try:
        return bool(root.winfo_exists())
    except tk.TclError:
        return False


def pump(app, condition, timeout=20.0):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "zaman aşımı"
        app.root.update()
        time.sleep(0.002)


def settle(app):
    app.root.update()
    pump(app, lambda: app._batch is None and app._preview is None and app._render_timer is None)
    app.root.update()


def load(app, photos, count=3):
    app.import_files([path for path, _ in photos[:count]])
    settle(app)


def drag(app, start, end, steps=6):
    v = app.viewer
    v.event_generate("<ButtonPress-1>", x=round(start[0]), y=round(start[1]))
    for k in range(1, steps + 1):
        x = start[0] + (end[0] - start[0]) * k / steps
        y = start[1] + (end[1] - start[1]) * k / steps
        v.event_generate("<B1-Motion>", x=round(x), y=round(y))
        app.root.update()
    v.event_generate("<ButtonRelease-1>", x=round(end[0]), y=round(end[1]))
    app.root.update()


def press(app, key):
    app.root.focus_force()
    app.viewer.focus_force()
    app.root.update()
    app.viewer.event_generate(f"<{key}>")
    app.root.update()


# --- Testler ---


def test_empty_window_ignores_every_action(ui):
    for key in ("Return", "space", "Control-s", "Control-e", "Control-r", "Control-d", "Delete", "Control-Up",
                "Next", "Control-0", "Control-plus", "Escape", "Left"):
        press(ui, key)
    ui.viewer.event_generate("<Button-4>", x=50, y=50)
    drag(ui, (100, 100), (200, 200))
    ui.apply_settings_to_all()
    assert ui.pdf_button.instate(["disabled"]) and not ui.dialogs.shown


def test_import_finds_corners_and_enter_shows_result(ui, photos):
    load(ui, photos)
    assert [p.name for p in ui.document.pages] == [p.name for p, _ in photos]
    for page, (_, truth) in zip(ui.document.pages, photos):
        assert page.detected and corner_error(page.quad, truth) < 1
    assert ui.view_mode == CORNERS and ui.document.current_index == 0
    assert np.allclose(ui.viewer.quad, ui.document.current.quad)
    press(ui, "Return")
    settle(ui)
    assert ui.view_mode == RESULT and ui.viewer.quad is None
    assert np.array_equal(ui.viewer.image, ui.document.current.render())
    press(ui, "space")
    settle(ui)
    assert ui.view_mode == CORNERS and ui.viewer.image.shape[:2] == (1200, 900)


def test_each_corner_moves_independently_while_zoomed(ui, photos):
    load(ui, photos, 1)
    v = ui.viewer
    for corner in range(4):
        v.fit()
        before = v.quad.copy()
        sx, sy = v.to_screen(*before[corner])
        for _ in range(4):
            v.event_generate("<Button-4>", x=round(sx), y=round(sy))
        ui.root.update()
        assert np.array_equal(v.quad, before)  # yakınlaştırma köşeyi değiştirmez
        start = v.to_screen(*before[corner])
        inward = np.sign(before.mean(axis=0) - before[corner])
        drag(ui, start, np.add(start, inward * [40, 25]))
        expected = before.copy()
        expected[corner] += inward * np.array([40, 25]) / v.scale_factor
        assert np.allclose(v.quad, expected, atol=1.5 / v.scale_factor)
        assert np.allclose(ui.document.current.quad, v.quad)
    settle(ui)


def test_wheel_zoom_keeps_the_point_under_the_cursor(ui, photos):
    load(ui, photos, 1)
    v = ui.viewer
    v.zoom_by(4)
    point = v.to_image(200, 250)
    for button in (4, 4, 5):
        v.event_generate(f"<Button-{button}>", x=200, y=250)
        ui.root.update()
        assert np.allclose(v.to_image(200, 250), point)


def test_resize_and_pan_do_not_change_corners(ui, photos):
    load(ui, photos, 1)
    before = ui.viewer.quad.copy()
    for size in ("950x650", "1300x700", "1000x850"):
        ui.root.geometry(size)
        settle(ui)
        v = ui.viewer
        left, top = v.to_screen(0, 0)
        right, bottom = v.to_screen(900, 1200)
        assert 0 <= left < right <= v.winfo_width() and 0 <= top < bottom <= v.winfo_height()
    ui.viewer.zoom_by(5)
    drag(ui, (300, 300), (340, 380))
    assert np.array_equal(ui.viewer.quad, before)


def test_corner_cannot_leave_the_image_or_cross(ui, photos):
    load(ui, photos, 1)
    v = ui.viewer
    drag(ui, v.to_screen(*v.quad[0]), (-500, -500))
    assert v.quad[0].tolist() == [0, 0]
    before = v.quad.copy()
    drag(ui, v.to_screen(*v.quad[0]), v.to_screen(890, 1190))  # karşı köşenin ötesi
    assert np.array_equal(v.quad, before)
    assert np.array_equal(ui.document.current.quad, before)
    settle(ui)


def test_arrow_keys_nudge_the_selected_corner(ui, photos):
    load(ui, photos, 1)
    v = ui.viewer
    drag(ui, v.to_screen(*v.quad[1]), v.to_screen(*v.quad[1]))
    x, y = v.quad[1]
    press(ui, "Left")
    press(ui, "Shift-Down")
    assert np.allclose(v.quad[1], [x - 1, y + 10])
    settle(ui)


def test_manual_corners_drive_the_result_and_survive_enter(ui, photos):
    load(ui, photos, 1)
    v = ui.viewer
    drag(ui, v.to_screen(*v.quad[2]), v.to_screen(*(v.quad[2] - [150, 200])))
    manual = ui.document.current.quad.copy()
    press(ui, "Return")
    settle(ui)
    assert np.array_equal(ui.document.current.quad, manual)
    assert np.array_equal(v.image, ui.document.current.render())
    press(ui, "Control-d")  # yeniden otomatik tarama elle ayarı bilerek siler
    settle(ui)
    assert corner_error(ui.document.current.quad, photos[0][1]) < 1 and ui.view_mode == RESULT


def test_rotation_in_both_views(ui, photos):
    load(ui, photos, 1)
    page = ui.document.current
    press(ui, "Control-r")
    settle(ui)
    assert ui.viewer.image.shape[:2] == (900, 1200) and np.allclose(ui.viewer.quad, page.quad)
    press(ui, "Return")
    settle(ui)
    assert ui.viewer.image.shape[1] > ui.viewer.image.shape[0]
    press(ui, "Control-Shift-R")
    settle(ui)
    assert page.turns == 0 and ui.viewer.image.shape[1] < ui.viewer.image.shape[0]


def test_settings_update_result_and_are_kept_per_page(ui, photos):
    load(ui, photos)
    ui.settings.mode.set("bw")
    ui.settings._changed()
    for value in range(-60, 61, 10):  # kaydırıcıyı sürükler gibi
        ui.settings.sliders["brightness"].set(value)
        ui.root.update()
    settle(ui)
    assert ui.view_mode == RESULT and set(np.unique(ui.viewer.image)) == {0, 255}
    assert ui.document.current.settings.brightness == 60
    ui.select_page(1)
    settle(ui)
    assert ui.settings.mode.get() == "color" and ui.viewer.image.ndim == 3
    ui.select_page(0)
    settle(ui)
    assert ui.settings.mode.get() == "bw" and round(ui.settings.sliders["brightness"].get()) == 60
    ui.apply_settings_to_all()
    settle(ui)
    assert {p.settings for p in ui.document.pages} == {ui.settings.current()}
    assert all(p.thumbnail.ndim == 2 for p in ui.document.pages)


def test_rapid_page_switching_never_shows_a_stale_result(ui, photos):
    load(ui, photos)
    ui.set_view(RESULT)
    for index in [1, 2, 0, 2, 1, 0, 2]:
        ui.select_page(index)
        ui.root.update()
    settle(ui)
    assert np.array_equal(ui.viewer.image, ui.document.pages[2].render())


def test_page_buttons_and_drag_reorder(ui, photos):
    load(ui, photos)
    a, b, c = ui.document.pages
    press(ui, "Control-Down")
    assert ui.document.pages == [b, a, c] and ui.document.current is a
    ui.up_button.invoke()
    assert ui.document.pages == [a, b, c]
    canvas, card = ui.page_list.canvas, ui.page_list.card
    canvas.event_generate("<ButtonPress-1>", x=60, y=card // 2)
    for y in range(card // 2, card * 2 + 20, 25):
        canvas.event_generate("<B1-Motion>", x=60, y=y)
        ui.root.update()
    canvas.event_generate("<ButtonRelease-1>", x=60, y=card * 2 + 10)
    assert ui.document.pages == [b, a, c] and ui.document.current is a
    ui.duplicate_button.invoke()
    assert len(ui.document) == 4 and ui.document.current_index == 2
    ui.dialogs.answer = False
    ui.delete_button.invoke()
    assert len(ui.document) == 4
    ui.dialogs.answer = True
    for remaining in (3, 2, 1, 0):
        press(ui, "Delete")
        settle(ui)
        assert len(ui.document) == remaining
    assert ui.viewer.image is None and ui.delete_button.instate(["disabled"])


def test_pdf_export_from_the_ui(ui, photos, tmp_path):
    load(ui, photos)
    ui.move_page(2, 0)
    ui.dialogs.path = str(tmp_path / "çıktı.pdf")
    assert ui.dirty
    press(ui, "Control-s")
    settle(ui)
    document = pypdfium2.PdfDocument(ui.dialogs.path)
    assert len(document) == 3
    for pdf_page, page in zip(document, ui.document.pages):
        images = Image.fromarray(page.render()[:, :, ::-1]), pdf_page.render(scale=2).to_pil().convert("RGB")
        expected, actual = (np.asarray(i.resize((59, 84), Image.Resampling.BOX), float) for i in images)
        assert np.corrcoef(expected.ravel(), actual.ravel())[0, 1] > 0.97
    assert not ui.dirty and len(ui.document) == 3  # sayfalar kaybolmaz
    assert ui.dialogs.shown[-1][0] == "info"


def test_image_export_formats_and_errors(ui, photos, tmp_path):
    load(ui, photos, 1)
    for name in ("a.jpg", "b.png", "c.tif"):
        ui.dialogs.path = str(tmp_path / name)
        ui.image_button.invoke()
        settle(ui)
        assert Image.open(tmp_path / name).size == ui.document.current.render().shape[1::-1]
    for bad in (tmp_path / "x.gif", tmp_path / "olmayan klasör" / "x.jpg"):
        ui.dialogs.path = str(bad)
        ui.image_button.invoke()
        settle(ui)
        assert ui.dialogs.shown[-1][0] == "error"
    ui.dialogs.path = str(tmp_path / "olmayan" / "x.pdf")
    ui.pdf_button.invoke()
    settle(ui)
    assert ui.dialogs.shown[-1][0] == "error" and ui.dirty


def test_bad_file_does_not_stop_the_others(ui, photos, tmp_path):
    broken = tmp_path / "bozuk.jpg"
    broken.write_bytes(b"\xff\xd8\xff gorsel degil")
    ui.import_files([photos[0][0], broken, tmp_path / "yok.png", photos[1][0]])
    settle(ui)
    assert len(ui.document) == 2
    kind, message = ui.dialogs.shown[-1]
    assert kind == "error" and "bozuk.jpg" in message and "yok.png" in message


def test_window_stays_responsive_and_cancel_works(ui, photos, tmp_path):
    ui.import_files([photos[i % 3][0] for i in range(12)])
    longest, last = 0.0, time.monotonic()
    while ui._batch is not None:
        ui.root.update()
        now = time.monotonic()
        longest, last = max(longest, now - last), now
        if len(ui.document) == 5:
            press(ui, "Escape")
        time.sleep(0.001)
    assert longest < 0.4
    assert 5 <= len(ui.document) < 12 and "iptal" not in ui.dialogs.shown
    settle(ui)
    path = tmp_path / "iptal.pdf"
    ui.export_pdf(path)
    ui.cancel_batch()
    settle(ui)
    assert not path.exists() and ui.dirty


def test_close_asks_when_there_is_unsaved_work(ui, photos):
    load(ui, photos, 1)
    ui.dialogs.answer = False
    ui.quit()
    assert root_alive(ui.root)
    ui.dialogs.answer = True
    ui.quit()
    assert not root_alive(ui.root)
