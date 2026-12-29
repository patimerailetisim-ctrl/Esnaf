"""Geometri, köşe algılama ve görüntü iyileştirme testleri."""

import functools
import itertools

import cv2
import numpy as np
import pytest

from belge_tarayici import geometry as g
from belge_tarayici.detection import detect_document
from belge_tarayici.enhance import MODES, analyze, choose_plan, enhance
from synth import corner_error, make_background, make_page, make_photo, make_qr_page

# --- Geometri ---


@pytest.mark.parametrize("angle", range(0, 360, 15))
def test_order_corners_never_duplicates(angle):
    """Eski x+y / x-y yöntemi 45° civarında aynı köşeyi iki kez seçiyordu."""
    a = np.radians(angle)
    square = np.array([[-100, -100], [100, -100], [100, 100], [-100, 100]], float)
    points = square @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]) + 300
    ordered = g.order_corners(points[[2, 0, 3, 1]])
    assert len(np.unique(ordered.round(2), axis=0)) == 4
    assert g.is_valid_quad(ordered)


def test_valid_quad_rejects_bad_shapes():
    assert g.is_valid_quad(g.full_image_quad(100, 80))
    assert not g.is_valid_quad([[0, 0], [100, 100], [100, 0], [0, 100]])  # kelebek
    assert not g.is_valid_quad([[0, 0], [100, 0], [30, 30], [0, 100]])  # içbükey
    assert not g.is_valid_quad([[5, 5]] * 4)
    assert not g.is_valid_quad([[0, 0], [np.nan, 0], [100, 100], [0, 100]])
    with pytest.raises(g.GeometryError):
        g.warp_document(np.zeros((50, 50, 3), np.uint8), [[5, 5]] * 4)


def test_rotate_quad_follows_the_image():
    image = np.zeros((60, 100, 3), np.uint8)
    image[5:15, 10:20] = 255
    quad = np.float32([[10, 5], [20, 5], [20, 15], [10, 15]])
    for turns in range(1, 5):
        rotated = np.rot90(image, -turns)
        q = g.rotate_quad(quad, 100, 60, turns)
        (x0, y0), (x1, y1) = q.min(axis=0).astype(int), q.max(axis=0).astype(int)
        assert rotated[y0:y1, x0:x1].min() == 255
    assert np.allclose(g.rotate_quad(quad, 100, 60, 4), quad)


@pytest.mark.parametrize("angle,tilt", [(0, 0), (5, 0.1), (-15, 0.2), (10, 0.3)])
def test_true_aspect_is_recovered_from_perspective(angle, tilt):
    _, quad = make_photo(angle=angle, tilt=tilt)
    assert g.estimate_aspect(quad, 1500, 2000) == pytest.approx(1000 / 1414, rel=0.03)


def test_warp_reproduces_the_page():
    photo, quad = make_photo(angle=12, tilt=0.15, noise=0)
    result = g.warp_document(photo, quad)
    assert result.shape[1] / result.shape[0] == pytest.approx(1 / np.sqrt(2), rel=0.005)
    page = cv2.resize(make_page(), result.shape[1::-1], interpolation=cv2.INTER_AREA)
    a, b = (cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY), (0, 0), 2).ravel() for i in (page, result))
    assert np.corrcoef(a, b)[0, 1] > 0.97


# --- Algılama ---


@pytest.mark.parametrize("kind", ["dark", "wood", "gray", "light", "green"])
@pytest.mark.parametrize("light", ["even", "gradient", "dim", "shadow"])
def test_detects_document(kind, light):
    for (angle, tilt), seed in zip([(3, 0.0), (-20, 0.2), (30, 0.12)], range(3)):
        photo, truth = make_photo(kind, angle, tilt, light, seed=seed, size=(1050, 1400))
        found = detect_document(photo)
        assert found.found, (angle, tilt)
        assert corner_error(found.quad, truth) < 1.0, (angle, tilt)


def test_inner_table_is_not_mistaken_for_the_document():
    page = make_page()
    cv2.rectangle(page, (60, 500), (940, 1300), (20, 20, 20), 8)
    photo, truth = make_photo(page=page)
    assert corner_error(detect_document(photo).quad, truth) < 1.0


@pytest.mark.parametrize("kind", ["dark", "wood", "light"])
def test_empty_scene_falls_back_to_full_image(kind):
    rng = np.random.default_rng(0)
    scene = np.clip(make_background(kind, 900, 1200, rng), 0, 255).astype(np.uint8)
    result = detect_document(scene)
    assert not result.found
    assert np.array_equal(result.quad, g.full_image_quad(900, 1200))


