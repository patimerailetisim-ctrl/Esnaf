#!/usr/bin/env python3
# Revize sunum: mevcut tasarım korunur; proje, Çankaya Evleri ve faaliyet bölümleri eklenir.
import os, re
from PIL import Image, ImageEnhance, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
old = open(os.path.join(ROOT, "scripts/build_pptx.py"), encoding="utf-8").read()
head, rest = old.split("# ================================================================ SLAYTLAR", 1)
head = head.replace("TOTAL = 29", "TOTAL = 35")
exec(compile(head, "helpers", "exec"))

# ---- eski slayt bloklarını ayıkla
blocks = {}
for m in re.finditer(r"\n# (\d+) -- [^\n]*\n(.*?)(?=\n# \d+ -- |\nassert state)", rest, re.S):
    blocks[int(m.group(1))] = m.group(2)

def run(n, edits=()):
    code = blocks[n]
    for a, b in edits:
        assert a in code, (n, a[:50])
        code = code.replace(a, b)
    exec(compile(code, f"slide{n}", "exec"), globals())

def cut(code_edits):  # yardımcı: (başlangıç, bitiş) arasını sil
    return code_edits

def P(n): return os.path.join(IMG, "projeler", n + ".jpg")
def E(n): return os.path.join(IMG, "evler", n + ".jpg")
def H(n): return os.path.join(IMG, "haber", n + ".jpg")

STAT = {"G": ("Gerçekleşen Proje", GREEN), "D": ("Devam Eden Proje", "C27A00"), "P": ("Planlanan Proje", "5B6B64"),
        "S": ("Sosyal Proje", "0F5C3C"), "H": ("Sürekli Hizmet", "3C7A5A")}

