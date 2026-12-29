"""Köşe geometrisi ve perspektif düzeltme.

Koordinat kuralı: köşeler sürekli görsel koordinatındadır; ``(0, 0)`` sol üst
pikselin sol üst köşesi, ``(genişlik, yükseklik)`` sağ alt pikselin sağ alt
köşesidir. Dörtgen sırası her yerde sol-üst, sağ-üst, sağ-alt, sol-alt'tır.
"""

from __future__ import annotations

import cv2
import numpy as np

MIN_SIDE_PX = 12.0
MAX_OUTPUT_PIXELS = 40_000_000
ISO_RATIO = 1 / np.sqrt(2)  # A4, A5... için kısa kenar / uzun kenar
SNAP_TOLERANCE = 0.04


class GeometryError(ValueError):
    """Köşeler geçerli bir belge alanı oluşturmuyor."""


def full_image_quad(width: int, height: int) -> np.ndarray:
    return np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float32)


def order_corners(points) -> np.ndarray:
    """Dört noktayı sol-üstten başlayıp saat yönünde sıralar.

    Merkez etrafındaki açıya göre sıralandığı için, x+y / x-y yönteminin aksine
    45° civarında dönük belgelerde aynı noktayı iki kez seçmez.
    """
    pts = np.asarray(points, np.float32).reshape(4, 2)
    center = pts.mean(axis=0)
    angles = np.arctan2(pts[:, 1] - center[1], pts[:, 0] - center[0])
    pts = pts[np.argsort(angles)]
    return np.roll(pts, -int(np.argmin(pts.sum(axis=1))), axis=0)


def clamp_point(x: float, y: float, width: int, height: int) -> tuple[float, float]:
    return min(max(float(x), 0.0), float(width)), min(max(float(y), 0.0), float(height))


def side_lengths(quad: np.ndarray) -> np.ndarray:
    """Üst, sağ, alt, sol kenar uzunlukları."""
    return np.linalg.norm(np.roll(quad, -1, axis=0) - quad, axis=1)


def is_valid_quad(quad) -> bool:
    """Dörtgen dışbükey mi, kenarları kendini kesmiyor ve yeterince uzun mu?"""
    q = np.asarray(quad, np.float64).reshape(4, 2)
    if not np.isfinite(q).all() or side_lengths(q).min() < MIN_SIDE_PX:
        return False
    edges = np.roll(q, -1, axis=0) - q
    following = np.roll(edges, -1, axis=0)
    cross = edges[:, 0] * following[:, 1] - edges[:, 1] * following[:, 0]
    sine = cross / (np.linalg.norm(edges, axis=1) * np.linalg.norm(following, axis=1))
    return bool((sine > 0.03).all())


def rotate_quad(quad: np.ndarray, width: int, height: int, quarter_turns: int) -> np.ndarray:
    """Görsel 90°'lik adımlarla saat yönünde döndüğünde köşeleri de taşır.

    ``width`` ve ``height`` döndürmeden önceki görsel boyutudur.
    """
    q = np.asarray(quad, np.float32).copy()
    for _ in range(quarter_turns % 4):
        q = np.column_stack([height - q[:, 1], q[:, 0]]).astype(np.float32)
        q = np.roll(q, 1, axis=0)  # eski sol-alt köşe yeni sol-üst köşe olur
        width, height = height, width
    return q


def estimate_aspect(quad: np.ndarray, image_width: int, image_height: int) -> float:
    """Belgenin gerçek genişlik/yükseklik oranını perspektiften hesaplar.

    Açılı çekimde kenar uzunlukları kısaldığı için oran doğrudan ölçülemez.
    Yöntem: Zhang & He, "Whiteboard Scanning and Image Enhancement". Kameranın
    optik merkezi görsel merkezi kabul edilir.
    """
    q = np.asarray(quad, np.float64)
    top, right, bottom, left = side_lengths(q)
    naive = (top + bottom) / (left + right)

    long_side = max(image_width, image_height)
    centered = (q - [image_width / 2, image_height / 2]) / long_side
    m1, m2, m4, m3 = (np.append(p, 1.0) for p in centered)
    try:
        k2 = np.dot(np.cross(m1, m4), m3) / np.dot(np.cross(m2, m4), m3)
        k3 = np.dot(np.cross(m1, m4), m2) / np.dot(np.cross(m3, m4), m2)
        n2, n3 = k2 * m2 - m1, k3 * m3 - m1
        focal_sq = -1.0
        if abs(n2[2] * n3[2]) > 1e-3:
            focal_sq = -(n2[0] * n3[0] + n2[1] * n3[1]) / (n2[2] * n3[2])
        if not 0.5**2 < focal_sq < 3.0**2:
            focal_sq = 0.8**2  # tipik telefon kamerası (yaklaşık 28 mm eşdeğeri)
        weights = np.array([1 / focal_sq, 1 / focal_sq, 1.0])
        ratio = float(np.sqrt((n2**2 * weights).sum() / (n3**2 * weights).sum()))
    except (FloatingPointError, ZeroDivisionError):
        return float(naive)
    if not np.isfinite(ratio) or not 0.4 < ratio / naive < 2.5:
        return float(naive)
    return ratio


def snap_aspect(ratio: float) -> float:
    """Oran A serisi kâğıda çok yakınsa tam değerine çeker."""
    for target in (ISO_RATIO, 1 / ISO_RATIO):
        if abs(ratio / target - 1) < SNAP_TOLERANCE:
            return float(target)
    return ratio


def output_size(quad: np.ndarray, image_width: int, image_height: int) -> tuple[int, int]:
    """Hiçbir kenarı küçültmeyen, doğru oranlı çıktı boyutu."""
    top, right, bottom, left = side_lengths(np.asarray(quad, np.float64))
    ratio = snap_aspect(estimate_aspect(quad, image_width, image_height))
    height = max(left, right, max(top, bottom) / ratio)
    width = height * ratio
    # Aşırı eğik açılarda gereksiz büyümeyi ve bellek taşmasını önle.
    limit = min(MAX_OUTPUT_PIXELS, 2.0 * image_width * image_height)
    shrink = min(1.0, float(np.sqrt(limit / (width * height))))
    return max(1, round(width * shrink)), max(1, round(height * shrink))


def warp_document(image: np.ndarray, quad) -> np.ndarray:
    """Dörtgenin içini düz, dik açılı bir sayfaya açar."""
    if not is_valid_quad(quad):
        raise GeometryError("Köşeler geçerli bir dörtgen oluşturmuyor.")
    q = np.asarray(quad, np.float32)
    h, w = image.shape[:2]
    if np.array_equal(q, full_image_quad(w, h)):
        return image.copy()
    out_w, out_h = output_size(q, w, h)
    # Yarım piksel kaydırma: OpenCV tam sayı koordinatı piksel merkezi sayar.
    matrix = cv2.getPerspectiveTransform(q - 0.5, full_image_quad(out_w, out_h) - 0.5)
    return cv2.warpPerspective(
        image, matrix, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )
