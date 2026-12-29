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

| Kütüphane | Sürüm | Görevi |
|---|---|---|
| opencv-python | 4.8 – 5.x | köşe algılama, perspektif, görüntü işleme |
| numpy | 1.24+ | diziler |
| Pillow | 10.0+ | dosya okuma/yazma, ekranda gösterme |
| pillow-heif | isteğe bağlı | iPhone HEIC fotoğrafları |

Windows'ta `py` tanınmıyorsa Python kurulu değildir; python.org'dan kurup
**Add python.exe to PATH** kutusunu işaretleyin.

## Kullanım

Arayüz özgün uygulamayla aynıdır.

1. **📁 Seç** ile fotoğrafı açın.
2. **⚙️ Otomatik Tara** (Enter) köşeleri bulur ve sonucu gösterir. Belge kenarından
   emin olamazsa sonuç üretmez, köşeleri elle ayarlamanız için fotoğrafı gösterir.
3. Sonuç yanlış kırpılmışsa **📐 Manuel Perspektif**'e basın: fotoğraf ve dört mavi
   köşe açılır. Köşeleri sürükleyin, aynı düğmeye yeniden basıp uygulayın.
4. **S/B, Gri, Renk** arasında geçince ekrandaki sonuç yeni modda üretilir.
5. Çok sayfa için her sonuçta **➕ Sayfa Ekle**, en sonda **📄 PDF** (Ctrl+S).
   Hafızada sayfa varsa PDF'e yalnızca eklenen sayfalar yazılır.

Fare tekerleği yakınlaştırır; yakınken boş alanı sürükleyerek görsel kaydırılır.

## Belgeye göre uyarlanan işleme

Her sayfada gürültü, gölge, yazı kalınlığı, mürekkep koyuluğu ve netlik ölçülür
(`enhance.py`, `analyze`), ayarlar bunlara göre seçilir (`choose_plan`):

| Durum | Uygulanan |
|---|---|
| Gölge, düzensiz ışık | Kâğıt rengi haritası çıkarılıp ışık eşitlenir |
| Soluk yazı | Yalnızca yazıya CLAHE, daha duyarlı eşik |
| Gürültü | Kenar koruyan yumuşatma, daha az keskinleştirme, toz temizliği |
| Bulanıklık | Daha güçlü, hâle bırakmayan unsharp mask |
| Küçük yazı | S/B modda eşiklemeden önce büyütme |
| Temiz sayfa | Gereksiz işlem yapılmaz |

## Bilinen sınırlar

- Belgenin bir köşesi fotoğrafın dışındaysa otomatik kırpma tam olmaz; köşeleri
  elle ayarlayın. Hiçbir kenar görünmüyorsa bütün fotoğraf kullanılır.
- Beyaz kâğıt beyaz masadaysa, özellikle gölge de varsa, köşeler yanlış
  bulunabilir veya bulunamayabilir.
- Kırışık ve bombeli sayfalar düzleştirilmez; derin kırışık iz bırakabilir.
- Metin tanıma (OCR) yoktur; PDF içindeki yazı aranamaz.

## Proje yapısı

```
scanner.py                   başlatıcı
belge_tarayici/
  app.py                     pencere (özgün arayüz)
  detection.py               belge köşelerini bulma, QR kodunu eleme
  geometry.py                köşe sırası, gerçek en-boy oranı, perspektif
  enhance.py                 belgeyi ölçme ve uyarlanan görüntü işleme
  imaging.py                 dosya okuma, güvenli yazma
  document.py                fotoğraf ve sayfa modeli
  pdf.py                     PDF yazıcı
  worker.py                  arka plan işleri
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
| Tarama sonrası köşeler, özgün fotoğraf yerine **sonuç görselinin** üstüne çiziliyordu | Elle düzeltme yanlış yeri kırpıyordu | Köşeler yalnızca özgün fotoğraf üzerinde düzenlenir |
| PDF'e BGR veri RGB gibi yazılıyordu | Renkli PDF'te kırmızı ile mavi yer değiştiriyordu | Renk dönüşümü ve testi |
| PDF, JPEG kalite 75 ve 100 dpi ile yazılıyordu | Kalite kaybı, dev sayfa boyutu | A4 sayfa, tam çözünürlük, S/B kayıpsız |
| `cv2.imread` / `imwrite` Windows'ta Türkçe yol açamaz; sonuç denetlenmiyordu | Dosya yazılmadan "kaydedildi" denebiliyordu | Pillow ile okuma/yazma, atomik kayıt, gerçek hata iletisi |
| QR kodu, kusursuz bir kare olduğu için belge sınırıyla yarışıyordu | Sayfa yerine QR kodu taranıyordu | QR kodu tanınıp aramadan önce kapatılır; küçük alanlardan daha güçlü kanıt istenir |
| Köşe algılama tek konturun tam 4 noktalı olmasına bağlıydı; 1000 piksellik alan yeterliydi | Harf veya tablo belge sanılıyordu | Üç yöntem, ortak puanlama, hassaslaştırma |
| Köşe sıralama x+y / x−y ile yapılıyordu | 45° civarında aynı köşe iki kez seçiliyordu | Açıya göre sıralama |
| Belge bulunamayınca %10 içeriden kırpılıyordu | İçerik kesiliyordu | Bütün görsel seçilir, kullanıcı uyarılır |
| Kenar temizleme yalnızca zaten beyaz olan bölgeyi beyazlatıyordu | Koyu masa şeritleri kalıyordu | Kenardan başlayan dar şeritleri bulan yöntem |
| Eşikleme 11 piksellik sabit pencereyle yapılıyordu | Kalın harf ve koyu alanların içi boşalıyordu | Aydınlatma eşitleme ve Sauvola |
| En-boy oranı kenar uzunluğundan alınıyordu | Açılı çekimde sayfa basık çıkıyordu | Oran perspektiften hesaplanır |
| Yeni görsel yüklenince eski sonuç temizlenmiyordu | "Sayfa Ekle" ve kaydet eski sayfayı kullanıyordu | Sonuç sayfaya ve ayarlarına bağlı |
| Bütün işlemler arayüz iş parçacığındaydı | Pencere donuyordu | Arka plan işleri |
| Yakınlaştırma merkeze doğruydu, kaydırma yoktu, Linux tekerleği çalışmıyordu | Yakınken köşeye ulaşılamıyordu | İmlece yakınlaştırma, sürükleyerek kaydırma |
| Pencere boyutu değişince görsel yenilenmiyordu | Tutamaçlar kayıyordu | Tek koordinat dönüşümü, otomatik sığdırma |