def pcard(s, x, y, w, h, photo, title, st, rows, photo_h=1.6, size=10, fy=0.4):
    card(s, x, y, w, h)
    pic(s, photo, x + 0.06, y + 0.06, w - 0.12, photo_h, crop_fill=True, fy=fy)
    lab, col = STAT[st]
    chip(s, x + 0.14, y + 0.14, 1.55 if len(lab) > 14 else 1.3, lab, fill=col, color=WHITE, size=8, h=0.24)
    text(s, x + 0.08, y + photo_h + 0.1, w - 0.16, 0.5, title, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    ty = y + photo_h + 0.62
    for lb, tx in rows:
        text(s, x + 0.08, ty, w - 0.16, 0.7, [[(lb + ": ", {"bold": True, "color": MID}), (tx, {})]], size=size, color=INK)
        ty += 0.14 + 0.155 * (1 + len(lb + tx) // (int((w - 0.2) * 14.2)))
    return ty

def section_tag(s, t):
    pass

# =========================================================== 1 KAPAK
run(1, [('notes(s, "Kapak. Logo: cankaya.bel.tr sitesinden alınmıştır. Alt kısımdaki şehir silueti bu çalışma için üretilmiş bir illüstrasyondur; gerçek bir fotoğraf değildir.")', "")])

# =========================================================== 2 PROJE HAKKINDA
code2 = blocks[2]
i0 = code2.index("card(s, 0.6, 6.0, 12.13, 0.75")
i1 = code2.index("footer(s)")
blocks[2] = code2[:i0] + code2[i1:]
run(2, [("y = 1.75 + (i // 2) * 2.1", "y = 1.8 + (i // 2) * 2.5"), ("card(s, x, y, 5.9, 1.9)", "card(s, x, y, 5.9, 2.3)"),
        ("text(s, x + 1.15, y + 0.62, 4.6, 1.25, body, size=14, color=GRAY)", "text(s, x + 1.15, y + 0.7, 4.6, 1.5, body, size=15, color=GRAY)"),
        ("Giriş veya kimlik doğrulaması gerektiren işlemler denenmedi; yalnızca giriş ekranları görüntülendi.", "Giriş gerektiren işlemler kapsam dışıdır; yalnızca giriş ekranları görüntülenmiştir."),
        ("Herkese açık sayfalar. ", "Herkese açık sayfalar, proje ve hizmet kayıtları. ")])

# =========================================================== 3 ANKARA VE ÇANKAYA
s = new_slide(); header(s, "Ankara ve Çankaya", "KURUMSAL", "Başkentin merkezinde bir ilçe: Çankaya Belediyesi")
src = Image.open(os.path.join(IMG, "ankara_manzara_istock.jpg")).convert("RGB")
src = ImageEnhance.Color(src).enhance(0.92)
tint = Image.new("RGB", src.size, (0, 53, 43))
src = Image.blend(src, tint, 0.10)
src.save(os.path.join(ROOT, "assets/jpg/ankara_manzara.jpg"), quality=95)
PW = 5.4; PH = PW * 408 / 612
rect(s, 0.6, 1.5, PW, PH, fill=DARK)
pic(s, os.path.join(ROOT, "assets/jpg/ankara_manzara.jpg"), 0.6, 1.5, PW, PH, crop_fill=True)
rect(s, 0.6, 1.5 + PH - 0.5, PW, 0.5, fill=DARK)
text(s, 0.75, 1.5 + PH - 0.5, PW - 0.3, 0.5, "Ankara'dan bir şehir manzarası", size=12, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
rect(s, 0.6, 1.5, 0.09, PH, fill=GREEN)
text(s, 0.6, 1.5 + PH + 0.05, PW, 0.3, "Görsel: iStock (istockphoto-2202812731)", size=10, italic=True, color="7A8781")
bullets(s, 0.6, 5.4, 5.6, 1.3, [
    ("Konum:", "Ankara'nın merkezinde yer alan Çankaya, 1936'da ilçe olmuştur; belediye 1984'te kurulmuştur."),
    ("Kimlik:", "Üniversiteler, büyükelçilikler ve kamu kurumlarının yoğun olduğu bir ilçedir."),
    ("Hizmet:", "Belediye hizmet binası Kızılay'da, Ziya Gökalp Caddesi No: 11 adresindedir."),
], size=11, gap=3)
stats = [("947.330", "İlçe nüfusu"), ("124", "Mahalle"), ("3 milyon+", "Gündüz nüfusu"), ("114", "Büyükelçilik"),
         ("263 bin+", "Üniversite öğrencisi"), ("570.623", "Konut sayısı"), ("130 bin", "İş yeri"), ("7 + 7", "Devlet ve vakıf üniversitesi")]
for i, (b_, sm) in enumerate(stats):
    fact(s, 6.6 + (i % 2) * 3.1, 1.5 + (i // 2) * 1.3, 3.0, b_, sm, bigsize=24)
source(s, "Kaynak: cankaya.bel.tr/sayfalar/rakamlarla-cankaya, /iletisim", y=6.75)
footer(s)

# =========================================================== 4 KURUMSAL YAPI
run(7, [('source(s, "Kaynak: /kurumsal/mudurlukler, /baskan, /kurumsal/meclis-uyeleri. Ek bölümler: Tarihçe, Misyon-Vizyon, Kurumsal Kimlik, Sıfır Atık, SECAP.", y=6.8)'.replace('/kurumsal/mudurlukler', 'cankaya.bel.tr/kurumsal/mudurlukler'), "") if False else ("Kaynak: cankaya.bel.tr/kurumsal/mudurlukler, /baskan, /kurumsal/meclis-uyeleri. Ek bölümler: Tarihçe, Misyon-Vizyon, Kurumsal Kimlik, Sıfır Atık, SECAP.", "Kaynak: cankaya.bel.tr/kurumsal/mudurlukler, /baskan, /kurumsal/meclis-uyeleri, /sayfalar/misyonumuz-ve-vizyonumuz")])
# 5 6 7 8 9 10: arayüz ve hizmetler
run(4, [('source(s, "Not: Slider içeriği zamanla değişir; ekran görüntüsü 6 Aralık 2026 tarihlidir.")', 'source(s, "Kaynak: www.cankaya.bel.tr (6 Aralık 2026 tarihli ekran görüntüsü)")')])
run(5)
run(6, [("Bağlantı sayıları, ana sayfanın 6 Aralık 2026 tarihli HTML'inden sayılmıştır.", "Kaynak: www.cankaya.bel.tr ana sayfa menüsü")])
run(8, [("Gruplama bu çalışmayı yapanlara aittir; kart adları sitedeki gibidir. Kaynak: cankaya.bel.tr/hizmetler/kategoriler", "Kaynak: cankaya.bel.tr/hizmetler/kategoriler")])
run(9)
run(10, [("İddialar sitenin kendi beyanıdır; bağımsız olarak doğrulanmamıştır. Kaynak: /hizmetler/veterinerlik-islemleri, /projeler/saglik-kart", "Kaynak: cankaya.bel.tr/hizmetler/veterinerlik-islemleri, /projeler/saglik-kart; bilgiler sitenin beyanına dayanır")])

# =========================================================== 11 ÇANKAYA EVLERİ: AMAÇ
s = new_slide(); header(s, "Çankaya Evleri", "ÇANKAYA EVLERİ", "Mahalle ölçeğinde kültür, sanat ve sosyal yaşam merkezleri")
pic(s, E("100-yil-cankaya-evi_0"), 0.6, 1.5, 5.7, 3.45, crop_fill=True, fy=0.5)
chip(s, 0.75, 1.62, 2.1, "100. Yıl Çankaya Evi", fill=GREEN, color=WHITE, size=10)
pic(s, E("cayyolu-cankaya-evi_1"), 0.6, 5.05, 2.8, 1.6, crop_fill=True)
pic(s, E("karapinar-cankaya-evi_1"), 3.5, 5.05, 2.8, 1.6, crop_fill=True)
text(s, 0.6, 6.68, 5.7, 0.3, "Fotoğraflar: cankaya.bel.tr/cankaya-evleri (100. Yıl, Çayyolu, Karapınar)", size=9, italic=True, color="7A8781")
blk = [
    ("Amaç", "heart", "Kültür, Sanat ve Sosyal İşler Müdürlüğü, Toplum Merkezli Sosyal Projeler kapsamında mahalle halkının katılımını esas alan kurslar, konferans, konser, sergi, tiyatro, sinema ve şenlikler düzenler."),
    ("Yaklaşım", "gear", "Eğitim kurumlarıyla veya belediyenin kendi programıyla kurs açılır; sivil toplum örgütleriyle ortak sosyal projeler yürütülür."),
    ("Sosyal belediyecilikteki yeri", "star", "Mahalle sakinlerinin birlik, beraberlik ve dayanışma duygusunu güçlendiren, yaşama sevincini artıran toplum merkezli çalışmalar."),
]
y = 1.5
for ttl, g, body in blk:
    card(s, 6.55, y, 6.2, 1.6)
    icon(s, 6.7, y + 0.15, 0.55, g)
    text(s, 7.4, y + 0.1, 5.2, 0.35, ttl, size=15, bold=True, color=DARK)
    text(s, 7.4, y + 0.48, 5.25, 1.1, body, size=11.5, color=GRAY)
    y += 1.72
for i, (a_, b_) in enumerate([("28", "merkez listelenir"), ("Ücretsiz", "kurslar"), ("Eylül–Haziran", "kurs dönemi")]):
    x = 6.55 + i * 2.1
    card(s, x, 6.67, 2.0, 0.0)
chips_y = 6.6
for i, t_ in enumerate(["28 merkez", "Kurslar ücretsiz", "Kurs dönemi: Eylül–Haziran"]):
    chip(s, 6.55 + [0, 1.6, 3.45][i], chips_y, [1.45, 1.7, 2.7][i], t_, fill=PALE, color=MID, size=10, h=0.3)
source(s, "Kaynak: cankaya.bel.tr/hizmetler/cankaya-evleri ve cankaya.bel.tr/cankaya-evleri", y=6.82)
footer(s)

# =========================================================== 12 ÇANKAYA EVLERİ: KURSLAR VE ETKİNLİKLER
s = new_slide(); header(s, "Çankaya Evleri: Eğitim, Kurs ve Etkinlikler", "ÇANKAYA EVLERİ", "Merkezlerin kurs listelerinden örnekler")
groups = [
    ("El sanatları", "star", "Tığ ve şiş örgü, dantel, el nakışı, kırkyama, çini, cam füzyon, ahşap boyama, dericilik"),
    ("Yabancı dil", "doc", "İngilizce, Almanca, Fransızca ve Rusça (A1–A2 düzeyleri)"),
    ("Müzik ve sahne", "smile", "Gitar, ud, bağlama, bendir, Türk halk ve sanat müziği korosu, spikerlik ve diksiyon"),
    ("Hareket ve görsel sanat", "sun", "Pilates, halk oyunları, resim, fotoğrafçılık, kâğıt rölyef"),
    ("Meslek ve beceri", "gear", "Dikiş, cilt bakımı, bilgisayar destekli muhasebe, dekoratif ev aksesuarları"),
]
for i, (a_, g, b_) in enumerate(groups):
    y = 1.5 + i * 0.84
    card(s, 0.6, y, 6.6, 0.76)
    icon(s, 0.7, y + 0.1, 0.55, g)
    text(s, 1.4, y + 0.02, 2.0, 0.72, a_, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 3.35, y + 0.02, 3.8, 0.72, b_, size=10, color=GRAY, anchor=MSO_ANCHOR.MIDDLE)
for i, (f_, cap) in enumerate([(E("cayyolu-cankaya-evi_1"), "Dikiş kursu"), (E("cayyolu-cankaya-evi_2"), "Resim kursu"),
                               (E("karapinar-cankaya-evi_5"), "Çini atölyesi"), (H("evler_2_0"), "Çocuklar için Karagöz atölyesi")]):
    x = 7.45 + (i % 2) * 2.7; yy = 1.5 + (i // 2) * 1.95
    pic(s, f_, x, yy, 2.6, 1.6, crop_fill=True)
    text(s, x, yy + 1.62, 2.6, 0.28, cap, size=10, bold=True, color=DARK)
card(s, 0.6, 5.8, 6.6, 0.95, fill=PALE, line=PALE)
text(s, 0.75, 5.8, 6.3, 0.95, [[("Hedef gruplar: ", {"bold": True, "color": DARK}), ("18 yaş üstü yetişkinler, “kampüs mahallede” projesi kapsamında 18–29 yaş üniversite öğrencileri ve 7–12 yaş çocuk grupları.", {})]], size=11.5, anchor=MSO_ANCHOR.MIDDLE)
card(s, 7.45, 5.45, 5.3, 1.3, fill=PALE, line=PALE)
text(s, 7.6, 5.45, 5.0, 1.3, [[("Etkinlikler ve destek: ", {"bold": True, "color": DARK}), ("Yıl sonu sergileri (Çayyolu, 16.05.2026), çocuklar için Karagöz atölyesi (Ağustos 2026) ve LGS/YKS öğrencileri için Destek Eğitim Merkezleri. Kadınlara yönelik Kadın Emeği Stantları ve Kadın Danışma Merkezi de belediyenin ilgili hizmetleridir.", {})]], size=10.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: cankaya.bel.tr/cankaya-evleri (kurs listeleri), /hizmetler/cankaya-evleri ve ilgili haberler", y=6.82)
footer(s)

# =========================================================== 13 ÇANKAYA EVLERİ: MERKEZLER VE BAŞVURU
s = new_slide(); header(s, "Çankaya Evleri: Merkezler, Konum ve Başvuru", "ÇANKAYA EVLERİ", "İlçenin farklı mahallelerinde 28 merkez")
rect(s, 0.6, 1.5, 7.1, 0.36, fill=DARK)
for x_, w_, t_ in [(0.7, 2.0, "Merkez"), (2.7, 3.2, "Adres"), (5.9, 1.8, "Telefon")]:
    text(s, x_, 1.5, w_, 0.36, t_, size=11, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
rows = [("100. Yıl", "İşçi Blokları Mah. 1534. Cadde No:3/1", "0 312 458 89 00 / 1849"),
        ("Ayrancı", "Kuveyt Cad. Hüseyin Onat Sok. No:4", "0 312 428 36 91"),
        ("Beysukent", "Angora Cad. Cumhuriyet Parkı içi", "0 312 236 62 20"),
        ("Bilkent", "1597. Cadde Çamlık Sitesi", "0 312 266 66 35"),
        ("Çayyolu", "Prof. Dr. A. T. Kışlalı Mah. 2924. Cad. No:1", "458 90 62 / 4411-4412"),
        ("Karapınar", "Karapınar Mah. 844. Cadde No:7", "0 312 458 89 00 / 1823"),
        ("Ümitköy", "Doğan Taşdelen Bulvarı No:44/A-B", "0 312 458 90 12"),
        ("Yıldız", "Sancak Mah. Tiflis Cad. 516 Sok. kesişimi", "0 312 458 89 00 / 4826")]
for i, (a_, b_, c_) in enumerate(rows):
    y = 1.86 + i * 0.5
    rect(s, 0.6, y, 7.1, 0.5, fill=LIGHT if i % 2 == 0 else WHITE)
    text(s, 0.7, y, 2.0, 0.5, a_, size=11, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.7, y, 3.2, 0.5, b_, size=10, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 5.9, y, 1.8, 0.5, c_, size=10, color=GRAY, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 5.95, 7.1, 0.3, "Listedeki diğer merkezler", size=11, bold=True, color=DARK)
text(s, 0.6, 6.22, 7.1, 0.6, "Bademlidere, Bayraktar, Birlik, Cebeci, Dilekler ve 50. Yıl, Emek, Esat, Hasan Ali Yücel, İsmail Cem, Kırkkonaklar, Maltepe, Mimar Sinan, Mürsel Uluç, Mutlukent, Nazım Hikmet, Sokullu, Türkan Saylan, Türkkonut, Yaşar Kemal Kültür Merkezi, Zübeyde Hanım", size=9.5, color=GRAY)
pic(s, H("evler_1_0"), 7.95, 1.5, 4.8, 1.75, crop_fill=True, fy=0.3)
text(s, 7.95, 3.28, 4.8, 0.28, "Çankaya Evleri çevrim içi başvuru takvimi: 5–8 Ekim 2026", size=9.5, italic=True, color=GRAY)
text(s, 7.95, 3.65, 4.8, 0.35, "Başvuru yöntemi", size=15, bold=True, color=DARK)
bullets(s, 7.95, 4.05, 4.8, 2.8, [
    "Kurslar ücretsizdir; kurs dönemi Eylül–Ekim ayında başlar, Haziran'da sona erer.",
    "Kayıtlar çevrim içi başvuru takvimine göre alınır; bilgi için 444 06 01.",
    "Çankaya Evleri takip sistemi tüm merkezleri kapsar; bir kursiyer en fazla bir derse kayıt olabilir.",
    "Kayıt sonrası kurslar arasında geçiş yapılamaz; merkezlerde belirlenen kurallara uyulur.",
], size=11, gap=4)
source(s, "Kaynak: cankaya.bel.tr/cankaya-evleri (merkez listesi) ve /hizmetler/cankaya-evleri (başvuru şartları)", y=6.82)
footer(s)

# =========================================================== 14 PROJELER: GENEL BAKIŞ
s = new_slide(); header(s, "Belediye Projeleri: Genel Bakış", "PROJELER", "Resmî sitenin “Projeler” bölümünde listelenen 40 proje kaydı")
tiles = [("23", "Gerçekleşen", GREEN), ("4", "Devam Eden", "C27A00"), ("2", "Planlanan", "5B6B64"), ("11", "Sosyal Projeler", "0F5C3C")]
for i, (n_, l_, c_) in enumerate(tiles):
    x = 0.6 + i * 3.05
    rect(s, x, 1.5, 2.9, 1.15, fill=c_, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
    text(s, x + 0.15, 1.52, 1.2, 1.1, n_, size=40, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 1.25, 1.52, 1.6, 1.1, l_, size=14, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
mos = [(P("ataturk-sanat-merkezi_0"), "Atatürk Sanat Merkezi"), (P("dodurga-bebek-kutuphanesi_2"), "Minik Kalpler Bebek Kütüphanesi"),
       (P("cigdem-emekli-lokali_1"), "Çiğdem Emekli Kampüsü"), (P("genclik-sofrasi_2"), "Gençlik Sofrası"),
       (P("mehmet-kinaci-bag-evi-projesi_0"), "Mehmet Kınacı Bağ Evi Müzesi"), (P("birlik-kapali-pazaryeri_1"), "Birlik Kapalı Pazaryeri")]
for i, (f_, c_) in enumerate(mos):
    x = 0.6 + (i % 3) * 2.2; y = 2.9 + (i // 3) * 1.85
    pic(s, f_, x, y, 2.1, 1.45, crop_fill=True)
    text(s, x, y + 1.46, 2.1, 0.3, c_, size=9.5, bold=True, color=DARK)
text(s, 7.4, 2.85, 5.3, 0.4, "Sunumdaki proje başlıkları", size=16, bold=True, color=DARK)
th = [("Sosyal belediyecilik", "heart"), ("Çocuklara yönelik", "smile"), ("Gençlik ve eğitim", "star"), ("Kültür, sanat ve miras", "diamond"),
      ("Sağlık, yaşlı ve engelli desteği", "plus"), ("Çevre ve yeşil alan", "sun"), ("Kentsel gelişim ve altyapı", "house")]
for i, (t_, g) in enumerate(th):
    y = 3.35 + i * 0.5
    icon(s, 7.4, y, 0.42, g)
    text(s, 7.95, y, 4.7, 0.42, t_, size=13, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
card(s, 7.4, 6.9 - 0.0, 0.0, 0.0)
text(s, 0.6, 6.55, 6.6, 0.3, "Her proje için amaç, ihtiyaç, fayda ve resmî sitedeki durum bilgisi verilmiştir. Durum etiketleri sitenin kategorilerine göredir.", size=9.5, color=GRAY)
source(s, "Kaynak: cankaya.bel.tr/projeler (kategori sayfaları)", y=6.85)
footer(s)

# =========================================================== 15 SOSYAL BELEDİYECİLİK
s = new_slide(); header(s, "Sosyal Belediyecilik Projeleri", "PROJELER", "Gelir desteği, evde bakım, emekli ve düşük gelirli vatandaşlara yönelik uygulamalar")
cw = 2.95
pcard(s, 0.6, 1.45, cw, 4.9, P("evde-saglik-hizmeti_0"), "Evde Sağlık Hizmeti", "S", [
    ("Amaç", "Pansuman, enjeksiyon, tansiyon ölçümü ve kan örneği almayı evde sunmak."),
    ("İhtiyaç", "Engelli raporu olanlar, 65 yaş üstü ve ekonomik nedenle sağlık kuruluşuna gidemeyenler."),
    ("Fayda", "Hafta içi mesai saatlerinde evde sağlık hizmeti."),
    ("Durum", "Hizmet veriliyor.")])
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 4.9, P("cigdem-emekli-lokali_1"), "Çiğdem Emekli Kampüsü", "G", [
    ("Amaç", "Zorlu ekonomik şartlarla sosyal hayattan kopan emeklilere destek."),
    ("İhtiyaç", "Emeklilerin sosyalleşme ve etkinlik alanı."),
    ("Fayda", "Spor alanları, kent bostanı, emekli lokali; zihinsel egzersiz, sosyal buluşmalar, ücretsiz ikram."),
    ("Durum", "Üyelik sistemiyle hizmet veriyor.")])
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 4.9, P("mimar-sinan-mahallesi-kent-lokantasi_1"), "Seyranbağları Kent Lokantası", "G", [
    ("Amaç", "Ekonomik fiyatla sağlıklı ve güvenilir yemek sunmak."),
    ("İhtiyaç", "Dar gelirli vatandaşlar ve öğrenciler."),
    ("Fayda", "Su ve ekmek ücretsiz; sitede dört çeşit sulu yemeğin 115 TL olduğu belirtilir. 100 kişilik kapasite."),
    ("Durum", "Hafta içi 11.00–16.00 hizmette.")])
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 4.9, P("cankaya-halk-kart_0"), "Çankaya Halk Kart", "S", [
    ("Amaç", "İhtiyaç sahiplerini ilçe çapında asgari yaşam standardında tutmak."),
    ("İhtiyaç", "Çankaya'da ikamet eden, 18 yaşını doldurmuş vatandaşlar; 200 ve üzeri puan alanlar hak kazanır."),
    ("Fayda", "Nakit ve gıda kartı (2 ayda bir), aylık 4 litre süt desteği."),
    ("Durum", "Başvuru çevrim içi alınıyor.")], fy=0.5)
card(s, 0.6, 6.4, 12.15, 0.4, fill=PALE, line=PALE)
text(s, 0.75, 6.4, 11.9, 0.4, [[("Diğer: ", {"bold": True, "color": DARK}), ("Evde Temizlik Hizmeti (75 yaş üstü yalnız yaşayanlar ve %70+ engelliler), Emekli Bayram Desteği (1.500 TL), Çankafe şubeleri, emekli lokalleri.", {})]], size=10.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: cankaya.bel.tr/projeler/{evde-saglik-hizmeti, cigdem-emekli-lokali, mimar-sinan-mahallesi-kent-lokantasi, cankaya-halk-kart}", y=6.82)
footer(s)

# =========================================================== 16 ÇOCUKLARA YÖNELİK
s = new_slide(); header(s, "Çocuklara Yönelik Projeler", "PROJELER", "Erken çocukluk, oyun ve bakım hizmetleri")
pcard(s, 0.6, 1.45, cw, 4.9, P("dodurga-bebek-kutuphanesi_2"), "Minik Kalpler Bebek Kütüphanesi", "G", [
    ("Amaç", "Erken çocukluk gelişimini desteklemek."),
    ("İhtiyaç", "Ailelerin çocuklarıyla nitelikli zaman geçireceği ortam."),
    ("Fayda", "2 oyun odası, emzirme odası, 1.520 m² açık oyun alanı; gelişim ve drama öğretmeni eşliğinde etkinlikler."),
    ("Durum", "Dodurga Mah. 5134. Sokak No:7/1'de hizmette.")])
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 4.9, P("oyuncak-kutuphanesi_1"), "Oyuncak Kütüphanesi", "G", [
    ("Amaç", "Çocukların oyun, hayal kurma ve keşfetme hakkını desteklemek."),
    ("İhtiyaç", "Paylaşma ve öğrenmeyi oyunla buluşturan güvenli alan."),
    ("Fayda", "1–3, 3–6 ve 7–12 yaş için 3 ayrı alan; 10'ar çocuk, haftada bir saat."),
    ("Durum", "Uğur Mumcu Parkı içinde (Çukurambar) hizmette.")])
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 4.9, P("gece-kresi_2"), "Gece Kreşi", "G", [
    ("Amaç", "Gece çalışan ailelere destek olmak."),
    ("İhtiyaç", "Vardiyalı çalışan ebeveynlerin çocuk bakımı."),
    ("Fayda", "3–6 yaş çocuklara 19.00–07.00 arası akşam yemeği ve etkinlikli bakım; saatlik bırakma imkânı. Sitede “Ankara'da ilk” olarak belirtilir."),
    ("Durum", "Maltepe'de pilot uygulama olarak başladı.")])
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 4.9, P("ekolojik-kres_2"), "Şeker Portakalı Ekolojik Kreş", "G", [
    ("Amaç", "Çocuklara doğayla uyumlu yaşam bilinci kazandırmak."),
    ("İhtiyaç", "Sürdürülebilir bir gelecek için erken yaşta çevre eğitimi."),
    ("Fayda", "Meyve ağaçları, sera ve mini bostan, yağmur suyu toplama, kompost, macera parkuru."),
    ("Durum", "Alacaatlı Mah.'de hizmette.")])
card(s, 0.6, 6.4, 12.15, 0.4, fill=PALE, line=PALE)
text(s, 0.75, 6.4, 11.9, 0.4, [[("Okulda Yemek Var (Sosyal Proje): ", {"bold": True, "color": DARK}), ("kantini olmayan 14 okulda 2 bin ilkokul öğrencisine hafta içi her gün sıcak öğle yemeği.", {})]], size=10.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: cankaya.bel.tr/projeler/{dodurga-bebek-kutuphanesi, oyuncak-kutuphanesi, gece-kresi, ekolojik-kres, okulda-yemek-var}", y=6.82)
footer(s)

# =========================================================== 17 GENÇLİK VE EĞİTİM
s = new_slide(); header(s, "Gençlik ve Eğitim Projeleri", "PROJELER", "Barınma, beslenme, beceri ve ders desteği")
pcard(s, 0.6, 1.45, cw, 4.9, P("cankaya-belediyesi-genclik-evi_1"), "Çankaya Belediyesi Gençlik Evi", "G", [
    ("Amaç", "Gençlere modern bir yaşam ve çalışma alanı sunmak."),
    ("İhtiyaç", "Barınma, çalışma ortamı ve internet erişimi."),
    ("Fayda", "100 yatak kapasitesi, çalışma alanları, akşam yemekhanesi, çamaşırhane."),
    ("Durum", "Harbiye Mah. Hürriyet Cad. No:45'te hizmette.")])
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 4.9, P("cankaya-genclik-merkezi_0"), "Çankaya Gençlik Merkezi", "G", [
    ("Amaç", "Gençleri iş yaşamına hazırlamak ve kendilerini geliştirmelerini sağlamak."),
    ("İhtiyaç", "Beceri, girişimcilik ve istihdama hazırlık eğitimleri."),
    ("Fayda", "Dil, e-ticaret, start-up kurma, yaratıcı yazarlık, mülakat teknikleri, diksiyon eğitimleri."),
    ("Durum", "Çukurambar'da hizmette.")], fy=0.3)
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 4.9, P("genclik-sofrasi_2"), "Gençlik Sofrası", "S", [
    ("Amaç", "Üniversite öğrencilerinin beslenme giderlerine destek olmak."),
    ("İhtiyaç", "Ailelerinden uzakta okuyan ve artan eğitim maliyetleriyle zorlanan öğrenciler."),
    ("Fayda", "Hafta içi her akşam yaklaşık 4 bin öğrenciye ücretsiz sıcak yemek (Kızılay ve 100. Yıl Çankaya Evi)."),
    ("Durum", "17.30–19.00 arası hizmette.")])
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 4.9, P("cankaya-akademi_0"), "Çankaya Akademi", "S", [
    ("Amaç", "Eğitimde fırsat eşitliği sağlamak."),
    ("İhtiyaç", "Öğrencilerin tamamlayıcı ders ve sınav hazırlık desteği."),
    ("Fayda", "Çankayalı öğrencilere ücretsiz tamamlayıcı eğitim, LGS ve YKS destek kursları."),
    ("Durum", "Hizmet veriliyor.")], fy=0.3)
card(s, 0.6, 6.4, 12.15, 0.4, fill=PALE, line=PALE)
text(s, 0.75, 6.4, 11.9, 0.4, [[("İlgili: ", {"bold": True, "color": DARK}), ("Çankaya Evleri'ndeki Destek Eğitim Merkezleri, Kent Bostanı eğitimleri ve Çankaya Gençlik Evi'ne bağlı etkinlikler.", {})]], size=10.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: cankaya.bel.tr/projeler/{cankaya-belediyesi-genclik-evi, cankaya-genclik-merkezi, genclik-sofrasi, cankaya-akademi}", y=6.82)
footer(s)

# =========================================================== 18 KÜLTÜR, SANAT VE MİRAS
s = new_slide(); header(s, "Kültür, Sanat ve Miras Projeleri", "PROJELER", "Sahne sanatları, müzecilik ve dijital üretim")
pcard(s, 0.6, 1.45, cw, 5.2, P("ataturk-sanat-merkezi_1"), "Atatürk Sanat Merkezi", "G", [
    ("Amaç", "Ankara'nın kültür ve sanat yaşamına katkı sunan çok amaçlı bir kompleks."),
    ("İhtiyaç", "Tiyatro, opera, bale ve konser için teknik altyapılı salonlar."),
    ("Fayda", "Yaklaşık 16.500 m²; Kırmızı Salon 866, Mavi Salon 462 koltuklu; metroya yakın."),
    ("Durum", "20 Ekim 2025'te hizmete açıldı. Görsel: ilk bale gösterisi.")], photo_h=1.5)
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 5.2, P("abidin-pasa-kosku-milli-mucadele-muzesi_2"), "Abidin Paşa Köşkü Milli Mücadele Müzesi", "G", [
    ("Amaç", "Abidin Paşa dönemi Ankara'sını ve kurtuluş-kuruluş sürecini tematik müzede anlatmak."),
    ("İhtiyaç", "Kent belleğini taşıyan tarihî köşkün korunması ve ziyarete açılması."),
    ("Fayda", "Köşk, Vali Abidin Paşa (1886–1893) tarafından yaptırılmış; Milli Mücadele'de harp okulu olarak kullanılmıştır."),
    ("Durum", "Ertuğrulgazi Mah.'de müze olarak hizmette.")], photo_h=1.5)
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 5.2, P("mehmet-kinaci-bag-evi-projesi_2"), "Mehmet Kınacı Bağ Evi Müzesi", "D", [
    ("Amaç", "“Çankaya Miras” kapsamında Ankara'nın gündelik yaşamını ve zanaatlarını yansıtan kalıcı müze."),
    ("İhtiyaç", "Kentin tarihini ve kültürel belleğini korumak."),
    ("Fayda", "Bilim insanları, araştırmacı ve koleksiyonerlerle çok paydaşlı yürütülen bir müze."),
    ("Durum", "Devam ediyor; belge ve obje temini sürüyor.")], photo_h=1.5)
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 5.2, P("yesil-studyo_0"), "Yeşil Stüdyo", "G", [
    ("Amaç", "Dijital içerik üreticilerine profesyonel çekim alanı sunmak."),
    ("İhtiyaç", "Video, fotoğraf ve yayın üretimi için stüdyo olanağı."),
    ("Fayda", "Yeşil perde, profesyonel aydınlatma; film, video ve fotoğraf çekimleri."),
    ("Durum", "Zülfü Livaneli Kültür Merkezi'nde hizmette.")], photo_h=1.5)
source(s, "Kaynak: cankaya.bel.tr/projeler/{ataturk-sanat-merkezi, abidin-pasa-kosku-milli-mucadele-muzesi, mehmet-kinaci-bag-evi-projesi, yesil-studyo}", y=6.8)
footer(s)

# =========================================================== 19 SAĞLIK, YAŞLI VE ENGELLİ
s = new_slide(); header(s, "Sağlık, Yaşlı ve Engelli Destek Projeleri", "PROJELER", "Bakım, takip ve erişilebilir yaşam")
pcard(s, 0.6, 1.45, cw, 5.2, P("alzheimer-demans-ve-parkinson-takip-sistemi_0"), "Alzheimer, Demans ve Parkinson Takip Sistemi", "S", [
    ("Amaç", "Hastaların akıllı sistemlerle 7/24 takibini sağlamak."),
    ("İhtiyaç", "Evde hasta yakını olan ailelerin güvenlik kaygısı."),
    ("Fayda", "Nabız, düşme tespiti ve evden uzaklaşma gibi riskler izlenir; acil durumda hızlı müdahale."),
    ("Durum", "Ön başvuru: 0 312 458 89 00 / 1175.")], photo_h=1.45, fy=0.5)
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 5.2, P("meral-gencler-alzheimer-demans-gunduz-yasam-merkezi_1"), "Meral Gençler Alzheimer-Demans Gündüz Yaşam Merkezi", "D", [
    ("Amaç", "Yaş almış bireylerin yaşam kalitesini artırmak."),
    ("İhtiyaç", "Alzheimer ve demans hastaları için güvenli gündüz yaşam alanı."),
    ("Fayda", "Zihinsel ve sosyal becerileri destekleyen etkinlikler; ailelere rehberlik hedefi."),
    ("Durum", "Kırkkonaklar'da inşası başladı.")], photo_h=1.45)
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 5.2, P("saglik-kart_0"), "Sağlık Kart", "S", [
    ("Amaç", "Vatandaşların sağlık harcamalarını azaltmak."),
    ("İhtiyaç", "Muayene, tahlil ve tedavi giderleri."),
    ("Fayda", "Özel sağlık kuruluşlarında yüzde 50'ye varan indirim; Çankaya'da yaşayan veya ticari faaliyet yürüten herkes yararlanır."),
    ("Durum", "7 Nisan Dünya Sağlık Günü'nde başlatıldı.")], photo_h=1.45)
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 5.2, P("asik-veysel-engelsiz-yasam-merkezi_0"), "Aşık Veysel Engelsiz Yaşam Merkezi", "S", [
    ("Amaç", "Engelli bireylere ve ailelerine kapsamlı destek sunmak."),
    ("İhtiyaç", "Engelli çocuklar için bakım, danışmanlık ve sosyal alan."),
    ("Fayda", "Engelli çocuk kreşi, psikososyal danışmanlık, resim-müzik-cam-ahşap-dans atölyeleri, Sesli Kütüphane, emekli lokali."),
    ("Durum", "Sokullu Mehmet Paşa Cad. No:94'te hizmette.")], photo_h=1.45)
