"""Dosya okuma/yazma, sayfa modeli ve PDF testleri."""

import io

import numpy as np
import pypdfium2
import pytest
from PIL import Image

from belge_tarayici import pdf
from belge_tarayici.document import Document, Page, source_cache
from belge_tarayici.enhance import EnhanceSettings
from belge_tarayici.imaging import ImageReadError, atomic_output, decode_image, read_file, write_image
from synth import corner_error, make_page, make_photo


def encoded(image, fmt="JPEG", **options):
    buffer = io.BytesIO()
    pil = image if isinstance(image, Image.Image) else Image.fromarray(image[:, :, ::-1])
    pil.save(buffer, fmt, **options)
    return buffer.getvalue()


# --- Okuma / yazma ---


def test_turkish_path_round_trip(tmp_path):
    folder = tmp_path / "Şişli Öğrenci Işığı"
    folder.mkdir()
    page = make_page()
    for ext in ("jpg", "png", "tif"):
        path = folder / f"çıktı ğüş.{ext}"
        write_image(path, page)
        assert np.abs(decode_image(read_file(path)).astype(int) - page).mean() < 2
    assert sorted(p.suffix for p in folder.iterdir()) == [".jpg", ".png", ".tif"]  # geçici dosya kalmadı


def test_exif_orientation_is_applied():
    image = np.zeros((40, 80, 3), np.uint8)
    image[:, :20] = 255
    exif = Image.Exif()
    exif[274] = 6  # saat yönünde 90° göster
    decoded = decode_image(encoded(image, exif=exif, quality=95))
    assert decoded.shape == (80, 40, 3)
    assert decoded[:15].mean() > 240 and decoded[30:].mean() < 15


def test_special_pixel_formats():
    rgba = Image.new("RGBA", (30, 20), (255, 0, 0, 0))
    assert decode_image(encoded(rgba, "PNG")).min() == 255  # saydam alan beyaz olur
    gray16 = Image.fromarray(np.full((20, 30), 32768, np.uint16))
    assert decode_image(encoded(gray16, "PNG")).mean() == pytest.approx(127, abs=2)
    palette = Image.new("RGB", (30, 20), (0, 0, 255)).convert("P")
    assert decode_image(encoded(palette, "PNG"))[0, 0].tolist() == [255, 0, 0]  # BGR
    assert decode_image(encoded(Image.new("CMYK", (30, 20)), "JPEG")).shape == (20, 30, 3)


def test_bad_files_give_readable_errors(tmp_path):
    with pytest.raises(ImageReadError, match="bulunamadı"):
        read_file(tmp_path / "yok.jpg")
    (tmp_path / "bos.jpg").touch()
    with pytest.raises(ImageReadError, match="boş"):
        read_file(tmp_path / "bos.jpg")
    with pytest.raises(ImageReadError):
        decode_image(b"bu bir gorsel degil")
    with pytest.raises(ImageReadError):
        decode_image(encoded(make_page())[:5000])


def test_failed_write_keeps_the_existing_file(tmp_path):
    path = tmp_path / "belge.pdf"
    path.write_bytes(b"eski")
    with pytest.raises(OSError), atomic_output(path) as stream:
        stream.write(b"yarim")
        raise OSError("disk dolu")
    assert path.read_bytes() == b"eski"
    assert list(tmp_path.iterdir()) == [path]


# --- Sayfa modeli ---


@pytest.fixture
def page():
    photo, truth = make_photo(size=(750, 1000), noise=2)
    page = Page.from_bytes("a.png", encoded(photo, "PNG"), EnhanceSettings())
    page.truth = truth
    return page


def test_rotation_keeps_the_document_selected(page):
    assert corner_error(page.quad, page.truth) < 1
    upright = page.render().astype(int)
    page.rotate(1)
    assert (page.width, page.height) == (1000, 750)
    sideways = np.rot90(page.render(), 1).astype(int)
    assert abs(sideways.shape[0] - upright.shape[0]) <= 1
    h, w = np.minimum(sideways.shape[:2], upright.shape[:2])
    a, b = sideways[:h, :w], upright[:h, :w]
    assert np.corrcoef(a.ravel(), b.ravel())[0, 1] > 0.9
    page.rotate(3)
    assert page.turns == 0 and corner_error(page.quad, page.truth) < 1


def test_source_is_rebuilt_identically_after_cache_eviction(page):
    page.rotate(1)
    first = page.source().copy()
    source_cache.clear()
    assert np.array_equal(page.source(), first)


