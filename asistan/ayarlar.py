"""Uygulama ayarları: varsayılanlar + arayüzden değiştirilenler (veri/ayarlar.json).

Her şey bu klasörde ve yerelde çalışır:
  ollama/     taşınabilir Ollama (model sunucusu), uygulama açılınca arka planda başlatılır
  modeller/   indirilen model dosyaları (OLLAMA_MODELS)
  veri/       ayarlar, sohbetler, bellek
Bulut modelleri (Ollama'daki ':cloud' etiketliler) bilerek listelenmez; token/ücret yok.
"""
import json
import sys
from pathlib import Path

AD = "SENTINEL"
# SENTINEL.exe (PyInstaller) olarak çalışırken kök exe'nin klasörü; arayüz dosyaları paketin içinde (_MEIPASS).
DONMUS = getattr(sys, "frozen", False)
KOK = Path(sys.executable).resolve().parent if DONMUS else Path(__file__).resolve().parent.parent
PAKET = Path(getattr(sys, "_MEIPASS", KOK))
OLLAMA_EXE = KOK / "ollama" / "ollama.exe"
MODELLER = KOK / "modeller"
VERI = KOK / "veri"
SOHBETLER = VERI / "sohbetler"
AYAR_DOSYASI = VERI / "ayarlar.json"
BELLEK_DOSYASI = VERI / "bellek.json"

# Varsayılan 11434 yerine 11435: bilgisayara ayrıca Ollama kurulursa ikisi çakışmaz.
OLLAMA_PORT = 11435

VARSAYILAN = {
    "ollama_adresi": f"http://127.0.0.1:{OLLAMA_PORT}",
    "model": "",
    "mod": "sohbet",          # sohbet | ajan (plan -> uygula -> denetle) | coklu (yönetici + uzman ajanlar, coklu.py)
    "profil": "orta",         # güç profili: dusuk | orta | yuksek | maks (PROFILLER)
    "araclar": True,          # dosya, komut, bellek araçları
    "internet": True,         # web_ara + sayfa_oku (kapalıyken uygulama tamamen çevrimdışı)
    "otomatik_onay": False,   # dosya yazma / komut için onay sorma (riskli)
    "calisma_klasoru": "",    # dosya araçları yalnızca bu klasörün içinde çalışır
    "olcek": 0.0,             # arayüz ölçeği; 0 = pencere boyutuna göre otomatik
    "oled": True,             # OLED koruması: piksel kaydırma, boşta karartma, parlaklık sınırı
    "koruyucu_dk": 5,         # boşta kaç dakika sonra ekran koruyucu (0 = kapalı)
    "oled_mod": False,        # OLED modu: tam ekran, kenarlar gizli, fare gelince görünür (F11)
    "tema": "siyah",          # siyah (OLED) | gri | beyaz | cam (liquid glass) — Ayarlar > Görünüm
    "vurgu": "#FFDC01",       # vurgu rengi (düğmeler, işaretler, grafiklerin ilk serisi)
    "yan_kapali": False,      # sol kenar çubuğu daraltılmış mı
    # bellek
    "uzun_bellek": True,      # sohbetler arası bellek (veri/bellek.json): okunur + bellek_kaydet aracı
    "kisa_bellek": 0,         # modele gönderilen geçmiş: son N kullanıcı mesajı (0 = bağlama sığdığı kadar)
    "gpu_kullanimi": "otomatik",   # otomatik | gpu (tüm katmanlar ekran kartında) | cpu (ekran kartı kullanılmaz)
    "is_parcacigi": 0,        # Ollama num_thread (0 = Ollama karar verir). KMP_BLOCKTIME=0 ile sınır gereksiz
                              # (llm.Ollama.baslat, llm._secenekler; DONANIM_ANALIZI.md 6 Ekim A/B ölçümü)
    "kv_onbellek": "q8_0",    # bağlam belleği (KV) sıkıştırması: f16 | q8_0 | q4_0 (değişince Ollama yeniden başlar)
    "vram_oto": True,         # otomatik VRAM uyarlaması: model karta tam sığmazsa bağlamı kademeli düşür
    "tutma": "30m",           # model iş bitince VRAM'de ne kadar kalır: 0 | 5m | 30m | -1 (sürekli)
}

# Güç profilleri: düşünme, bağlam (num_ctx; VRAM'i bu da yer), adım sınırı, ajan modunda düzeltme turu.
# Bağlam değişince Ollama modeli yeniden yükler (birkaç saniye).
PROFILLER = {
    "dusuk":  {"ad": "Düşük",  "dusunme": "kapali", "baglam": 6144,  "max_adim": 8,  "duzeltme": 0,
               "not": "En hızlı, en az kaynak. Düşünme kapalı, ajan denetimi yok."},
    "orta":   {"ad": "Orta",   "dusunme": "low",    "baglam": 8192,  "max_adim": 15, "duzeltme": 1,
               "not": "Dengeli. Model tamamen ekran kartında; günlük kullanım için önerilen."},
    "yuksek": {"ad": "Yüksek", "dusunme": "medium", "baglam": 16384, "max_adim": 25, "duzeltme": 1,
               "not": "Daha uzun dosya ve sohbet; daha çok düşünür."},
    "maks":   {"ad": "Maks",   "dusunme": "high",   "baglam": 32768, "max_adim": 40, "duzeltme": 2,
               "not": "En kapsamlı. Bağlamın bir kısmı RAM'e taşabilir, yavaşlar."},
}


def profil(ayar: dict) -> dict:
    return PROFILLER.get(ayar.get("profil"), PROFILLER["orta"])


# Tamamı yerelde çalışan, araç destekli önerilen modeller (Ollama etiketleri, 6 Ekim 2026; boyut: ollama.com).
# Bu bilgisayara sığıp sığmadığı açılışta donanımdan hesaplanır (sistem.uygunluk); seçimin gerekçesi DONANIM_ANALIZI.md.
ONERILEN_MODELLER = [
    {"ad": "qwen3.5:9b", "boyut_gb": 6.6, "gorsel": True, "not": "Varsayılan. Araç + düşünme + görsel"},
    {"ad": "gemma4:e4b-it-qat", "boyut_gb": 6.1, "gorsel": True, "not": "Google Gemma 4 (QAT). Araç + düşünme + görsel + ses"},
    {"ad": "gemma4:12b-it-qat", "boyut_gb": 7.2, "gorsel": True, "not": "Gemma 4 12B (QAT). Daha güçlü; kartın sınırında"},
    {"ad": "qwen3.5:4b", "boyut_gb": 3.3, "gorsel": True, "not": "Hafif ve çok hızlı; basit işler, zayıf bilgisayarlar"},
    {"ad": "gpt-oss:20b", "boyut_gb": 13.8, "gorsel": False, "not": "MoE (3,6B aktif), güçlü akıl yürütme; görsel yok"},
]


def yukle() -> dict:
    try:
        kayitli = json.loads(AYAR_DOSYASI.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        kayitli = {}
    return {**VARSAYILAN, **{k: v for k, v in kayitli.items() if k in VARSAYILAN}}


def kaydet(ayar: dict):
    VERI.mkdir(exist_ok=True)
    AYAR_DOSYASI.write_text(json.dumps(ayar, ensure_ascii=False, indent=2), encoding="utf-8")