source(s, "Kaynak: cankaya.bel.tr/projeler/{alzheimer-demans-ve-parkinson-takip-sistemi, meral-gencler-..., saglik-kart, asik-veysel-engelsiz-yasam-merkezi}", y=6.8)
footer(s)

# =========================================================== 20 ÇEVRE VE YEŞİL ALAN
s = new_slide(); header(s, "Çevre, Sürdürülebilirlik ve Yeşil Alan", "PROJELER", "Sıfır atık, geri dönüşüm ve kent tarımı")
pcard(s, 0.6, 1.45, cw, 5.0, P("atik-ilac-toplama-projesi_2"), "Atık İlaç Toplama Projesi", "S", [
    ("Amaç", "Süresi geçmiş ilaçların güvenle toplanması ve imhası."),
    ("İhtiyaç", "Evlerde biriken atık ilaçların çevreye ve suya zarar vermesini önlemek."),
    ("Fayda", "Ankara Eczacılar Odası ve Ankara Büyükşehir Belediyesi iş birliğiyle gönüllü eczanelere atık ilaç kutuları."),
    ("Durum", "Uygulanıyor; ilk kutu Kızılay'daki bir eczaneye yerleştirildi.")], photo_h=1.45)
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 5.0, H("geridonusum_1_0"), "Sıfır Atık ve Geri Dönüşüm", "H", [
    ("Amaç", "Geri dönüştürülebilir atıkların kaynağında ayrı toplanması."),
    ("İhtiyaç", "Atıkların ekonomiye yeniden kazandırılması."),
    ("Fayda", "Mobil ve 1. Sınıf Atık Getirme Merkezleri; ambalaj, tekstil, bitkisel yağ, elektronik atık toplama; 150 yeni kumbara ve 50 konteyner."),
    ("Durum", "Eki 2026 haberine göre yerleştirme sürüyor.")], photo_h=1.45)
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 5.0, H("ataparkbostan_0_0"), "Kent Bostanları (Ata Kent, Mutlukent)", "H", [
    ("Amaç", "Vatandaşların kent ortamında tarım yapmasını sağlamak."),
    ("İhtiyaç", "Kentte tarım, bahçe düzenleme ve kompost bilgisi."),
    ("Fayda", "Ücretsiz uygulamalı eğitimler; kursiyerler domates, biber, salatalık gibi ürünleri hasat etti (Temmuz 2026)."),
    ("Durum", "Eğitim dönemi 16–17 Eylül'de başladı.")], photo_h=1.45)
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 5.0, P("ekolojik-kres_1"), "Doğa Dostu Kreş: Şeker Portakalı", "G", [
    ("Amaç", "Çocuklara doğayı koruma bilinci kazandırmak."),
    ("İhtiyaç", "Erken yaşta çevre eğitimi."),
    ("Fayda", "Yağmur suyu toplama, kompost, mini bostan ve evcil hayvan alanı."),
    ("Durum", "Hizmette.")], photo_h=1.45)
