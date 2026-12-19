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

İşaret parmaklarınızı iki baget gibi kullanın. Vurmak için renkli çizgiyi yukarıdan aşağı geçin. Daha hızlı hareket daha güçlü ses verir. Parmağı geri kaldırmak ses çıkarmaz.

| Soldan sağa | Çizginin ortası | Çizginin uçları |
| --- | --- | --- |
| Hi-hat | Kapalı, kısa ses | Açık, uzun ses |
| Trampet | Gövde | Kasnak |
| Bas davul, tom, crash | Her biri kendi sesini verir | Ortayla aynı |

Önce hi-hat'in kenarına, ardından ortasına vurun. İkinci vuruş açık hi-hat'in uzayan sesini keser.

### 3 · Gitar

**Tek elle** işaret parmağınızı aşağı veya yukarı hareket ettirin. Üstten alta açık teller Mi, La, Re, Sol, Si ve Mi olarak akortludur. Soldaki ilk alan açık teldir. Sağa doğru her sütun sesi bir yarım ton yükseltir. Tek bir teli çalmak için o teli geçtikten sonra bir sonraki tele ulaşmadan durun.

**İki elle** bir işaret parmağınızı üstteki akorlardan birinin üzerinde kısa süre tutun. Diğer işaret parmağınızla telleri tarayın. Altın noktalar basılan perdeleri gösterir. Çarpı işaretli teller sessiz kalır. Akoru bırakınca tek elle perde seçimine dönersiniz.

| Akor | Kalından inceye perdeler | Çalan tel sayısı |
| --- | --- | --- |
| Em · Mi minör | 0 2 2 0 0 0 | 6 |
| G · Sol majör | 3 2 0 0 0 3 | 6 |
| C · Do majör | × 3 2 0 1 0 | 5 |
| D · Re majör | × × 0 2 3 2 | 4 |
| Am · La minör | × 0 2 2 1 0 | 5 |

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

## Kodun akışı

Başlangıç noktası [konser.py](konser.py) dosyasındaki `main()` fonksiyonudur. Döngü kameradan bir kare okur. `process_frame()` o kareyi işler. Ardından `draw()` tuşları ve el noktalarını görüntünün üzerine çizer. Böylece program, kendi çizdiği renkli noktaları kamera hareketi olarak algılamaz.

| Dosya | Görevi | İlk bakılacak bölüm |
| --- | --- | --- |
| [konser.py](konser.py) | Kamera, takip ve enstrüman seçimini birleştirir | `process_frame`, `perform` |
| [kamera.py](kamera.py) | El noktalarını bulur, avuç merkezi ile parmak konumlarını hesaplar | `detect_hands`, `measure` |
| [tuslar.py](tuslar.py) | El noktalarını piksele çevirir ve piyano tuşlarının durumunu izler | `Keyboard.detect`, `Hand.update` |
| [klavye.py](klavye.py) | Bir konuma karşılık gelen siyah veya beyaz tuşu bulur | `key_at` |
| [dogrula.py](dogrula.py) | Basışın yönünü, hızını ve görüntüdeki hareketi denetler | `is_downstroke`, `motion` |
| [ayrim.py](ayrim.py) | Komşu parmakların istemsiz hareketini ayırır ve kişisel el ayarını yönetir | `select`, `Calibration` |
| [calgilar.py](calgilar.py) | Parmak bir çizgiyi geçtiğinde davul vuruşunu veya gitar telini belirler | `crossings`, `drum`, `strum` |
| [ornekler.py](ornekler.py) | Enstrüman seslerini hazırlar | `library` |
| [ses.py](ses.py) | Başlayan ve biten sesleri yönetir, birden fazla sesi karıştırır | `play`, `mix` |
| [gorunum.py](gorunum.py) | Ekrandaki enstrümanı ve el işaretlerini çizer | `draw` |

### Bir parmağın izlediği yol

