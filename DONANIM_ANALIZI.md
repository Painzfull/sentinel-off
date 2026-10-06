# Bu cihazda hangi model? Donanım analizi

6 Ekim 2026. Model indirmeden, yalnız donanım ölçümü + Ollama kütüphanesi + canirun.ai yöntemiyle.

## Cihaz
| Bileşen | Değer | Yerel model için anlamı |
|---|---|---|
| Ekran kartı | RTX 5070 Laptop, 8 GB GDDR7, 128 bit, **384 GB/s**, en çok 115 W, Blackwell (CC 12.0) | Hızı belirleyen bant genişliği; modele kalan ~5,1 GiB |
| VRAM'de başkaları | ~1,2 GB (Windows, Edge/WebView, WhatsApp, Epic, NVIDIA Broadcast) | Bu uygulamalar kapatılırsa ~0,5 GB kazanılır |
| RAM | 32 GB DDR5-5600 çift kanal (2×16 Samsung), teorik 89,6 GB/s; şu an ~23 GB boş | RAM'e taşan katmanlar ~45 GB/s'te okunur (ekran kartından ~5 kat yavaş) |
| İşlemci | Core Ultra 7 255HX, 20 çekirdek | RAM'e taşan modelde işi işlemci yapar: ısı ve fan |
| Disk | C: 670 GB boş | Yer sorunu yok |
| Yazılım | Ollama 0.35.1, kurulu: qwen3.5:9b; gpt-oss:20b indirmesi yarım | |
| Soğutma | Lenovo 83F0, CPU ve GPU ortak soğutucu; güç planı Dengeli; Lenovo Legion Toolkit kurulu | Fan devirleri okunamıyor (Lenovo EC) |

## Ölçümler (6 Ekim, `olcum/model_olc.py`)
Düzenek: Ollama 0.35.1, 8K bağlam, KV 8 bit, sıcaklık 0, istem başına 256 token, sürekli üretim.
GPU: nvidia-smi (1 sn). İşlemci gücü: Intel RAPL (Windows Enerji Ölçer). İşlemci sıcaklığı: LibreHardwareMonitor 0.9.6 +
PawnIO 2.2.0 sürücüsü, yönetici yetkisiyle (`olcum/sensor_kaydedici.ps1`). Ham veri: `olcum/sonuclar/*.json`.
Boşta: işlemci 11–16 W / 52–54 °C, GPU 7–10 W / 43–44 °C, VRAM 1,1–1,2 GB.

**qwen3.5:9b, model ekran kartında (metin katmanlarının tamamı; 0,73 GiB görsel kodlayıcı `--no-mmproj-offload` ile
işlemcide), Ollama iş parçacığı sayısı (`num_thread`), 30 sn:**

| İş parçacığı | Üretim tok/s | İşlemci W | İşlemci °C (baş→en çok) | İşlemci % | GPU W | Toplam W | J/token |
|---|---|---|---|---|---|---|---|
| varsayılan | 42,8 | 80,4 | 68→88 | 53,0 | 45,9 | 126,3 | 2,95 |
| 8 | 42,5 | 72,2 | 69→88 | 42,9 | 46,1 | 118,3 | 2,78 |
| **4** | **42,4** | **46,2** | 64→81 | 23,0 | 51,3 | 97,5 | **2,30** |
| 2 | 38,8 | 34,6 | 67→79 | 13,5 | 47,8 | 82,4 | 2,12 |
| 1 | 36,2 | 27,8 | 66→76 | 8,4 | 47,8 | 75,6 | 2,09 |

**3 dk sürekli (dengedeki değerler, 60. saniyeden sonra):**

| İş parçacığı | Üretim tok/s | İşlemci W | İşlemci °C ort. (anlık en çok) | GPU W / °C / MHz | J/token |
|---|---|---|---|---|---|
| 4 | 46,8 | 49,4 | 83–85 (88; bir kez 93) | 69 / 68 / ~1900 | 2,45 |
| 3 | 45,4 | 42,3 | 81–84 (88) | 75 / 69 / ~2080 | 2,48 |

Sonuçlar:
- Varsayılan ayarda işlemcinin çektiği 80 W'ın ~35 W'ı, GPU'yu beklerken boşa dönen iş parçacıklarından geliyor.
  4 iş parçacığı hızı korurken işlemci gücünü %43 düşürüyor. **SENTINEL varsayılanı: `is_parcacigi = 4`**
  (yalnız işlemci modunda uygulanmaz).
