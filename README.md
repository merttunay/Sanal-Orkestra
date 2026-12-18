# Hava Piyano

Web kamerasıyla iki eli takip eden, 25 tuşlu sanal piyano. Görüntü işleme dersi için Python, OpenCV ve MediaPipe ile geliştirildi.

## Çalıştırma

macOS ve Python 3.13 ile proje klasöründe çalıştırın.

```sh
zsh Baslat.command
```

İlk çalıştırmada bağımlılıklar için internet ve kamera kullanımı için sistem izni gerekebilir. El modeli pakete dahildir. Uygulama kamera görüntülerini kaydetmez.

Kendi Python ortamınızda çalıştırmak için

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python konser.py
```

## Kullanım

İki elinizi kameraya gösterip boşluk tuşuyla klavyeyi hizalayın. Parmağınızı hedef tuşun üzerinde kısa bir hareketle aşağı indirin. Yeniden basmak için parmağınızı kaldırın. Bir notayı tutarken aynı elinizle başka bir notaya basabilirsiniz.

| Tuş | İşlev |
| --- | --- |
| Boşluk | Klavyeyi el hizasına taşı |
| C | Orta, yüzük ve serçe parmaklarını kalibre et |
| V / N | El iskeletini veya nota adlarını göster ve gizle |
| + / - | Hassasiyeti değiştir |
| 8 / 5 / 0 | Klavyeyi yukarı taşı, aşağı taşı veya sıfırla |
| A S D F G H J K | Beyaz tuşları çal |
| W E T Y U | Siyah tuşları çal |
| 1 / 2 | Bilgisayar klavyesinin oktavını seç |
| X / Esc | Sesi kes veya çık |

## Basış algılama

Her elde 21 nokta izlenir. Parmak ucunun konumu hedef notayı belirler. Program parmağın avuca göre hareketini ölçer ve Lucas–Kanade optik akışıyla görüntüdeki hareketi doğrular. Tek kamera fiziksel teması ölçemez. Düşük ışık ve parmakların birbirini örtmesi algılamayı etkileyebilir.

## Testler

```sh
zsh Baslat.command --test
```

Testler yapay el hareketlerini, tuş sınırlarını, akorları, ses üretimini ve uygulama döngüsünü kontrol eder. Canlı kamera ve hoparlör denemesi ayrıca yapılmalıdır.

## Kaynaklar

- [MediaPipe Hand Landmarker ve el modeli](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- [OpenCV optik akış](https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html)
- [1€ Filter](https://gery.casiez.net/publications/CHI2012-casiez.pdf)
