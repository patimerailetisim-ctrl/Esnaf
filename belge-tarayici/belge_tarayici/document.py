"""Sayfa modeli. Arayüzden bağımsızdır.

Sayfa özgün görseli, köşeleri ve modu saklar; sonuç bunlardan üretilir.
Hafızaya eklenen sayfalar sıkıştırılmış tutulur, böylece çok sayfalı belgede
açılmış büyük görseller birikmez.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .detection import detect_document
from .enhance import MODE_BW, enhance
from .geometry import full_image_quad, is_valid_quad, rotate_quad, warp_document


class Photo:
    """Düzenlenmekte olan fotoğraf ve üzerindeki belge köşeleri."""

    def __init__(self, image: np.ndarray):
        self.image = image
        self.quad: np.ndarray | None = None  # henüz aranmadıysa None

    @property
    def size(self) -> tuple[int, int]:
        return self.image.shape[1], self.image.shape[0]

    def rotate(self) -> None:
        """Görseli ve varsa köşeleri birlikte 90° sağa döndürür."""
        if self.quad is not None:
            self.quad = rotate_quad(self.quad, *self.size, 1)
        self.image = cv2.rotate(self.image, cv2.ROTATE_90_CLOCKWISE)

    def detect(self) -> tuple[np.ndarray, bool]:
        """Köşeleri arar; bulunamazsa bütün görselin köşelerini verir."""
        detection = detect_document(self.image)
        return detection.quad, detection.found

    def render(self, quad: np.ndarray, mode: str) -> np.ndarray:
        return enhance(warp_document(self.image, quad), mode)

    def full_quad(self) -> np.ndarray:
        return full_image_quad(*self.size)

    def set_quad(self, quad) -> bool:
        """Geçerliyse köşeleri uygular."""
        if not is_valid_quad(quad):
            return False
        self.quad = np.array(quad, np.float32)
        return True


@dataclass(frozen=True)
class StoredPage:
    """PDF için bekleyen, kayıpsız sıkıştırılmış sayfa."""

    data: bytes
    bilevel: bool

    @classmethod
    def from_image(cls, image: np.ndarray, mode: str) -> StoredPage:
        bilevel = mode == MODE_BW
        options = [cv2.IMWRITE_PNG_COMPRESSION, 1]
        if bilevel:
            options += [cv2.IMWRITE_PNG_BILEVEL, 1]
        ok, data = cv2.imencode(".png", image, options)
        if not ok:
            raise ValueError("Sayfa hafızaya alınamadı.")
        return cls(data.tobytes(), bilevel)

    def image(self) -> np.ndarray:
        return cv2.imdecode(np.frombuffer(self.data, np.uint8), cv2.IMREAD_UNCHANGED)
