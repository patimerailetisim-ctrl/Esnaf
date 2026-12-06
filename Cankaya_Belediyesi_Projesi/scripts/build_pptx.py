#!/usr/bin/env python3
# Çankaya Belediyesi web sitesi tanıtım sunumu üreticisi (python-pptx)
import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JPG = os.path.join(ROOT, "assets/jpg")
IMG = os.path.join(ROOT, "images")
ILL = os.path.join(IMG, "illustrations")

def rgb(h): h = h.lstrip("#"); return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
GREEN, DARK, MID = "0A8838", "00352B", "007B32"
LIGHT, GRAY, INK, WHITE, RED = "F1F5F3", "5B6B64", "1F2A26", "FFFFFF", "B02830"
PALE = "E3F1E8"
FONT = "Arial"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
TOTAL = 29
state = {"n": 0}

# ---------------------------------------------------------------- yardımcılar
def new_slide(bg=WHITE):
    s = prs.slides.add_slide(BLANK); state["n"] += 1
    f = s.background.fill; f.solid(); f.fore_color.rgb = rgb(bg)
    return s

def rect(s, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, lw=1, radius=None):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill: sh.fill.solid(); sh.fill.fore_color.rgb = rgb(fill)
    else: sh.fill.background()
    if line: sh.line.color.rgb = rgb(line); sh.line.width = Pt(lw)
    else: sh.line.fill.background()
    sh.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    return sh

def text(s, x, y, w, h, t, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         italic=False, spacing=None, shape=None):
    tb = shape or s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05); tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    lines = t if isinstance(t, list) else [t]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing: p.space_after = Pt(spacing)
        runs = ln if isinstance(ln, list) else [(ln, {})]
        for r_t, r_o in runs:
            r = p.add_run(); r.text = r_t
            r.font.name = FONT; r.font.size = Pt(r_o.get("size", size))
            r.font.bold = r_o.get("bold", bold); r.font.italic = r_o.get("italic", italic)
            r.font.color.rgb = rgb(r_o.get("color", color))
    return tb

def bullets(s, x, y, w, h, items, size=16, color=INK, gap=6, mark="•", mcolor=GREEN, lcolor=INK):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        r0 = p.add_run(); r0.text = mark + " "; r0.font.name = FONT; r0.font.size = Pt(size); r0.font.bold = True
        r0.font.color.rgb = rgb(mcolor)
        if isinstance(it, tuple):
            r1 = p.add_run(); r1.text = it[0] + " "; r1.font.bold = True; r1.font.name = FONT; r1.font.size = Pt(size); r1.font.color.rgb = rgb(lcolor)
            r2 = p.add_run(); r2.text = it[1]; r2.font.name = FONT; r2.font.size = Pt(size); r2.font.color.rgb = rgb(color)
        else:
            r1 = p.add_run(); r1.text = it; r1.font.name = FONT; r1.font.size = Pt(size); r1.font.color.rgb = rgb(color)
    return tb

def pic(s, path, x, y, w=None, h=None, crop_fill=False, fx=0.5, fy=0.0):
    """Oranı koruyarak yerleştirir. crop_fill=True ise kutuyu doldurur (kırparak), aksi halde sığdırır."""
    im = Image.open(path); iw, ih = im.size
    if w and h:
        if crop_fill:
            p = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))
            br = (w / h); ir = iw / ih
            if ir > br:  # kenarlardan kırp
                vis = br / ir; p.crop_left = (1 - vis) * fx; p.crop_right = (1 - vis) * (1 - fx)
            else:
                vis = ir / br; p.crop_top = (1 - vis) * fy; p.crop_bottom = (1 - vis) * (1 - fy)
            return p
        r = min(w / (iw / ih), h)  # yükseklik
        pw = r * iw / ih; ph = r
        return s.shapes.add_picture(path, Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))
    if w: return s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(w * ih / iw))
    return s.shapes.add_picture(path, Inches(x), Inches(y), Inches(h * iw / ih), Inches(h))

def J(n): return os.path.join(JPG, n + ".jpg")

