# SENTINEL · Yerel Asistan

Tamamen bu bilgisayarda çalışan yapay zekâ asistanı. Token yok, ücret yok, hesap yok.
Model Ollama ile ekran kartında çalışır; internete yalnızca **İnternet** düğmesi açıkken, web araması için çıkar.

## Çalıştırma
- **SENTINEL.exe**: çift tıkla (Ollama'yı kendisi başlatır, modeli önceden yükler).
- Geliştirme: `baslat.bat` (Python'dan çalıştırır) · `derle.bat` (exe'yi yeniden derler; SENTINEL kapalıyken).
- Testler (sahte model, Ollama'ya istek yok): `.venv\Scripts\python.exe -m pytest testler -q`

## Modlar ve profiller
- **Sohbet**: model araçları gerektikçe kullanır.
- **Ajan**: plan → araçlarla uygula → kendi cevabını denetle → eksikse düzelt.
- **Çoklu ajan** (`asistan/coklu.py`): Yönetici görevi en çok 4 alt göreve böler; **Araştırmacı** (yalnız okuma: web, sayfa, dosya) ve **Uygulayıcı** (dosya yazma/düzenleme, komut) sırayla çalışır, her biri önceki raporları ortak panodan görür; Yönetici sentezler, **Denetçi** cevabı gerçekte çalışan araç kaydıyla karşılaştırır, eksikse Uygulayıcı düzeltir. Tek GPU'da ajanlar sırayla çalışır (paralel istek VRAM'i böler).
- **Güç profili**: Düşük / Orta / Yüksek / Maks. Düşünme, bağlam (6K-32K; otomatik VRAM optimizasyonu karta sığdırmak için kademeli düşürür, araçlar açıkken en az 8K), adım sınırı (8-40) ve ajan denetim turu (0-2) birlikte değişir.

## Bellek
- **Kısa süreli**: modele giden sohbet geçmişi (son 1 / 5 / 20 mesaj ya da tümü).
- **Uzun süreli**: sohbetler arası kayıtlar (`veri/bellek.json`); üst çubuktan aç/kapa, Bellek sekmesinden düzenle.
- **Kaynak**: ekran kartı kullanımı (otomatik / tamamı GPU / yalnız CPU), modelin VRAM'de kalma süresi, sistem panelinden "VRAM'i boşalt".

## OLED
- **OLED modu** (F11 ya da üst çubuktaki ◐): tam ekran; kenar çubuğu, üst çubuk, yazı kutusu ve sistem paneli gizlenir, fare hareket edince kayarak gelir, 2,5 sn sonra yeniden gizlenir. Yazmaya başlayınca yalnız yazı kutusu gelir.
- **OLED koruması** (Ayarlar > Genel): dakikada bir ±2 px piksel kaydırma, 1 dk boşta kenarları karartma, sabit metin/sarı parlaklığını kısma, ekran koruyucu (2/5/10 dk).
- Kenar çubuğu: ▤ düğmesi ya da Ctrl+B ile daraltılır.

## Araçlar
- İnternet: `web_ara` (DuckDuckGo), `sayfa_oku` (web sayfası / PDF)
- Dosya: listele, oku (PDF dahil), ara, yaz\*, düzenle\*
- Bilgisayar: `komut_calistir`\* (PowerShell), `ac`\*, `ekran_goruntusu` (görsel destekli modelde)
- Bellek: `bellek_kaydet`, `bellek_sil`

\* Onay ister (kartta Onayla / Bu araca hep izin ver / Reddet). Çalışma klasörü dışını okumak da onaylıdır.
Üst çubuktaki ⚡ Otomatik onay hepsini sormadan yapar (riskli).

## Klasör
| | |
|---|---|
| `SENTINEL.exe`, `_internal/` | derlenmiş uygulama |
| `asistan/` | kaynak kod (Python + `arayuz/` HTML/JS) |
| `ollama/` | taşınabilir Ollama (port 11435, 8 bit KV önbelleği) |
| `modeller/` | indirilen modeller (Ayarlar > Modeller) |
| `veri/` | ayarlar, sohbetler, bellek |

Klasörü silmek her şeyi kaldırır; bilgisayarın başka yerine dosya yazılmaz.
Küçük yerel modeller hata yapabilir ve bazen uydurur; önemli bilgileri doğrula.
