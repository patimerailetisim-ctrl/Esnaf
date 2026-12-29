"""Düzeltilmiş sayfayı okunaklı bir taramaya dönüştürür.

Her belgeye aynı ayar uygulanmaz: ``analyze`` önce gürültüyü, gölgeyi, yazı
kalınlığını, mürekkep koyuluğunu ve netliği ölçer; ``choose_plan`` bu
ölçümlerden işlem ayarlarını seçer; ``enhance`` uygular.

Sıra: gürültü azaltma → aydınlatma eşitleme → kenar temizleme → yazıya özel
CLAHE → keskinleştirme → (S/B modda) yerel eşikleme.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

MODE_BW = "bw"
MODE_GRAY = "gray"
MODE_COLOR = "color"
MODES = (MODE_BW, MODE_GRAY, MODE_COLOR)

EDGE_BAND = 0.04  # kenar temizliğinin sayfanın içine girebileceği en büyük oran
MAX_BW_PIXELS = 36_000_000


@dataclass(frozen=True)
class PageStats:
    """Belgenin ölçülen durumu (aydınlatma eşitlendikten sonra, 0-255 ölçeğinde)."""

    noise: float  # gürültünün standart sapması
    shading: float  # 0 düzgün ışık, 1 çok düzensiz
    ink: float  # yazının tipik koyuluğu: 0 görünmez, 255 simsiyah
    stroke: float  # tipik çizgi kalınlığı (piksel)
    acuity: float  # kenar dikliği: ~1 net, ~0.3 bulanık


@dataclass(frozen=True)
class Plan:
    """Bir belge için seçilen işlem ayarları."""

    denoise: float  # yumuşatmanın renk eşiği; 0 = kapalı
    clahe: float  # CLAHE kırpma sınırı; 0 = kapalı
    sharpen: float  # unsharp mask gücü
    sharpen_sigma: float
    upscale: float  # S/B modda eşiklemeden önceki büyütme
    sensitivity: float  # Sauvola k: küçüldükçe soluk yazı yakalanır
    speck: float  # silinecek en büyük lekenin çizgi alanına oranı


def enhance(page: np.ndarray, mode: str) -> np.ndarray:
    """BGR sayfayı işler. Renkli modda BGR, diğerlerinde tek kanal döner."""
    if mode not in MODES:
        raise ValueError(f"Bilinmeyen tarama modu: {mode}")
    background = _paper_background(page)
    stats = analyze(page, background)
    plan = choose_plan(stats)

    flat = cv2.divide(_denoise(page, plan.denoise), background, scale=255)
    flat[_border_mask(flat)] = 255
    if mode != MODE_COLOR:
        flat = cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY)
    if mode == MODE_BW:
        return _binarize(flat, stats, plan)
    flat = _whiten_paper(flat, stats)
    flat = _deepen_ink(flat, plan.clahe, stats)
    return _sharpen(flat, plan.sharpen, plan.sharpen_sigma)


# --- Belgeyi ölçme --------------------------------------------------------


def analyze(page: np.ndarray, background: np.ndarray | None = None) -> PageStats:
    if background is None:
        background = _paper_background(page)
    gray = cv2.cvtColor(cv2.divide(page, background, scale=255), cv2.COLOR_BGR2GRAY)

    # Laplace farkının ortancası yazıdan etkilenmez, yalnızca gürültüyü görür.
    kernel = np.float32([[1, -2, 1], [-2, 4, -2], [1, -2, 1]])
    raw = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
    level = cv2.cvtColor(background, cv2.COLOR_BGR2GRAY)
    residual = np.abs(cv2.filter2D(raw, cv2.CV_32F, kernel))[2:-2:2, 2:-2:2]
    noise = float(np.median(residual)) / 0.6745 / 6 if residual.size else 0.0
    noise *= 255.0 / max(40.0, float(np.median(level)))  # eşitleme gürültüyü de büyütür

    low, high = np.percentile(level[::8, ::8], (5, 95))
    shading = float((high - low) / max(high, 1.0))

    smooth = cv2.GaussianBlur(gray, (0, 0), 0.8 + min(1.2, noise / 20))
    ink_mask = smooth < 255 - max(28.0, 3.0 * noise)
    count = int(ink_mask.sum())
    if count < 60:
        return PageStats(noise, shading, 200.0, 4.0, 1.0)
    ink = 255.0 - float(np.percentile(smooth[ink_mask], 8))
    # Kalınlık = 2 x alan / çevre; ölçüm yarı koyulukta yapılır.
    core = (smooth < 255 - ink * 0.5).astype(np.uint8)
    rim = core - cv2.erode(core, np.ones((3, 3), np.uint8))
    stroke = 2.0 * float(core.sum()) / max(1.0, float(rim.sum()))
    gradient = cv2.magnitude(cv2.Sobel(smooth, cv2.CV_32F, 1, 0, scale=0.25),
                             cv2.Sobel(smooth, cv2.CV_32F, 0, 1, scale=0.25))
    acuity = float(np.percentile(gradient[rim > 0], 75)) / max(ink, 1.0) if rim.any() else 1.0
    return PageStats(noise, shading, ink, stroke, acuity)


def choose_plan(stats: PageStats) -> Plan:
    """Ölçümleri işlem ayarlarına çevirir."""
    blurred = float(np.clip((0.55 - stats.acuity) / 0.3, 0, 1))
    faint = float(np.clip((165 - stats.ink) / 90, 0, 1))
    noisy = float(np.clip((stats.noise - 3) / 6, 0, 1))
    thin = float(np.clip((3.6 - stats.stroke) / 1.8, 0, 1))
    return Plan(
        # Temiz sayfaya dokunma; ince yazıda gürültü azaltmayı hafiflet.
        denoise=0.0 if stats.noise < 2.5 else min(60.0, stats.noise * (2.6 - 0.8 * thin + 2.0 * noisy)),
        clahe=0.0 if faint < 0.05 else 1.5 + 1.5 * faint - 0.5 * noisy,
        # Gürültülü sayfada keskinleştirme gürültüyü büyütür; bulanıkta gerekir.
        sharpen=(0.35 + 0.65 * blurred) * (1 - 0.7 * noisy),
        sharpen_sigma=float(np.clip(stats.stroke / 3.0, 0.8, 2.5)),
        upscale=float(np.clip(5.0 / stats.stroke, 1.0, 2.5)),
        sensitivity=0.16 - 0.07 * faint + 0.05 * noisy,
        speck=0.12 + 0.35 * noisy,
    )


# --- Adımlar --------------------------------------------------------------


def _denoise(page: np.ndarray, strength: float) -> np.ndarray:
    """Kenarları (harfleri) koruyan yumuşatma."""
    if strength <= 0:
        return page
    page = cv2.bilateralFilter(page, 5, strength, 1.6)
    return cv2.bilateralFilter(page, 5, strength * 0.7, 1.6) if strength > 22 else page


def _paper_background(page: np.ndarray) -> np.ndarray:
    """Yazısız kâğıdın her noktadaki rengi: gölge ve renk sapması haritası."""
    h, w = page.shape[:2]
    scale = min(1.0, 500 / max(h, w))
    small = cv2.resize(
        page, (max(1, round(w * scale)), max(1, round(h * scale))), interpolation=cv2.INTER_AREA
    )
    size = max(5, round(max(small.shape[:2]) / 14) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    background = cv2.medianBlur(cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel, borderType=cv2.BORDER_REPLICATE), 7)

    # Büyük koyu veya renkli alanlar (fotoğraf, dolgulu başlık) kâğıt değildir.
    # Onları bölersek beyaza dönerler; çevrelerindeki kâğıttan doldururuz.
    lab = cv2.cvtColor(background, cv2.COLOR_BGR2LAB).astype(np.float32)
    light = lab[..., 0]
    paper = light >= np.percentile(light, 70)
    tint = np.median(lab[paper][:, 1:], axis=0)
    chroma = np.linalg.norm(lab[..., 1:] - tint, axis=2)
    valid = (light > 0.42 * np.percentile(light, 95)) & (chroma < 16)
    valid &= ~_inner_tone_areas(light)
    if 0.05 < valid.mean() < 1.0:
        valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
        if valid.mean() > 0.05:
            background = _fill_from_valid(background, valid)
    background = cv2.GaussianBlur(background, (0, 0), size / 4)
    background = cv2.resize(background, (w, h), interpolation=cv2.INTER_LINEAR)
    return np.maximum(background, 1)


def _inner_tone_areas(light: np.ndarray) -> np.ndarray:
    """Sayfanın içindeki, kesin sınırlı daha koyu alanlar (gri kutu, fotoğraf).

    Gölgeden iki özellikle ayrılır: sınırı keskindir ve sayfa kenarına
    dayanmaz. Bu alanlar kâğıt sanılıp beyazlatılmamalıdır.
    """
    level = float(np.percentile(light, 95))
    kernel = np.ones((3, 3), np.uint8)
    step = cv2.dilate(light, kernel) - cv2.erode(light, kernel)
    count, labels, stats, _ = cv2.connectedComponentsWithStats((step < 0.1 * level).astype(np.uint8), connectivity=4)
    h, w = light.shape
    result = np.zeros((h, w), np.uint8)
    for i in range(1, count):
        x, y, width, height, area = stats[i]
        if area < 30 or min(x, y, w - x - width, h - y - height) <= 2:
            continue
        box = slice(y, y + height), slice(x, x + width)
        inside = labels[box] == i
        if np.median(light[box][inside]) < 0.88 * level:
            result[box][inside] = 1
    return cv2.dilate(result, np.ones((5, 5), np.uint8)) > 0


def _fill_from_valid(image: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Geçersiz pikselleri giderek genişleyen ağırlıklı ortalamalarla doldurur."""
    source = image.astype(np.float32)
    result, filled = source * valid[..., None], valid.copy()
    for sigma in (8, 24, 72, 200):
        weight = cv2.GaussianBlur(valid, (0, 0), sigma)
        average = cv2.GaussianBlur(source * valid[..., None], (0, 0), sigma)
        usable = (filled == 0) & (weight > 0.02)
        result[usable] = average[usable] / weight[usable][:, None]
        filled[usable] = 1
    rest = filled == 0
    if rest.any():
        result[rest] = np.median(source[valid > 0], axis=0)
    return np.clip(result, 0, 255).astype(np.uint8)


