"""Görsel dosyalarını güvenle okuma ve yazma.

``cv2.imread``/``imwrite`` Windows'ta Türkçe karakterli yolları açamaz ve hatayı
sessizce yutar; bu yüzden dosya işlemleri Python ve Pillow ile yapılır.
"""

from __future__ import annotations

import io
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

try:  # isteğe bağlı: iPhone HEIC/HEIF fotoğrafları
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:
    HEIF_AVAILABLE = False

INPUT_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp") + (
    (".heic", ".heif") if HEIF_AVAILABLE else ()
)
MAX_INPUT_PIXELS = 120_000_000
Image.MAX_IMAGE_PIXELS = MAX_INPUT_PIXELS


class ImageReadError(Exception):
    """Dosya açılamadı ya da desteklenen bir görsel değil."""


def read_file(path: str | os.PathLike) -> bytes:
    path = Path(path)
    try:
        data = path.read_bytes()
    except FileNotFoundError as exc:
        raise ImageReadError(f"Dosya bulunamadı: {path.name}") from exc
    except OSError as exc:
        raise ImageReadError(f"Dosya okunamadı: {path.name} ({exc.strerror or exc})") from exc
    if not data:
        raise ImageReadError(f"Dosya boş: {path.name}")
    return data


def decode_image(data: bytes) -> np.ndarray:
    """Dosya içeriğini, EXIF yönü uygulanmış 8 bit BGR diziye çevirir."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > MAX_INPUT_PIXELS:
                raise ImageReadError("Görsel çok büyük (en fazla 120 megapiksel).")
            image = ImageOps.exif_transpose(image)
            if image.mode.startswith("I") or image.mode == "F":  # 16 bit gri tarama
                values = np.asarray(image, np.float32)
                top = 65535.0 if values.max() > 255 else 255.0
                image = Image.fromarray(np.clip(values / top * 255, 0, 255).astype(np.uint8))
            if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
                image = image.convert("RGBA")
                image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
            rgb = np.asarray(image.convert("RGB"))
    except ImageReadError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageReadError("Görsel çok büyük (en fazla 120 megapiksel).") from exc
    except UnidentifiedImageError as exc:
        raise ImageReadError("Dosya desteklenen bir görsel değil.") from exc
    except (OSError, ValueError, SyntaxError, EOFError) as exc:
        raise ImageReadError("Görsel bozuk ya da eksik.") from exc
    return rgb[:, :, ::-1].copy()


def to_pil(image: np.ndarray, bilevel: bool = False) -> Image.Image:
    """BGR veya tek kanallı diziyi Pillow görseline çevirir."""
    if image.ndim == 3:
        return Image.fromarray(np.ascontiguousarray(image[:, :, ::-1]))
    pil = Image.fromarray(image)
    return pil.convert("1", dither=Image.Dither.NONE) if bilevel else pil


@contextmanager
def atomic_output(path: str | os.PathLike):
    """Geçici dosyaya yazıp yalnızca başarı hâlinde hedefin yerine koyar.

    Disk dolması veya iptal, var olan dosyayı bozmaz; yarım dosya bırakmaz.
    """
    path = Path(path)
    handle, temp_name = tempfile.mkstemp(prefix=".belge-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            yield stream
        if os.name == "posix":  # mkstemp 0600 verir; olağan dosya iznine dön
            mask = os.umask(0)
            os.umask(mask)
            os.chmod(temp_name, 0o666 & ~mask)
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def write_image(path: str | os.PathLike, image: np.ndarray, bilevel: bool = False, dpi: int = 300) -> None:
    """Uzantıya göre JPEG, PNG veya TIFF yazar."""
    extension = Path(path).suffix.lower()
    if extension in (".jpg", ".jpeg"):
        pil, options = to_pil(image), {"format": "JPEG", "quality": 95, "subsampling": 0}
    elif extension == ".png":
        pil, options = to_pil(image, bilevel), {"format": "PNG"}
    elif extension in (".tif", ".tiff"):
        pil = to_pil(image, bilevel)
        options = {"format": "TIFF", "compression": "tiff_deflate"}
    else:
        raise ValueError(f"Desteklenmeyen dosya türü: {extension or '(uzantısız)'}")
    buffer = io.BytesIO()
    pil.save(buffer, dpi=(dpi, dpi), **options)
    with atomic_output(path) as stream:
        stream.write(buffer.getbuffer())