@pytest.mark.parametrize("shape", [(1, 1), (30, 2000), (2000, 30), (45, 45), (600, 41)])
def test_unusual_sizes_do_not_crash(shape):
    rng = np.random.default_rng(1)
    for image in (np.zeros((*shape, 3), np.uint8), rng.integers(0, 256, (*shape, 3), np.uint8)):
        quad = detect_document(image).quad
        assert (quad >= 0).all() and (quad <= [shape[1], shape[0]]).all()


@pytest.mark.parametrize("kind", ["dark", "wood", "light", "gray"])
@pytest.mark.parametrize("light", ["even", "shadow", "dim"])
def test_qr_code_is_never_taken_as_the_document(kind, light):
    pages = [make_qr_page(180), make_qr_page(260, paper=(150, 205, 235)), make_qr_page(520, (240, 420)),
             make_qr_page(box=True)]
    for seed, page in enumerate(pages):
        photo, truth = make_photo(kind, angle=-20 + 13 * seed, tilt=0.12, light=light, size=(1050, 1400),
                                  seed=seed, page=page)
        found = detect_document(photo)
        assert found.found and corner_error(found.quad, truth) < 1.5, seed


@pytest.mark.parametrize("paper", [(250, 250, 250), (150, 205, 235), (150, 90, 60)])
def test_qr_code_with_page_edges_outside_the_frame_keeps_the_whole_image(paper):
    """Kâğıt kenarı görünmüyorsa QR değil, bütün görsel seçilmeli."""
    for size, position in ((260, (640, 120)), (520, (240, 420))):
        photo, quad = make_photo(angle=8, tilt=0.05, size=(1050, 1400), page=make_qr_page(size, position, paper))
        (x0, y0), (x1, y1) = quad.min(axis=0).astype(int) + 90, quad.max(axis=0).astype(int) - 90
        found = detect_document(photo[y0:y1, x0:x1])
        assert cv2.contourArea(found.quad) > 0.9 * (x1 - x0) * (y1 - y0)


# --- İyileştirme ---


@functools.lru_cache
def flat_page(light, noise=4.0):
    photo, quad = make_photo(angle=5, tilt=0.1, light=light, noise=noise)
    return g.warp_document(photo, quad)


