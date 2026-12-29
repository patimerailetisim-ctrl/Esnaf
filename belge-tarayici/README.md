# Belge Tarayıcı

Telefon fotoğraflarını düzgün, okunaklı sayfalara ve çok sayfalı PDF'e çeviren
masaüstü uygulaması. Bütün işlemler bilgisayarınızda yapılır; internet gerekmez.

## Kurulum ve çalıştırma

Python 3.9 veya üstü gerekir. Bu klasörde:

**Windows**

```bash
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scanner.py
```

**Linux / macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scanner.py
```

Debian/Ubuntu'da Tkinter ayrı pakettir: `sudo apt install python3-tk`.
Fotoğraflar komutla da açılabilir: `python scanner.py a.jpg b.jpg`

| Kütüphane | Sürüm | Görevi |
|---|---|---|
| opencv-python | 4.8 – 5.x | köşe algılama, perspektif, görüntü işleme |
| numpy | 1.24+ | diziler |
| Pillow | 10.0+ | dosya okuma/yazma, ekranda gösterme |
| pillow-heif | isteğe bağlı | iPhone HEIC fotoğrafları |

## Kullanım

1. **Görsel Ekle** ile bir veya birden çok fotoğraf seçin. Her fotoğraf bir sayfa
   olur, köşeleri otomatik bulunur. `!` işaretli sayfada köşe bulunamamıştır.
2. Gerekirse köşeleri sürükleyin (büyüteç yardımcı olur) veya bir köşeyi seçip ok
   tuşlarıyla 1 piksel, Shift ile 10 piksel oynatın.
3. **Enter** ile sonucu görün; sağdan modu ve görüntü ayarlarını seçin.
4. **PDF Kaydet** bütün sayfaları listedeki sırayla yazar.

Hiçbir düzenleme kalıcı değildir: istediğiniz sayfaya dönüp köşesini, modunu
veya ayarını yeniden değiştirebilirsiniz.

| Kısayol | İşlem | Kısayol | İşlem |
|---|---|---|---|
| Ctrl+O | Görsel ekle | Ctrl+S | PDF kaydet |
| Enter | Köşeleri uygula, sonucu göster | Ctrl+E | Sayfayı görsel kaydet |
| Ctrl+D | Köşeleri yeniden bul | Boşluk | Köşeler ↔ Sonuç |
| Ctrl+R / Ctrl+Shift+R | Sağa / sola döndür | Page Up / Down | Sayfa değiştir |
| Ctrl+↑ / ↓ | Sayfayı taşı | Delete | Sayfayı sil |
| Tekerlek, Ctrl + / − | Yakınlaştır | Ctrl+0, çift tık | Sığdır |
| Boş alanı veya sağ tuşla sürükle | Kaydır | Esc | Süren işlemi iptal et |

**Modlar:** *S/B* yalnız metin için en küçük ve en keskin sonuç; *Gri*; *Renkli*
gölgeyi siler ve kâğıdı beyazlatır; *Orijinal* yalnızca perspektifi düzeltir
(renkli kâğıt ve fotoğraf için). S/B modunda Parlaklık çizgileri inceltir,
Kontrast daha soluk yazıları yakalar.

## Bilinen sınırlar

- Bir köşesi fotoğrafın **dışında** kalan belgede otomatik algılama çoğunlukla
  yanılır; köşeleri elle ayarlayın.
- Belge ile zemin aynı renkteyse köşeler bulunamayabilir; uygulama bunu `!` ile
  bildirir ve bütün görseli seçer.
- Kıvrılmış veya kitap sırtı gibi bombeli sayfalar düzleştirilmez.
- Metin tanıma (OCR) yoktur; PDF içindeki yazı aranamaz.
- Oturum kaydedilmez; kapatmadan önce PDF alın.

## Proje yapısı

```
scanner.py                   başlatıcı
belge_tarayici/
  geometry.py                köşe sırası, gerçek en-boy oranı, perspektif
  detection.py               belge köşelerini bulma
  enhance.py                 modlar, gölge ve kenar temizleme, S/B eşikleme
  imaging.py                 dosya okuma, güvenli yazma
  document.py                sayfa ve belge modeli
  pdf.py                     PDF yazıcı
  worker.py                  arka plan işleri
  ui/                        pencere, görüntüleyici, paneller, tema
tests/                       otomatik testler
```

Testler (Linux sunucuda ekran yoksa başına `xvfb-run -a` ekleyin):

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

## İlk sürümde bulunan ve düzeltilen hatalar

| Sorun | Sonuç | Çözüm |
|---|---|---|
| Tarama sonrası köşeler, özgün fotoğraf yerine **sonuç görselinin** üstüne çiziliyordu | Elle düzeltme yanlış yeri kırpıyordu | Köşeler ve Sonuç ayrı görünümler |
| PDF'e BGR veri RGB gibi yazılıyordu | Renkli PDF'te kırmızı ile mavi yer değiştiriyordu | Renk dönüşümü ve testi |
| PDF, JPEG kalite 75 ve 100 dpi ile yazılıyordu | Kalite kaybı, dev sayfa boyutu | A4/A5/Letter, kalite seçimi, S/B kayıpsız |
| PDF kaydedince sayfalar siliniyordu | İkinci kez kaydetmek veya düzeltmek olanaksızdı | Sayfalar kalır |
| `cv2.imread` / `imwrite` Windows'ta Türkçe yol açamaz; sonuç denetlenmiyordu | Dosya yazılmadan "kaydedildi" denebiliyordu | Pillow ile okuma/yazma, atomik kayıt, gerçek hata iletisi |
| Köşe algılama tek konturun tam 4 noktalı olmasına bağlıydı; 1000 piksellik alan yeterliydi | Harf veya tablo belge sanılıyordu | Üç yöntem, ortak puanlama, hassaslaştırma |
| Köşe sıralama x+y / x−y ile yapılıyordu | 45° civarında aynı köşe iki kez seçiliyordu | Açıya göre sıralama |
| Belge bulunamayınca %10 içeriden kırpılıyordu | İçerik kesiliyordu | Bütün görsel seçilir, kullanıcı uyarılır |
| Kenar temizleme yalnızca zaten beyaz olan bölgeyi beyazlatıyordu | Koyu masa şeritleri kalıyordu | Kenardan başlayan dar şeritleri bulan yöntem |
| Eşikleme 11 piksellik sabit pencereyle yapılıyordu | Kalın harf ve koyu alanların içi boşalıyordu | Aydınlatma eşitleme ve Sauvola |
| En-boy oranı kenar uzunluğundan alınıyordu | Açılı çekimde sayfa basık çıkıyordu | Oran perspektiften hesaplanır |
| Yeni görsel yüklenince eski sonuç temizlenmiyordu | "Sayfa Ekle" ve kaydet eski sayfayı kullanıyordu | Sonuç sayfaya ve ayarlarına bağlı |
| Bütün işlemler arayüz iş parçacığındaydı | Pencere donuyordu | Arka plan işleri, ilerleme, iptal |
| Yakınlaştırma merkeze doğruydu, kaydırma yoktu, Linux tekerleği çalışmıyordu | Yakınken köşeye ulaşılamıyordu | İmlece yakınlaştırma, kaydırma, büyüteç |
| Pencere boyutu değişince görsel yenilenmiyordu | Tutamaçlar kayıyordu | Tek koordinat dönüşümü, otomatik sığdırma |