- Sıcaklık ~60 sn'de dengeye oturuyor (~84 °C) ve 3 ile 4 iş parçacığında neredeyse aynı: bu noktadan sonra sıcaklığı
  dizüstünün fan eğrisi ve CPU-GPU'nun paylaştığı soğutucu belirliyor. İşlemci az çekince GPU'ya daha çok güç kalıyor
  (uzun koşuda 42 → 46,8 tok/s). GPU sürekli yazılım güç sınırında (kısma nedeni 0x4).
- 5 Ekim'deki "RAM'e taşan %12 görsel kodlayıcı" varsayımı doğru çıktı; ama işlemci ısısının nedeni taşma değil,
  iş parçacıkları.
- İşlemci sınırı TjMax 105 °C; ölçümlerde en çok 96 °C (varsayılan ayar, kısa süre) görüldü.

**Modeller, 3 dk sürekli, 4 iş parçacığı, num_gpu gönderilmeden (Ollama/llama.cpp yerleştirir), 11:03–11:21:**

| Model | Yüklenen | Ekran kartında | RAM'de | Üretim tok/s | İstem tok/s | İşlemci W | İşlemci °C ort. (en çok) | GPU W | J/token |
|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b | 3,0 GiB | %100 | – | **88,3** | 371 | 28,9 | 79 (88) | 73,5 | **1,16** |
| gemma4:e4b-it-qat | 2,86 GiB | %100 | – | **82,9** | 127 | 28,9 | 78 (88) | 68,1 | **1,17** |
| qwen3.5:9b | 5,83 GiB | %88 (metin %100) | 0,73 (görsel) | 46,8 | 351 | 49,4 | 84 (93) | 65,3 | 2,45 |
| gemma4:12b-it-qat | 7,71 GiB | %74 | 2,04 | 14,6 | 20 | 51,8 | 79 (98) | 34,9 | 5,95 |
| gpt-oss:20b | 13,07 GiB | %43 | 7,42 | 23,7 | 62 | 55,7 | 80 (89) | 33,3 | 3,75 |
| gpt-oss:20b, varsayılan thread | 13,07 GiB | %43 | 7,42 | 33,3 | 146 | 89,6 | 82 (93) | 41,1 | 3,93 · **37. sn'de ısı koruması (90 °C)** |

