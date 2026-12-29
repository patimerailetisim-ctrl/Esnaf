"""Düzeltilmiş sayfayı okunaklı bir taramaya dönüştürür.

İşlem sırası: gürültü azaltma → aydınlatma eşitleme → kenar temizleme →
renk moduna özgü son işlem (ton eğrisi + keskinlik ya da ikili eşikleme).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import cv2
import numpy as np

MODE_BW = "bw"
MODE_GRAY = "gray"
MODE_COLOR = "color"
MODE_ORIGINAL = "original"
MODES = {MODE_BW: "S/B", MODE_GRAY: "Gri", MODE_COLOR: "Renkli", MODE_ORIGINAL: "Orijinal"}

EDGE_BAND = 0.04  # kenar temizliğinin sayfanın içine girebileceği en büyük oran
BW_MIN_LONG_SIDE = 2000  # küçük taramalar eşiklemeden önce büyütülür


@dataclass(frozen=True)
class EnhanceSettings:
    mode: str = MODE_COLOR
    brightness: int = 0  # -100..100
    contrast: int = 0  # -100..100
    sharpness: int = 40  # 0..100
    denoise: int = 1  # 0 kapalı, 1 hafif, 2 güçlü
    clean_edges: bool = True

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"Bilinmeyen tarama modu: {self.mode}")

    def with_defaults(self) -> EnhanceSettings:
        """Modu koruyup diğer ayarları varsayılana döndürür."""
        return replace(EnhanceSettings(), mode=self.mode)


def enhance(page: np.ndarray, settings: EnhanceSettings) -> np.ndarray:
    """BGR sayfayı işler. S/B ve gri modda tek kanal, diğerlerinde BGR döner."""
    page = _denoise(page, settings.denoise)
    background = _paper_background(page)
    flat = cv2.divide(page, background, scale=255)
    border = _border_mask(flat) if settings.clean_edges else None

    if settings.mode == MODE_ORIGINAL:
        result = _apply_tone(page, settings.brightness, settings.contrast)
        result = _sharpen(result, settings.sharpness)
        fill = _apply_tone(background, settings.brightness, settings.contrast)
        if border is not None:
            result[border] = fill[border]
        return result

    if border is not None:
        flat[border] = 255
    if settings.mode == MODE_BW:
        return _binarize(cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY), settings)
    if settings.mode == MODE_GRAY:
        flat = cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY)
    flat = _stretch_levels(flat)
    flat = _apply_tone(flat, settings.brightness, settings.contrast)
    return _sharpen(flat, settings.sharpness)


# --- Adımlar --------------------------------------------------------------


def _denoise(page: np.ndarray, level: int) -> np.ndarray:
    """Kenarları (harfleri) koruyan yumuşatma."""
    if level <= 0:
        return page
    if level == 1:
        return cv2.bilateralFilter(page, 5, 22, 2)
    return cv2.bilateralFilter(cv2.bilateralFilter(page, 7, 40, 3), 5, 30, 2)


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
    if 0.05 < valid.mean() < 1.0:
        valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
        if valid.mean() > 0.05:
            background = _fill_from_valid(background, valid)
    background = cv2.GaussianBlur(background, (0, 0), size / 4)
    background = cv2.resize(background, (w, h), interpolation=cv2.INTER_LINEAR)
    return np.maximum(background, 1)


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


def _stretch_levels(flat: np.ndarray) -> np.ndarray:
    """Kâğıdı saf beyaza, mürekkebi koyuya çeker."""
    gray = flat if flat.ndim == 2 else cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY)
    black = min(float(np.percentile(gray[::4, ::4], 0.5)), 100.0)
    white = 236.0
    ramp = np.clip((np.arange(256) - black) / (white - black), 0, 1)
    ramp = ramp**1.15  # ince ve soluk yazıları biraz koyulaştır
    return cv2.LUT(flat, np.round(ramp * 255).astype(np.uint8))


def _apply_tone(image: np.ndarray, brightness: int, contrast: int) -> np.ndarray:
    if brightness == 0 and contrast == 0:
        return image.copy()
    values = np.arange(256) / 255.0
    values = values ** (2.0 ** (-brightness / 60.0))  # uçları koruyan parlaklık
    values = (values - 0.5) * 2.0 ** (contrast / 60.0) + 0.5
    return cv2.LUT(image, np.round(np.clip(values, 0, 1) * 255).astype(np.uint8))


def _sharpen(image: np.ndarray, amount: int) -> np.ndarray:
    if amount <= 0:
        return image
    sigma = min(2.5, max(0.8, max(image.shape[:2]) / 2200))
    strength = amount / 100 * 1.4
    return cv2.addWeighted(image, 1 + strength, cv2.GaussianBlur(image, (0, 0), sigma), -strength, 0)


def _binarize(gray: np.ndarray, settings: EnhanceSettings) -> np.ndarray:
    """Sauvola yerel eşiklemesi; büyük koyu alanların içi boşalmaz."""
    long_side = max(gray.shape)
    if long_side < BW_MIN_LONG_SIDE:
        factor = min(3.0, BW_MIN_LONG_SIDE / long_side)
        gray = cv2.resize(gray, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
    gray = _sharpen(gray, settings.sharpness)

    values = gray.astype(np.float32)
    window = (max(gray.shape) // 45) | 1
    mean = cv2.blur(values, (window, window))
    deviation = cv2.blur(values * values, (window, window)) - mean * mean
    deviation = np.sqrt(np.maximum(deviation, 0, out=deviation), out=deviation)
    # Kontrast arttıkça daha soluk yazı yakalanır, parlaklık arttıkça çizgi incelir.
    k = 0.12 * 2.0 ** (-settings.contrast / 60.0)
    offset = 2.0 ** (-settings.brightness / 160.0)
    threshold = mean * (1 + k * (deviation / 128.0 - 1)) * offset
    always_ink = 95.0 * offset
    paper_level = min(250.0, 230.0 * offset)
    ink = ((values < threshold) | (values < always_ink)) & (values < paper_level)
    result = np.where(ink, 0, 255).astype(np.uint8)
    return _despeckle(result, settings.denoise)


def _despeckle(binary: np.ndarray, level: int) -> np.ndarray:
    """Tek başına duran toz noktalarını siler; i/ü noktaları çok daha büyüktür."""
    if level <= 0:
        return binary
    unit = (max(binary.shape) / 3500) ** 2  # A4'te 300 dpi için 1
    limit = max(2, round((5 if level == 1 else 14) * unit))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(255 - binary, connectivity=8)
    small = stats[:, cv2.CC_STAT_AREA] <= limit
    small[0] = False  # 0 numaralı etiket zemindir
    binary[small[labels]] = 255
    return binary
