# Sanal Orkestra

Web kamerasıyla iki eli takip eden üç enstrümanlı bir müzik uygulaması. Görüntü işleme dersi için Python, OpenCV ve MediaPipe ile geliştirildi.

## Çalıştırma

macOS'ta Python 3.13 yüklüyken `Baslat.command` dosyasına çift tıklayın veya proje klasöründe şu komutu çalıştırın.

```sh
zsh Baslat.command
```

Başlatıcı ilk çalıştırmada proje klasöründe bir `.venv` ortamı oluşturur. Paketleri indirmek için internet ve kamera kullanımı için sistem izni gerekebilir. El modeli pakete dahildir. Kurulumdan sonra uygulama çevrimdışı çalışır ve kamera görüntülerini kaydetmez.

Kendi Python ortamınızda çalıştırmak için

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python konser.py
```

## Kullanım

Üstteki sekmeleri veya 1, 2 ve 3 tuşlarını kullanarak enstrümanı seçin. Yalnızca kameradaki el hareketleri ses üretir. Enstrümanı değiştirince önceki sesler söner.

### 1 · Piyano

İki elinizi kameraya gösterip boşluk tuşuyla klavyeyi hizalayın. Parmağınızı hedef tuşun üzerinde kısa bir hareketle aşağı indirin. Yeniden basmak için parmağınızı kaldırın. Bir notayı tutarken aynı elinizle başka bir notaya basabilirsiniz.

Bir akor çalmak için parmaklarınızı farklı tuşların üzerine getirip birlikte indirin. Örneğin Do, Mi ve Sol ile Do majör çalabilirsiniz. Program tek elde beş, iki elde toplam on farklı notayı aynı anda destekler. Bir parmağı kaldırdığınızda diğer notalar çalmaya devam eder.

### 2 · Bateri

İki işaret parmağınızı baget gibi kullanın. Seçtiğiniz dairenin renkli çizgisini yukarıdan aşağıya doğru hızlıca geçin. Parmağı geri kaldırmak ses çıkarmaz. Soldan sağa hi-hat, trampet, bas davul, tom ve crash bulunur.

### 3 · Gitar

İşaret parmağınızı telleri kesecek şekilde aşağı veya yukarı gezdirin. Üstten alta açık teller Mi, La, Re, Sol, Si ve Mi olarak akortludur. En soldaki alan açık teldir. Sağa doğru her sütun sesi bir yarım ton yükseltir. Tek tel için iki komşu tel arasında durun. Gitar ve bateri sesleri NumPy ile sentezlenir.

### Kontroller

V, R, X ve Esc tüm enstrümanlarda çalışır. Diğer ayarlar piyanoya aittir.

| Tuş | İşlev |
| --- | --- |
| Boşluk | Klavyeyi el hizasına taşı |
| C | Orta, yüzük ve serçe parmaklarını kalibre et |
| V / N | El iskeletini veya nota adlarını göster ve gizle |
| + / - | Hassasiyeti değiştir |
| 8 / 5 / 0 | Klavyeyi yukarı taşı, aşağı taşı veya sıfırla |
| R | Görüntü gelmiyorsa kamerayı yeniden aç |
| X / Esc | Sesi kes veya çık |

## Hareket algılama

Bateri ve gitarda iki elin işaret parmağı uçları ayrı ayrı izlenir. Program her çizginin iki yanındaki küçük titreşimleri yok sayar. Hız ve yön koşullarını sağlayan geçişlerde sesi bir kez tetikler. Takip kesildiğinde eski konumu siler.

### Piyano basışları

1. OpenCV kamera görüntüsünü ayna gibi çevirir. MediaPipe her elde 21 noktayı bulur.
2. Parmak ucunun konumu hedef tuşu belirler. Tuş sınırındaki küçük titreşimler hedefi hemen değiştirmez.
3. Program parmağın avuca göre aşağı hareketini ölçer. Lucas–Kanade optik akışıyla görüntüde de hareket olup olmadığını kontrol eder.
4. Parmak kalkınca nota söner. Program bu kararı son üç ölçümün ortanca değerine göre verir. Böylece tek karelik bir sıçrama sesi kesmez.

Takip kesilirse program basılı notayı en fazla 120 milisaniye korur. El geri gelince yeni bir basış için hareketi baştan ölçer. Tek kamera fiziksel teması ölçemez. Düşük ışık ve parmakların birbirini örtmesi algılamayı etkileyebilir.

## Testler

```sh
zsh Baslat.command --test
```

Testler tel geçişlerini, davul vuruşlarını, enstrüman değişimini, yapay el hareketlerini, tuş sınırlarını, akorları, ses üretimini ve uygulama döngüsünü kontrol eder. Canlı kamera ve hoparlör denemesi ayrıca yapılmalıdır.

## Kaynaklar

- [MediaPipe Hand Landmarker ve el modeli](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- [OpenCV optik akış](https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html)
- [1€ Filter](https://gery.casiez.net/publications/CHI2012-casiez.pdf)
- [itsJvmes / Virtual Piano](https://github.com/itsJvmes/Virtual-Piano) ile parmak hareketinin el hareketinden ayrılması karşılaştırıldı.
- [malakhishams / Virtual Piano](https://github.com/malakhishams/Virtual-Piano) ile aynı tuşun tekrar tetiklenmesini önleme yöntemi karşılaştırıldı.
