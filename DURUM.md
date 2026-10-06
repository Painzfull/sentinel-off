# SENTINEL Off: durum ve sıradaki işler

Son güncelleme: 6 Ekim 2026, 14:05 · https://github.com/Painzfull/sentinel-off (private)

## Hedef
Gündelik işlerde güvenilir, tamamen yerel bir asistan: kodlama, literatür taraması, PDF ve çıktı yorumlama,
güncel bilgi (kur, altın). Token yok, bulut yok. İleride başka bilgisayarlarda da kullanılabilecek.
Bilgisayarı yormamak öncelikli: varsayılan model ekran kartına sığan model olarak kalacak.

## Donanım (bu bilgisayar)
RTX 5070 Laptop 8 GB · 32 GB RAM · Core Ultra 7 255HX · ekran 2560x1600 (%150-200 ölçek).
Windows ve diğer uygulamalar yaklaşık 0,9-1,6 GB VRAM tutuyor.

## Yapılanlar
- **Modlar:** Sohbet, Ajan (plan → uygula → denetim → düzeltme), Çoklu ajan (Yönetici, Araştırmacı,
  Uygulayıcı, Denetçi; ortak pano, denetçi gerçek araç kaydını görür).
- **Araçlar:** web_ara, sayfa_oku (HTML, JSON, PDF, JavaScript'li siteler Edge ile, bölüm bölüm),
  altin_doviz (Altınkaynak canlı), makale_ara (Semantic Scholar / PubMed / arXiv / Crossref),
  dosya okuma/yazma/düzenleme/arama, PDF sayfa aralığı + pdf_ara, python_calistir (pandas, scipy,
  statsmodels, scikit-learn, seaborn, openpyxl), PowerShell, ac, ekran_goruntusu, bellek.
- **Kaynak yönetimi:** güç profilleri, kısa/uzun süreli bellek, otomatik VRAM uyarlaması, KV önbellek
  8/4 bit, VRAM'i boşalt, sistem paneli (CPU, GPU, VRAM, model kullanımı, GPU sıcaklığı).
- **Arayüz:** OLED modu (F11, tam ekran, kenarlar fare gelince), piksel kaydırma, ekran koruyucu,
  dinamik ölçek, Burç ikonu.

## Ölçümler (qwen3.5:9b, 8192 bağlam)
| KV önbellek | Model | Ekran kartında | Hız |
|---|---|---|---|
| 8 bit (varsayılan) | 5,83 GB | %88 | 38 token/sn |
| 4 bit | 5,16 GB | %100 | 42 token/sn |

- Dolar kuru sorusu: 10,9 sn, 1 araç çağrısı.
- Çoklu ajan (klasörü tara + dosyaya yaz): 152 sn, doğru.
- **6 Ekim, güç/ısı ölçümü** (ayrıntı `DONANIM_ANALIZI.md`): Ollama varsayılanında işlemci GPU'yu beklerken 80 W
  çekiyordu (42,8 tok/s). `num_thread=4` ile 42,4 tok/s · 46 W; 3 dk sürekli 46,8 tok/s · 49 W · işlemci ~84 °C
  dengede. Kök neden OpenMP boşa dönmesi: `KMP_BLOCKTIME=0` ile varsayılan thread 45,4 tok/s · 37 W (A/B), SENTINEL
  Ollama'yı bu ayarla başlatır, iş parçacığı sınırı kaldırıldı (`is_parcacigi = 0`).

## Ölçüm düzeneği (`olcum/`)
- `model_olc.py`: sürekli üretim + 1 sn örnekleme (tok/s, GPU/CPU güç ve sıcaklık, J/token), ısı koruması
  (işlemci 90 °C / GPU 85 °C, 3 sn), her yapılandırmadan sonra kayıt. Ör.
  `.venv\Scripts\python.exe -u -m olcum.model_olc qwen3.5:9b --yap "oto,oto:t4" --sure 180`
- `rapor.py`: sonuçları Markdown tabloya çevirir.
- İşlemci sıcaklığı: `sensor_kaydedici.ps1`, yönetici yetkisiyle (UAC), LibreHardwareMonitor 0.9.6 (`olcum/lhm/`,
  depoda yok) + PawnIO 2.2.0 sürücüsü (6 Ekim'de kuruldu; kaldırma: `PawnIO_setup.exe -uninstall`).
  Ölçümden önce başlat, sonra `olcum/sonuclar/sensor.dur` dosyasını oluşturarak durdur.

## Bilinen sınırlar
- İşlemci sıcaklığı Windows'tan doğrudan okunamıyor; yalnız LibreHardwareMonitor + PawnIO ile (yönetici).
- Semantic Scholar anahtarsız kullanımda sık 429 veriyor; Crossref'e düşülüyor.
- JavaScript'li sayfa okuma (Edge) 13-35 sn sürüyor; yalnız düz okuma boş dönerse devreye giriyor.
- Ekran görüntüsü aracı onay sormuyor (onay eklenmesi önerildi, karar bekliyor).

## 6 Ekim'de eklenenler (exe 14:02)
Model seçici (yazı kutusunun altında, donanıma/ölçüme göre uygunluk) · işlemci sıcaklığı/gücü (LHM + PawnIO,
"SENTINEL Sensor" görevi) · KMP_BLOCKTIME=0 (işlemci 80 → 37 W) · grafikler (grafik_ciz, doviz_gecmis, python
grafik(), fareyle değer, çift eksen, özet satırı, zoom düzeltmesi, örnek veri damgası) · Ajan modu kendi karar verir
(selamda plan yok) · çalışırken mesaj gönderme · görsel/dosya ekleme (📎, sürükle-bırak, Ctrl+V) · tema
(siyah/gri/beyaz/cam) + vurgu rengi (kalıcı). Kullanıcı birkaç gün kullanıp geri bildirim verecek.

## Sıradaki işler
1. **Tema motoru ve geniş tema kataloğu (kullanıcı isteği):** IDE temaları (One Dark, Dracula, Tokyo Night,
   Catppuccin, Nord, Solarized, Gruvbox, Rosé Pine, GitHub, Ayu, Kanagawa, Synthwave…), tasarım ilkeleri (Liquid Glass,
   Fluent Mica/Acrylic, Material You, Neumorphism, Neo-brutalism, retro CRT, cyberpunk, yüksek kontrast, sepya),
   "Sarı-Lacivert". Tam özelleştirme: vurgu, köşe yarıçapı, yazı tipi/boyutu, yoğunluk, cam bulanıklık/saydamlık/
   kenar ışığı/kırılma, arka plan (hazır/düz/görsel), animasyon, saydamlığı azalt, sıfırla. Araştırma notları:
   `TEMA_ARASTIRMASI.md` (iki ajan raporu: Liquid Glass + IDE/tasarım sistemleri kataloğu).
2. **Isı koruması:** GPU 85°C'yi geçerse adımlar arasında bekle, bildir.
3. **Değerlendirme seti (kalite):** kur/altın, literatür, PDF, kod, grafik × modeller; doğruluk, süre, enerji.
   Bugünkü gözlem: gpt-oss:20b araç seçiminde şaşırıp veri uydurabiliyor; qwen3.5:9b daha yavaş ama tutarlı.
4. **Ölçülecekler (LITERATUR_TARAMASI.md):** gpt-oss:20b KMP_BLOCKTIME=0 ile; qwen3.5:4b-mtp; EPP (Dengeli kopyası);
   GPU saat sınırı; pil ve priz karşılaştırması (kullanıcı: pilde serin ve sorunsuz).
5. Kod incelemesi orta/düşük bulguları (aşağıda; 8. madde 6 Ekim'de düzeltildi).
6. Ertelenenler: ekran bağlamı düğmesi, VS Code eklentisi (açık dosya + seçim + hatalar), NPU (OpenVINO).

## Kod incelemesi bulguları (5 Ekim)
Yalnız okuyarak yapılan inceleme; satır numaraları o anki koda göre.

**Yüksek (6 Ekim'de düzeltildi, testleri eklendi)**
1. ✓ Kayıtlı sohbet açılınca boş ekran: `sohbetiCiz` yalnız tool_calls olan mesajda önce `turAc()`;
   `gecis()` try/finally ile `cikis` sınıfını her durumda kaldırıyor.
2. ✓ Onay kimliği çakışması: her Ajan örneği uygulama boyunca benzersiz önek alıyor (`_AJAN_SAYACI`);
   `onay_cevap` yalnız bekleyen onayı kabul ediyor ("hep izin ver" eski düğmeden gelmez); tur bitince/hata
   olunca arayüz cevapsız onay kartlarını kapatıyor.
3. ✓ `komut_calistir` / `python_calistir` takılması: `_surec_calistir` (Popen, `stdin=DEVNULL`, okuma
   iş parçacıkları, zaman aşımı ya da Durdur'da psutil ile süreç ağacını öldürme, okuma en çok 3 sn beklenir).
   Durdur artık çalışan komutu da kesiyor (`Araclar(iptal=...)`).

**Orta**
4. Onay kartı odağı çalıyor (`evet.focus()`): yazarken basılan Enter okunmamış komutu onaylar.
5. Çoklu ajanda PLAN/DENETIM/RAPOR istemleri `_gizli` değil: `kisa_bellek=1` iken yönetici kullanıcı
   isteğini görmüyor; uzun panoda denetçi cevabı görmeyebiliyor.
6. Yöneticinin sistem istemi "internet kapalı" diyor (araçsız kurulduğu için); Araştırmacı'ya elinde
   olmayan araçlar anlatılıyor. Sistem istemi yalnız eldeki araçları anlatmalı.
7. `uygulama.py` `_calistir`: `try` öncesi kurulumda istisna olursa `_calisiyor` True kalır (arayüz kilitlenir);
   çalışırken etkin sohbet silinirse yeni boş sohbete yazılıyor; bayrak kayıttan önce sıfırlanıyor.
8. Önceki turların `_gizli` istemleri ve `_plan`/`_denetim` cevapları sonraki turlarda modele gidiyor
   (bağlam israfı, model biçimi taklit edebilir). `_sor`'da süz.
9. Bağlam bütçesine araç şemaları (~1,5K token) ve üretim payı dahil değil; `num_predict` yok.
10. `web.sayfa_oku`: boyut sınırı yok (büyük dosyayı tümden indirir), charset yoksa ISO-8859-1 varsayımı.
11. `dosya_yaz`/`dosya_duzenle` satır sonlarını CRLF'ye çeviriyor; cp1254 dosyayı düzenlemek hata veriyor.
12. Güvenlik: klasör seçilmemişse kök tüm kullanıcı klasörü (onaysız okuma); `bellek_kaydet` onaysız
   (sayfadan enjeksiyonla kalıcı bellek zehirlenebilir); DOMPurify `video/audio/source/style`'a izin
   veriyor, CSP yok. Öneri: klasörsüzken okumayı onaylı yap, FORBID_TAGS/ATTR genişlet, CSP meta ekle.

**Düşük**
13. `ayar_degistir`: kv_onbellek denetimden önce atanıyor; `ollama_adresi` değişince eski süreç sahipsiz
    kalıyor; `bool("false")` True; izinli değer listeleri yok.
14. Çalışma sırasında `_vram_uyarla` modeli yeniden yükleyebiliyor; `tutma=0` her adımda yeniden yükletiyor;
    başarısız `/api/show` sonucu önbelleğe alınıyor.
15. Kenar durumlar: onay özeti hata verirse onay atlanıyor; sözlük olmayan argümanda tur kesiliyor;
    ekran görüntüsü `arac_kaydi`'na girmiyor; `liste.forEach(isle)` korumasız.

## Geliştirme notları
- Çalıştırma: `SENTINEL.exe` · kaynaktan `baslat.bat` · yeniden derleme `derle.bat` (SENTINEL kapalıyken).
- Testler (sahte model): `.venv\Scripts\python.exe -m pytest testler -q` (23 test).
- Arayüz testi: fare tıklaması güvenilmez; `webview.start(test, pencere)` + `evaluate_js` ile computed
  style okuyarak doğrula. Testler ortak `veri/ayarlar.json`'u değiştirir, sonra geri al.
- Türkçe içeren kod değişikliklerini bash heredoc ile yapma (karakterler bozuluyor); dosyaya yazıp çalıştır.