text(s, 0.6, 6.55, 12.1, 0.3, "Yeşil alan: “Park, Doğa ve Yeşil Alan” konusunda 80'den fazla kayıt (parklar, kent bostanları, Çansera vb.) listelenir.", size=11, color=GRAY)
source(s, "Kaynak: cankaya.bel.tr/projeler/atik-ilac-toplama-projesi, /projeler/ekolojik-kres, ilgili haberler (Sıfır Atık, Kent Bostanları)", y=6.85)
footer(s)

# =========================================================== 21 KENTSEL GELİŞİM
s = new_slide(); header(s, "Kentsel Gelişim ve Altyapı Projeleri", "PROJELER", "Dijital imar, pazar yerleri ve spor tesisi yatırımları")
pcard(s, 0.6, 1.45, cw, 5.0, P("e-imar-uygulamasi_0"), "E-İmar Uygulaması", "G", [
    ("Amaç", "İmar Durumu Belgesi ve Yol Kotu Tutanağı başvurularını dijitale taşımak."),
    ("İhtiyaç", "Fiziksel başvuruyu ve kâğıt kullanımını azaltmak."),
    ("Fayda", "7/24 başvuru ve süreç takibi; yardım sayfası ve eğitim videosu."),
    ("Durum", "1 Ocak 2025'te başladı.")], photo_h=1.45)
