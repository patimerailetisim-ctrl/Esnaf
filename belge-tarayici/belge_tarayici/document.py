"""Sayfa ve belge modeli. Arayüzden bağımsızdır.

Sayfalar tahribatsızdır: özgün dosya, köşeler ve ayarlar saklanır; sonuç
gerektiğinde bunlardan üretilir. Böylece eklenmiş bir sayfa her zaman yeniden
düzenlenebilir ve bellekte açılmış büyük görseller birikmez.
"""

from __future__ import annotations

import itertools
import threading
from collections import OrderedDict
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from .detection import detect_document
from .enhance import MODE_BW, EnhanceSettings, enhance
from .geometry import GeometryError, full_image_quad, is_valid_quad, rotate_quad, warp_document
from .imaging import decode_image

_page_ids = itertools.count(1)


@dataclass
class Page:
    name: str
    data: bytes = field(repr=False)
    width: int  # döndürme uygulanmış boyut
    height: int
    quad: np.ndarray
    settings: EnhanceSettings
    detected: bool = False
    confidence: float = 0.0
    turns: int = 0
    thumbnail: np.ndarray | None = field(default=None, repr=False)
    id: int = field(default_factory=lambda: next(_page_ids))

    @classmethod
    def from_bytes(cls, name: str, data: bytes, settings: EnhanceSettings) -> Page:
        """Dosyayı açar ve belge köşelerini arar (arka planda çağrılmalı)."""
        image = decode_image(data)
        height, width = image.shape[:2]
        detection = detect_document(image)
        page = cls(name, data, width, height, detection.quad, settings,
                   detection.found, detection.confidence)
        source_cache.put(page, image)
        return page

    def snapshot(self) -> Page:
        """Arka plan işi için, sonraki düzenlemelerden etkilenmeyen kopya."""
        return replace(self, quad=self.quad.copy())

    def duplicate(self) -> Page:
        return replace(self, quad=self.quad.copy(), id=next(_page_ids))

    def rotate(self, quarter_turns: int) -> None:
        """Görseli ve köşeleri birlikte saat yönünde döndürür."""
        turns = quarter_turns % 4
        self.quad = rotate_quad(self.quad, self.width, self.height, turns)
        if turns % 2:
            self.width, self.height = self.height, self.width
        self.turns = (self.turns + turns) % 4

    def set_quad(self, quad) -> None:
        quad = np.clip(np.asarray(quad, np.float32), 0, [self.width, self.height])
        if not is_valid_quad(quad):
            raise GeometryError("Köşeler geçerli bir dörtgen oluşturmuyor.")
        self.quad = quad.astype(np.float32)

    def reset_quad(self) -> None:
        self.quad = full_image_quad(self.width, self.height)

    def source(self) -> np.ndarray:
        """Döndürülmüş özgün görsel. Dönen dizi değiştirilmemelidir."""
        image = source_cache.get(self)
        if image is None:
            image = np.ascontiguousarray(np.rot90(decode_image(self.data), -self.turns))
            source_cache.put(self, image)
        return image

    def source_if_cached(self) -> np.ndarray | None:
        """Bellekte hazırsa özgün görsel; arayüzü bekletmemek için dosyayı açmaz."""
        return source_cache.get(self)

    def render(self) -> np.ndarray:
        """Son hâli tam çözünürlükte üretir."""
        return enhance(warp_document(self.source(), self.quad), self.settings)

    @property
    def is_bilevel(self) -> bool:
        return self.settings.mode == MODE_BW


class _SourceCache:
    """Açılmış son birkaç görsel; iş parçacıkları arasında paylaşılır."""

    def __init__(self, capacity: int = 3):
        self._items: OrderedDict = OrderedDict()
        self._capacity = capacity
        self._lock = threading.Lock()

    @staticmethod
    def _key(page: Page):
        return id(page.data), page.turns

    def get(self, page: Page) -> np.ndarray | None:
        with self._lock:
            entry = self._items.get(self._key(page))
            if entry is None:
                return None
            self._items.move_to_end(self._key(page))
            return entry[1]

    def put(self, page: Page, image: np.ndarray) -> None:
        with self._lock:
            # Veri başvurusu tutulduğu sürece id() başka nesneye geçemez.
            self._items[self._key(page)] = (page.data, image)
            self._items.move_to_end(self._key(page))
            while len(self._items) > self._capacity:
                self._items.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


source_cache = _SourceCache()


def make_thumbnail(image: np.ndarray, box: int = 160) -> np.ndarray:
    h, w = image.shape[:2]
    scale = min(1.0, box / max(h, w))
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


class Document:
    """Sıralı sayfa listesi ve seçili sayfa."""

    def __init__(self):
        self.pages: list[Page] = []
        self.current_index: int = -1

    def __len__(self) -> int:
        return len(self.pages)

    @property
    def current(self) -> Page | None:
        if 0 <= self.current_index < len(self.pages):
            return self.pages[self.current_index]
        return None

    def index_of(self, page_id: int) -> int:
        return next((i for i, page in enumerate(self.pages) if page.id == page_id), -1)

    def add(self, page: Page) -> int:
        self.pages.append(page)
        if self.current is None:
            self.current_index = len(self.pages) - 1
        return len(self.pages) - 1

    def select(self, index: int) -> None:
        if not 0 <= index < len(self.pages):
            raise IndexError(index)
        self.current_index = index

    def remove(self, index: int) -> None:
        del self.pages[index]
        if index < self.current_index or self.current_index >= len(self.pages):
            self.current_index -= 1

    def move(self, source: int, target: int) -> None:
        """Sayfayı taşır; seçili sayfa seçili kalır."""
        target = max(0, min(target, len(self.pages) - 1))
        current = self.current
        self.pages.insert(target, self.pages.pop(source))
        if current is not None:
            self.current_index = self.index_of(current.id)

    def duplicate(self, index: int) -> int:
        self.pages.insert(index + 1, self.pages[index].duplicate())
        self.current_index = index + 1
        return index + 1

    def clear(self) -> None:
        self.pages.clear()
        self.current_index = -1
        source_cache.clear()