def browser(s, name, x, y, w, url="", crop_h=None, fy=0.0):
    """Tarayıcı çerçevesi içinde gerçek ekran görüntüsü. w: toplam genişlik; yüksekliği oran belirler."""
    path = J(name); im = Image.open(path); ar = im.size[1] / im.size[0]
    bar = 0.28
    ih = w * ar if not crop_h else crop_h
    rect(s, x - 0.02, y - 0.02, w + 0.04, ih + bar + 0.04, fill="D5DDD9", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.02)
    rect(s, x, y, w, bar, fill="EEF2F0")
    for i, c in enumerate(["E5625E", "E8B53C", "5DB760"]):
        rect(s, x + 0.12 + i * 0.17, y + 0.09, 0.1, 0.1, fill=c, shape=MSO_SHAPE.OVAL)
    rect(s, x + 0.75, y + 0.05, w - 0.95, 0.18, fill=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    if url: text(s, x + 0.8, y + 0.04, w - 1.0, 0.2, url, size=8, color=GRAY)
    if crop_h:
        p = pic(s, path, x, y + bar, w, crop_h, crop_fill=True, fy=fy)
    else:
        p = s.shapes.add_picture(path, Inches(x), Inches(y + bar), Inches(w), Inches(ih))
    return ih + bar

def header(s, title, tag=None, sub=None):
    rect(s, 0, 0, 13.333, 0.09, fill=GREEN)
    rect(s, 0.6, 0.55, 0.09, 0.62, fill=GREEN)
    text(s, 0.8, 0.45, 11.2, 0.55, title, size=30, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    if sub: text(s, 0.8, 0.98, 11.6, 0.35, sub, size=14, color=GRAY)
    if tag:
        t = rect(s, 11.0, 0.55, 1.75, 0.3, fill=PALE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
        text(s, 0, 0, 0, 0, tag, size=10, bold=True, color=MID, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=t)

def footer(s, dark=False):
    c = "9FB8AB" if dark else "8A9690"
    text(s, 0.6, 7.08, 8, 0.3, "Çankaya Belediyesi Web Sitesi Tanıtımı ve Kullanıcı Deneyimi Analizi", size=10, color=c)
    text(s, 11.7, 7.08, 1.05, 0.3, f"{state['n']} / {TOTAL}", size=10, bold=True, color=c, align=PP_ALIGN.RIGHT)
    rect(s, 0.6, 7.04, 12.13, 0.01, fill="3E6B5C" if dark else "D9E1DD")

def source(s, t, y=6.78, dark=False):
    text(s, 0.6, y, 12.1, 0.3, t, size=10, italic=True, color="9FB8AB" if dark else "7A8781")

def card(s, x, y, w, h, fill=WHITE, line="DDE5E0", r=0.06):
    return rect(s, x, y, w, h, fill=fill, line=line, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=r)

GLYPHS = {
    "heart": MSO_SHAPE.HEART, "plus": MSO_SHAPE.MATH_PLUS, "star": MSO_SHAPE.STAR_5_POINT, "sun": MSO_SHAPE.SUN,
    "doc": MSO_SHAPE.FLOWCHART_DOCUMENT, "pin": MSO_SHAPE.TEAR, "bolt": MSO_SHAPE.LIGHTNING_BOLT,
    "cloud": MSO_SHAPE.CLOUD, "check": MSO_SHAPE.CHEVRON, "gear": MSO_SHAPE.GEAR_6, "cube": MSO_SHAPE.CUBE,
    "moon": MSO_SHAPE.MOON, "smile": MSO_SHAPE.SMILEY_FACE, "diamond": MSO_SHAPE.DIAMOND, "arrow": MSO_SHAPE.RIGHT_ARROW,
    "hex": MSO_SHAPE.HEXAGON, "tri": MSO_SHAPE.ISOSCELES_TRIANGLE, "house": MSO_SHAPE.PENTAGON, "oct": MSO_SHAPE.OCTAGON,
    "cross": MSO_SHAPE.CROSS, "lock": MSO_SHAPE.FLOWCHART_DELAY, "can": MSO_SHAPE.CAN, "wave": MSO_SHAPE.WAVE,
}

def icon(s, x, y, d, glyph, fill=GREEN, fg=WHITE):
    rect(s, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    g = d * 0.5
    sh = rect(s, x + (d - g) / 2, y + (d - g) / 2, g, g, fill=fg, shape=GLYPHS[glyph])
    return sh

def num(s, x, y, n, d=0.36, fill=RED):
    c = rect(s, x, y, d, d, fill=fill, line=WHITE, lw=1.5, shape=MSO_SHAPE.OVAL)
    text(s, 0, 0, 0, 0, str(n), size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=c)

def chip(s, x, y, w, t, fill=PALE, color=MID, size=11, h=0.3):
    c = rect(s, x, y, w, h, fill=fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    text(s, 0, 0, 0, 0, t, size=size, bold=True, color=color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=c)

def phone(s, x, y, w, img_path, crop_top=0.0):
    """Telefon mockup'ı: gerçek ekran görüntüsü kasanın içinde."""
    h = w * 2.05
    rect(s, x, y, w, h, fill="111816", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
    pad = w * 0.045
    sw, sh_ = w - 2 * pad, h - 2 * pad
    pic(s, img_path, x + pad, y + pad, sw, sh_, crop_fill=True, fy=crop_top)
    rect(s, x + w / 2 - w * 0.17, y + pad * 0.9, w * 0.34, w * 0.05, fill="111816", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    return h

def fact(s, x, y, w, big, small, fill=WHITE, bigc=GREEN, line="DDE5E0", bigsize=30):
    card(s, x, y, w, 1.15, fill=fill, line=line)
    text(s, x + 0.1, y + 0.08, w - 0.2, 0.6, big, size=bigsize, bold=True, color=bigc, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.1, y + 0.68, w - 0.2, 0.42, small, size=12, color=GRAY)

def notes(s, t):
    s.notes_slide.notes_text_frame.text = t

# ================================================================ SLAYTLAR
# 1 -- KAPAK
s = new_slide(DARK)
rect(s, 0, 0, 13.333, 7.5, fill=DARK)
rect(s, 0, 0, 0.35, 7.5, fill=GREEN)
pic(s, os.path.join(ILL, "skyline.png"), 0.35, 4.55, 12.98, 2.95)
card(s, 0.95, 0.75, 3.7, 1.35, fill=WHITE, line=WHITE, r=0.1)
pic(s, os.path.join(IMG, "logo.png"), 1.1, 0.88, 3.4, 1.1)
text(s, 0.95, 2.45, 11.5, 1.0, "ÇANKAYA BELEDİYESİ", size=54, bold=True, color=WHITE)
rect(s, 1.0, 3.5, 1.4, 0.07, fill=GREEN)
text(s, 0.95, 3.7, 11.5, 0.6, "Web Sitesi Tanıtımı ve Kullanıcı Deneyimi Analizi", size=26, color="CFE8D8")
text(s, 0.95, 4.3, 8, 0.4, "www.cankaya.bel.tr  •  Aralık 2026", size=14, color="9FB8AB")
notes(s, "Kapak. Logo: cankaya.bel.tr sitesinden alınmıştır. Alt kısımdaki şehir silueti bu çalışma için üretilmiş bir illüstrasyondur; gerçek bir fotoğraf değildir.")

# 2 -- PROJE HAKKINDA
s = new_slide(); header(s, "Proje Hakkında", "GİRİŞ", "Neyi, nasıl ve hangi kapsamda inceledik?")
items = [
    ("target", "Amaç", "Çankaya Belediyesi'nin resmi web sitesini tanıtmak; yapısını, dijital hizmetlerini ve kullanıcı deneyimini gözleme dayalı olarak değerlendirmek.", "star"),
    ("site", "İncelenen site", "www.cankaya.bel.tr ve ana sayfadan erişilen alt alan adları: e-Belediye, İmar Durumu, Kent Rehberi, Dijital Çankaya.", "cube"),
    ("scope", "Kapsam", "Herkese açık sayfalar. Giriş veya kimlik doğrulaması gerektiren işlemler denenmedi; yalnızca giriş ekranları görüntülendi.", "check"),
    ("method", "Yaklaşım", "Playwright (Chromium) ile 1440, 768 ve 390 piksel genişliklerde ekran görüntüsü ve ölçüm; sayfa metinlerinin okunması; elle gözlem.", "gear"),
]
for i, (_, ttl, body, g) in enumerate(items):
    x = 0.6 + (i % 2) * 6.1; y = 1.75 + (i // 2) * 2.1
    card(s, x, y, 5.9, 1.9)
    icon(s, x + 0.25, y + 0.3, 0.7, g)
    text(s, x + 1.15, y + 0.2, 4.5, 0.4, ttl, size=20, bold=True, color=DARK)
    text(s, x + 1.15, y + 0.62, 4.6, 1.25, body, size=14, color=GRAY)
card(s, 0.6, 6.0, 12.13, 0.75, fill=PALE, line=PALE)
text(s, 0.8, 6.05, 11.8, 0.65, [[("Doğruluk ilkesi: ", {"bold": True, "color": DARK}),
     ("Yalnızca sitede gerçekten bulunan ve incelenebilen özellikler anlatılmıştır. Erişilemeyen sayfalar için ekran görüntüsü üretilmemiştir.", {})]],
     size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
footer(s)

# 3 -- ÇANKAYA BELEDİYESİ
s = new_slide(); header(s, "Çankaya Belediyesi", "KURUMSAL", "Ankara'nın merkez ilçesi: sayılarla Çankaya")
stats = [("947.330", "İlçe nüfusu"), ("124", "Mahalle"), ("1984", "Belediyenin kuruluşu"), ("1936", "İlçe olma yılı"),
         ("3 milyon+", "Gündüz nüfusu"), ("114", "Büyükelçilik"), ("263 bin+", "Üniversite öğrencisi"), ("570.623", "Konut sayısı")]
for i, (b, sm) in enumerate(stats):
    fact(s, 0.6 + (i % 4) * 1.95, 1.7 + (i // 4) * 1.3, 1.85, b, sm, bigsize=22)
bullets(s, 0.6, 4.4, 7.7, 2.3, [
    ("Konum:", "Ankara'nın merkezinde yer alan ilçe; Kızılay'daki hizmet binası Ziya Gökalp Caddesi No: 11 adresindedir."),
    ("Eğitim:", "7 devlet ve 7 vakıf üniversitesi ile Kara Harp Okulu ilçe sınırları içindedir."),
    ("Yönetim:", "Belediye Başkanı Av. Hüseyin Can Güner; başkan yardımcıları, müdürlükler, encümen ve meclis."),
    ("İştirakler:", "Çankaya İmar A.Ş., Çankaya BELDE A.Ş., ÇANPAŞ, BELPET."),
], size=14, gap=5)
browser(s, "rakamlarla", 8.55, 1.75, 4.2, "cankaya.bel.tr/sayfalar/rakamlarla-cankaya")
text(s, 8.55, 4.2, 4.2, 0.5, "Veriler, sitenin “Rakamlarla Çankaya” sayfasından alınmıştır.", size=11, italic=True, color=GRAY)
source(s, "Kaynak: cankaya.bel.tr/sayfalar/rakamlarla-cankaya, /iletisim, /kurumsal/mudurlukler (inceleme: 6 Aralık 2026)")
footer(s)

# 4 -- GENEL GÖRÜNÜM
s = new_slide(); header(s, "Web Sitesinin Genel Görünümü", "ARAYÜZ", "Ana sayfa, 1440 × 900 masaüstü görünümü")
browser(s, "homepage", 0.6, 1.5, 7.6, "www.cankaya.bel.tr")
text(s, 9.1, 1.5, 3.7, 0.4, "Tasarım yapısı", size=20, bold=True, color=DARK)
bullets(s, 9.1, 2.0, 3.65, 4.6, [
    ("Üst bant:", "Logo, beş başlıklı ana menü, arama ve slogan görseli."),
    ("Slider:", "Duyuru ve proje afişlerinin döndüğü tam genişlik alan."),
    ("Hızlı erişim:", "Slider'ın altında dört yeşil başlık: Başvurular, E-Belediye, Bilgi Edinme, Size Özel."),
    ("Renk:", "Beyaz zemin üzerinde logodaki yeşil tonlar."),
    ("Yazı tipi:", "Sade, geometrik bir sans-serif."),
], size=13, gap=6)
source(s, "Not: Slider içeriği zamanla değişir; ekran görüntüsü 6 Aralık 2026 tarihlidir.")
footer(s)

# 5 -- ANA SAYFA ANALİZİ
s = new_slide(); header(s, "Ana Sayfa Analizi", "ARAYÜZ", "Numaralı bölgeler: sayfanın başlıca bileşenleri")
mw = 7.6
hh = browser(s, "homepage", 0.6, 1.5, mw, "www.cankaya.bel.tr")
ar = Image.open(J("homepage")).size
ih = mw * ar[1] / ar[0]
for n_, fx, fy in [(1, 0.067, 0.055), (2, 0.43, 0.055), (3, 0.5, 0.32), (4, 0.5, 0.925)]:
    num(s, 0.6 + mw * fx - 0.18, 1.5 + 0.28 + ih * fy - 0.18, n_)
legend = [
    (1, "Logo", "Sol üstte; ana sayfaya dönüş bağlantısı. Yeşil yaprak simgesi ve “Çankaya Belediyesi” yazısı."),
    (2, "Menü", "Kurumsal, Hizmetler, Duyurular, Ne Nerede?, İletişim."),
    (3, "Banner / slider", "Duyuru ve proje afişleri; sağ-sol oklarla gezinme."),
    (4, "Hızlı erişim", "Başvurular, E-Belediye, Bilgi Edinme, Size Özel."),
]
y = 1.5
for n_, t_, d_ in legend:
    num(s, 8.55, y + 0.03, n_, 0.32)
    text(s, 9.0, y - 0.02, 3.7, 0.3, t_, size=14, bold=True, color=DARK)
    text(s, 9.0, y + 0.27, 3.75, 0.6, d_, size=11, color=GRAY)
    y += 0.88
# alt bölgeler (ek görüntüler)
pic(s, J("home-s2-haber"), 8.55, 5.05, 2.0, 1.25, crop_fill=True, fy=0.05)
pic(s, J("home-s6-footer"), 10.75, 5.05, 2.0, 1.25, crop_fill=True, fy=0.3)
num(s, 8.45, 4.95, 5, 0.3); num(s, 10.65, 4.95, 6, 0.3)
text(s, 8.55, 6.33, 2.0, 0.4, "Haberler ve öne çıkan hizmetler", size=10, color=GRAY)
text(s, 10.75, 6.33, 2.0, 0.4, "Alt bilgi: bağlantılar, iletişim, sosyal medya", size=10, color=GRAY)
footer(s)

# 6 -- MENÜ VE NAVİGASYON
s = new_slide(); header(s, "Menü ve Navigasyon", "NAVİGASYON", "İki katmanlı yapı: üst menü ve ana sayfadaki dört hızlı erişim başlığı")
# şema
rect(s, 0.6, 1.55, 7.5, 0.55, fill=DARK, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
text(s, 0.6, 1.55, 7.5, 0.55, "Ana menü (üst bant)", size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
top = [("Kurumsal", "Başkan, meclis, müdürlükler, tarihçe, şirketler"), ("Hizmetler", "27 hizmet konusu kartı"),
       ("Duyurular", "Etkinlik, ihale, askıdaki planlar, meclis"), ("Ne Nerede?", "24 rehber kategorisi"), ("İletişim", "Adres, telefon, e-posta")]
for i, (a, b) in enumerate(top):
    x = 0.6 + i * 1.52
    rect(s, x + 0.65, 2.1, 0.02, 0.3, fill="9FB8AB")
    card(s, x, 2.4, 1.45, 1.55, fill=PALE, line=PALE)
    text(s, x, 2.45, 1.45, 0.35, a, size=12, bold=True, color=DARK, align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 2.82, 1.35, 1.1, b, size=10, color=GRAY, align=PP_ALIGN.CENTER)
rect(s, 0.6, 4.25, 7.5, 0.55, fill=GREEN, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
text(s, 0.6, 4.25, 7.5, 0.55, "Hızlı erişim başlıkları (slider altı)", size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
bar = [("Başvurular", "21 bağlantı"), ("E-Belediye", "9 bağlantı"), ("Bilgi Edinme", "8 bağlantı"), ("Size Özel", "18 hedef kitle")]
for i, (a, b) in enumerate(bar):
    x = 0.6 + i * 1.9
    rect(s, x + 0.85, 4.8, 0.02, 0.3, fill="9FB8AB")
    card(s, x, 5.1, 1.8, 1.0, fill=PALE, line=PALE)
    text(s, x, 5.18, 1.8, 0.35, a, size=13, bold=True, color=DARK, align=PP_ALIGN.CENTER)
    text(s, x, 5.55, 1.8, 0.4, b, size=12, color=GRAY, align=PP_ALIGN.CENTER)
text(s, 0.6, 6.2, 7.5, 0.5, "Kullanıcı hizmete konudan (Hizmetler), işlemden (Başvurular, E-Belediye) ya da kendi profilinden (Size Özel) ulaşabilir.", size=12, color=INK)
browser(s, "menu-hizmetler", 8.4, 1.55, 4.35, "Hizmetler menüsü", crop_h=2.75)
browser(s, "menu-ebelediye", 8.4, 4.9, 4.35, "E-Belediye açılır listesi", crop_h=1.75, fy=0.85)
source(s, "Bağlantı sayıları, ana sayfanın 6 Aralık 2026 tarihli HTML'inden sayılmıştır.")
footer(s)

# 7 -- KURUMSAL YAPI
s = new_slide(); header(s, "Kurumsal Yapı", "KURUMSAL", "“Kurumsal” menüsü altında yer alan bölümler")
browser(s, "mudurlukler", 0.6, 1.55, 5.6, "cankaya.bel.tr/kurumsal/mudurlukler")
cols = [
    ("Yönetim", "heart", 1.85, ["Belediye Başkanı: Av. Hüseyin Can Güner", "Başkan Vekili ve Başkan Yardımcıları", "Belediye Encümeni ve Meclis Üyeleri", "Meclis çalışma ve etik komisyonları"]),
    ("Birimler", "gear", 1.6, ["Yaklaşık 30 müdürlük ve birim", "Ör. İmar ve Şehircilik, Fen İşleri, Park ve Bahçeler, Veteriner İşleri, Kreş, Bilgi İşlem"]),
    ("İştirakler", "cube", 1.4, ["Çankaya İmar A.Ş. ve Çankaya BELDE A.Ş.", "ÇANPAŞ ve BELPET"]),
]
y = 1.55
for ttl, g, h, its in cols:
    card(s, 6.5, y, 6.25, h)
    icon(s, 6.65, y + 0.12, 0.5, g)
    text(s, 7.3, y + 0.15, 5, 0.4, ttl, size=16, bold=True, color=DARK)
    bullets(s, 7.3, y + 0.62, 5.35, h - 0.65, its, size=12, gap=2)
    y += h + 0.15
card(s, 0.6, 6.0, 5.6, 0.75, fill=PALE, line=PALE)
text(s, 0.75, 6.02, 5.3, 0.7, "Müdürlükler sayfası, her birimin sorumlu yöneticisini isim ve unvanla listeler.", size=12, color=INK, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: cankaya.bel.tr/kurumsal/mudurlukler, /baskan, /kurumsal/meclis-uyeleri. Ek bölümler: Tarihçe, Misyon-Vizyon, Kurumsal Kimlik, Sıfır Atık, SECAP.", y=6.8)
footer(s)

# 8 -- BELEDİYE HİZMETLERİ
s = new_slide(); header(s, "Belediye Hizmetleri", "HİZMETLER", "“Hizmetler” menüsünde 27 konu kartı bulunur")
groups = [
    ("Sosyal ve Toplum", "heart", ["Sosyal Hizmetler", "Yaşlılar", "Engelliler", "Yardım ve Bağış", "Cinsiyet Eşitliği, Aile İçi Şiddet"]),
    ("Sağlık ve Hayvan", "plus", ["Sağlık", "Spor ve Sağlık", "Sokak Hayvanları ve Veterinerlik", "İlaçlama ve Haşere Mücadelesi"]),
    ("Eğitim ve Kültür", "star", ["Eğitim ve Kurslar", "Kültür ve Sanat", "Park, Doğa ve Yeşil Alan"]),
    ("Çevre ve Temizlik", "sun", ["Sokak Temizliği ve Bakım", "Geri Dönüşüm", "Çevresel Denetim", "Yol ve Kaldırım"]),
    ("İmar ve Ruhsat", "house", ["İmar: İnşaat ve Yapılaşma", "Plan ve Harita", "İşyeri Ruhsatı", "Evlendirme Hizmetleri"]),
    ("Denetim ve Mali", "doc", ["Zabıta: Pazar ve İşyeri Denetimi", "Pazar Yerleri", "Vergi Ödemesi", "İhale", "Denetim ve Şeffaflık", "Kanun ve Mevzuat", "Cenaze"]),
]
for i, (ttl, g, its) in enumerate(groups):
    x = 0.6 + (i % 3) * 4.1; y = 1.55 + (i // 3) * 2.65
    card(s, x, y, 3.95, 2.5)
    icon(s, x + 0.2, y + 0.18, 0.55, g)
    text(s, x + 0.9, y + 0.25, 3, 0.4, ttl, size=16, bold=True, color=DARK)
    bullets(s, x + 0.2, y + 0.85, 3.65, 1.65, its, size=12, gap=1)
source(s, "Gruplama bu çalışmayı yapanlara aittir; kart adları sitedeki gibidir. Kaynak: cankaya.bel.tr/hizmetler/kategoriler", y=6.8)
footer(s)

# 9 -- SOSYAL HİZMETLER
s = new_slide(); header(s, "Sosyal Hizmetler", "HİZMETLER", "Sosyal Hizmetler konu sayfasında listelenen uygulamalar")
browser(s, "hizmet-sosyal", 0.6, 1.5, 5.5, "cankaya.bel.tr/hizmetler/kategoriler/sosyal-hizmetler")
sv = [("Halk Kart", "heart"), ("Emekli Lokalleri", "smile"), ("Kent Lokantaları", "house"), ("Çankafe", "cloud"),
      ("Gece Kreşi", "moon"), ("Çocuk Meclisi", "star"), ("Çocuk Hakları Birimi", "plus"), ("Gelişimsel Oyunevleri", "cube"),
      ("Gençlik Evi", "hex"), ("İftar Çadırları", "sun"), ("Çorba İkramı", "can"), ("Gazi/Şehit Yakınları Birimi", "diamond")]
for i, (t_, g) in enumerate(sv):
    x = 6.4 + (i % 2) * 3.2; y = 1.5 + (i // 2) * 0.7
    card(s, x, y, 3.1, 0.62)
    icon(s, x + 0.1, y + 0.08, 0.46, g)
    text(s, x + 0.65, y, 2.4, 0.62, t_, size=11, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
card(s, 0.6, 5.4, 5.5, 1.25, fill=PALE, line=PALE)
text(s, 0.8, 5.4, 5.1, 1.25, [[("Amaç: ", {"bold": True, "color": DARK}), ("Sayfa, çocuk, genç, yaşlı ve ihtiyaç sahibi grupların belediye desteklerini tek konu altında toplar. Her kartın ayrı bir ayrıntı sayfası ve 444 06 01 çağrı merkezi bilgisi vardır.", {})]], size=13, color=INK, anchor=MSO_ANCHOR.MIDDLE)
text(s, 6.4, 5.85, 6.3, 0.8, "Ayrıca Kadın Danışma Merkezi ve Sığınma Evi ile Engelsiz Çankaya, ana sayfadaki “Öne Çıkan Hizmetler” şeridinde yer alır.", size=12, color=GRAY)
source(s, "Kaynak: cankaya.bel.tr/hizmetler/kategoriler/sosyal-hizmetler (6 Aralık 2026)")
footer(s)

# 10 -- SAĞLIK VE VETERİNERLİK
s = new_slide(); header(s, "Sağlık ve Veterinerlik", "HİZMETLER", "İnsan sağlığı ve hayvan sağlığı için ayrı konu sayfaları")
card(s, 0.6, 1.5, 6.0, 5.1)
icon(s, 0.8, 1.7, 0.6, "plus"); text(s, 1.55, 1.78, 4.5, 0.45, "Sağlık", size=22, bold=True, color=DARK)
bullets(s, 0.85, 2.5, 5.55, 2.4, [
    ("Sağlık Kart:", "Çankaya'da yaşayan veya ticari faaliyette bulunanlar için özel sağlık kuruluşlarında yüzde 50'ye varan indirim (7 Nisan Dünya Sağlık Günü'nde başlatıldığı belirtiliyor)."),
    ("Karapınar Sağlıklı Yaşam Merkezi", "ve Diş Hekimliği Muayene."),
    ("Alzheimer, Demans ve Parkinson Takip Sistemi,", "Hasta Nakil Hizmeti."),
    ("Danışmanlık:", "Aile ve çift, çocuk psikolojik danışma, gönüllü test hizmetleri."),
], size=12, gap=5)
browser(s, "hizmet-saglik", 0.85, 4.75, 3.2, "", crop_h=1.1)
card(s, 6.75, 1.5, 6.0, 5.1)
icon(s, 6.95, 1.7, 0.6, "smile"); text(s, 7.7, 1.78, 4.5, 0.45, "Veterinerlik ve Sokak Hayvanları", size=20, bold=True, color=DARK)
bullets(s, 7.0, 2.5, 5.55, 2.4, [
    ("Veterinerlik İşlemleri:", "kısırlaştırma, aşılama, küpeleme ve popülasyonu dengeleme."),
    ("Bakımevi ve Rehabilitasyon Merkezi:", "sahiplenilene kadar barındırma. Site, belediyenin Türkiye'nin en büyük hayvan barınağına sahip olduğunu belirtir; kapasite 1.500'e çıkarıldı (haber, 09.12.2025)."),
    ("Şikâyet ve bildirim,", "sokak hayvanı evlat edinme."),
    ("İlaçlama:", "30 kişilik ekiple 7/24 hizmet."),
], size=12, gap=5)
browser(s, "hizmet-veteriner", 7.0, 4.75, 3.2, "", crop_h=1.1)
text(s, 10.35, 4.75, 2.3, 1.4, "Başvuru için “Veterinerlik İşlemleri” sayfasında “Başvuru Yap” düğmesi bulunur.", size=11, color=GRAY)
source(s, "İddialar sitenin kendi beyanıdır; bağımsız olarak doğrulanmamıştır. Kaynak: /hizmetler/veterinerlik-islemleri, /projeler/saglik-kart", y=6.78)
footer(s)

# 11 -- EĞİTİM KÜLTÜR SANAT
s = new_slide(); header(s, "Eğitim, Kültür ve Sanat", "HİZMETLER", "Kurslar, kütüphaneler, atölyeler ve etkinlik programı")
card(s, 0.6, 1.5, 4.0, 4.9)
icon(s, 0.8, 1.7, 0.55, "star"); text(s, 1.5, 1.78, 3, 0.4, "Eğitim ve Kurslar", size=17, bold=True, color=DARK)
bullets(s, 0.8, 2.45, 3.7, 3.9, ["İş ve İstihdam Merkezi", "Minik Kalpler Bebek Kütüphanesi", "Oyuncak Kütüphanesi", "Çankaya Akademi", "Bahçıvanlık Eğitim Kursu", "Kent Bostanları (Ata Kent, Mutlukent)", "Muammer Sun Müzik Atölyesi", "Çocuk Atölyeleri, Gençlik Merkezi"], size=12, gap=4)
card(s, 4.75, 1.5, 3.9, 4.9)
icon(s, 4.95, 1.7, 0.55, "diamond"); text(s, 5.65, 1.78, 3, 0.4, "Kültür ve Sanat", size=17, bold=True, color=DARK)
bullets(s, 4.95, 2.45, 3.6, 3.9, ["Aylık etkinlik programı (PDF)", "Bilet Çankaya: etkinlikler tek noktada", "Sergi: “Bir Şehir Kurmak: Ankara 1923-1933”", "Sergi: “Bir Bakıştan Diğerine”", "Okan Koparan: “Bir Kıyı Gezintisi”", "Kültür merkezleri ve kültür alanları rehberi"], size=12, gap=4)
browser(s, "etkinlikler", 8.85, 1.5, 3.9, "cankaya.bel.tr/kultur-sanat", crop_h=1.9)
browser(s, "hizmet-egitim", 8.85, 3.95, 3.9, "", crop_h=2.1)
source(s, "Kaynak: /hizmetler/kategoriler/egitim-ve-kurslar, /kultur-sanat, ana sayfa “Kültür Sanat Etkinlikleri” bölümü (6 Aralık 2026)", y=6.55)
footer(s)

# 12 -- SPOR VE SOSYAL YAŞAM
s = new_slide(); header(s, "Spor ve Sosyal Yaşam", "HİZMETLER", "Tesisler “Spor ve Sağlık” ile “Ne Nerede?” bölümlerinde")
browser(s, "hizmet-spor", 0.6, 1.5, 5.6, "cankaya.bel.tr/hizmetler/kategoriler/spor-ve-saglik")
card(s, 6.75, 1.5, 6.0, 2.55)
icon(s, 6.95, 1.65, 0.5, "bolt"); text(s, 7.6, 1.7, 4, 0.4, "Spor", size=17, bold=True, color=DARK)
bullets(s, 6.95, 2.3, 5.7, 1.7, ["Spor parkları: Abdullah Baştürk, Tayfun Talipoğlu, Yaşamkent, Karapınar, Şenol Güneş", "M. K. Atatürk Spor Merkezi, Erdal İnönü Kapalı Yüzme Havuzu", "Bülent Ecevit Buz Sporları Salonu", "Görme Engelliler Spor Kulübü; 19 Mayıs Gençlik Futbol Turnuvası"], size=11, gap=2)
card(s, 6.75, 4.2, 6.0, 2.2)
icon(s, 6.95, 4.35, 0.5, "smile"); text(s, 7.6, 4.4, 4, 0.4, "Sosyal yaşam", size=17, bold=True, color=DARK)
bullets(s, 6.95, 5.0, 5.7, 1.4, ["Emekli lokalleri, kent lokantaları, Çankafe", "Çankaya Evleri, kütüphaneler, gençlik merkezleri", "Parklar ve Wi-Fi noktaları (Ne Nerede? rehberi)"], size=11, gap=2)
card(s, 0.6, 5.45, 5.9, 1.0, fill=PALE, line=PALE)
text(s, 0.8, 5.45, 5.5, 1.0, [[("Gözlem: ", {"bold": True, "color": DARK}), ("Her tesis ayrı bir kart olarak listelenir; konum ve iletişim ayrıntılarına “Ne Nerede?” rehberinden de ulaşılabilir.", {})]], size=13, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: /hizmetler/kategoriler/spor-ve-saglik, ana sayfa menüsü “Ne Nerede?”", y=6.55)
footer(s)

# 13 -- E-BELEDİYE
s = new_slide(); header(s, "E-Belediye Sistemi", "DİJİTAL", "ebelediye.cankaya.bel.tr: bilgi edinme ve çevrim içi işlemler")
browser(s, "e-belediye", 0.6, 1.5, 5.4, "ebelediye.cankaya.bel.tr")
text(s, 0.6, 5.2, 6.2, 0.6, "Ana sayfa; “Bilgi Edinme İşlemleri”, “Online İşlemler” ve “Ödeme Noktaları” bölümleri. Görüntüde sitenin kendi bilgilendirme penceresi açıktır.", size=11, italic=True, color=GRAY)
ops = [("Beyan bilgileri sorgulama", "doc"), ("Emlak beyan başvurusu", "house"), ("İlan reklam başvurusu", "star"), ("İmar durum sorgulama", "pin"),
       ("İnşaat maliyet değeri sorgulama", "cube"), ("Sicil bilgisi sorgulama", "diamond"), ("Vergi ödeme (hızlı veya şifreli giriş)", "bolt"), ("Vergi ödeme ve hizmet adresleri", "pin")]
for i, (t_, g) in enumerate(ops):
    y = 1.5 + i * 0.58
    card(s, 7.05, y, 5.7, 0.5)
    icon(s, 7.12, y + 0.05, 0.4, g)
    text(s, 7.65, y, 5.0, 0.5, t_, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
card(s, 0.6, 5.9, 6.2, 0.8, fill=PALE, line=PALE)
text(s, 0.75, 5.9, 5.9, 0.8, [[("Fayda: ", {"bold": True, "color": DARK}), ("Vatandaş belediyeye gitmeden borç, beyan ve sicil bilgilerine ulaşabilir; ödeme noktalarını görebilir.", {})]], size=12, anchor=MSO_ANCHOR.MIDDLE)
text(s, 7.05, 6.2, 5.7, 0.55, "Kimlik doğrulama gerektiren adımlar bu çalışmada denenmemiştir.", size=11, bold=True, color=RED)
source(s, "Kaynak: ana sayfa E-Belediye menüsü ve ebelediye.cankaya.bel.tr (6 Aralık 2026)")
footer(s)

# 14 -- ÖDEME VE SORGULAMA
s = new_slide(); header(s, "Online Ödeme ve Sorgulama", "DİJİTAL", "Herkese açık ekranlar ile giriş gerektiren ekranlar ayrıştırıldı")
cols3 = [
    ("Sicil Bilgisi Sorgulama", "e-belediye-sicil", "Açık erişimli arama ekranı", "GİRİŞSİZ", PALE, MID),
    ("İnşaat Maliyet Değeri", "e-belediye-maliyet", "Bina birim değerleri sorgulama ekranı", "GİRİŞSİZ", PALE, MID),
    ("Vergi / Borç Ödeme", "e-belediye-vergi", "Yalnızca giriş ekranı görüntülendi", "GİRİŞ GEREKİR", "F6E1E3", RED),
]
for i, (ttl, nm, d_, tag, tf_, tc) in enumerate(cols3):
    x = 0.6 + i * 4.1
    card(s, x, 1.5, 3.95, 4.15)
    text(s, x + 0.15, 1.55, 3.7, 0.4, ttl, size=15, bold=True, color=DARK)
    browser(s, nm, x + 0.15, 2.0, 3.65, "", crop_h=2.1)
    text(s, x + 0.15, 4.5, 3.7, 0.5, d_, size=12, color=GRAY)
    chip(s, x + 0.15, 5.15, 1.6, tag, fill=tf_, color=tc, size=10)
bullets(s, 0.6, 5.8, 12.1, 1.0, [
    ("Vergi, borç ve beyan işlemleri", "üyelik veya hızlı giriş gerektirir; bu nedenle yalnızca giriş ekranları incelenmiş, hiçbir kimlik bilgisi girilmemiştir."),
    ("E-Belediye sayfasındaki uyarı:", "borç ödeme, hızlı giriş ile yapılır; ayrıntılı bilgi için sitenin “Bilgilendirme” penceresine bakılır."),
], size=12, gap=3)
footer(s)

# 15 -- DİJİTAL BAŞVURU SİSTEMLERİ
s = new_slide(); header(s, "Dijital Başvuru Sistemleri", "DİJİTAL", "Hizmet sayfasından başvuruya: gözlemlenen akış")
steps = [("1", "Hizmeti bul", "Başvurular menüsü veya Hizmetler"), ("2", "Şartları oku", "Amaç, kimler başvurabilir, belgeler"),
         ("3", "Başvuru Yap", "Hizmet sayfasındaki düğme"), ("4", "Giriş / üyelik", "Dijital Çankaya: e-Devlet ile giriş seçeneği"),
         ("5", "Takip", "Sürece ilişkin ayrıntılar sistemden izlenir")]
for i, (n_, a, b) in enumerate(steps):
    x = 0.6 + i * 2.45
    card(s, x, 1.55, 2.2, 1.7, fill=PALE, line=PALE)
    c = rect(s, x + 0.1, 1.65, 0.45, 0.45, fill=GREEN, shape=MSO_SHAPE.OVAL)
    text(s, 0, 0, 0, 0, n_, size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=c)
    text(s, x + 0.1, 2.15, 2.0, 0.35, a, size=14, bold=True, color=DARK)
    text(s, x + 0.1, 2.5, 2.0, 0.75, b, size=11, color=GRAY)
    if i < 4: rect(s, x + 2.22, 2.2, 0.2, 0.25, fill=GREEN, shape=MSO_SHAPE.RIGHT_ARROW)
tp = [("Evlilik başvurusu", "Sağlık raporu ve kimlik ile birlikte başvuru; koşullar sayfada listelenir"), ("Gündüz bakımevi", "3–6 yaş arası çocuğu olanlar"),
      ("Veterinerlik işlemleri", "“Başvuru Yap” düğmesi"), ("Dijital imar işlemleri", "İmar durumu, yol kotu, proje onayları"),
      ("Yol, asfalt, kaldırım", "Hizmet sayfası ve başvuru"), ("Çağrı merkezi ve form", "444 06 01, WhatsApp, çevrim içi form")]
for i, (a, b) in enumerate(tp):
    x = 0.6 + (i % 3) * 2.75; y = 3.55 + (i // 3) * 1.25
    card(s, x, y, 2.6, 1.1)
    text(s, x + 0.1, y + 0.05, 2.4, 0.3, a, size=12, bold=True, color=DARK)
    text(s, x + 0.1, y + 0.38, 2.4, 0.7, b, size=10, color=GRAY)
browser(s, "dijital-cankaya", 8.95, 3.55, 3.8, "dijital.cankaya.bel.tr/login", crop_h=2.3)
card(s, 0.6, 6.1, 8.1, 0.62, fill=PALE, line=PALE)
text(s, 0.75, 6.1, 7.8, 0.62, "Başvuru Portalı (basvuru.cankaya.bel.tr) ve Kariyer sitesine test ortamından bağlanılamadı; bu nedenle bu iki sitenin ekranı sunuma konmadı.", size=11, color=INK, anchor=MSO_ANCHOR.MIDDLE)
footer(s)

# 16 -- HABERLER VE DUYURULAR
s = new_slide(); header(s, "Haberler ve Duyurular", "İÇERİK", "Haber akışı ana sayfada; duyurular ayrı bir menüde")
browser(s, "haberler", 0.6, 1.5, 5.8, "cankaya.bel.tr/haberler")
browser(s, "menu-duyurular", 6.6, 1.5, 3.1, "Duyurular menüsü", crop_h=2.2, fy=0.0)
text(s, 9.9, 1.5, 2.85, 0.4, "Duyurular menüsü", size=15, bold=True, color=DARK)
bullets(s, 9.9, 1.95, 2.85, 2.6, ["Tüm Etkinlikler (aylık PDF)", "Askıdaki Planlar, İhaleler", "Meclis Gündemi ve Kararları", "Kadın Bülteni", "Stratejik Plan", "Sosyal Yardım Yönetmeliği"], size=11, gap=3)
text(s, 6.6, 4.0, 3.1, 0.4, "Öne çıkan haberler (Aralık 2026)", size=13, bold=True, color=DARK)
bullets(s, 6.6, 4.4, 6.1, 1.6, ["Türk kadınının seçme ve seçilme hakkı yıl dönümü kutlandı", "Engel Tanımayan Yetenekler Çankaya'da sahne aldı", "Çankaya'da Aralık ayı sanatla dolu geçecek", "Ücretsiz fizyoterapi hizmeti"], size=11, gap=2)
card(s, 0.6, 5.5, 5.8, 1.2, fill=PALE, line=PALE)
text(s, 0.75, 5.5, 5.5, 1.2, [[("Gözlem: ", {"bold": True, "color": DARK}), ("Haberler tarihli ve hizmet sayfalarına bağlıdır; örneğin Veterinerlik İşlemleri sayfasında “İlgili Haberler” bölümü yer alır.", {})]], size=12, anchor=MSO_ANCHOR.MIDDLE)
card(s, 6.6, 5.5, 6.15, 1.2, fill=PALE, line=PALE)
text(s, 6.75, 5.5, 5.85, 1.2, [[("Şeffaflık: ", {"bold": True, "color": DARK}), ("İhaleler, askıdaki planlar, meclis kararları, mali tablolar ve stratejik plan arşivi herkese açık bölümlerdir.", {})]], size=12, anchor=MSO_ANCHOR.MIDDLE)
footer(s)

# 17 -- ETKİNLİKLER
s = new_slide(); header(s, "Etkinlikler", "İÇERİK", "Kültür ve sanat etkinlikleri; Bilet Çankaya bağlantısı")
browser(s, "home-s4-etkinlik-proje", 0.6, 1.5, 7.2, "Ana sayfa: Kültür Sanat Etkinlikleri", crop_h=3.0, fy=0.0)
browser(s, "etkinlikler", 8.05, 1.5, 4.7, "cankaya.bel.tr/kultur-sanat", crop_h=1.8)
ev = [("18.09.2026", "Bir Şehir Kurmak: Ankara 1923-1933"), ("06.11.2026", "Bir Bakıştan Diğerine"),
      ("25.11.2026", "Okan Koparan – Bir Kıyı Gezintisi"), ("01.12.2026", "“Tekinsizin Formları” – Zeynep Baloğlu Kişisel Resim Sergisi")]
for i, (d_, t_) in enumerate(ev):
    y = 5.0 + (i % 2) * 0.8; x = 0.6 + (i // 2) * 6.2
    card(s, x, y, 6.0, 0.7)
    chip(s, x + 0.1, y + 0.2, 1.1, d_, size=10)
    text(s, x + 1.3, y, 4.6, 0.7, t_, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
text(s, 8.05, 3.75, 4.7, 1.2, "Etkinlik kartları tarih, başlık ve görsel içerir. “Bilet Çankaya” bölümü, etkinliklerin tek noktadan biletlenmesi için bilet.cankaya.bel.tr adresini tanıtır.", size=11, color=GRAY)
source(s, "Kaynak: ana sayfa ve /kultur-sanat (6 Aralık 2026). Etkinlik detayları sayfalarda ayrıca incelenmemiştir.", y=6.78)
footer(s)

# 18 -- PROJELER
s = new_slide(); header(s, "Belediye Projeleri", "PROJELER", "Gerçekleşen, devam eden, planlanan ve sosyal projeler")
for i, (t_, c_) in enumerate([("Gerçekleşen", GREEN), ("Devam Eden", MID), ("Planlanan", DARK), ("Sosyal Projeler", RED)]):
    chip(s, 0.6 + i * 1.75, 1.45, 1.65, t_, fill=c_, color=WHITE, size=11)
pr = [("minik_kalpler21062026_1782049952_r9VB539j.jpg", "Minik Kalpler Bebek Kütüphanesi", "Dodurga Mahallesi'nde hizmete açılan bebek kütüphanesi; ana sayfa afişinde adres belirtilmiştir."),
      ("seyran-kent72_1778951050_v7g7XET1.jpg", "Seyranbağları Kent Lokantası", "Kent lokantaları projeler listesinde “Gerçekleşen Projeler” altında yer alır."),
      ("Ekolojik-Kres__-Ac____ld__2_1768674125_GXzsC0AS.jpg", "Şeker Portakalı Gündüz Bakımevi", "Ekolojik kreş olarak tanıtılan gündüz bakımevi projesi.")]
for i, (f_, t_, d_) in enumerate(pr):
    x = 0.6 + i * 2.75
    card(s, x, 1.95, 2.6, 3.2)
    pic(s, os.path.join(IMG, f_), x + 0.08, 2.03, 2.44, 1.3, crop_fill=True)
    text(s, x + 0.1, 3.4, 2.4, 0.5, t_, size=12, bold=True, color=DARK)
    text(s, x + 0.1, 3.95, 2.4, 1.2, d_, size=10, color=GRAY)
card(s, 8.9, 1.95, 3.85, 1.55)
text(s, 9.0, 1.98, 3.7, 0.35, "E-İmar Uygulaması", size=13, bold=True, color=DARK)
text(s, 9.0, 2.33, 3.7, 1.15, "Dijital Çankaya kapsamında 1 Ocak 2025'ten itibaren İmar Durumu Belgesi ve Yol Kotu Tutanağı başvuruları çevrim içi alınır.", size=10, color=GRAY)
card(s, 8.9, 3.6, 3.85, 1.55)
text(s, 9.0, 3.63, 3.7, 0.35, "Sağlık Kart (sosyal proje)", size=13, bold=True, color=DARK)
text(s, 9.0, 3.98, 3.7, 1.15, "Özel sağlık kuruluşlarında muayene, tahlil ve tedavide indirim sağlar; 7 Nisan Dünya Sağlık Günü'nde başlatıldığı belirtilir.", size=10, color=GRAY)
browser(s, "projeler", 0.6, 5.25, 3.3, "", crop_h=1.1)
text(s, 4.1, 5.3, 8.6, 1.4, [[("Amaç: ", {"bold": True, "color": DARK}), ("Proje sayfaları, belediyenin yaptığı yatırım ve sosyal uygulamaları kategorilere ayırarak gösterir. Ana sayfada kategori sekmeleri ve kaydırmalı kartlar bulunur.", {})],
     [("Ek örnekler: ", {"bold": True, "color": DARK}), ("Çankafe şubeleri, emekli lokalleri, Atatürk Sanat Merkezi, Çankaya Halk Kart, Evde Sağlık Hizmeti, Atık İlaç Toplama Projesi.", {})]], size=12, color=INK, spacing=4)
source(s, "Kaynak: cankaya.bel.tr/projeler ve proje detay sayfaları (6 Aralık 2026). Görseller resmi siteden alınmıştır.", y=6.78)
footer(s)

# 19 -- KENT REHBERİ
s = new_slide(); header(s, "Kent Rehberi", "HARİTA", "Coğrafi bilgi sistemi tabanlı interaktif harita")
browser(s, "kent-rehberi", 0.6, 1.5, 5.4, "kentrehberi.cankaya.bel.tr")
text(s, 0.6, 5.2, 6.4, 0.6, "Ekran görüntüsünde sitenin açılış penceresi görünür. Test ortamında harita altlığı yüklenmediği için harita yüzeyi gösterilmemiştir.", size=11, italic=True, color=GRAY)
text(s, 7.25, 1.5, 5.5, 0.4, "Sitenin kendi tanımıyla özellikler", size=17, bold=True, color=DARK)
fe = [("Önemli noktalar", "Park, hastane, resmi kurum gibi noktalar kategorilere göre bulunur.", "pin"),
      ("Nöbetçi eczaneler", "Bugün açık olan eczaneler görüntülenir.", "plus"),
      ("Katmanlar ve altlıklar", "Harita katmanları ve uydu/sokak altlıkları değiştirilebilir.", "cube"),
      ("Arama ve rota", "Adres veya mekân aranır; iki nokta arasındaki en kısa güzergâh hesaplanır.", "arrow")]
for i, (a, b, g) in enumerate(fe):
    y = 2.0 + i * 0.95
    card(s, 7.25, y, 5.5, 0.85)
    icon(s, 7.35, y + 0.14, 0.55, g)
    text(s, 8.05, y + 0.04, 4.6, 0.3, a, size=13, bold=True, color=DARK)
    text(s, 8.05, y + 0.35, 4.6, 0.5, b, size=10, color=GRAY)
browser(s, "menu-nerede", 7.25, 5.85, 3.0, "", crop_h=0.0 + 0.75, fy=0.1)
text(s, 10.4, 5.85, 2.35, 1.0, "“Ne Nerede?” menüsü: 24 kategori (emekli lokali, Wi-Fi noktası, kütüphane, park, nikâh salonu vb.).", size=10, color=GRAY)
card(s, 0.6, 5.95, 6.4, 0.8, fill=PALE, line=PALE)
text(s, 0.75, 5.95, 6.1, 0.8, "Altyapı: arayüzde “MoskGIS” markası görünmektedir; sistem belediyenin coğrafi bilgilerini tek haritada sunar.", size=11, color=INK, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: kentrehberi.cankaya.bel.tr açılış penceresi ve ana sayfa “Ne Nerede?” menüsü (6 Aralık 2026)", y=6.8)
footer(s)

# 20 -- ÇANKAPP
s = new_slide(DARK);
rect(s, 0, 0, 13.333, 0.09, fill=GREEN)
text(s, 0.8, 0.45, 8, 0.6, "Çankapp Mobil Uygulaması", size=30, bold=True, color=WHITE)
text(s, 0.8, 1.0, 9, 0.4, "Ana sayfada “Dijital Belediye” olarak tanıtılan mobil uygulama", size=14, color="9FB8AB")
phone(s, 8.9, 1.2, 2.3, J("home-s5-cankapp"), crop_top=0.0) if False else None
# telefon: site görüntüsünden uygulama bölümü (resmî görsel) kasası içinde
rect(s, 9.0, 1.0, 3.0, 5.75, fill="111816", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12, line="3E6B5C")
rect(s, 9.12, 1.12, 2.76, 5.51, fill=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
rect(s, 9.12, 1.12, 2.76, 0.75, fill=GREEN, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
text(s, 9.12, 1.12, 2.76, 0.75, "Çankapp", size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
feat = [("Öğrenci Sofrası", "house"), ("Diş Hekimi Randevusu", "plus"), ("Çek Gönder", "pin"), ("Ne Nerede", "cube"), ("Patili Dostlarımız", "heart"), ("Gündüz Bakımevleri", "star")]
for i, (t_, g) in enumerate(feat):
    y = 2.0 + i * 0.77
    rect(s, 9.25, y, 2.5, 0.65, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
    icon(s, 9.32, y + 0.1, 0.45, g)
    text(s, 9.88, y, 1.85, 0.65, t_, size=10, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
text(s, 9.0, 6.77, 3.0, 0.25, "Mockup: özellik adları site metninden", size=8, italic=True, color="9FB8AB", align=PP_ALIGN.CENTER)
pic(s, J("home-s5-cankapp"), 0.8, 1.7, 7.7, 2.6, crop_fill=True, fy=0.0)
text(s, 0.8, 4.4, 7.7, 0.35, "Resmî site görüntüsü: Çankapp bölümü (ana sayfa)", size=10, italic=True, color="9FB8AB")
bullets(s, 0.8, 4.8, 7.7, 2.0, [
    ("Amaç:", "Belediye hizmetlerini mobil cihazdan sunmak; ana sayfada “Dijital Belediye” başlığıyla duyurulur."),
    ("Dağıtım:", "App Store ve Google Play bağlantıları ile QR kodları sitede yer alır (Android paket adı: com.cankaya.cankaya)."),
    ("Web ilişkisi:", "Ana sayfa uygulamayı tanıtır; “Ne Nerede”, gündüz bakımevleri gibi başlıklar web sitesindeki bölümlerle örtüşür."),
], size=13, color="DCEBE2", gap=6, mcolor="6FD08F", lcolor=WHITE)
source(s, "Uygulamanın kendisi (mağaza sayfaları) bu çalışmada incelenmemiştir; bilgiler yalnızca resmî web sitesindendir.", y=6.75, dark=True)
footer(s, dark=True)

# 21 -- MOBİL UYUMLULUK
s = new_slide(); header(s, "Mobil Uyumluluk", "UYUMLULUK", "Aynı sayfa, üç genişlikte: 1440, 768 ve 390 piksel")
# laptop
browser(s, "homepage", 0.6, 1.7, 5.4, "1440 px – masaüstü", crop_h=3.2)
rect(s, 0.4, 5.25, 5.8, 0.14, fill="B9C4BE", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
# tablet
rect(s, 6.45, 1.55, 3.0, 4.0, fill="111816", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
pic(s, J("tablet_768"), 6.55, 1.65, 2.8, 3.8, crop_fill=True, fy=0.0)
# telefon
phone(s, 10.0, 1.55, 1.85, J("mobile_390"), 0.0)
phone(s, 11.9, 1.55, 1.15, J("mobile_390_menu"), 0.0) if os.path.exists(J("mobile_390_menu")) else None
text(s, 6.45, 5.6, 3.0, 0.3, "768 px – tablet", size=12, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 10.0, 5.6, 1.85, 0.3, "390 px – telefon", size=12, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 0.6, 5.6, 5.4, 0.3, "1440 px – masaüstü", size=12, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 11.75, 5.6, 1.45, 0.3, "menü açık", size=11, color=GRAY, align=PP_ALIGN.CENTER)
bullets(s, 0.6, 6.0, 12.1, 0.9, [
    ("Ölçüm:", "Üç genişlikte de yatay kaydırma oluşmadı (sayfa genişliği = ekran genişliği)."),
    ("Telefon görünümü:", "Menü, hamburger simgesinde toplanır; dört hızlı erişim başlığı alt alta dizilir."),
], size=12, gap=2)
footer(s)

# 22 -- UX
s = new_slide(); header(s, "Kullanıcı Deneyimi (UX)", "DEĞERLENDİRME", "Gözleme dayalı beş ölçüt")
ux = [("Kullanım kolaylığı", "doc", "Beş başlıklı sade menü; hizmet sayfalarında tutarlı yapı (amaç, başvuru şartları, “Başvuru Yap”).", "Güçlü"),
      ("Navigasyon", "arrow", "Hizmete konu, işlem ve hedef kitle olmak üzere üç yoldan ulaşılır. Menü içerikleri uzundur (27 hizmet, 24 rehber kategorisi).", "Güçlü / uzun listeler"),
      ("Bilgiye erişim", "pin", "Arama düğmesi, çağrı merkezi, WhatsApp hattı ve iletişim formu üst düzeyde görünür.", "Güçlü"),
      ("Görsel hiyerarşi", "star", "Büyük slider dikkati çeker; yeşil hızlı erişim başlıkları ikinci odaktır. Slider içeriği çok yoğun olabilir.", "Orta–güçlü"),
      ("İçerik düzeni", "cube", "Kartlı, bol boşluklu düzen. Alt alan adlarında (e-Belediye, Kent Rehberi, Dijital Çankaya) farklı arayüzler kullanılır.", "Orta")]
for i, (a, g, b, r_) in enumerate(ux):
    y = 1.5 + i * 1.03
    card(s, 0.6, y, 12.15, 0.93)
    icon(s, 0.75, y + 0.18, 0.57, g)
    text(s, 1.55, y + 0.05, 2.8, 0.83, a, size=15, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 4.3, y + 0.05, 6.4, 0.83, b, size=11, color=GRAY, anchor=MSO_ANCHOR.MIDDLE)
    chip(s, 10.85, y + 0.28, 1.8, r_, size=9)
source(s, "Değerlendirme, yazarın gözlemine dayalıdır; kullanıcı testi yapılmamıştır.", y=6.7)
footer(s)

# 23 -- TEKNİK
s = new_slide(); header(s, "Teknik ve İşlevsel Değerlendirme", "DEĞERLENDİRME", "Playwright/Chromium ile ana sayfada ölçülen değerler (6 Aralık 2026)")
rows = [("Mobil uyumluluk", "viewport meta var; 390/768/1440 px'te yatay taşma yok"),
        ("Erişilebilirlik", "html lang=\"tr\"; 41 aria-label; 84 görselin 12'sinde alt metin yok; <h1> yok; atlama bağlantısı yok"),
        ("Sayfa performansı", "≈57 istek, ≈6 MB aktarım; yükleme ≈4,5 sn; ilk içerik ≈1,8–2,6 sn (kısıtlı test ağı)"),
        ("Görsel optimizasyon", "84 görselin 64'ü WebP, 71'i tembel yüklemeli (lazy)"),
        ("Yapı ve SEO", "meta description var; canonical ve Open Graph yok; ana sayfa ve /iletisim başlığı yalnızca “Çankaya Belediyesi”"),
        ("Dijital entegrasyon", "e-Belediye, Dijital Çankaya, Kent Rehberi, İmar Durumu ayrı alt alan adlarında; Çankapp bağlantıları, WhatsApp, e-Devlet girişi"),
        ("Dış bağımlılıklar", "Tailwind CDN, jQuery, Swiper, DataTables, Google Tag Manager")]
for i, (a, b) in enumerate(rows):
    y = 1.5 + i * 0.7
    rect(s, 0.6, y, 12.15, 0.62, fill=LIGHT if i % 2 == 0 else WHITE)
    rect(s, 0.6, y, 0.07, 0.62, fill=GREEN)
    text(s, 0.8, y, 2.7, 0.62, a, size=13, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 3.6, y, 9.1, 0.62, b, size=12, color=INK, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 6.45, 12.1, 0.5, "Sınırlama: Ölçümler tek bir ağdan ve kısıtlı bir test ortamından alınmıştır; kesin performans ölçümü yerine gösterge olarak okunmalıdır. Erişilebilirlik için otomatik denetim aracı (ör. Lighthouse) çalıştırılmamıştır.", size=10, italic=True, color=GRAY)
footer(s)

# 24 -- GÜÇLÜ YÖNLER
s = new_slide(); header(s, "Güçlü Yönler", "DEĞERLENDİRME", "İncelemede öne çıkan başarılı özellikler")
st = [("Kapsamlı hizmet kataloğu", "27 konu kartı ve 21 başvuru bağlantısı ile geniş bir hizmet yelpazesi.", "star"),
      ("Çok yollu erişim", "Konu, işlem ve hedef kitle (18 profil) üzerinden gezinme.", "arrow"),
      ("Dijital hizmet ekosistemi", "e-Belediye, Dijital Çankaya, e-İmar, Kent Rehberi ve Çankapp birlikte sunulur.", "gear"),
      ("Şeffaflık", "İhale, meclis kararları, mali tablo, stratejik plan ve askıdaki planlar açıkça listelenir.", "doc"),
      ("Mobil uyum", "Üç genişlikte yatay taşma yok; menü telefonda hamburgere dönüşür.", "cube"),
      ("Kurumsal kimlik", "Logo, yeşil renk ve kart düzeni sitede tutarlı biçimde kullanılır.", "heart")]
for i, (a, b, g) in enumerate(st):
    x = 0.6 + (i % 3) * 4.1; y = 1.55 + (i // 3) * 2.6
    card(s, x, y, 3.95, 2.4)
    icon(s, x + 0.25, y + 0.25, 0.7, g)
    text(s, x + 0.25, y + 1.05, 3.5, 0.4, a, size=15, bold=True, color=DARK)
    text(s, x + 0.25, y + 1.5, 3.5, 0.9, b, size=12, color=GRAY)
footer(s)

# 25 -- GELİŞTİRİLEBİLECEK ALANLAR
s = new_slide(); header(s, "Geliştirilebilecek Alanlar", "DEĞERLENDİRME", "Gözlem ve ölçümlere dayalı öneriler")
imp = [("Başlık yapısı", "Ana sayfada <h1> yok; 85 <h3> ve 11 <h2> var.", "Sayfaya tek, anlamlı bir <h1> eklemek ekran okuyucu ve arama motorları için faydalı olur."),
       ("Alternatif metin", "84 görselin 12'sinde alt metin yok.", "Bilgi taşıyan görsellere açıklayıcı alt metin eklenmeli."),
       ("Sayfa başlıkları", "Ana sayfa ve /iletisim başlığı yalnızca “Çankaya Belediyesi”.", "Her sayfaya özgü başlık verilmeli."),
       ("Klavye erişimi", "Ana içeriğe atlama bağlantısı bulunmadı.", "“İçeriğe geç” bağlantısı eklenmeli."),
       ("Sayfa ağırlığı", "Ana sayfa ≈6 MB; Tailwind CDN betiği kullanılıyor.", "Derlenmiş CSS ve daha hafif görsellerle yükleme süresi azaltılabilir."),
       ("Tutarlılık", "Kent Rehberi koyu tema; e-Belediye ve Dijital Çankaya farklı arayüzde.", "Ortak tasarım dili ve gezinme alt sitelerde de sürdürülebilir."),
       ("Slider yoğunluğu", "İlk ekran, tek büyük görselle kaplı; hizmetler aşağıda kalıyor.", "Hızlı erişim başlıkları daha üstte konumlandırılabilir.")]
rect(s, 0.6, 1.5, 12.15, 0.4, fill=DARK)
for x_, w_, t_ in [(0.7, 2.3, "Alan"), (3.1, 4.3, "Gözlem"), (7.5, 5.2, "Öneri")]:
    text(s, x_, 1.5, w_, 0.4, t_, size=12, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
for i, (a, b, c) in enumerate(imp):
    y = 1.9 + i * 0.68
    rect(s, 0.6, y, 12.15, 0.68, fill=LIGHT if i % 2 == 0 else WHITE)
    text(s, 0.7, y, 2.3, 0.68, a, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 3.1, y, 4.3, 0.68, b, size=10.5, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.5, y, 5.2, 0.68, c, size=10.5, color=GRAY, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Öneriler yalnızca bu çalışmada gözlenen/ölçülen bulgulara dayanır; site yönetiminin iç kısıtları bilinmemektedir.", y=6.75)
footer(s)

# 26 -- DİJİTAL BELEDİYECİLİĞİN ÖNEMİ
s = new_slide(); header(s, "Dijital Belediyeciliğin Önemi", "DEĞERLENDİRME", "Vatandaş açısından geleneksel ve dijital hizmetin karşılaştırması")
pic(s, os.path.join(ILL, "dijital_belediye.png"), 8.6, 1.35, 4.2, 2.7)
hd = rect(s, 0.6, 1.5, 7.8, 0.4, fill=DARK)
for x_, w_, t_ in [(0.7, 2.0, "Ölçüt"), (2.8, 2.7, "Geleneksel"), (5.6, 2.7, "Dijital")]:
    text(s, x_, 1.5, w_, 0.4, t_, size=12, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
cmp = [("Zaman", "Mesai saatinde, belediyeye gidiş", "7/24 çevrim içi başvuru (e-İmar için sitede belirtilir)"),
       ("Kâğıt", "Fiziksel dosya", "Kâğıt kullanımının azalması hedeflenir"),
       ("Takip", "Telefon veya şahsen", "Sürecin sistemden izlenmesi"),
       ("Şeffaflık", "Sınırlı duyuru", "İhale, meclis kararları, mali tablo açık"),
       ("Erişim", "Tek merkez", "Mobil uygulama ve çağrı merkezi")]
for i, (a, b, c) in enumerate(cmp):
    y = 1.9 + i * 0.7
    rect(s, 0.6, y, 7.8, 0.7, fill=LIGHT if i % 2 == 0 else WHITE)
    text(s, 0.7, y, 2.0, 0.7, a, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.8, y, 2.7, 0.7, b, size=11, color=GRAY, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 5.6, y, 2.8, 0.7, c, size=11, color=INK, anchor=MSO_ANCHOR.MIDDLE)
av = [("Zaman tasarrufu", "bolt"), ("Erişilebilirlik", "smile"), ("Çevre dostu", "sun"), ("Şeffaflık", "doc"), ("Katılım", "heart")]
for i, (t_, g) in enumerate(av):
    x = 0.6 + i * 1.58
    icon(s, x + 0.45, 5.6, 0.6, g)
    text(s, x, 6.25, 1.5, 0.35, t_, size=11, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 8.6, 4.2, 4.2, 2.3, "Dijital hizmetler, vatandaşın belediyeye gitme ihtiyacını azaltır, işlem sürecini görünür kılar ve yaşlı, engelli veya uzakta yaşayan kullanıcılar için erişimi kolaylaştırır. Bu etkilerin ölçülmesi için kullanım verisi gerekir; bu çalışmada yalnızca sitenin beyanları ve arayüz gözlemleri kullanılmıştır.", size=12, color=GRAY)
source(s, "İllüstrasyon bu çalışma için üretilmiştir. Karşılaştırma genel bir değerlendirmedir; Çankaya'ya özgü sayısal veri içermez.", y=6.75)
footer(s)

# 27 -- GENEL DEĞERLENDİRME
s = new_slide(DARK)
rect(s, 0, 0, 13.333, 0.09, fill=GREEN)
text(s, 0.8, 0.45, 11, 0.6, "Genel Değerlendirme", size=32, bold=True, color=WHITE)
text(s, 0.8, 1.05, 11, 0.4, "Gözlemlenen özelliklere göre özet (öznel değerlendirme)", size=14, color="9FB8AB")
crit = [("Hizmet kapsamı", 5), ("Dijital hizmet çeşitliliği", 5), ("Navigasyon", 4), ("Mobil uyumluluk", 4), ("Erişilebilirlik ve yapı", 3), ("Performans", 3)]
for i, (a, v) in enumerate(crit):
    y = 1.8 + i * 0.7
    text(s, 0.8, y, 3.2, 0.5, a, size=14, color="DCEBE2", anchor=MSO_ANCHOR.MIDDLE)
    for k in range(5):
        rect(s, 4.1 + k * 0.5, y + 0.1, 0.4, 0.3, fill=GREEN if k < v else "2E5648", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.3)
card(s, 7.3, 1.7, 5.4, 4.4, fill="0B4A3C", line="1D6B58")
text(s, 7.55, 1.85, 5, 0.4, "Sonuç", size=18, bold=True, color=WHITE)
bullets(s, 7.55, 2.4, 4.95, 3.7, [
    "Site, geniş hizmet yelpazesini kart tabanlı ve tutarlı bir yapıyla sunuyor.",
    "e-Belediye, Dijital Çankaya, Kent Rehberi ve Çankapp, dijital belediyeciliği bütünlüyor.",
    "Başlık yapısı, alt metin ve sayfa ağırlığı en belirgin iyileştirme alanları.",
    "Giriş gerektiren işlemler incelenmediği için bu bölümler hakkında yorum yapılmamıştır.",
], size=12, color="DCEBE2", gap=7, mcolor="6FD08F", lcolor=WHITE)
text(s, 0.8, 6.15, 6.3, 0.6, "Puanlar (5 üzerinden) bu çalışmayı yapanın gözlemine dayanır; standart bir ölçek değildir.", size=10, italic=True, color="9FB8AB")
footer(s, dark=True)

# 28 -- KAYNAKÇA
s = new_slide(); header(s, "Kaynakça", "KAYNAKLAR", "Erişim tarihi: 6 Aralık 2026")
refs = [
    "Çankaya Belediyesi. Ana sayfa. https://www.cankaya.bel.tr/",
    "Çankaya Belediyesi. Rakamlarla Çankaya. https://www.cankaya.bel.tr/sayfalar/rakamlarla-cankaya",
    "Çankaya Belediyesi. Tarihçe; Misyonumuz ve Vizyonumuz; Müdürlükler; Başkan. /sayfalar/tarihce, /sayfalar/misyonumuz-ve-vizyonumuz, /kurumsal/mudurlukler, /baskan",
    "Çankaya Belediyesi. Hizmet konuları ve hizmet sayfaları. https://www.cankaya.bel.tr/hizmetler",
    "Çankaya Belediyesi. Haberler, Kültür Sanat, Projeler, İletişim. /haberler, /kultur-sanat, /projeler, /iletisim",
    "Çankaya Belediyesi. e-Belediye. https://ebelediye.cankaya.bel.tr/",
    "Çankaya Belediyesi. İmar Durumu Sorgulama. https://imardurumu.cankaya.bel.tr/",
    "Çankaya Belediyesi. Dijital Çankaya Başvuruları. https://dijital.cankaya.bel.tr/login",
    "Çankaya Belediyesi. Kent Rehberi. https://kentrehberi.cankaya.bel.tr/",
    "Çankapp bağlantıları (App Store, Google Play): ana sayfadaki bağlantılara göre; mağaza sayfaları incelenmemiştir.",
]
bullets(s, 0.6, 1.5, 12.1, 4.2, refs, size=12, gap=5)
card(s, 0.6, 5.55, 12.15, 1.2, fill=PALE, line=PALE)
text(s, 0.8, 5.58, 11.8, 1.15, [[("Görseller: ", {"bold": True, "color": DARK}), ("Ekran görüntüleri, logo ve proje fotoğrafları resmî siteden alınmıştır ve Çankaya Belediyesi'ne aittir; eğitim amacıyla kullanılmıştır. Şehir silueti ve dijital belediye çizimi bu çalışma için üretilmiş illüstrasyonlardır. Araçlar: Python, python-pptx, Playwright (Chromium), Pillow, LibreOffice.", {})]], size=12, color=INK, anchor=MSO_ANCHOR.MIDDLE)
footer(s)

# 29 -- TEŞEKKÜRLER
s = new_slide(DARK)
rect(s, 0, 0, 0.35, 7.5, fill=GREEN)
pic(s, os.path.join(ILL, "skyline.png"), 0.35, 4.55, 12.98, 2.95)
card(s, 0.95, 0.75, 3.7, 1.35, fill=WHITE, line=WHITE, r=0.1)
pic(s, os.path.join(IMG, "logo.png"), 1.1, 0.88, 3.4, 1.1)
text(s, 0.95, 2.4, 11, 1.0, "Teşekkürler", size=54, bold=True, color=WHITE)
rect(s, 1.0, 3.45, 1.4, 0.07, fill=GREEN)
text(s, 0.95, 3.65, 11, 0.5, "Sorularınız için hazırım.", size=22, color="CFE8D8")
text(s, 0.95, 4.2, 11, 0.4, "www.cankaya.bel.tr", size=14, color="9FB8AB")

assert state["n"] == TOTAL, state["n"]
out = os.path.join(ROOT, "presentation", "Cankaya_Belediyesi_Web_Sitesi_Tanitimi.pptx")
os.makedirs(os.path.dirname(out), exist_ok=True)
prs.save(out)
print("kaydedildi:", out, state["n"], "slayt")
