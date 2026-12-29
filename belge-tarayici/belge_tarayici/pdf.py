"""Çok sayfalı PDF yazıcı.

Her sayfa tek bir görseldir; sayfalar sırayla işlenip dosyaya akıtılır, bu
yüzden bellek kullanımı sayfa sayısıyla büyümez. S/B sayfalar kayıpsız (1 bit
Flate), gri ve renkli sayfalar JPEG olarak gömülür.
"""

from __future__ import annotations

import io
import os
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import cv2
import numpy as np

from .imaging import atomic_output, to_pil

MM = 72 / 25.4
FIT_DOCUMENT = "Belge boyutu"
PAPER_SIZES = {
    "A4": (210 * MM, 297 * MM),
    "A5": (148 * MM, 210 * MM),
    "Letter": (612.0, 792.0),
    FIT_DOCUMENT: None,
}


@dataclass(frozen=True)
class Quality:
    jpeg_quality: int
    max_dpi: int | None  # None: çözünürlük hiç düşürülmez


QUALITIES = {
    "Yüksek": Quality(93, None),
    "Dengeli": Quality(85, 300),
    "Küçük dosya": Quality(70, 200),
}


class ExportCancelled(Exception):
    pass


def page_geometry(width: int, height: int, paper: str) -> tuple[float, float, float, float]:
    """(sayfa eni, sayfa boyu, görsel eni, görsel boyu), punto cinsinden."""
    size = PAPER_SIZES[paper]
    if size is None:
        scale = PAPER_SIZES["A4"][1] / max(width, height)
        return width * scale, height * scale, width * scale, height * scale
    page_w, page_h = size if height >= width else size[::-1]
    scale = min(page_w / width, page_h / height)
    return page_w, page_h, width * scale, height * scale


def write_pdf(
    path: str | os.PathLike,
    pages: Iterable[Callable[[], tuple[np.ndarray, bool]]],
    paper: str = "A4",
    quality: Quality = QUALITIES["Yüksek"],
    progress: Callable[[int], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> int:
    """PDF'i yazar ve sayfa sayısını döndürür.

    ``pages`` öğeleri çağrıldığında ``(görsel, ikili_mi)`` üretir.
    """
    with atomic_output(path) as stream:
        writer = _PdfWriter(stream)
        for number, render in enumerate(pages, 1):
            if cancelled():
                raise ExportCancelled
            image, bilevel = render()
            writer.add_page(image, bilevel, paper, quality)
            if progress:
                progress(number)
        if cancelled():
            raise ExportCancelled
        if not writer.page_ids:
            raise ValueError("Kaydedilecek sayfa yok.")
        writer.finish()
        return len(writer.page_ids)


class _PdfWriter:
    CATALOG, PAGES, INFO = 1, 2, 3

    def __init__(self, stream):
        self._stream = stream
        self._position = 0
        self._offsets: dict[int, int] = {}
        self._next_id = 4
        self.page_ids: list[int] = []
        self._write(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")

    def _write(self, data: bytes) -> None:
        self._stream.write(data)
        self._position += len(data)

    def _object(self, body: bytes, number: int | None = None) -> int:
        if number is None:
            number, self._next_id = self._next_id, self._next_id + 1
        self._offsets[number] = self._position
        self._write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
        return number

    def _stream_object(self, header: str, data: bytes) -> int:
        body = f"<< {header} /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"
        return self._object(body)

    def add_page(self, image: np.ndarray, bilevel: bool, paper: str, quality: Quality) -> None:
        height, width = image.shape[:2]
        page_w, page_h, draw_w, draw_h = page_geometry(width, height, paper)
        if quality.max_dpi and not bilevel:
            scale = quality.max_dpi * draw_w / 72 / width
            if scale < 0.95:
                size = (max(1, round(width * scale)), max(1, round(height * scale)))
                image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)

        header, data = _encode(image, bilevel, quality)
        image_id = self._stream_object(header, data)
        left, bottom = (page_w - draw_w) / 2, (page_h - draw_h) / 2
        content = f"q {draw_w:.4f} 0 0 {draw_h:.4f} {left:.4f} {bottom:.4f} cm /Im0 Do Q".encode()
        content_id = self._stream_object("", content)
        self.page_ids.append(self._object(
            f"<< /Type /Page /Parent {self.PAGES} 0 R /MediaBox [0 0 {page_w:.4f} {page_h:.4f}] "
            f"/Resources << /XObject << /Im0 {image_id} 0 R >> >> /Contents {content_id} 0 R >>".encode()
        ))

    def finish(self) -> None:
        kids = " ".join(f"{i} 0 R" for i in self.page_ids)
        self._object(f"<< /Type /Pages /Count {len(self.page_ids)} /Kids [{kids}] >>".encode(), self.PAGES)
        self._object(f"<< /Type /Catalog /Pages {self.PAGES} 0 R >>".encode(), self.CATALOG)
        self._object(b"<< /Producer (Belge Tarayici) >>", self.INFO)
        start = self._position
        count = self._next_id
        self._write(f"xref\n0 {count}\n0000000000 65535 f \n".encode())
        for number in range(1, count):
            self._write(b"%010d 00000 n \n" % self._offsets[number])
        self._write(
            f"trailer\n<< /Size {count} /Root {self.CATALOG} 0 R /Info {self.INFO} 0 R >>\n"
            f"startxref\n{start}\n%%EOF\n".encode()
        )


def _encode(image: np.ndarray, bilevel: bool, quality: Quality) -> tuple[str, bytes]:
    """PDF görsel sözlüğü başlığını ve sıkıştırılmış veriyi üretir."""
    pil = to_pil(image, bilevel)
    header = f"/Type /XObject /Subtype /Image /Width {pil.width} /Height {pil.height}"
    if bilevel:
        header += " /ColorSpace /DeviceGray /BitsPerComponent 1"
        return f"{header} /Filter /FlateDecode", zlib.compress(pil.tobytes(), 9)
    buffer = io.BytesIO()
    pil.save(buffer, "JPEG", quality=quality.jpeg_quality, optimize=True,
             subsampling=0 if quality.max_dpi is None else 2)
    space = "/DeviceGray" if image.ndim == 2 else "/DeviceRGB"
    return f"{header} /ColorSpace {space} /BitsPerComponent 8 /Filter /DCTDecode", buffer.getvalue()

