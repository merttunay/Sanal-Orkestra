# Sanal Orkestra

**Tek bir web kamerasıyla piyano, bateri ve gitar çalın.** Sanal Orkestra iki elin hareketlerini takip eder. Piyanoda parmağınızı indirerek bir nota çalabilirsiniz. Bateride vuruşun yeri ve hızı sesi değiştirir. Gitarda bir elinizle akor tutarken diğeriyle telleri tarayabilirsiniz.

| Piyano | Bateri | Gitar |
| :---: | :---: | :---: |
| [![İki elin farklı tuşlara aynı anda bastığı piyano](docs/piyano.webp)](docs/piyano.webp) | [![Trampet kasnağına ve toma aynı anda vuruş](docs/bateri.webp)](docs/bateri.webp) | [![Sol majör akorunun seçildiği altı telli gitar](docs/gitar.webp)](docs/gitar.webp) |
| 25 tuş · Do3–Do5 | 5 bölge · 7 farklı ses | 6 tel · 5 hazır akor |

*Önizlemeleri büyütmek için görsellere tıklayın. Uygulamanın kendi çizim kodu bu örnekleri yapay el koordinatlarıyla oluşturdu. Canlı kullanımda arka planda kamera görüntüsü yer alır.*

[Kurulum](#kurulum) · [Kısa deneme](#kısa-deneme) · [Kontroller](#kontroller) · [Kodun akışı](#kodun-akışı) · [Sorun giderme](#sorun-giderme)

## Projenin çıkış noktası

Piyano çalmayı merak ediyordum. Henüz bir kursa gitmeden bilgisayar başında ilk akorumu çalmayı denemek istedim. Görüntü işleme dersinde bu fikirle **Hava Piyano** projesine başladım. Bateri ve gitar eklenince uygulamanın adı **Sanal Orkestra** oldu.

İlk denemelerde parmağımı tuşların üzerinde gezdirdiğimde aradaki notalar da çalıyordu. Bu sorunu çözmek için **tuş seçimini ve basış algılamayı ayırdım**. Parmak ucunun konumu hedef tuşu belirliyor. Program, parmağın avuca göre hareketini ardışık kamera karelerinde inceleyerek o tuşa basılıp basılmadığına karar veriyor.

## Kurulum

Uygulama macOS ve Python 3.13 ile geliştirildi. Çalıştırmak için bir web kamerası ve ses çıkışı gerekir. [Bağımlılık listesi](requirements.txt) ve [MediaPipe el modeli](hand_landmarker.task) depoda yer alır.

### macOS ile hızlı başlangıç

```sh
git clone https://github.com/merttunay/Sanal-Orkestra.git
cd Sanal-Orkestra
zsh Baslat.command
```

Projeyi ZIP olarak indirdiyseniz arşivi açın ve `Baslat.command` dosyasına çift tıklayın. Terminal kullanıyorsanız dosyanın bulunduğu klasörde yalnızca `zsh Baslat.command` çalıştırın.

Başlatıcı ilk çalıştırmada proje klasöründe `.venv` oluşturur ve gerekli paketleri indirir. macOS izin istediğinde uygulamayı başlattığınız programa kamera erişimi verin. Kurulumdan sonra uygulama çevrimdışı çalışır. Kamera görüntülerini dosyaya kaydetmez veya bir sunucuya göndermez.

<details>
<summary>Python ortamını elle kurmak için</summary>

Proje klasöründe şu komutları çalıştırın.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python konser.py
```

</details>

## Kısa deneme

1. **Piyano** açıkken avuçlarınız ve parmak uçlarınız kamerada görünsün. `Boşluk` ile tuşları parmaklarınıza hizalayın.
2. İşaret parmağınızı birkaç tuşun üzerinden yatay geçirin. Sonra **Do** üzerinde kısa bir hareketle aşağı indirin ve kaldırın. Bu iki hareket, hedef seçimi ile nota çalma arasındaki farkı gösterir.
3. **Do, Mi ve Sol** üzerine üç parmağınızı yerleştirip birlikte indirin. Do majör akorunu duyduğunuzda tek parmağınızı kaldırın. Diğer iki nota çalmaya devam eder.
4. `2` ile bateriye geçin. Hi-hat çizgisinin önce kenarına, ardından ortasına vurun. İkinci vuruş ilk sesin uzamasını keser.
5. `3` ile gitarı açın. Bir işaret parmağınızı **Em** üzerinde kısa süre tutun, diğeriyle altı teli yukarıdan aşağıya tarayın.

## Enstrümanlar

Enstrümanı üstteki sekmelerden veya `1`, `2` ve `3` tuşlarıyla seçin. Sesleri yalnızca kamera karşısındaki el hareketleri başlatır. Enstrümanı değiştirince önceki sesler söner.

### Piyano

İki elin parmakları ayrı ayrı izlenir. Uygulama aynı anda on farklı notaya kadar işleyebilir. Aynı notayı tekrar çalmak için önce parmağınızı kaldırın. Siyah ve beyaz tuşların sınırındaki küçük hareketlerde hedefin sürekli değişmesini önlemek için geçiş payı kullanılır.

### Bateri

İşaret parmaklarınızı iki baget gibi kullanın. Vuruş için her parçanın ortasındaki çizgiyi yukarıdan aşağı geçin. Daha hızlı vuruş daha güçlü ses verir. Parmağı geri kaldırmak ses çıkarmaz.

| Parça | Çizginin ortası | Çizginin uçları |
| --- | --- | --- |
| Hi-hat | Kapalı, kısa ses | Açık, uzun ses |
| Trampet | Gövde | Kasnak |
| Bas davul, tom, crash | Her biri kendi sesini verir | Ortayla aynı |

### Gitar

**Tek elle** işaret parmağınızı aşağı veya yukarı hareket ettirin. Üstten alta açık teller Mi, La, Re, Sol, Si ve Mi olarak akortludur. Soldaki ilk alan açık teldir. Sağa doğru her sütun sesi bir yarım ton yükseltir. Tek tel çalmak için sonraki tele ulaşmadan durun.

**İki elle** bir işaret parmağınızı üstteki akorlardan birinin üzerinde tutun. Diğer işaret parmağınızla telleri tarayın. Altın noktalar akordaki tel konumlarını gösterir. Akoru bırakınca tek elle perde seçimine dönersiniz.

| Akor | Kalından inceye perdeler | Çalan tel sayısı |
| --- | --- | --- |
| Em · Mi minör | 0 2 2 0 0 0 | 6 |
| G · Sol majör | 3 2 0 0 0 3 | 6 |
| C · Do majör | × 3 2 0 1 0 | 5 |
| D · Re majör | × × 0 2 3 2 | 4 |
| Am · La minör | × 0 2 2 1 0 | 5 |

`0` açık teli, `×` sessiz teli gösterir.

## Kontroller

| Tuş | İşlev | Nerede çalışır? |
| --- | --- | --- |
| `1` / `2` / `3` | Piyano, bateri veya gitarı seç | Tümünde |
| `V` | El iskeletini göster veya gizle | Tümünde |
| `R` | Görüntü gelmiyorsa kamerayı yeniden aç | Tümünde |
| `X` / `Esc` | Sesi kes / uygulamadan çık | Tümünde |
| `Boşluk` | Klavyeyi parmak hizasına taşı | Piyano |
| `C` | Kişisel parmak ayarını başlat veya iptal et | Piyano |
| `N` | Nota adlarını göster veya gizle | Piyano |
| `+` / `-` | Basış hassasiyetini artır / azalt | Piyano |
| `8` / `5` / `0` | Klavyeyi yukarı taşı / aşağı taşı / sıfırla | Piyano |

## Sorun giderme

| Belirti | Denenecek adım |
| --- | --- |
| Kamera görüntüsü gelmiyor | Kamerayı kullanan diğer uygulamaları kapatın. Kamera iznini kontrol edin. Ekranda kamera uyarısı varken `R` tuşuna basın. |
| Tuşlar parmaklarıma denk gelmiyor | İki eliniz de görünürken `Boşluk` ile hizalayın. Ardından `8` ve `5` ile ince ayar yapın. |
| Yüzük ve serçe birlikte tetikleniyor | `C` tuşuna basın. Tek elinizi sabit tutun. Ekrandaki sıraya göre orta, yüzük ve serçe parmaklarınızı indirip kaldırın. Diğer el için tekrarlayın. |
| Hafif titremede nota çalıyor veya basışlar kaçıyor | İyi aydınlatmada parmakların birbirini örtmediğinden emin olun. Yanlış tetiklenmede `-`, kaçan basışlarda `+` ile birer kademe ayarlayın. |
| Ses çıkışı açılamıyor | Sistem ses çıkışını kontrol edin ve uygulamayı yeniden başlatın. Terminaldeki hata mesajını ve yüklenen ses kaynaklarını inceleyin. |

## Kodun akışı

Başlangıç noktası [konser.py](konser.py) dosyasındaki `main()` fonksiyonudur. Döngü kameradan bir kare okur. `process_frame()` o kareyi işler. Ardından `draw()` tuşları ve el noktalarını görüntünün üzerine çizer. Böylece program kendi çizdiği renkli noktaları kamera hareketi olarak algılamaz.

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

MediaPipe işaret parmağının ucunu 8 numaralı noktayla bildirir. Parmak görüntü genişliğinin %50’sinde ve yüksekliğinin %75’indeyse 1120 × 630 piksellik karede yaklaşık (560, 473) konumuna düşer. Varsayılan klavyede bu konum Do4 tuşunun üzerindedir.

1. `targets` her parmağın hedefindeki tuşu tutar. Parmağı tuşun üzerine getirmek tek başına ses üretmez.
2. `pending` aşağı hareketi algılanan parmakları kısa süre tutar. Bu sırada program komşu parmakların birlikte hareketini değerlendirir.
3. `held` basılı kabul edilen tuşları saklar. `play_piano()` yeni notayı bir kez başlatır. Parmak kalkınca o notanın sesi söner.

### Bateri ve gitar hareketleri

Bateri ve gitarda program her işaret parmağının ucunu ve ona en yakın eklemi izler. Sadece uç noktası sıçrarsa ya da parmak çizgi çevresinde hafifçe titrerse ses vermez. Takip kesildiğinde eski konumu siler.

Hızlı bir gitar hareketinde parmak iki kamera karesi arasında birkaç teli birden geçebilir. Program bu iki konumu bir doğruyla birleştirir. Doğrunun her telle kesiştiği noktadan geçiş zamanını ve perdeyi hesaplar. Böylece aşağı ve yukarı taramalarda teller doğru sırayla çalar.

### Piyano basışları

1. OpenCV kamera görüntüsünü ayna gibi çevirir. MediaPipe her elde 21 noktayı bulur.
2. Parmak ucunun konumu hedef tuşu belirler. Tuş sınırındaki küçük titreşimler hedefi hemen değiştirmez.
3. Program parmağın avuca göre aşağı hareketini ölçer. Lucas–Kanade optik akışıyla görüntüde de hareket olup olmadığını kontrol eder.
4. Program, son 350 milisaniyede tuttuğu en fazla 20 ölçümün ortanca değerini her parmak için referans alır. Parmak hafifçe yukarı kalkıp eski yerine dönerse bu hareketin basış sayılma olasılığı azalır. Hızlı tekrarları kaçırmamak için son 400 milisaniyede çalan parmakta bu ek kontrolü atlar.
5. Parmağın avuca göre iniş hızı, elin görüntüdeki büyüklüğüne oranlanır. Hızlı basışlar daha güçlü ses verir.
6. Parmak kalkınca nota söner. Program bu kararı son üç ölçümün ortanca değerine göre verir. Böylece tek karelik bir sıçrama sesi kesmez.

Takip kesilirse program basılı notayı en fazla 120 milisaniye korur. El geri gelince yeni bir basış için hareketi baştan ölçer. Tek kamera fiziksel teması ölçemez. Düşük ışık ve parmakların birbirini örtmesi algılamayı etkileyebilir.

### Ses üretimi

Program açılırken macOS ses bankasından piyano, bateri ve çelik telli gitar seslerini belleğe alır. Ses bankası pakete dahil değildir. Bir enstrüman yüklenemezse NumPy o enstrümanın sesini üretir. Terminalde her enstrümanın kaynağı görünür.

Hafif vuruşlarda ses daha yumuşak çıkar. Üst üste gelen davul vuruşlarında aynı sesin küçük bir hız farkıyla hazırlanmış iki sürümü dönüşümlü çalar. Gitarda aynı teli yeniden çekince önceki titreşim söner. Diğer teller kendi süreleri boyunca çalmayı sürdürür. `ses.py` etkin sesleri birleştirir ve `sounddevice` üzerinden ses çıkışına iletir.

## Kaynaklar

<details>
<summary>El takibi, hareket algılama, enstrümanlar ve ses için incelenen kaynaklar</summary>

- [MediaPipe Hand Landmarker ve el modeli](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- [OpenCV optik akış](https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html)
- [1€ Filter](https://gery.casiez.net/publications/CHI2012-casiez.pdf)
- [itsJvmes / Virtual Piano](https://github.com/itsJvmes/Virtual-Piano) ile parmak hareketinin el hareketinden ayrılması karşılaştırıldı.
- [malakhishams / Virtual Piano](https://github.com/malakhishams/Virtual-Piano) ile aynı tuşun tekrar tetiklenmesini önleme yöntemi karşılaştırıldı.
- [AirStrum](https://github.com/rsarkin/AirStrum) ve [GarageBand gitar](https://support.apple.com/en-gb/guide/garageband-iphone/chs39282a88/ios) örneklerinde akor seçimi, tek tel çalma ve tarama hareketleri incelendi.
- [Guitar Coach](https://guitarcoachmag.com/beginners/beginner-guitar-chords/) üzerinden beş açık akorun perde düzenleri kontrol edildi.
- [GarageBand bateri](https://support.apple.com/en-lamr/guide/garageband-ipad/chs392830c2/ipados), [Aerodrums](https://aerodrums.com/playing/) ve [VisionPowered AirDrums](https://github.com/Electrolight123/VisionPowered-AirDrums) örneklerinde vuruş konumu ve hızının sese etkisi incelendi.
- [Ableton](https://help.ableton.com/hc/en-us/articles/115000267664-How-to-create-Round-Robin-sample-playback) ile tekrarlanan vuruşlarda ses çeşitleme yöntemi karşılaştırıldı.

</details>