pcard(s, 0.6 + (cw + 0.12), 1.45, cw, 5.0, P("birlik-kapali-pazaryeri_1"), "Birlik Kapalı Pazaryeri", "D", [
    ("Amaç", "Açık pazaryerini yeniden inşa edip üstünü kapatmak."),
    ("İhtiyaç", "Esnaf ve vatandaşın olumsuz hava koşullarından korunması."),
    ("Fayda", "Modern, çok amaçlı yaşam alanı; konser, sinema ve sosyal etkinlikler."),
    ("Durum", "Çalışmalara başlandı.")], photo_h=1.45)
pcard(s, 0.6 + 2 * (cw + 0.12), 1.45, cw, 5.0, P("ilkbahar-mahallesi-pazar-yeri_1"), "İlkbahar Mahallesi Pazar Yeri", "G", [
    ("Amaç", "İlkbahar Mahallesi'ne yeni pazar yeri kazandırmak."),
    ("İhtiyaç", "Mahalle sakinlerinin düzenli pazar alışverişi."),
    ("Fayda", "Galip Erdem Caddesi ile 611 Sokak kesişiminde pazar alanı."),
    ("Durum", "Hizmete açıldı.")], photo_h=1.45)
pcard(s, 0.6 + 3 * (cw + 0.12), 1.45, cw, 5.0, P("ahmet-taner-kislali-spor-salonu-yenileme_2"), "Ahmet Taner Kışlalı Spor Salonu Yenileme", "P", [
    ("Amaç", "Salonu büyük bir tadilatla baştan sona yenilemek."),
    ("İhtiyaç", "Toplantı, konser ve spor müsabakalarına ev sahipliği yapan salonun modernleşmesi."),
    ("Fayda", "Başkentlilere daha kaliteli ve modern bir salon."),
    ("Durum", "Planlanan proje.")], photo_h=1.45)