def test_source_cache_is_bounded():
    source_cache.clear()
    for i in range(8):
        Page.from_bytes("x", encoded(make_page(100, 140), quality=90 - i), EnhanceSettings())
    assert len(source_cache) <= 3


def test_snapshot_and_duplicate_are_independent(page):
    snapshot, copy = page.snapshot(), page.duplicate()
    before = page.quad.copy()
    page.quad[0] += 50
    assert np.array_equal(snapshot.quad, before) and np.array_equal(copy.quad, before)
    assert snapshot.id == page.id and copy.id != page.id


def make_document(count=4):
    document = Document()
    for i in range(count):
        document.add(Page(str(i), b"", 10, 10, np.zeros((4, 2)), EnhanceSettings()))
    return document


def names(document):
    return "".join(page.name for page in document.pages)


def test_page_order_operations_keep_the_selection():
    d = make_document()
    assert d.current.name == "0"
    d.move(0, 3)
    assert names(d) == "1230" and d.current.name == "0"
    d.move(1, 0)
    assert names(d) == "2130" and d.current.name == "0"
    d.select(1)
    d.remove(0)
    assert names(d) == "130" and d.current.name == "1"
    d.select(2)
    d.remove(2)
    assert names(d) == "13" and d.current.name == "3"
    d.duplicate(0)
    assert names(d) == "113" and d.current_index == 1
    for _ in range(3):
        d.remove(0)
    assert d.current is None and d.current_index == -1


# --- PDF ---


def solid(color, size=(300, 200)):
    return np.full((*size, 3), color, np.uint8)


def test_pdf_pages_keep_order_color_and_resolution(tmp_path):
    path = tmp_path / "sıralı çıktı.pdf"
    bw = np.full((3508, 2480), 255, np.uint8)
    bw[:1754] = 0  # üst yarı siyah
    pages = [lambda: (solid((255, 0, 0)), False), lambda: (solid((0, 0, 255)), False), lambda: (bw, True),
             lambda: (np.full((300, 200), 90, np.uint8), False)]
    assert pdf.write_pdf(path, pages, pdf.FIT_DOCUMENT) == 4
    document = pypdfium2.PdfDocument(path)
    assert len(document) == 4
    images = [np.asarray(document[i].render(scale=0.5).to_pil().convert("RGB")).astype(int) for i in range(4)]
    center = [i[i.shape[0] // 2 + 8, i.shape[1] // 2].tolist() for i in images]
    assert np.allclose(center[0], [0, 0, 255], atol=6)  # BGR mavi → PDF'te mavi
    assert np.allclose(center[1], [255, 0, 0], atol=6)
    assert images[2][10, 50].tolist() == [0, 0, 0] and images[2][-10, 50].tolist() == [255] * 3
    assert np.allclose(center[3], [90] * 3, atol=4)
    assert b"/Width 2480 /Height 3508" in path.read_bytes()


def test_paper_size_orientation_and_quality(tmp_path):
    path = tmp_path / "a.pdf"
    tall, wide = solid((9, 9, 9), (1414, 1000)), solid((9, 9, 9), (1000, 1414))
    pdf.write_pdf(path, [lambda: (tall, False), lambda: (wide, False)], "A4")
    sizes = [page.get_size() for page in pypdfium2.PdfDocument(path)]
    assert np.allclose(sizes, [[595.28, 841.89], [841.89, 595.28]], atol=0.05)
    big = solid((9, 9, 9), (5000, 3535))
    pdf.write_pdf(path, [lambda: (big, False)], "A4", pdf.QUALITIES["Yüksek"])
    assert b"/Height 5000" in path.read_bytes()
    pdf.write_pdf(path, [lambda: (big, False)], "A4", pdf.QUALITIES["Küçük dosya"])
    assert b"/Height 5000" not in path.read_bytes()


def test_cancelled_or_failed_export_leaves_no_file(tmp_path):
    path = tmp_path / "a.pdf"
    with pytest.raises(pdf.ExportCancelled):
        pdf.write_pdf(path, [lambda: (solid(0), False)] * 3, cancelled=lambda: True)

    def broken():
        raise MemoryError

    with pytest.raises(MemoryError):
        pdf.write_pdf(path, [lambda: (solid(0), False), broken])
    with pytest.raises(ValueError):
        pdf.write_pdf(path, [])
    assert list(tmp_path.iterdir()) == []