def _border_mask(flat: np.ndarray) -> np.ndarray:
    """Kırpma sonrası kenarda kalan masa/gölge şeritlerini işaretler.

    Yalnızca (1) sayfa sınırından başlayan, (2) dar banttan içeri taşmayan ve
    (3) kenar boyunca uzun süren şeritler silinir. Kenara dayanan fotoğraf,
    tablo çizgisi veya el yazısı bu koşulları sağlamadığı için korunur.
    """
    h, w = flat.shape[:2]
    darkest = flat.min(axis=2) if flat.ndim == 3 else flat
    foreign = (darkest < 0.74 * 255).astype(np.uint8)
    foreign = cv2.morphologyEx(foreign, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    mask = np.zeros((h, w), bool)
    for turns in range(4):
        # Her kenarı sırayla "üst kenar" gibi ele al; rot90 görünümü kopyasızdır.
        _mark_top_strip(np.rot90(foreign, turns), np.rot90(mask, turns))
    # Kâğıt kenarının masayla karışan son birkaç pikseli ince çizgi bırakmasın.
    rim = max(1, round(0.003 * max(h, w))) if min(h, w) > 100 else 0
    if rim:
        mask[:rim] = mask[-rim:] = True
        mask[:, :rim] = mask[:, -rim:] = True
    return mask


def _mark_top_strip(foreign: np.ndarray, mask: np.ndarray) -> None:
    h, w = foreign.shape
    band = max(3, round(EDGE_BAND * h))
    if h <= 2 * band:
        return
    strip = foreign[: band + 1].copy()
    skip = max(1, band // 12)  # en dıştaki birkaç piksel kâğıt rengi olabilir
    strip[:skip] |= strip[skip]
    depth = np.where(strip.all(axis=0), band + 1, (strip == 0).argmax(axis=0))
    present = ((depth > 0) & (depth <= band)).astype(np.uint8)[None]
    run = max(9, round(0.03 * w))
    present = cv2.morphologyEx(present, cv2.MORPH_CLOSE, np.ones((1, max(3, run // 6)), np.uint8))
    present = cv2.morphologyEx(present, cv2.MORPH_OPEN, np.ones((1, run), np.uint8))[0] > 0
    depth = np.where(present & (depth <= band), depth + max(2, band // 10), 0)
    rows = np.arange(strip.shape[0] + max(2, band // 10))[:, None]
    mask[: len(rows)] |= rows < depth[None]


def _whiten_paper(flat: np.ndarray, stats: PageStats) -> np.ndarray:
    """Kâğıdı beyaza çeker, orta tonları ve renkleri doğal bırakır."""
    white = float(np.clip(250 - 1.5 * stats.noise, 228, 248))
    ramp = np.arange(256, dtype=np.float64)
    # Beyaz noktanın altı doğrusal kalır: fotoğraf ve dolgular soluklaşmaz.
    knee = white - 40
    ramp = np.where(ramp > knee, knee + (ramp - knee) * (255 - knee) / (white - knee), ramp)
    return cv2.LUT(flat, np.round(np.clip(ramp, 0, 255)).astype(np.uint8))


def _deepen_ink(flat: np.ndarray, clip: float, stats: PageStats) -> np.ndarray:
    """CLAHE'yi yalnızca yazıya uygular.

    Bütün sayfaya uygulanan CLAHE boş kâğıttaki gürültüyü de güçlendirir;
    burada yalnızca kâğıttan belirgin biçimde koyu pikseller koyulaşabilir.
    """
    if clip <= 0:
        return flat
    color = flat.ndim == 3
    lab = cv2.cvtColor(flat, cv2.COLOR_BGR2LAB) if color else None
    light = lab[:, :, 0] if color else flat
    boosted = cv2.createCLAHE(clip, (8, 8)).apply(light)
    paper_gap = 14.0 + 2.5 * stats.noise
    weight = np.clip((255 - paper_gap - np.arange(256)) / 40.0, 0, 1).astype(np.float32)
    drop = cv2.subtract(light, boosted).astype(np.float32) * cv2.LUT(light, weight)
    result = cv2.subtract(light, np.round(drop).astype(np.uint8))
    if not color:
        return result
    lab[:, :, 0] = result
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def _sharpen(image: np.ndarray, amount: float, sigma: float) -> np.ndarray:
    """Hâlesiz unsharp mask: sonuç komşuluktaki en açık ve en koyu değeri aşamaz."""
    if amount < 0.03:
        return image
    kernel = np.ones((3, 3), np.uint8)
    low, high = cv2.erode(image, kernel), cv2.dilate(image, kernel)
    sharp = cv2.addWeighted(image, 1 + amount * 2, cv2.GaussianBlur(image, (0, 0), sigma), -amount * 2, 0)
    return cv2.max(cv2.min(sharp, high), low)


def _binarize(gray: np.ndarray, stats: PageStats, plan: Plan) -> np.ndarray:
    """Sauvola yerel eşiklemesi; ince yazıda önce büyütülür."""
    factor = min(plan.upscale, float(np.sqrt(MAX_BW_PIXELS / gray.size)))
    if factor > 1.05:
        gray = cv2.resize(gray, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
    else:
        factor = 1.0
    gray = _deepen_ink(gray, plan.clahe, stats)
    gray = _sharpen(gray, plan.sharpen, plan.sharpen_sigma * factor)

    stroke = stats.stroke * factor
    values = gray.astype(np.float32)
    window = int(np.clip(stroke * 9, 25, 151)) | 1  # birkaç harf genişliği
    mean = cv2.blur(values, (window, window))
    deviation = cv2.blur(values * values, (window, window)) - mean * mean
    deviation = np.sqrt(np.maximum(deviation, 0, out=deviation), out=deviation)
    # Yerel karşıtlık yazının kendi koyuluğuna göre ölçeklenir: soluk yazı kaybolmaz.
    reach = max(40.0, stats.ink * 0.5)
    threshold = mean * (1 + plan.sensitivity * (np.minimum(deviation / reach, 1.0) - 1))
    paper_level = 255 - max(16.0, 2.2 * stats.noise * (0.5 if plan.denoise else 1.0))
    # Harf ölçeğinde orta nokta: kenarın açık yarısı mürekkep sayılmaz (harf
    # şişmez) ve düz dolgu içindeki küçük dalgalanmalar benek bırakmaz.
    near = np.ones((int(np.clip(stroke * 3, 5, 41)) | 1,) * 2, np.uint8)
    low, high = cv2.erode(gray, near).astype(np.float32), cv2.dilate(gray, near).astype(np.float32)
    threshold = np.minimum(threshold, low + (high - low) * 0.58)
    threshold[high - low < max(22.0, 0.25 * stats.ink, 3.0 * stats.noise)] = 0
    # Büyük koyu alanların içi yerel ortalamayla boşalmasın.
    solid = 255 - stats.ink * 0.62
    ink = ((values < threshold) | (values < min(solid, 130.0))) & (values < paper_level)
    return _despeckle(np.where(ink, 0, 255).astype(np.uint8), plan.speck * stroke * stroke)


def _despeckle(binary: np.ndarray, limit: float) -> np.ndarray:
    """Toz noktalarını siler. Sınır çizgi kalınlığının karesine bağlıdır; bu
    yüzden nokta, virgül ve i/ü/ö işaretleri her yazı boyutunda korunur."""
    if limit < 1:
        return binary
    _, labels, stats, _ = cv2.connectedComponentsWithStats(255 - binary, connectivity=8)
    small = stats[:, cv2.CC_STAT_AREA] <= limit
    small[0] = False  # 0 numaralı etiket zemindir
    binary[small[labels]] = 255
    return binary