MediaPipe işaret parmağının ucunu 8 numaralı noktayla bildirir. Görüntüdeki oransal konum (0,50 · 0,75) ise 1120 × 630 piksel ekranda bu nokta yaklaşık (560, 473) konumuna düşer. Varsayılan klavyede bu konum Do4 tuşunun üzerindedir.

1. `targets` her parmağın hedefindeki tuşu tutar. Parmağı tuşun üzerine getirmek tek başına ses üretmez.
2. `pending` aşağı hareketi algılanan parmakları kısa süre tutar. Bu sırada program komşu parmakların birlikte hareketini değerlendirir.
3. `held` basılı kabul edilen tuşları saklar. `play_piano()` yeni notayı bir kez başlatır. Parmak kalkınca o notanın sesi söner.

## Hareket algılama

Bateri ve gitarda program her işaret parmağının ucunu ve ona en yakın eklemi izler. Sadece uç noktası sıçrarsa ya da parmak çizgi çevresinde hafifçe titrerse ses vermez. Takip kesildiğinde eski konumu siler.

Hızlı bir gitar hareketinde parmak iki kamera karesi arasında birkaç teli birden geçebilir. Program bu iki konumu bir doğruyla birleştirir. Doğrunun her telle kesiştiği noktadan geçiş zamanını ve perdeyi hesaplar. Böylece aşağı ve yukarı taramalarda teller doğru sırayla çalar.

### Piyano basışları

1. OpenCV kamera görüntüsünü ayna gibi çevirir. MediaPipe her elde 21 noktayı bulur.
2. Parmak ucunun konumu hedef tuşu belirler. Tuş sınırındaki küçük titreşimler hedefi hemen değiştirmez.
3. Program parmağın avuca göre aşağı hareketini ölçer. Lucas–Kanade optik akışıyla görüntüde de hareket olup olmadığını kontrol eder.
4. Parmağın avuca göre iniş hızı, elin görüntüdeki büyüklüğüne oranlanır. Hızlı basışlar daha güçlü ses verir.
5. Parmak kalkınca nota söner. Program bu kararı son üç ölçümün ortanca değerine göre verir. Böylece tek karelik bir sıçrama sesi kesmez.

Takip kesilirse program basılı notayı en fazla 120 milisaniye korur. El geri gelince yeni bir basış için hareketi baştan ölçer. Tek kamera fiziksel teması ölçemez. Düşük ışık ve parmakların birbirini örtmesi algılamayı etkileyebilir.

## Ses

Program açılırken macOS ses bankasından piyano, bateri ve çelik telli gitar seslerini belleğe alır. Ses bankası pakete dahil değildir. Bir enstrüman yüklenemezse NumPy o enstrümanın sesini üretir. Terminalde her enstrümanın kaynağı görünür.

Hafif vuruşlarda ses daha yumuşak çıkar. Üst üste gelen davul vuruşlarında aynı sesin küçük bir hız farkıyla hazırlanmış iki sürümü dönüşümlü çalar. Gitarda aynı teli yeniden çekince önceki titreşim söner. Diğer teller kendi süreleri boyunca çalmayı sürdürür.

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
- [AirStrum](https://github.com/rsarkin/AirStrum) ve [GarageBand gitar](https://support.apple.com/en-gb/guide/garageband-iphone/chs39282a88/ios) örneklerinde akor seçimi, tek tel çalma ve tarama hareketleri incelendi.
- [Guitar Coach](https://guitarcoachmag.com/beginners/beginner-guitar-chords/) üzerinden beş açık akorun perde düzenleri kontrol edildi.
- [GarageBand bateri](https://support.apple.com/en-lamr/guide/garageband-ipad/chs392830c2/ipados), [Aerodrums](https://aerodrums.com/playing/) ve [VisionPowered AirDrums](https://github.com/Electrolight123/VisionPowered-AirDrums) örneklerinde vuruş konumu ve hızının sese etkisi incelendi.
- [Ableton](https://help.ableton.com/hc/en-us/articles/115000267664-How-to-create-Round-Robin-sample-playback) ile tekrarlanan vuruşlarda ses çeşitleme yöntemi karşılaştırıldı.
