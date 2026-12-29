"""Testler için köşeleri kesin bilinen yapay belge fotoğrafları üretir."""

from __future__ import annotations

import cv2
import numpy as np

A4 = (1000, 1414)


def make_page(width=A4[0], height=A4[1], table=True, paper=(250, 250, 250)) -> np.ndarray:
    page = np.full((height, width, 3), paper, np.uint8)
    cv2.putText(page, "BELGE 2024/17", (90, 130), cv2.FONT_HERSHEY_DUPLEX, 1.8, (25, 25, 25), 3, cv2.LINE_AA)
    for i, y in enumerate(range(200, height - 520, 38)):
        text = "Bu satir tarama testi icin yazilmis ornek metindir." if i % 5 else "Kisa satir."
        cv2.putText(page, text, (90, y), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (40, 40, 40), 2, cv2.LINE_AA)
    if table:
        top = height - 470
        for r in range(6):
            cv2.line(page, (90, top + r * 50), (width - 90, top + r * 50), (30, 30, 30), 2)
        for c in range(4):
            x = 90 + c * (width - 180) // 3
            cv2.line(page, (x, top), (x, top + 250), (30, 30, 30), 2)
    cv2.circle(page, (width - 200, height - 130), 60, (180, 60, 30), 4, cv2.LINE_AA)
    return page


def make_background(kind: str, width: int, height: int, rng) -> np.ndarray:
    base = {"dark": (45, 40, 38), "wood": (70, 115, 165), "gray": (120, 122, 120),
            "light": (205, 208, 210), "green": (70, 110, 60)}[kind]
    image = np.empty((height, width, 3), np.float32)
    image[:] = base
    if kind == "wood":  # damarlı ahşap: uzun, yönlü dokular
        grain = rng.normal(0, 1, (height, 1)).astype(np.float32)
        grain = cv2.GaussianBlur(grain, (1, 9), 0)
        ripple = cv2.resize(rng.normal(0, 1, (height // 8, 8)).astype(np.float32), (width, height))
        image += (grain * 22 + ripple * 8)[..., None]
    else:
        blobs = rng.normal(0, 1, (12, 16)).astype(np.float32)
        blobs = cv2.resize(blobs, (width, height), interpolation=cv2.INTER_CUBIC)
        image += blobs[..., None] * 5
    return image


def make_photo(kind="dark", angle=6.0, tilt=0.12, light="even", size=(1500, 2000), fill=0.72,
               noise=4.0, seed=0, page=None):
    """``(fotoğraf, gerçek köşeler)`` döndürür. ``tilt`` perspektif miktarıdır."""
    rng = np.random.default_rng(seed)
    width, height = size
    page = make_page() if page is None else page
    ph, pw = page.shape[:2]

    # Sayfayı 3B'de döndürüp iğne deliği kamerayla izdüşür (odak = uzun kenar * 0.8).
    focal = 0.8 * max(size)
    z = np.radians(angle)
    x_tilt, y_tilt = tilt * 3.0, tilt * 1.2
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, np.cos(x_tilt), -np.sin(x_tilt)], [0, np.sin(x_tilt), np.cos(x_tilt)]])
    ry = np.array([[np.cos(y_tilt), 0, np.sin(y_tilt)], [0, 1, 0], [-np.sin(y_tilt), 0, np.cos(y_tilt)]])
    corners = np.array([[-pw, -ph, 0], [pw, -ph, 0], [pw, ph, 0], [-pw, ph, 0]], float) / 2
    corners = corners @ (rx @ ry @ rz).T
    distance = 6.0 * max(pw, ph)
    shift = np.zeros(3)
    for _ in range(40):  # belgeyi kadraja sığdır ve ortala (kamerayı 3B'de oynatarak)
        p = corners + shift + [0, 0, distance]
        quad = p[:, :2] / p[:, 2:] * focal
        shift[:2] -= (quad.max(axis=0) + quad.min(axis=0)) / 2 * distance / focal
        distance *= (np.ptp(quad, axis=0) / [width, height]).max() / fill
    p = corners + shift + [0, 0, distance]
    quad = p[:, :2] / p[:, 2:] * focal + [width / 2, height / 2]
    quad = quad.astype(np.float32)

    photo = make_background(kind, width, height, rng)
    src = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]])
    matrix = cv2.getPerspectiveTransform(src - 0.5, quad - 0.5)
    # Kâğıdın gölgesi: kenar algılamayı zorlayan gerçekçi bir ayrıntı.
    shadow = np.zeros((height, width), np.float32)
    cv2.fillConvexPoly(shadow, np.int32(quad + [10, 12]), 1.0)
    photo *= (1 - 0.35 * cv2.GaussianBlur(shadow, (0, 0), 9))[..., None]
    mask = cv2.warpPerspective(np.ones((ph, pw), np.float32), matrix, size, flags=cv2.INTER_LINEAR)[..., None]
    warped = cv2.warpPerspective(page, matrix, size, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
    photo = photo * (1 - mask) + warped.astype(np.float32) * mask

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    if light == "gradient":
        photo *= (0.35 + 0.65 * (xx / width * 0.6 + yy / height * 0.4))[..., None]
    elif light == "dim":
        photo *= 0.35
    elif light == "shadow":  # çapraz, yumuşak kenarlı el/telefon gölgesi
        edge = 1 / (1 + np.exp(-(xx + 0.5 * yy - 0.75 * width) / 25))
        photo *= (0.5 + 0.5 * edge)[..., None]
    photo = cv2.GaussianBlur(photo, (0, 0), 0.8)
    photo += rng.normal(0, noise, photo.shape)
    return np.clip(photo, 0, 255).astype(np.uint8), quad


def corner_error(found, truth) -> float:
    """En kötü köşenin hatası, görsel köşegenine değil belge köşegenine oranla (%)."""
    diagonal = np.linalg.norm(truth[2] - truth[0])
    best = min(np.linalg.norm(np.roll(found, k, axis=0) - truth, axis=1).max() for k in range(4))
    return float(best / diagonal * 100)


def make_qr(size: int, text="https://example.com/belge/2024/17") -> np.ndarray:
    """Beyaz sessiz bölgesiyle birlikte gerçek bir QR kodu (BGR)."""
    code = cv2.QRCodeEncoder.create().encode(text)
    code = cv2.resize(code, (size, size), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(code, cv2.COLOR_GRAY2BGR)


def make_qr_page(qr_size=260, position=(660, 80), paper=(250, 250, 250), table=True, box=False) -> np.ndarray:
    """Üzerinde QR kodu, istenirse içi dolu koyu kare de bulunan sayfa."""
    page = make_page(table=table, paper=paper)
    x, y = position
    page[y : y + qr_size, x : x + qr_size] = make_qr(qr_size)
    if box:
        page[980:1330, 120:480] = (40, 30, 30)
    return page