- Tamamen kartta duran modellerde işlemci 29 W'ta bile ortalama ~78 °C: ortak soğutucuda ısıyı GPU'nun 68–74 W'ı belirliyor.
- gemma4:e4b istemi Qwen'den ~3 kat yavaş okuyor (127'ye karşı 351–371 tok/s): uzun araç çıktılarında bekleme artar.
- gemma4:12b bu bilgisayarda verimsiz (tahmin %93 kartta demişti, ölçüm %74): önerilmez.
- gpt-oss:20b (MoE) RAM'e daha çok taşmasına rağmen gemma4:12b'den 1,6 kat hızlı. Kısmen RAM'deki modelde thread sayısı
  hız demek (4 → varsayılan: +%40), ama varsayılan sürdürülemez (90 °C'ye 37 sn). Ara değer ölçülmeli.
- Optimizasyon yolları ve kaynaklar: `LITERATUR_TARAMASI.md` (en önemlisi: `KMP_BLOCKTIME=0`).

**KMP_BLOCKTIME A/B (qwen3.5:9b, 45 sn, aynı oturum, 11:29–11:38) — kök neden bulundu:**
Ollama'nın Windows CPU motoru OpenMP'li; ggml varsayılanı `KMP_BLOCKTIME=200` ms işçi iş parçacıklarını her token'da
GPU'yu beklerken boşa döndürüyor (LITERATUR_TARAMASI.md).

| İş parçacığı | A: varsayılan (200 ms) | B: `KMP_BLOCKTIME=0` |
|---|---|---|
| varsayılan | 44,3 tok/s · 80,2 W · %52,5 · 91 °C (43 sn'de ısı koruması) · 2,90 J/tok | **45,4 tok/s · 37,3 W · %13,9 · 83 °C · 2,16 J/tok** |
| 4 | 44,8 · 47,8 W · 83 °C · 2,32 | 44,1 · 32,1 W · 81 °C · 2,08 |
| 2 | 41,2 · 35,9 W · 81 °C · 2,29 | 40,4 · 31,9 W · 80 °C · 2,17 |

Karar: SENTINEL Ollama'yı `KMP_BLOCKTIME=0` ile başlatır (doğrulandı: llama-server ortamında var), iş parçacığı sınırı
kaldırıldı (`is_parcacigi = 0`, Ollama karar verir): en hızlı ve RAM'e taşan modelleri (gpt-oss) yavaşlatmıyor.
Kalan ~32 W tabanı büyük olasılıkla CUDA eşitleme spin'i (tek çekirdek) + sistem; Ollama'dan değiştirilemiyor.

Sıradaki adaylar (LITERATUR_TARAMASI.md, ek CPU araştırması): Dengeli planın kopyasında EPP 25 → 50/70; gpt-oss:20b'yi
KMP_BLOCKTIME=0 ile yeniden ölçmek; qwen3.5:4b-mtp; GPU saat sınırı. Bu kasa (Legion 5 15IAX10) için 83–93 °C normal
aralıkta (TjMax 105 °C; aynı kasada stres testinde 92–94 °C raporlanmış).

Henüz ölçülmedi: varsayılan ayarın 3 dk dengesi, RAM'e taşan modeller (gpt-oss:20b vb.), güç modu (Lenovo
Sessiz/Dengeli/Performans) etkisi, KV 4 bit. Aşağıdaki tahmin tablosu bu ölçümlerle güncellenecek.

## Yöntem (tahmin tablosu için)
- **(A) canirun.ai:** sitenin kodundaki formül birebir uygulandı (RTX 5070 Laptop: 8 GB, 384 GB/s; sistem RAM 32 GB).
  VRAM ≈ parametre × bit/8 × 1,1 + 0,5; hız = bant genişliği ÷ model × 0,7; MoE'de yalnız aktif parametre;
  RAM'e taşarsa RAM 50 GB/s varsayılır. Not: hız %55 + bellek payı %35 + kalite %10 → S/A/B/C/D/F.
- **(B) Bu cihaza kalibre:** canirun'un iki eksiği düzeltildi: Windows'un tuttuğu VRAM ve dizüstünün gerçek verimi.
  Kalibrasyon 5 Ekim ölçümünden: qwen3.5:9b, 8K bağlam → %88 ekran kartında, **38 token/sn** (KV 4 bit: %100, 42).
  Buradan: modele kalan VRAM ~5,1 GiB, ekran kartı verimi ~%55 (canirun %70 varsayıyor), RAM'e taşan %12'nin
  görsel kodlayıcı olduğu (metin üretiminde okunmadığı için hızı düşürmedi). Tahmin aralığı ±%25.

## Sonuç tablosu (8K bağlam)
| Model (Ollama) | Dosya | canirun | canirun tok/s | Ekran kartında | RAM'e taşan | **Bu cihaz tok/s** | Durum |
|---|---|---|---|---|---|---|---|
| qwen3.5:4b | 3,3 GB | S | 108 | %100 | – | 57–96 | Tamamen ekran kartında |
| gemma4:e2b-it-q4_K_M | 4,6 GB | S | 87 | %100 | – | 41–69 | Tamamen ekran kartında |
| granite4.1:8b (görsel yok) | 5,3 GB | A | 58 | %100 | – | 31–52 | Tamamen ekran kartında |
| ministral-3:8b | 6,0 GB | A | 55 | %100 | 0,2 GB | 32–53 | Tamamen ekran kartında |
| **gemma4:e4b-it-qat** | 6,1 GB | A | 58 | %100 | 0,3 GB | 31–52 | Tamamen ekran kartında |
| **qwen3.5:9b (kurulu)** | 6,6 GB | B | 53 | %99 | 0,7 GB | 28–47 (**ölçülen 38**) | Tamamen ekran kartında |
| gemma4:e4b-it-q4_K_M | 6,6 GB | A | 58 | %99 | 0,7 GB | 28–47 | Tamamen ekran kartında |
| **gemma4:12b-it-qat** | 7,2 GB | B | 41 | %91 | 1,3 GB | 17–28 | Çoğu ekran kartında |
| ministral-3:14b | 9,1 GB | D | 35 | %72 | 3,0 GB | 9–14 | Kısmen RAM'de |
| **gpt-oss:20b** (MoE, 3,6B aktif) | 13,8 GB | D | 40 | %42 | 7,1 GB | 16–26 | Kısmen RAM'de, işlemci ısınır |
| gemma4:26b-a4b-it-qat (MoE) | 16 GB | D | 27 | %39 | 9,1 GB | 17–28 | Kısmen RAM'de, işlemci ısınır |
| qwen3.6:35b-a3b (MoE) | 23 GB | D | 30 | %27 | 15,2 GB | 18–29 | RAM sınırda (23 GB boş) |
| nemotron-3.5-lightning (MoE) | 25 GB | D | 30 | %23 | 17,0 GB | 12–20 | RAM sınırda |
| qwen3.8:27b (yoğun) | 18 GB | D | 4 | %35 | 10,8 GB | 2–4 | Kullanılamaz derecede yavaş |
| muse-glimmer:30b (yoğun) | 18 GB | D | 3 | %35 | 10,8 GB | 2–4 | Kullanılamaz derecede yavaş |

Tümü Ollama'da araç (tools) destekli. Görsel: qwen3.5/3.6/3.8, gemma4, ministral-3, muse-glimmer. gpt-oss, granite, nemotron, ornith yalnız metin.

## canirun ile bu cihaz arasındaki fark
- canirun bu dizüstünde hızı **~%40 fazla** gösteriyor (qwen3.5:9b için 53 der, ölçülen 38): verimi %70 alıyor,
  Windows'un VRAM'ini düşmüyor. Sıralama ve notlar yine de yol gösterici.
- RAM'e taşan her modele "D" veriyor; oysa **MoE modeller** (gpt-oss, gemma4 26b, qwen3.6 35b-a3b) token başına az
  ağırlık okuduğu için taşsa da 15–30 token/sn verebilir. Yoğun 27–30B modeller ise gerçekten 2–4 token/sn.
- Bedeli ısı: taşan kısmı işlemci hesaplar, fan ve sıcaklık artar. Uzun işlerde bilgisayarı yorar.

## Öneri (SENTINEL için: araç + Türkçe + ajan)
1. **Günlük, varsayılan:** qwen3.5:9b (kurulu). Tamamen kartta, 38 token/sn, araç + düşünme + görsel.
2. **Karşılaştırma adayı:** gemma4:e4b-it-qat (6,1 GB). q4_K_M'den 0,5 GB küçük, nicemlemeye duyarlı eğitimle
   kalitesi korunmuş; araç + düşünme + görsel + ses. qwen3.5:9b ile aynı hız sınıfı.
3. **Hafif yedek / zayıf bilgisayar:** qwen3.5:4b (3,3 GB, ~75 token/sn).
4. **Daha akıllı ama sınırda:** gemma4:12b-it-qat (7,2 GB): %91 kartta, ~22 token/sn. Kartta kalan en güçlü seçenek.
5. **Zor işler, kısa süreli:** gpt-oss:20b (indirmesi yarım) ya da görsel istenirse gemma4:26b-a4b-it-qat.
   ~20 token/sn ama işlemci ısınır; ısı korumasıyla birlikte kullanılmalı.
6. **Önerilmez:** yoğun 27–30B modeller (qwen3.8:27b, muse-glimmer:30b), ministral-3:14b; qwen3.6:35b-a3b ve
   nemotron yalnız diğer uygulamalar kapalıyken (RAM sınırda).
- NVFP4 sürümleri (Blackwell destekli) bu kartta avantajlı değil: dosyaları q4_K_M'den büyük, 8 GB'a daha az sığar.

## Doğrulama
Tahminler tek ölçümle kalibre edildi. Sıradaki değerlendirme setinde (DURUM.md, madde 4-5) 2, 4 ve 5. maddelerdeki
modeller gerçek hız + GPU payı + sıcaklıkla ölçülmeli; tablo ölçülen değerlerle güncellenmeli.

Kaynaklar: canirun.ai (yöntem: canirun.ai/why, kod: ui.js), ollama.com/library etiket sayfaları (6 Ekim 2026), nvidia-smi.
