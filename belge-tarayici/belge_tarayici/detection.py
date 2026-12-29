"""Fotoğraftaki belgenin dört köşesini bulur.

Tek bir eşik yerine birkaç bağımsız yöntem (kenar, bölge, doğru) aday dörtgen
üretir; adayların hepsi aynı ölçütlerle puanlanır ve en iyisi yüksek
çözünürlükte hassaslaştırılır.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import cv2
import numpy as np

from .geometry import full_image_quad, is_valid_quad, order_corners

WORK_SIZE = 720
REFINE_SIZE = 2400
MIN_AREA_FRACTION = 0.04
MIN_CONFIDENCE = 0.5
SMALL_AREA_CONFIDENCE = 0.7
RETRY_CONFIDENCE = 0.6
BORDER_PX = 5.0  # çalışma çözünürlüğünde "görselin kenarına dayanmış" sınırı


@dataclass(frozen=True)
class Detection:
    quad: np.ndarray
    confidence: float
    found: bool


def detect_document(image: np.ndarray) -> Detection:
    """Belgeyi arar; bulamazsa ``found=False`` ve tüm görselin köşelerini verir."""
    h, w = image.shape[:2]
    fallback = Detection(full_image_quad(w, h), 0.0, False)
    if min(h, w) < 40:
        return fallback

    small = _resize_to(image, WORK_SIZE)
    lab = _erase_qr_codes(cv2.cvtColor(small, cv2.COLOR_BGR2LAB))
    quad, confidence = _best_quad(lab)
    if confidence < RETRY_CONFIDENCE:
        # Kenar zayıfsa ikinci yöntem: yerel kontrastı (CLAHE) artırıp yeniden ara.
        boosted = lab.copy()
        boosted[:, :, 0] = cv2.createCLAHE(3.0, (4, 4)).apply(lab[:, :, 0])
        second, boosted_score = _best_quad(boosted)
        if second is not None:
            # CLAHE masa dokusunu da güçlendirir; aday özgün görselde de kanıt ister.
            original_score = float(_score_quads(second[None], cv2.GaussianBlur(lab, (0, 0), 1.2))[0])
            second_confidence = 0.35 * boosted_score + 0.55 * original_score
            if second_confidence > confidence:
                quad, confidence = second, second_confidence
    if quad is None:
        return fallback

    sh, sw = small.shape[:2]
    # Küçük alan ancak kenarları çok belirginse belgedir; yoksa logo veya kutudur.
    share = cv2.contourArea(quad) / (sw * sh)
    required = float(np.interp(share, [0.05, 0.15], [SMALL_AREA_CONFIDENCE, MIN_CONFIDENCE]))
    if confidence < required:
        return Detection(fallback.quad, confidence, False)

    refined = _refine(image, quad * np.array([w / sw, h / sh], np.float32))
    refined = np.clip(refined, 0, [w, h]).astype(np.float32)
    if not is_valid_quad(refined):
        return fallback
    return Detection(refined, confidence, True)


def _best_quad(lab: np.ndarray) -> tuple[np.ndarray | None, float]:
    """Bütün yöntemlerin adaylarını toplar, en yüksek puanlıyı seçer."""
    h, w = lab.shape[:2]
    edges = _edge_map(lab)
    batches = [_line_candidates(edges, w, h)]
    candidates = _contour_candidates(edges) + _region_candidates(lab)
    if candidates:
        batches.append(np.asarray(candidates, np.float32))
    quads = _filter_quads(np.concatenate(batches), w, h)
    if len(quads) == 0:
        return None, 0.0
    scores = _score_quads(quads, cv2.GaussianBlur(lab, (0, 0), 1.2))
    best = int(np.argmax(scores))
    return quads[best].astype(np.float32), min(1.0, float(scores[best]))


# --- Ön işleme ------------------------------------------------------------


def _resize_to(image: np.ndarray, long_side: int) -> np.ndarray:
    h, w = image.shape[:2]
    scale = long_side / max(h, w)
    if scale >= 1:
        return image
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def _erase_qr_codes(lab: np.ndarray) -> np.ndarray:
    """QR kodlarını çevrelerindeki kâğıt rengiyle kapatır.

    QR kodu güçlü kenarlı kusursuz bir karedir; silinmezse belge sınırı
    adayları arasında gerçek kâğıt kenarıyla yarışır.
    """
    gray = lab[:, :, 0]
    corners = None
    for attempt in (gray, cv2.createCLAHE(2.0, (8, 8)).apply(gray), cv2.GaussianBlur(gray, (0, 0), 1.5)):
        try:
            found, corners = cv2.QRCodeDetector().detectMulti(attempt)
        except cv2.error:
            found = False
        if found and corners is not None:
            break
    else:
        return lab
    lab = lab.copy()
    for quad in corners.reshape(-1, 4, 2):
        area = cv2.contourArea(quad.astype(np.float32))
        if not np.isfinite(quad).all() or not 100 < area < 0.7 * gray.size:
            continue
        center = quad.mean(axis=0)
        inner, outer = np.zeros_like(gray), np.zeros_like(gray)
        # Kod + beyaz sessiz bölge kapatılır; renk hemen dışındaki halkadan alınır.
        cv2.fillConvexPoly(inner, np.int32(center + (quad - center) * 1.32), 255)
        cv2.fillConvexPoly(outer, np.int32(center + (quad - center) * 1.55), 255)
        ring = lab[(outer > 0) & (inner == 0)]
        if len(ring) < 20:
            continue
        paper = np.median(ring[ring[:, 0] >= np.median(ring[:, 0])], axis=0)
        # Kod sayfa kenarındaysa gerçek kenarı silme: masa rengindeki yere dokunma.
        core = np.zeros_like(gray)
        cv2.fillConvexPoly(core, np.int32(center + (quad - center) * 1.06), 255)
        whitish = np.linalg.norm(lab.astype(np.float32) - paper, axis=2) < 45
        lab[(core > 0) | ((inner > 0) & (whitish | (lab[:, :, 0] > paper[0])))] = paper
    return lab


def _edge_map(lab: np.ndarray) -> np.ndarray:
    """Parlaklık ve renk kanallarının birleşik kenar haritası.

    Eşikler görselin kendi gradyan dağılımından geldiği için loş ve düşük
    kontrastlı çekimlerde de kenar kalır.
    """
    combined = np.zeros(lab.shape[:2], np.uint8)
    for channel in cv2.split(lab):
        blurred = cv2.GaussianBlur(cv2.medianBlur(channel, 5), (0, 0), 1.0)
        gx = cv2.Sobel(blurred, cv2.CV_16S, 1, 0)
        gy = cv2.Sobel(blurred, cv2.CV_16S, 0, 1)
        magnitude = np.abs(gx.astype(np.int32)) + np.abs(gy.astype(np.int32))
        high = float(np.clip(np.percentile(magnitude, 93), 24, 160))
        combined |= cv2.Canny(gx, gy, high * 0.4, high)
    return combined


# --- Aday üretimi ---------------------------------------------------------


def _quads_from_contour(contour: np.ndarray) -> list[np.ndarray]:
    """Bir konturun dış bükey zarfını iki farklı yolla dörtgene indirger."""
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    quads = []
    for tolerance in (0.01, 0.02, 0.035, 0.05, 0.08):
        approx = cv2.approxPolyDP(hull, tolerance * perimeter, True)
        if len(approx) == 4:
            quads.append(order_corners(approx))
            break
        if len(approx) < 4:
            break

    # Kıvrık veya yuvarlak köşeler: en uzun dört kenarı uzatıp kesiştir.
    poly = cv2.approxPolyDP(hull, 0.008 * perimeter, True).reshape(-1, 2).astype(np.float64)
    if len(poly) > 4:
        lengths = np.linalg.norm(np.roll(poly, -1, axis=0) - poly, axis=1)
        idx = np.sort(np.argsort(lengths)[-4:])
        lines = [_line_through(poly[i], poly[(i + 1) % len(poly)]) for i in idx]
        corners = [_intersect(lines[i - 1], lines[i]) for i in range(4)]
        if all(c is not None for c in corners):
            quads.append(order_corners(corners))
    return quads


def _contour_candidates(edges: np.ndarray) -> list[np.ndarray]:
    quads = []
    min_area = MIN_AREA_FRACTION * edges.size
    for size in (3, 9):
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((size, size), np.uint8))
        contours, _ = cv2.findContours(closed, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        sized = [(cv2.contourArea(cv2.convexHull(c)), i) for i, c in enumerate(contours) if len(c) >= 4]
        for area, i in sorted(sized, reverse=True)[:15]:
            if area >= min_area:
                quads += _quads_from_contour(contours[i])
    return quads


def _region_candidates(lab: np.ndarray) -> list[np.ndarray]:
    """Belgeyi renk/parlaklık bölgesi olarak arka plandan ayırır."""
    h, w = lab.shape[:2]
    blurred = cv2.medianBlur(lab, 7)
    lightness = blurred[:, :, 0]

    # Arka plan rengi: görselin dış çerçevesi. Uzaklık haritası belgeyi öne çıkarır.
    band = max(4, min(h, w) // 30)
    frame = np.concatenate(
        [blurred[:band].reshape(-1, 3), blurred[-band:].reshape(-1, 3),
         blurred[:, :band].reshape(-1, 3), blurred[:, -band:].reshape(-1, 3)]
    )
    difference = blurred.astype(np.float32) - np.median(frame, axis=0).astype(np.float32)
    distance = np.sqrt((difference * difference * np.float32([0.5, 1.5, 1.5])).sum(axis=2))
    distance = np.clip(distance * 2, 0, 255).astype(np.uint8)

    masks = []
    for channel in (lightness, distance):
        level, mask = cv2.threshold(channel, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        masks.append(mask)
        # Otsu gölgede kalan kâğıdı kaçırabilir; daha düşük ve yüksek eşikler de dene.
        masks += [cv2.threshold(channel, level * f, 255, cv2.THRESH_BINARY)[1] for f in (0.75, 1.2)]
    block = (min(h, w) // 3) | 1
    masks.append(cv2.adaptiveThreshold(
        lightness, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, block, 0))

    quads = []
    close, open_ = np.ones((11, 11), np.uint8), np.ones((15, 15), np.uint8)
    for mask in masks:
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close)  # yazıları kapat
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_)  # ince bağlantıları kopar
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:3]:
            if cv2.contourArea(contour) >= MIN_AREA_FRACTION * mask.size:
                quads += _quads_from_contour(contour)
    return quads


def _line_candidates(edges: np.ndarray, w: int, h: int) -> np.ndarray:
    """Kesik veya kısmen örtülü kenarlar için: doğruları bul, ikişerli eşleştir."""
    empty = np.zeros((0, 4, 2), np.float32)
    diagonal = float(np.hypot(w, h))
    segments = cv2.HoughLinesP(
        edges, 1, np.pi / 360, threshold=40, minLineLength=0.10 * diagonal, maxLineGap=0.02 * diagonal
    )
    if segments is None:
        return empty

    # Aynı kâğıt kenarına ait parçaları birleştir; ağırlık = toplam uzunluk.
    lines: list[list] = []  # [açı, mesafe, ağırlık]
    segments = segments.reshape(-1, 4).astype(np.float64)
    lengths = np.hypot(segments[:, 2] - segments[:, 0], segments[:, 3] - segments[:, 1])
    center = np.array([w / 2, h / 2])
    for i in np.argsort(-lengths)[:300]:
        x1, y1, x2, y2 = segments[i]
        theta = float(np.arctan2(x2 - x1, -(y2 - y1)) % np.pi)
        rho = float((np.array([x1, y1]) - center) @ [np.cos(theta), np.sin(theta)])
        for line in lines:
            delta = theta - line[0]
            flipped = abs(delta) > np.pi / 2
            delta = np.pi - abs(delta) if flipped else abs(delta)
            if delta < np.radians(3) and abs((-rho if flipped else rho) - line[1]) < 0.012 * diagonal:
                line[2] += lengths[i]
                break
        else:
            lines.append([theta, rho, lengths[i]])
    # Fotoğraf kenarında kesilen belgeler için görsel sınırları da aday doğrudur.
    borders = [[0.0, -w / 2, 0], [0.0, w / 2, 0], [np.pi / 2, -h / 2, 0], [np.pi / 2, h / 2, 0]]
    lines = sorted(lines, key=lambda line: -line[2])[:16] + borders

    params = np.array(lines)
    pairs = []
    for i, j in combinations(range(len(params)), 2):
        delta = abs(params[i, 0] - params[j, 0])
        if min(delta, np.pi - delta) < np.radians(35):  # karşılıklı kenarlar
            pairs.append((i, j))
    if len(pairs) < 2:
        return empty
    pairs = np.array(pairs)
    first, second = np.triu_indices(len(pairs), 1)
    a, c = pairs[first].T
    b, d = pairs[second].T

    normals = np.column_stack([np.cos(params[:, 0]), np.sin(params[:, 0])])

    def meet(i, j):
        det = normals[i, 0] * normals[j, 1] - normals[i, 1] * normals[j, 0]
        ok = np.abs(det) > 0.5  # komşu kenarlar arasında en az 30°
        det = np.where(ok, det, 1.0)
        x = (params[i, 1] * normals[j, 1] - params[j, 1] * normals[i, 1]) / det
        y = (normals[i, 0] * params[j, 1] - normals[j, 0] * params[i, 1]) / det
        return np.column_stack([x, y]) + center, ok

    corners, valid = zip(*(meet(i, j) for i, j in ((a, b), (b, c), (c, d), (d, a))))
    quads = np.stack(corners, axis=1)[np.all(valid, axis=0)]
    margin = 0.02 * diagonal
    inside = ((quads > -margin) & (quads < np.array([w, h]) + margin)).all(axis=(1, 2))
    return np.clip(quads[inside], 0, [w, h]).astype(np.float32)


def _filter_quads(quads: np.ndarray, w: int, h: int) -> np.ndarray:
    """Köşeleri sıralar; içbükey, çok küçük veya aşırı çarpık adayları atar."""
    if len(quads) == 0:
        return quads
    quads = np.clip(quads, 0, [w, h])
    centers = quads.mean(axis=1, keepdims=True)
    offset = quads - centers
    order = np.argsort(np.arctan2(offset[..., 1], offset[..., 0]), axis=1)
    quads = np.take_along_axis(quads, order[..., None], axis=1)

    edges = np.roll(quads, -1, axis=1) - quads
    following = np.roll(edges, -1, axis=1)
    lengths = np.linalg.norm(edges, axis=2)
    cross = edges[..., 0] * following[..., 1] - edges[..., 1] * following[..., 0]
    sine = cross / np.maximum(lengths * np.roll(lengths, -1, axis=1), 1e-6)
    x, y = quads[..., 0], quads[..., 1]
    area = 0.5 * np.abs((x * np.roll(y, -1, 1) - y * np.roll(x, -1, 1)).sum(axis=1))
    keep = (sine > 0.5).all(axis=1) & (area > MIN_AREA_FRACTION * w * h)
    keep &= lengths.min(axis=1) > 0.08 * min(w, h)
    quads = quads[keep]
    if len(quads) == 0:
        return quads
    start = np.argmin(quads.sum(axis=2), axis=1)
    index = (start[:, None] + np.arange(4)) % 4
    return np.take_along_axis(quads, index[..., None], axis=1)


# --- Puanlama -------------------------------------------------------------


def _score_quads(quads: np.ndarray, lab: np.ndarray) -> np.ndarray:
    return np.concatenate(
        [_score_chunk(quads[i : i + 512], lab) for i in range(0, len(quads), 512)]
    )


def _brightest(layers: np.ndarray) -> np.ndarray:
    """İlk eksendeki Lab örneklerinden en parlak olanı seçer."""
    index = layers[..., 0].argmax(axis=0)
    return np.take_along_axis(layers, index[None, ..., None], axis=0)[0]


def _score_chunk(quads: np.ndarray, lab: np.ndarray, samples: int = 36) -> np.ndarray:
    """Her aday için 0-1 arası puan.

    Bir kenar ancak iki koşulda iyi sayılır: boyunca gerçek bir gradyan vardır
    *ve* iki yanı farklı renktedir. İkinci koşul, kâğıdın içindeki tablo ve
    çerçeveleri (iki yanı da beyaz) belgenin kendisinden ayırır.
    """
    h, w = lab.shape[:2]
    k = len(quads)
    start = quads
    edge = np.roll(quads, -1, axis=1) - quads
    length = np.linalg.norm(edge, axis=2, keepdims=True)
    inward = np.stack([-edge[..., 1], edge[..., 0]], axis=2) / length  # saat yönünde: iç taraf
    t = np.linspace(0.04, 0.96, samples, dtype=np.float32)
    points = start[:, :, None] + edge[:, :, None] * t[None, None, :, None]

    def sample(offset: float) -> np.ndarray:
        p = points + inward[:, :, None] * offset
        xi = np.clip(p[..., 0], 0, w - 1).astype(np.intp)
        yi = np.clip(p[..., 1], 0, h - 1).astype(np.intp)
        return lab[yi, xi].astype(np.float32)

    profile = np.stack([sample(o) for o in (-5, -3, -1, 1, 3, 5)])
    steps = np.abs(profile[2:] - profile[:-2]).max(axis=-1).max(axis=0)
    support = np.clip(steps / 14.0, 0, 1).mean(axis=2)

    # Yazı ve çizgiler yanıltmasın: her yanda yakın şeridin en açık rengi, yani
    # kâğıdın (veya masanın) kendi rengi karşılaştırılır.
    inside = _brightest(np.stack([sample(o) for o in (6, 9, 12, 16, 20)]))
    outside = _brightest(np.stack([sample(-o) for o in (6, 9, 12, 16, 20)]))
    weights = np.float32([1.0, 1.4, 1.4])
    delta = np.linalg.norm((inside - outside) * weights, axis=-1)
    contrast = np.clip(np.median(delta, axis=2) / 22.0, 0, 1)
    # Kâğıt kenarı birkaç pikselde değişir; gölge sınırı aynı farka yavaşça ulaşır.
    sharpness = np.median(steps / np.maximum(delta, 8.0), axis=2)
    contrast *= np.clip((sharpness - 0.15) / 0.3, 0, 1)
    side = support * (0.2 + 0.8 * contrast)

    # Görsel sınırına dayanan kenar ölçülemez: ne ödül ne ağır ceza.
    x, y = points[..., 0], points[..., 1]
    at_border = np.minimum.reduce([x, y, w - x, h - y]).max(axis=2) < BORDER_PX
    side = np.where(at_border, 0.45, side)
    measured = (~at_border).sum(axis=1)

    quad_x, quad_y = quads[..., 0], quads[..., 1]
    area = 0.5 * np.abs(
        (quad_x * np.roll(quad_y, -1, 1) - quad_y * np.roll(quad_x, -1, 1)).sum(axis=1)
    ) / (w * h)
    # Belge genellikle açık renklidir; içi dışından parlaksa küçük bir artı.
    brighter = np.clip((inside[..., 0] - outside[..., 0]).reshape(k, -1).mean(axis=1) / 40, -1, 1)
    # Karşılıklı kenarların uzunlukları aşırı farklıysa ceza.
    sides = length[..., 0]
    balance = np.minimum(
        np.minimum(sides[:, 0], sides[:, 2]) / np.maximum(sides[:, 0], sides[:, 2]),
        np.minimum(sides[:, 1], sides[:, 3]) / np.maximum(sides[:, 1], sides[:, 3]),
    )
    score = 0.55 * side.mean(axis=1) + 0.45 * side.min(axis=1)
    score *= np.clip(area / 0.5, 0, 1) ** 0.18
    score *= 1 + 0.06 * brighter
    score *= np.clip(0.6 + 0.6 * balance, 0, 1)
    # Yalnızca iki gerçek kenarı olan aday çoğu zaman masa dokusudur.
    score *= np.where(measured == 2, 0.8, 1.0)
    return np.where(measured >= 2, score, 0.0)


# --- Hassaslaştırma -------------------------------------------------------


def _line_through(p, q) -> tuple[np.ndarray, np.ndarray]:
    p, q = np.asarray(p, np.float64), np.asarray(q, np.float64)
    direction = q - p
    return p, direction / max(float(np.linalg.norm(direction)), 1e-9)


def _intersect(first, second) -> np.ndarray | None:
    (p, r), (q, s) = first, second
    det = r[0] * s[1] - r[1] * s[0]
    if abs(det) < 0.2:
        return None
    diff = q - p
    return p + r * ((diff[0] * s[1] - diff[1] * s[0]) / det)


def _refine(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Kenarları yüksek çözünürlükte yeniden ölçüp köşeleri kesişimden bulur."""
    h, w = image.shape[:2]
    work = _resize_to(image, REFINE_SIZE)
    scale = np.array([work.shape[1] / w, work.shape[0] / h])
    q = quad.astype(np.float64) * scale
    size = np.array([work.shape[1], work.shape[0]], np.float64)
    radius = int(max(5, 0.007 * np.hypot(*size)))
    lab = cv2.cvtColor(work, cv2.COLOR_BGR2LAB)

    lines = []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        origin, direction = _line_through(a, b)
        normal = np.array([-direction[1], direction[0]])
        t = np.linspace(0.05, 0.95, 160)[:, None]
        base = a + (b - a) * t
        if min(base.min(axis=0).min(), (size - base).min(axis=0).min()) < 2:
            lines.append((origin, direction))  # görsel sınırındaki kenar yerinde kalır
            continue
        offsets = np.arange(-radius - 3, radius + 4)
        grid = base[:, None] + normal * offsets[None, :, None] - 0.5
        strip = cv2.remap(
            lab, grid[..., 0].astype(np.float32), grid[..., 1].astype(np.float32),
            cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE,
        ).astype(np.float32)
        strip = cv2.GaussianBlur(strip, (0, 0), sigmaX=1.2, sigmaY=2.0)
        # Belge kenarının yönlü geçişi (dıştan içe) kenar boyunca tutarlıdır.
        step = strip[:, 4:] - strip[:, :-4]
        typical = np.median(strip[:, -5:], axis=(0, 1)) - np.median(strip[:, :5], axis=(0, 1))
        norm = float(np.linalg.norm(typical))
        if norm < 4:
            lines.append((origin, direction))
            continue
        response = step @ (typical / norm).astype(np.float32)
        position = offsets[2:-2]
        response = response * (1 - 0.35 * np.abs(position) / position.max())
        best = response.argmax(axis=1)
        strong = response.max(axis=1) > 0.35 * norm
        if strong.sum() < 30:
            lines.append((origin, direction))
            continue
        points = (base + normal * position[best][:, None])[strong]
        lines.append(_robust_line(points, direction) or (origin, direction))

    corners = [_intersect(lines[i - 1], lines[i]) for i in range(4)]
    if any(c is None for c in corners):
        return quad
    refined = np.array(corners)
    if np.linalg.norm(refined - q, axis=1).max() > 3.0 * radius:
        return quad
    return (refined / scale).astype(np.float32)


def _robust_line(points: np.ndarray, direction: np.ndarray):
    """Aykırı noktaları (yazı, gölge, parmak) eleyerek doğru uydurur."""
    selected = points
    for _ in range(4):
        vx, vy, x0, y0 = cv2.fitLine(
            selected.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01
        ).ravel().astype(np.float64)
        distance = np.abs((points[:, 0] - x0) * vy - (points[:, 1] - y0) * vx)
        limit = max(1.2, 2.5 * float(np.median(distance)))
        keep = points[distance < limit]
        if len(keep) < 20:
            return None
        if len(keep) == len(selected):
            break
        selected = keep
    fitted = np.array([vx, vy])
    if fitted @ direction < 0:
        fitted = -fitted
    return np.array([x0, y0]), fitted