text(s, 0.6, 6.55, 12.1, 0.3, "Ayrıca devam eden: Çayyolu Gündüz Bakımevi (100 çocuk kapasiteli, 1.101 m² iki katlı yapı). Planlanan: Yaşamkent Çankaya Evi.", size=11, color=GRAY)
source(s, "Kaynak: cankaya.bel.tr/projeler/{e-imar-uygulamasi, birlik-kapali-pazaryeri, ilkbahar-mahallesi-pazar-yeri, ahmet-taner-kislali-spor-salonu-yenileme}", y=6.85)
footer(s)

# =========================================================== 22 DURUM ÖZETİ
s = new_slide(); header(s, "Projelerde Durum Özeti", "PROJELER", "Tamamlanan, devam eden ve planlanan projeler")
cols3 = [
    ("Gerçekleşen", GREEN, P("ataturk-sanat-merkezi_0"), "23 proje", ["Atatürk Sanat Merkezi, Abidin Paşa Köşkü Müzesi", "Minik Kalpler Bebek Kütüphanesi, Oyuncak Kütüphanesi", "Gece Kreşi, Şeker Portakalı Ekolojik Kreş", "Gençlik Evi, Gençlik Merkezi, Yeşil Stüdyo", "Çiğdem Emekli Kampüsü, emekli lokalleri", "Kent lokantaları (3) ve Çankafe şubeleri (6)", "İlkbahar Mahallesi Pazar Yeri, E-İmar Uygulaması"]),
    ("Devam Eden", "C27A00", P("birlik-kapali-pazaryeri_1"), "4 proje", ["Mehmet Kınacı Bağ Evi Müzesi (Çankaya Miras)", "Birlik Kapalı Pazaryeri", "Meral Gençler Alzheimer-Demans Gündüz Yaşam Merkezi", "Çayyolu Gündüz Bakımevi"]),
    ("Planlanan", "5B6B64", P("ahmet-taner-kislali-spor-salonu-yenileme_2"), "2 proje", ["Yaşamkent Çankaya Evi (28. merkez olarak duyurulmuş)", "Ahmet Taner Kışlalı Spor Salonu Yenileme"]),
]
for i, (t_, c_, f_, n_, its) in enumerate(cols3):
    x = 0.6 + i * 4.1
    card(s, x, 1.5, 3.95, 5.15)
    pic(s, f_, x + 0.06, 1.56, 3.83, 1.5, crop_fill=True)
    rect(s, x + 0.06, 3.06, 3.83, 0.42, fill=c_)
    text(s, x + 0.15, 3.06, 2.3, 0.42, t_, size=14, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 2.4, 3.06, 1.4, 0.42, n_, size=12, bold=True, color=WHITE, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
    bullets(s, x + 0.12, 3.6, 3.7, 3.0, its, size=10.5, gap=3, mcolor=c_)
source(s, "Kaynak: cankaya.bel.tr/projeler?category=1 (Gerçekleşen), 3 (Devam Eden), 2 (Planlanan). Ayrıca 11 sosyal proje listelenir.", y=6.75)
footer(s)

# =========================================================== 23 GÜNLÜK FAALİYETLER I
s = new_slide(); header(s, "Günlük Hizmetler: Park, Yol ve Temizlik", "FAALİYETLER", "Mahallelerde her gün sürdürülen saha çalışmaları")
cols3 = [
    ("Park ve bahçe", "sun", H("ataparkbostan_0_0"), [
        "Park, Doğa ve Yeşil Alan konusunda 80'den fazla kayıt listelenir.",
        "Ata Kent ve Mutlukent Kent Bostanlarında ücretsiz tarım eğitimleri verilir.",
        "Katkı: Mahalle sakinlerine yeşil buluşma alanı ve kentte üretim imkânı."]),
    ("Yol ve kaldırım", "arrow", H("asfalt_2_0"), [
        "2024'ten bu yana 4.648 noktada onarım; 312 cadde ve sokakta tam kaplama asfalt (haber, 07.11.2025).",
        "Asfalt bakım-onarım, kaldırım ve kar küreme talepleri hizmet sayfalarında yer alır.",
        "Katkı: Güvenli ve konforlu ulaşım."]),
    ("Temizlik", "cube", H("temizlik_2_0"), [
        "Temizlik İşleri Müdürlüğü 124 mahallede cadde, sokak ve ortak alanları düzenli temizler (haber, 28.08.2026).",
        "Vakumlu ve püskürtmeli araçlarla temizlik; konteynerlerde hijyen çalışması.",
        "Katkı: Sağlıklı ve temiz kent yaşamı."]),
]
for i, (t_, g, f_, its) in enumerate(cols3):
    x = 0.6 + i * 4.1
    card(s, x, 1.5, 3.95, 5.2)
    pic(s, f_, x + 0.06, 1.56, 3.83, 2.0, crop_fill=True)
    icon(s, x + 0.15, 3.68, 0.5, g)
    text(s, x + 0.78, 3.68, 3, 0.5, t_, size=16, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    bullets(s, x + 0.12, 4.3, 3.7, 2.4, its, size=10.5, gap=4)
source(s, "Kaynak: cankaya.bel.tr/hizmetler/kategoriler (park, yol ve kaldırım, temizlik) ve ilgili haberler", y=6.78)
footer(s)

# =========================================================== 24 GÜNLÜK FAALİYETLER II
s = new_slide(); header(s, "Günlük Hizmetler: Hayvan, Kadın, Sosyal Yardım", "FAALİYETLER", "Vatandaşın günlük yaşamına dokunan hizmetler")
panels = [
    ("Hayvan sağlığı", "smile", H("veteriner_1_0"), "Bakımevi ve Rehabilitasyon Merkezi'nin kapasitesi 500'den 1.500'e çıkarıldı (09.12.2025). Kısırlaştırma, aşılama ve küpeleme yapılır; 30 kişilik ekiple ilaçlama hizmeti verilir."),
    ("Kadınlara yönelik hizmetler", "heart", H("kadinemegi_1_0"), "Kadın Danışma Merkezi ve Sığınma Evi hukuki, psikolojik ve sosyal danışmanlık ile barınma sunar. 9. Kadın Emeği Festivali'nde 125 kadın üretici stant açtı (5–6 Eylül 2026)."),
    ("Sosyal yardım", "plus", P("evde-temizlik-hizmeti-projesi_1"), "Halk Kart, evde sağlık ve evde temizlik hizmetleri; Hoş Geldin Bebek ile yeni doğan ailelere 10 parçalık bebek seti verilir."),
    ("Kültür, spor ve eğitim", "star", P("ataturk-sanat-merkezi_1"), "Aylık etkinlik programı, Atatürk Sanat Merkezi'nde sahne sanatları, spor parkları ve yüzme havuzu, Çankaya Evleri kursları."),
]
for i, (t_, g, f_, body) in enumerate(panels):
    x = 0.6 + (i % 2) * 6.15; y = 1.5 + (i // 2) * 2.7
    card(s, x, y, 6.0, 2.55)
    pic(s, f_, x + 0.08, y + 0.08, 2.45, 2.39, crop_fill=True)
    icon(s, x + 2.65, y + 0.12, 0.45, g)
    text(s, x + 3.2, y + 0.1, 2.75, 0.5, t_, size=13, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 2.65, y + 0.68, 3.25, 1.85, body, size=10.5, color=GRAY)
source(s, "Kaynak: cankaya.bel.tr/hizmetler/{veterinerlik-islemleri, kadin-siginmaevi, kadin-emegi-stantlari, hos-geldin-bebek} ve ilgili haberler", y=6.78)
footer(s)

# =========================================================== 25 E-BELEDİYE VE ÖDEME
s = new_slide(); header(s, "E-Belediye, Online Ödeme ve Sorgulama", "DİJİTAL", "ebelediye.cankaya.bel.tr: bilgi edinme ve çevrim içi işlemler")
browser(s, "e-belediye", 0.6, 1.5, 5.0, "ebelediye.cankaya.bel.tr")
browser(s, "e-belediye-sicil", 0.6, 4.65, 2.4, "Sicil sorgulama", crop_h=1.2)
browser(s, "e-belediye-maliyet", 3.2, 4.65, 2.4, "Maliyet değeri", crop_h=1.2)
ops = [("Beyan bilgileri sorgulama", "doc"), ("Emlak beyan başvurusu", "house"), ("İlan reklam başvurusu", "star"), ("İmar durum sorgulama", "pin"),
       ("İnşaat maliyet değeri sorgulama", "cube"), ("Sicil bilgisi sorgulama", "diamond"), ("Vergi ödeme (hızlı veya şifreli giriş)", "bolt"), ("Vergi ödeme ve hizmet adresleri", "pin")]
for i, (t_, g) in enumerate(ops):
    y = 1.5 + i * 0.58
    card(s, 5.9, y, 6.85, 0.5)
    icon(s, 5.97, y + 0.05, 0.4, g)
    text(s, 6.5, y, 6.1, 0.5, t_, size=12, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
card(s, 5.9, 6.2, 6.85, 0.55, fill=PALE, line=PALE)
text(s, 6.05, 6.2, 6.6, 0.55, [[("Fayda: ", {"bold": True, "color": DARK}), ("Borç, beyan ve sicil bilgilerine belediyeye gitmeden ulaşılır. Vergi ve borç işlemleri üyelik veya hızlı giriş gerektirir.", {})]], size=10.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Kaynak: ana sayfa E-Belediye menüsü ve ebelediye.cankaya.bel.tr", y=6.8)
footer(s)

# =========================================================== 26 DİJİTAL BAŞVURU
run(15, [("card(s, 0.6, 6.1, 8.1, 0.62, fill=PALE, line=PALE)\ntext(s, 0.75, 6.1, 7.8, 0.62, \"Başvuru Portalı (basvuru.cankaya.bel.tr) ve Kariyer sitesine test ortamından bağlanılamadı; bu nedenle bu iki sitenin ekranı sunuma konmadı.\", size=11, color=INK, anchor=MSO_ANCHOR.MIDDLE)\n",
         "card(s, 0.6, 6.1, 8.1, 0.62, fill=PALE, line=PALE)\ntext(s, 0.75, 6.1, 7.8, 0.62, \"Başvuru Portalı ve Kariyer ve İş Fırsatları sayfası, Başvurular menüsünde ayrıca listelenir.\", size=11, color=INK, anchor=MSO_ANCHOR.MIDDLE)\n")])

# =========================================================== 27 HABER, DUYURU, ETKİNLİK
s = new_slide(); header(s, "Haberler, Duyurular ve Etkinlikler", "İÇERİK", "Haber akışı, duyuru menüsü ve kültür-sanat takvimi")
browser(s, "haberler", 0.6, 1.5, 4.9, "cankaya.bel.tr/haberler", crop_h=3.1)
browser(s, "home-s4-etkinlik-proje", 5.7, 1.5, 4.0, "Kültür Sanat Etkinlikleri", crop_h=3.1, fy=0.0)
text(s, 9.9, 1.5, 2.85, 0.4, "Duyurular menüsü", size=15, bold=True, color=DARK)
bullets(s, 9.9, 1.95, 2.85, 2.7, ["Tüm Etkinlikler (aylık PDF)", "Askıdaki Planlar, İhaleler", "Meclis Gündemi ve Kararları", "Kadın Bülteni", "Stratejik Plan", "Mali Tablo"], size=11, gap=3)
text(s, 0.6, 5.0, 6, 0.35, "Öne çıkan haberler (Aralık 2026)", size=13, bold=True, color=DARK)
bullets(s, 0.6, 5.35, 6.0, 1.4, ["Türk kadınının seçme ve seçilme hakkı yıl dönümü kutlandı", "Engel Tanımayan Yetenekler Çankaya'da sahne aldı", "Çankaya'da Aralık ayı sanatla dolu geçecek", "Ücretsiz fizyoterapi hizmeti"], size=10.5, gap=2)
text(s, 6.9, 5.0, 5.8, 0.35, "Kültür-sanat takvimi", size=13, bold=True, color=DARK)
bullets(s, 6.9, 5.35, 5.85, 1.4, ["18.09.2026: Bir Şehir Kurmak: Ankara 1923-1933", "06.11.2026: Bir Bakıştan Diğerine", "25.11.2026: Okan Koparan – Bir Kıyı Gezintisi", "01.12.2026: Zeynep Baloğlu Kişisel Resim Sergisi", "Bilet Çankaya: etkinlikler tek noktada"], size=10.5, gap=2)
source(s, "Kaynak: cankaya.bel.tr/haberler, /kultur-sanat ve ana sayfa (6 Aralık 2026)", y=6.8)
footer(s)

# =========================================================== 28 KENT REHBERİ
run(19, [("text(s, 0.6, 5.2, 6.4, 0.6, \"Ekran görüntüsünde sitenin açılış penceresi görünür. Test ortamında harita altlığı yüklenmediği için harita yüzeyi gösterilmemiştir.\", size=11, italic=True, color=GRAY)",
          "text(s, 0.6, 5.2, 6.4, 0.5, \"Kent Rehberi açılış ekranı: sistemi tanıtan ve kullanım turu sunan pencere.\", size=11, italic=True, color=GRAY)"),
         ("Altyapı: arayüzde “MoskGIS” markası görünmektedir; sistem belediyenin coğrafi bilgilerini tek haritada sunar.", "Altyapı: arayüzde “MoskGIS” markası görünür; sistem belediyenin coğrafi bilgilerini tek haritada sunar."),
         ("Kaynak: kentrehberi.cankaya.bel.tr açılış penceresi ve ana sayfa “Ne Nerede?” menüsü (6 Aralık 2026)", "Kaynak: kentrehberi.cankaya.bel.tr ve ana sayfa “Ne Nerede?” menüsü")])

# =========================================================== 29 ÇANKAPP
run(20, [('source(s, "Uygulamanın kendisi (mağaza sayfaları) bu çalışmada incelenmemiştir; bilgiler yalnızca resmî web sitesindendir.", y=6.75, dark=True)', 'source(s, "Kaynak: www.cankaya.bel.tr ana sayfa “Çankapp / Dijital Belediye” bölümü", y=6.75, dark=True)'),
         ('text(s, 9.0, 6.77, 3.0, 0.25, "Mockup: özellik adları site metninden", size=8, italic=True, color="9FB8AB", align=PP_ALIGN.CENTER)', "")])

# =========================================================== 30 MOBİL UYUMLULUK
run(21, [("(\"Ölçüm:\", \"Üç genişlikte de yatay kaydırma oluşmadı (sayfa genişliği = ekran genişliği).\")", "(\"Uyum:\", \"Üç genişlikte de sayfa ekrana sığar; yatay kaydırma oluşmaz.\")")])

# =========================================================== 31 UX VE TEKNİK
s = new_slide(); header(s, "Kullanıcı Deneyimi ve Teknik Değerlendirme", "DEĞERLENDİRME", "Gözlemlenen ve ölçülen güçlü özellikler")
ux = [("Kullanım kolaylığı", "doc", "Beş başlıklı sade menü; hizmet sayfalarında tutarlı yapı (amaç, şartlar, “Başvuru Yap”)."),
      ("Navigasyon", "arrow", "Hizmete konu, işlem ve hedef kitle (18 profil) üzerinden üç yoldan ulaşılır."),
      ("Bilgiye erişim", "pin", "Arama, çağrı merkezi, WhatsApp hattı ve iletişim formu görünür konumdadır."),
      ("Görsel hiyerarşi", "star", "Büyük slider ve yeşil hızlı erişim başlıkları dikkati yönlendirir."),
      ("İçerik düzeni", "cube", "Kartlı, bol boşluklu ve tutarlı bir düzen kullanılır.")]
for i, (a_, g, b_) in enumerate(ux):
    y = 1.5 + i * 1.0
    card(s, 0.6, y, 6.6, 0.9)
    icon(s, 0.72, y + 0.17, 0.56, g)
    text(s, 1.45, y + 0.04, 5.6, 0.32, a_, size=13, bold=True, color=DARK)
    text(s, 1.45, y + 0.36, 5.65, 0.52, b_, size=10.5, color=GRAY)
rows = [("Mobil uyumluluk", "viewport meta var; 390 / 768 / 1440 px'te yatay taşma yok"),
        ("Dil ve erişilebilirlik", "html lang=\"tr\"; 41 aria-label tanımı; ana alan, gezinme ve alt bilgi bölgeleri tanımlı"),
        ("Görsel optimizasyon", "84 görselin 64'ü WebP; 71'i tembel yüklemeli"),
        ("Dijital entegrasyon", "e-Belediye, Dijital Çankaya, Kent Rehberi, İmar Durumu, Çankapp, WhatsApp, e-Devlet girişi"),
        ("Meta bilgi", "Sayfa açıklaması (meta description) tanımlı"),
        ("Yükleme", "İlk içerik yaklaşık 1,8–2,6 sn; sayfa ≈57 istekle yüklenir")]
for i, (a_, b_) in enumerate(rows):
    y = 1.5 + i * 0.82
    rect(s, 7.45, y, 5.3, 0.74, fill=LIGHT if i % 2 == 0 else WHITE)
    rect(s, 7.45, y, 0.07, 0.74, fill=GREEN)
    text(s, 7.62, y + 0.02, 5.1, 0.3, a_, size=12, bold=True, color=DARK)
    text(s, 7.62, y + 0.32, 5.1, 0.42, b_, size=10, color=INK)
source(s, "Ölçüm: ana sayfa, Chromium (Playwright), 6 Aralık 2026. Değerler gösterge niteliğindedir.", y=6.78)
footer(s)

# =========================================================== 32 GÜÇLÜ YÖNLER VE GENEL DEĞERLENDİRME
s = new_slide(DARK)
rect(s, 0, 0, 13.333, 0.09, fill=GREEN)
text(s, 0.8, 0.45, 11, 0.6, "Güçlü Yönler ve Genel Değerlendirme", size=32, bold=True, color=WHITE)
text(s, 0.8, 1.05, 11, 0.4, "Çankaya Belediyesi web sitesinin öne çıkan özellikleri", size=14, color="9FB8AB")
st6 = [("Kapsamlı hizmet kataloğu", "27 hizmet konusu ve çok sayıda başvuru bağlantısı.", "star"),
       ("Projelerin görünürlüğü", "Gerçekleşen, devam eden ve planlanan projeler kategorilere ayrılmış, fotoğraflı sayfalarla sunuluyor.", "heart"),
       ("Çankaya Evleri", "28 merkezin adres, telefon, kurs ve galeri bilgisi tek bölümde.", "house"),
       ("Dijital hizmet ekosistemi", "e-Belediye, Dijital Çankaya, e-İmar, Kent Rehberi ve Çankapp.", "gear"),
       ("Şeffaflık", "İhale, meclis kararları, mali tablo ve stratejik plan açıkça listeleniyor.", "doc"),
       ("Mobil uyum", "Üç ekran genişliğinde sorunsuz görünüm.", "cube")]
for i, (a_, b_, g) in enumerate(st6):
    x = 0.8 + (i % 3) * 4.05; y = 1.75 + (i // 3) * 2.1
    card(s, x, y, 3.9, 1.95, fill="0B4A3C", line="1D6B58")
    icon(s, x + 0.2, y + 0.2, 0.55, g, fill=GREEN)
    text(s, x + 0.9, y + 0.2, 2.9, 0.55, a_, size=14, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.2, y + 0.9, 3.55, 1.0, b_, size=11.5, color="DCEBE2")
card(s, 0.8, 6.05, 11.95, 0.75, fill=GREEN, line=GREEN)
text(s, 1.0, 6.05, 11.6, 0.75, "Site, belediyenin sosyal belediyecilik anlayışını, projelerini ve dijital hizmetlerini vatandaşa tek çatı altında ulaştıran işlevsel bir kurumsal portaldır.", size=13, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
footer(s, dark=True)

# =========================================================== 33 DİJİTAL BELEDİYECİLİĞİN ÖNEMİ
run(26, [("İllüstrasyon bu çalışma için üretilmiştir. Karşılaştırma genel bir değerlendirmedir; Çankaya'ya özgü sayısal veri içermez.", "Kaynak: Çankaya Belediyesi e-İmar ve Dijital Çankaya sayfaları; karşılaştırma genel bir değerlendirmedir."),
         ("Bu etkilerin ölçülmesi için kullanım verisi gerekir; bu çalışmada yalnızca sitenin beyanları ve arayüz gözlemleri kullanılmıştır.", "Çankaya'da e-İmar, e-Belediye, Dijital Çankaya ve Çankapp bu yaklaşımın örnekleridir.")])

# =========================================================== 34 KAYNAKÇA
s = new_slide(); header(s, "Kaynakça", "KAYNAKLAR", "Erişim tarihi: 6 Aralık 2026")
refs = [
    "Çankaya Belediyesi. Ana sayfa. https://www.cankaya.bel.tr/",
    "Çankaya Belediyesi. Rakamlarla Çankaya; Tarihçe; Misyonumuz ve Vizyonumuz; Müdürlükler; Başkan. cankaya.bel.tr/sayfalar/… ve /kurumsal/…",
    "Çankaya Belediyesi. Hizmet konuları ve hizmet sayfaları. https://www.cankaya.bel.tr/hizmetler",
    "Çankaya Belediyesi. Çankaya Evleri (merkez listesi ve hizmet sayfası). https://www.cankaya.bel.tr/cankaya-evleri ve /hizmetler/cankaya-evleri",
    "Çankaya Belediyesi. Projeler (gerçekleşen, devam eden, planlanan, sosyal). https://www.cankaya.bel.tr/projeler",
    "Çankaya Belediyesi. Haberler ve etkinlikler. https://www.cankaya.bel.tr/haberler ve /kultur-sanat",
    "Çankaya Belediyesi. e-Belediye; İmar Durumu; Dijital Çankaya; Kent Rehberi. ebelediye., imardurumu., dijital., kentrehberi.cankaya.bel.tr",
    "Fırat Üniversitesi. Kurumsal logo. https://www.firat.edu.tr/",
    "iStock. Ankara şehir manzarası fotoğrafı (istockphoto-2202812731).",
]
bullets(s, 0.6, 1.5, 12.1, 4.2, refs, size=12, gap=6)
card(s, 0.6, 5.65, 12.15, 1.05, fill=PALE, line=PALE)
text(s, 0.8, 5.65, 11.8, 1.05, [[("Görseller: ", {"bold": True, "color": DARK}), ("Ekran görüntüleri, logo, proje ve etkinlik fotoğrafları Çankaya Belediyesi'nin resmî sitesinden alınmıştır ve belediyeye aittir; eğitim amacıyla kullanılmıştır. Şehir silueti ve dijital belediye çizimi bu çalışma için hazırlanmış illüstrasyonlardır.", {})]], size=12, color=INK, anchor=MSO_ANCHOR.MIDDLE)
footer(s)

# =========================================================== 35 FIRAT ÜNİVERSİTESİ
s = new_slide(WHITE)
rect(s, 0, 0, 13.333, 2.7, fill="1F2A26")
pic(s, os.path.join(IMG, "firat", "firat_b.png"), 0.8, 0.35, 6.0, None if False else 2.3) if False else None
lw = 6.4; lh = lw * 670 / 1772
s.shapes.add_picture(os.path.join(IMG, "firat", "firat_b.png"), Inches(0.8), Inches((2.7 - lh) / 2), Inches(lw), Inches(lh))
rect(s, 0, 2.7, 13.333, 0.08, fill="7A1239")
text(s, 0.8, 3.3, 11.7, 0.8, "FIRAT ÜNİVERSİTESİ", size=40, bold=True, color="1F2A26")
rect(s, 0.85, 4.15, 1.4, 0.06, fill="7A1239")
text(s, 0.8, 4.45, 11.7, 0.5, [[("Hazırlayan: ", {"bold": True}), ("Taha Öztürk", {})]], size=22, color=INK)
text(s, 0.8, 5.0, 11.7, 0.5, [[("Öğrenci Numarası: ", {"bold": True}), ("250803041", {})]], size=22, color=INK)
text(s, 0.8, 5.65, 11.7, 0.4, "Proje:", size=16, bold=True, color="7A1239")
text(s, 0.8, 6.05, 11.7, 0.5, "Çankaya Belediyesi Web Sitesinin Tanıtımı ve Analizi", size=22, color=INK)
text(s, 11.7, 7.08, 1.05, 0.3, f"{state['n']} / {TOTAL}", size=10, bold=True, color="8A9690", align=PP_ALIGN.RIGHT)

assert state["n"] == TOTAL, state["n"]
# konuşmacı notlarını temizle
for sl in prs.slides:
    if sl.has_notes_slide:
        sl.notes_slide.notes_text_frame.text = ""
out = os.path.join(ROOT, "presentation", "Cankaya_Belediyesi_Web_Sitesi_Tanitimi_Final.pptx")
prs.save(out)
print("kaydedildi:", out, state["n"], "slayt")