@pytest.mark.parametrize("light", ["even", "gradient", "dim", "shadow"])
@pytest.mark.parametrize("mode", ["bw", "gray", "color"])
def test_paper_becomes_white_and_ink_stays_dark(mode, light):
    result = enhance(flat_page(light), mode)
    gray = result if result.ndim == 2 else cv2.cvtColor(result, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    paper = gray[int(h * 0.02) : int(h * 0.05), int(w * 0.1) : int(w * 0.9)]
    title = gray[int(h * 0.055) : int(h * 0.1), int(w * 0.09) : int(w * 0.4)]
    assert paper.mean() > 250
    assert np.percentile(title, 5) < 60


def test_bw_output_is_strictly_two_level_and_matches_the_page():
    result = enhance(flat_page("shadow"), "bw")
    assert set(np.unique(result)) == {0, 255}
    truth = cv2.resize(cv2.cvtColor(make_page(), cv2.COLOR_BGR2GRAY), result.shape[::-1]) < 128
    found = result == 0
    near = lambda m: cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0  # noqa: E731
    assert (found & near(truth)).sum() / found.sum() > 0.97  # fazladan leke yok
    assert (truth & near(found)).sum() / truth.sum() > 0.97  # kaybolan yazı yok


def test_large_dark_area_is_not_hollowed_out():
    page = make_page(table=False)
    page[950:1250, 100:600] = 35
    for mode in ("bw", "gray", "color"):
        result = enhance(page, mode)
        k = result.shape[0] / page.shape[0]
        assert result[int(970 * k) : int(1230 * k), int(120 * k) : int(580 * k)].mean() < 70, mode


def test_edge_cleaning_removes_table_strip_but_keeps_content():
    page = make_page()
    page[:, :18] = (60, 80, 110)  # solda masa şeridi
    page[-14:, :] = (30, 30, 30)  # altta koyu şerit
    page[700:703, 500:] = 20  # sağ kenara dayanan tablo çizgisi
    page[300:600, 800:] = 70  # sağ kenara dayanan fotoğraf
    for mode in ("gray", "color"):
        clean = enhance(page, mode)
        assert clean[50:1350, :16].min() > 250 and clean[-12:, 50:].min() > 250
        assert clean[701, 985:995].max() < 110
        assert clean[350:550, 850:995].mean() < 120


def test_measurements_react_to_the_document():
    clean, noisy = analyze(flat_page("even", 1)), analyze(flat_page("even", 14))
    assert noisy.noise > 3 * clean.noise
    assert analyze(flat_page("gradient")).shading > clean.shading + 0.2
    blurred = analyze(cv2.GaussianBlur(flat_page("even", 1), (0, 0), 3))
    assert blurred.acuity < 0.75 * clean.acuity
    faint = analyze(cv2.addWeighted(flat_page("even", 1), 0.35, np.full_like(flat_page("even", 1), 250), 0.65, 0))
    assert faint.ink < 0.6 * clean.ink


def test_each_condition_gets_its_own_plan():
    page = flat_page("even", 1)
    clean = choose_plan(analyze(page))
    noisy = choose_plan(analyze(flat_page("even", 14)))
    blurred = choose_plan(analyze(cv2.GaussianBlur(page, (0, 0), 3)))
    faint = choose_plan(analyze(cv2.addWeighted(page, 0.35, np.full_like(page, 250), 0.65, 0)))
    assert clean.denoise == 0 and noisy.denoise > 5
    assert noisy.sharpen <= clean.sharpen * 1.1 < blurred.sharpen
    assert faint.clahe > 0 and faint.sensitivity < clean.sensitivity


@pytest.mark.parametrize("ink", [40, 120, 185])
def test_small_text_and_dots_survive_in_bw(ink):
    page = np.full((900, 900, 3), 248, np.uint8)
    for row in range(12):
        cv2.putText(page, "kucuk yazi ii;:,. 1234567890", (40, 60 + row * 60), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (ink,) * 3, 1, cv2.LINE_AA)
    dots = [(700 + 30 * i, 800) for i in range(5)]
    for x, y in dots:
        cv2.circle(page, (x, y), 2, (ink,) * 3, -1, cv2.LINE_AA)
    page = np.clip(page + np.random.default_rng(0).normal(0, 2, page.shape), 0, 255).astype(np.uint8)
    result = enhance(page, "bw")
    k = result.shape[0] / 900
    truth = cv2.resize(page[:, :, 0], result.shape[::-1], interpolation=cv2.INTER_CUBIC) < (248 + ink) / 2
    assert (truth & (result == 0)).sum() / truth.sum() > 0.9
    for x, y in dots:
        assert result[int((y - 4) * k) : int((y + 4) * k), int((x - 4) * k) : int((x + 4) * k)].min() == 0


def test_inner_gray_box_is_not_bleached():
    page = np.full((800, 600, 3), 210, np.uint8)
    page[250:550, 150:450] = 100
    result = enhance(page, "gray")
    assert result[300:500, 200:400].mean() < 140 and result[50:200].min() > 245


def test_sharpening_leaves_no_halo():
    page = np.full((400, 400, 3), 200, np.uint8)
    page[100:300, 100:300] = 90
    result = cv2.cvtColor(enhance(cv2.GaussianBlur(page, (0, 0), 1.5), "gray"), cv2.COLOR_GRAY2BGR)[:, :, 0]
    inside, ring = result[180:220, 180:220].mean(), result[104:296, 104:108]
    assert abs(float(ring.min()) - inside) < 12  # iç kenarda koyu hâle yok


def test_color_mode_keeps_natural_colors():
    page = make_page()
    page[950:1200, 100:600] = (180, 120, 60)
    result = enhance(page, "color")[1000:1150, 150:550].reshape(-1, 3).mean(axis=0)
    assert np.allclose(result, (180, 120, 60), atol=14)


def test_enhance_never_modifies_its_input_and_handles_tiny_or_blank_pages():
    pages = [make_page(), np.zeros((40, 30, 3), np.uint8), np.full((20, 300, 3), 255, np.uint8),
             np.full((1, 1, 3), 128, np.uint8)]
    for page, mode in itertools.product(pages, MODES):
        before = page.copy()
        enhance(page, mode)
        assert np.array_equal(page, before)
    assert enhance(np.full((500, 400, 3), 180, np.uint8), "bw").min() == 255  # boş kâğıt bembeyaz
