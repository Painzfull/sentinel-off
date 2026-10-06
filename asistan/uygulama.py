"""Masaüstü penceresi (pywebview) ve arayüz ile Python arasındaki köprü.

Arayüz (arayuz/*.html|js) Python'u window.pywebview.api.<metot>() ile çağırır;
Python arayüze olayları window.olay({...}) ile iter (cevap parçaları, araç kartları, onay istekleri).
Çalıştırma: python -m asistan.uygulama
"""
import json
import queue
import re
import threading
import time
import webbrowser
from pathlib import Path

import webview

from asistan import ajan as ajan_mod, ayarlar, bellek, coklu, sensor, sistem, sohbetler
from asistan import tam_ekran as tam_ekran_mod
from asistan.llm import Durduruldu, ModelHatasi, Ollama

KADEMELER = [4096, 6144, 8192, 12288, 16384, 32768]   # otomatik VRAM uyarlamasında denenen bağlam boyları
ARAYUZ = ayarlar.PAKET / "asistan" / "arayuz" / "index.html"
SIMGE = ayarlar.PAKET / "asistan" / "arayuz" / "sentinel.ico"


class Api:
    def __init__(self):
        self._ayar = ayarlar.yukle()
        self._ollama = Ollama(self._ayar["ollama_adresi"], self._ayar["kv_onbellek"])
        self._pencere: webview.Window | None = None
        self._sohbet = sohbetler.yeni()
        self._iptal = threading.Event()
        self._calisiyor = False
        self._bekleyen: list[dict] = []          # çalışma sırasında gönderilen mesajlar
        self._bekleyen_kilit = threading.Lock()
        self._onaylar: dict[str, tuple[threading.Event, list]] = {}
        self._izinli: set[str] = set()      # "bu araca hep izin ver" (uygulama kapanana kadar)
        self._onay_adlari: dict[str, str] = {}
        self._indirme_iptal = threading.Event()
        self._tam = tam_ekran_mod.TamEkran()
        self._yetenek_onbellek: dict[str, list[str]] = {}
        self._sigan_baglam: dict[str, int] = {}   # model -> ekran kartına tamamen sığan en büyük bağlam
        self._uyarlama_kilidi = threading.Lock()
        self._kuyruk: queue.Queue = queue.Queue()
        threading.Thread(target=self._olay_pompasi, daemon=True).start()

    # ——— Python -> arayüz ———
    def _gonder(self, olay: dict):
        self._kuyruk.put(olay)

    def _olay_pompasi(self):
        """Olayları ~25 ms'lik paketlerle iletir; ardışık metin parçaları birleştirilir (akıcı yazım, az evaluate_js)."""
        while True:
            paket = [self._kuyruk.get()]
            time.sleep(0.025)
            while not self._kuyruk.empty():
                paket.append(self._kuyruk.get())
            birlesik = []
            for o in paket:
                if birlesik and o["tip"] in ("icerik", "dusunce") and birlesik[-1]["tip"] == o["tip"]:
                    birlesik[-1] = {**birlesik[-1], "metin": birlesik[-1]["metin"] + o["metin"]}
                else:
                    birlesik.append(o)
            if self._pencere:
                try:
                    self._pencere.evaluate_js(f"window.olaylar({json.dumps(birlesik, ensure_ascii=False)})")
                except Exception:
                    pass

    # ——— başlangıç ve ayarlar ———
    def baslangic(self) -> dict:
        return {"ayar": self._ayar, "onerilen": ayarlar.ONERILEN_MODELLER, "sohbetler": sohbetler.liste(),
                "bellek": bellek.kayitlar(), "profiller": ayarlar.PROFILLER}

    def ollama_hazirla(self) -> dict:
        if sensor.durum() == "kurulu":   # işlemci sıcaklığı görevi (onaysız başlar; kurulum sensor_kur)
            threading.Thread(target=sensor.baslat, daemon=True).start()
        if not self._ollama.baslat():
            return {"hata": "Ollama başlatılamadı. ollama/ klasörü eksik olabilir; baslat.bat'ı yeniden çalıştır."}
        sonuc = self.modeller()
        self._isit()
        return sonuc

    def modeller(self) -> dict:
        try:
            liste = self._ollama.modeller()
        except Exception as e:
            return {"hata": f"Ollama'ya ulaşılamadı: {e}"}
        adlar = [m["ad"] for m in liste]
        if adlar and self._ayar["model"] not in adlar:
            onerilen = [o["ad"] for o in ayarlar.ONERILEN_MODELLER]
            self.ayar_degistir("model", next((a for a in onerilen if a in adlar), adlar[0]))
        # bu bilgisayara uygunluk (donanımdan hesap) + varsa bu bilgisayarda ölçülmüş değerler
        d = sistem.donanim()
        for m in liste:
            yetenek = self._yetenek_onbellek.get(m["ad"]) or self._ollama.yetenekler(m["ad"])
            if yetenek:   # başarısız /api/show ([]) önbelleğe alınmasın
                self._yetenek_onbellek[m["ad"]] = yetenek
            m["yetenek"] = [y for y in yetenek if y in ("tools", "thinking", "vision", "audio")]
            m["olculen"] = sistem.olculen(m["ad"], self._ayar["is_parcacigi"])
            m["uygunluk"] = (sistem.uygunluk_olculen(m["olculen"]) if m["olculen"] and m["olculen"].get("gpu_pay") is not None
                             else sistem.uygunluk(m["boyut_gb"], d, "vision" in yetenek))
        yuklu_uygunluk = {m["ad"]: m["uygunluk"] for m in liste}
        onerilen = [{**o, "uygunluk": yuklu_uygunluk.get(o["ad"]) or sistem.uygunluk(o["boyut_gb"], d, o["gorsel"])}
                    for o in ayarlar.ONERILEN_MODELLER]
        return {"modeller": liste, "secili": self._ayar["model"], "donanim": d, "onerilen": onerilen}

    def _baglam(self, model: str) -> int:
        """Profilin bağlamı; otomatik VRAM uyarlaması daha küçüğünü bulduysa o."""
        b = ayarlar.profil(self._ayar)["baglam"]
        return min(b, self._sigan_baglam.get(model, b)) if self._ayar["vram_oto"] else b

    def _isit(self):
        """Seçili modeli arka planda belleğe yükler, sonra karta tam sığıyor mu bakar (otomatik VRAM uyarlaması)."""
        model = self._ayar["model"]
        if not model or self._calisiyor:
            return

        def is_():
            self._ollama.isit(model, self._baglam(model), self._ayar["gpu_kullanimi"], self._ayar["tutma"],
                              self._ayar["is_parcacigi"])
            self._vram_uyarla(model)

        threading.Thread(target=is_, daemon=True).start()

    def _vram_uyarla(self, model: str):
        """Model ekran kartına tam sığmıyorsa bağlamı bir kademe düşürüp yeniden yükler (en az 4096).

        Model katmanlarının bir kısmı RAM'de çalışınca üretim hızı belirgin düşer; küçük bağlam KV önbelleğini
        küçültür ve modelin tamamı VRAM'e sığar. Yalnız 'Otomatik' ekran kartı kullanımında çalışır.
        """
        if not self._ayar["vram_oto"] or self._ayar["gpu_kullanimi"] != "otomatik" or self._ayar["tutma"] == "0":
            return
        with self._uyarlama_kilidi:
            for _ in range(3):
                yuklu = next((m for m in sistem._modeller(self._ayar["ollama_adresi"]) if m["ad"] == model), None)
                if not yuklu or yuklu["gpu_yuzde"] >= 100:
                    return
                simdiki = yuklu["baglam"] or self._baglam(model)
                yeni = max([b for b in KADEMELER if b < simdiki] or [0])
                # araçlar açıkken sistem istemi + araç şemaları ~3 bin token: daha küçük bağlamda ajana yer kalmaz
                alt_sinir = 8192 if self._ayar["araclar"] else 4096
                if yeni < alt_sinir:
                    return
                self._sigan_baglam[model] = yeni
                self._gonder({"tip": "vram", "metin": f"VRAM optimizasyonu: model ekran kartına tam sığmıyordu (%{yuklu['gpu_yuzde']}). "
                                                      f"Bağlam {simdiki:,} → {yeni:,} düşürüldü, model yeniden yükleniyor.".replace(",", ".")})
                self._ollama.isit(model, yeni, "otomatik", self._ayar["tutma"])

    def ayar_degistir(self, anahtar: str, deger) -> dict:
        if anahtar not in ayarlar.VARSAYILAN:
            return {"hata": "Bilinmeyen ayar"}
        tip = type(ayarlar.VARSAYILAN[anahtar])
        self._ayar[anahtar] = tip(deger) if tip in (int, float, bool) else deger
        if anahtar == "ollama_adresi":
            self._ollama = Ollama(deger, self._ayar["kv_onbellek"])
        if anahtar == "kv_onbellek":
            if self._calisiyor:
                return {**self._ayar, "_hata": "Cevap üretilirken değiştirilemez."}
            self._sigan_baglam.clear()
            self._gonder({"tip": "vram", "metin": f"Bağlam belleği {deger} olarak ayarlanıyor; Ollama yeniden başlatılıyor…"})
            ayarlar.kaydet(self._ayar)

            def yeniden():
                ok = self._ollama.yeniden_baslat(deger)
                self._gonder({"tip": "vram", "metin": "Hazır: model yeni ayarla yükleniyor." if ok else "Ollama yeniden başlatılamadı."})
                self._isit()

            threading.Thread(target=yeniden, daemon=True).start()
            return self._ayar
        ayarlar.kaydet(self._ayar)
        if anahtar == "profil":
            self._sigan_baglam.clear()   # yeni profilde sığma yeniden denensin (VRAM durumu değişmiş olabilir)
        if anahtar in ("model", "profil", "gpu_kullanimi", "tutma", "vram_oto", "is_parcacigi"):
            self._isit()
        return self._ayar

    def klasor_sec(self) -> str:
        tur = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
        secim = self._pencere.create_file_dialog(tur)
        if secim:
            self.ayar_degistir("calisma_klasoru", secim[0])
            return secim[0]
        return self._ayar["calisma_klasoru"]

    # ——— sohbetler ———
    def sohbet_listesi(self) -> list[dict]:
        return sohbetler.liste()

    def yeni_sohbet(self) -> dict:
        if self._calisiyor:
            return {"hata": "Önce çalışan cevabı durdur."}
        self._sohbet = sohbetler.yeni()
        return {"id": self._sohbet["id"]}

    def sohbet_ac(self, sid: str) -> dict:
        if self._calisiyor:
            return {"hata": "Önce çalışan cevabı durdur."}
        self._sohbet = sohbetler.yukle(sid)
        return self._sohbet

    def sohbet_sil(self, sid: str) -> list[dict]:
        sohbetler.sil(sid)
        if self._sohbet["id"] == sid:
            self._sohbet = sohbetler.yeni()
        return sohbetler.liste()

    # ——— mesaj gönderme ———
    def gonder(self, metin: str, ekler: list | None = None) -> dict:
        """Mesaj gönderir. Çalışma sürerken gelen mesaj sıraya girer: ajan bir sonraki adımda görür
        (_ara_mesaj_al); iş o arada biterse sıradakiler yeni tur olarak kendiliğinden çalışır."""
        metin = (metin or "").strip()
        if not metin and not ekler:
            return {"hata": "Boş mesaj"}
        if not self._ayar["model"]:
            return {"hata": "Önce bir model indir (Ayarlar > Modeller)."}
        try:
            mesaj = self._mesaj_hazirla(metin, ekler or [])
        except ValueError as e:
            return {"hata": str(e)}
        with self._bekleyen_kilit:
            if self._calisiyor:
                self._bekleyen.append(mesaj)
                return {"sirada": True}
            self._calisiyor = True
        self._baslat(mesaj)
        return {"tamam": True}

    def _baslat(self, mesaj: dict):
        self._iptal.clear()
        self._sohbet["mesajlar"].append(mesaj)
        self._sohbet["model"] = self._ayar["model"]
        threading.Thread(target=self._calistir, daemon=True).start()

    def _ara_mesaj_al(self) -> list[dict]:
        """Ajan her model çağrısından önce sorar: çalışma sırasında gelen mesajlar bu adımda modele gider."""
        with self._bekleyen_kilit:
            gelen, self._bekleyen = self._bekleyen, []
        for m in gelen:
            m["_ara"] = True
        if gelen:
            self._gonder({"tip": "ara_mesaj_alindi", "adet": len(gelen)})
        return gelen

    def _mesaj_hazirla(self, metin: str, ekler: list) -> dict:
        """Ekler: görsel (base64) -> modele 'images' (görsel destekli modelde); dosya (yol ya da base64) ->
        veri/ekler altına kaydedilir, [Ekli dosyalar: ...] ile bildirilir ve onaysız okunur."""
        import base64
        import io
        from PIL import Image
        gorseller, dosyalar, gosterim = [], [], []
        for e in ekler[:10]:
            if e.get("tur") == "gorsel":
                ham = base64.b64decode(str(e.get("base64", "")).split(",")[-1])
                img = Image.open(io.BytesIO(ham)).convert("RGB")
                img.thumbnail((1600, 1600))
                tampon = io.BytesIO()
                img.save(tampon, format="JPEG", quality=85)
                gorseller.append(base64.b64encode(tampon.getvalue()).decode())
                img.thumbnail((240, 240))
                kucuk = io.BytesIO()
                img.save(kucuk, format="JPEG", quality=70)
                gosterim.append({"tur": "gorsel", "ad": e.get("ad") or "görsel",
                                 "onizleme": base64.b64encode(kucuk.getvalue()).decode()})
            else:
                yol = e.get("yol")
                if not yol:
                    klasor = ayarlar.VERI / "ekler" / self._sohbet["id"]
                    klasor.mkdir(parents=True, exist_ok=True)
                    ad = re.sub(r'[\\/:*?"<>|]', "_", e.get("ad") or "dosya")
                    hedef = klasor / ad
                    n = 1
                    while hedef.exists():
                        hedef = klasor / f"{hedef.stem}_{n}{hedef.suffix}"
                        n += 1
                    hedef.write_bytes(base64.b64decode(str(e.get("base64", "")).split(",")[-1]))
                    yol = str(hedef)
                dosyalar.append(yol)
                gosterim.append({"tur": "dosya", "ad": e.get("ad") or Path(yol).name})
        if gorseller:
            model = self._ayar["model"]
            yetenek = self._yetenek_onbellek.get(model) or self._ollama.yetenekler(model)
            if yetenek and "vision" not in yetenek:
                raise ValueError(f"{model} görsel okuyamıyor. Görsel için qwen3.5:9b, qwen3.5:4b ya da gemma4 seç "
                                 "(model seçicide 'görsel' yazanlar).")
        if dosyalar:
            self._sohbet.setdefault("_ekli", []).extend(dosyalar)
            metin = (metin + "\n\n" if metin else "") + "[Ekli dosyalar: " + "; ".join(dosyalar) + "]"
        mesaj = {"role": "user", "content": metin or "Bu görsele bak."}
        if gorseller:
            mesaj["images"] = gorseller
        if gosterim:
            mesaj["_ekler"] = gosterim
        return mesaj

    def dosya_sec(self) -> list[dict]:
        """📎 düğmesi: Windows dosya penceresi (çoklu seçim). Görsellere küçük önizleme eklenir."""
        import base64
        tur = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        secim = self._pencere.create_file_dialog(tur, allow_multiple=True) or []
        sonuc = []
        for yol in list(secim)[:10]:
            p = Path(yol)
            if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
                sonuc.append({"tur": "gorsel", "ad": p.name, "base64": base64.b64encode(p.read_bytes()).decode()})
            else:
                sonuc.append({"tur": "dosya", "ad": p.name, "yol": str(p)})
        return sonuc

    def _calistir(self):
        model = self._ayar["model"]
        if model not in self._yetenek_onbellek:
            self._yetenek_onbellek[model] = self._ollama.yetenekler(model)
        yetenek = self._yetenek_onbellek[model]
        ayar = dict(self._ayar)
        ayar["_ekli"] = set(self._sohbet.get("_ekli", []))   # kullanıcının eklediği dosyalar: onaysız okunur
        ayar["_ara_mesaj"] = self._ara_mesaj_al              # çalışma sırasında gelen mesajlar
        if ayar["vram_oto"] and model in self._sigan_baglam:
            ayar["_baglam_siniri"] = self._sigan_baglam[model]
        if yetenek and "tools" not in yetenek and ayar["araclar"]:
            ayar["araclar"] = False
            self._gonder({"tip": "bilgi", "metin": f"{model} araç desteklemiyor; bu cevap araçsız."})
        if ayar["mod"] == "coklu" and not ayar["araclar"]:
            ayar["mod"] = "ajan"
            self._gonder({"tip": "bilgi", "metin": "Çoklu ajan araç ister; araçlar kapalı olduğu için tek ajanla çalışıldı."})
        sinif = coklu.CokluAjan if ayar["mod"] == "coklu" else ajan_mod.Ajan
        a = sinif(self._ollama, ayar, self._gonder, self._onay_bekle, self._iptal, gorsel="vision" in yetenek)
        try:
            ozet = a.calistir(self._sohbet["mesajlar"])
            self._gonder({"tip": "bitti", "ozet": ozet})
        except Durduruldu:
            self._sohbet["mesajlar"].append({"role": "assistant", "content": "*(durduruldu)*"})
            self._gonder({"tip": "bitti", "durduruldu": True})
        except ModelHatasi as e:
            self._gonder({"tip": "hata", "metin": str(e)})
        except Exception as e:
            self._gonder({"tip": "hata", "metin": f"{type(e).__name__}: {e}"})
        finally:
            self._onaylar.clear()
            self._onay_adlari.clear()
            try:
                sohbetler.kaydet(self._sohbet)
            except OSError:
                pass
            self._gonder({"tip": "sohbetler", "liste": sohbetler.liste(), "aktif": self._sohbet["id"]})
            with self._bekleyen_kilit:   # iş bitti ama sırada mesaj var: yeni tur olarak hemen başlat
                sirada, self._bekleyen = self._bekleyen, []
                self._calisiyor = bool(sirada)
            if sirada:
                birlesik = {"role": "user", "content": "\n\n".join(m["content"] for m in sirada)}
                gorseller = [g for m in sirada for g in m.get("images", [])]
                ekler = [e for m in sirada for e in m.get("_ekler", [])]
                if gorseller:
                    birlesik["images"] = gorseller
                if ekler:
                    birlesik["_ekler"] = ekler
                self._gonder({"tip": "yeni_tur"})
                self._baslat(birlesik)
            else:
                threading.Thread(target=self._vram_uyarla, args=(model,), daemon=True).start()

    def durdur(self):
        self._iptal.set()

    def _onay_bekle(self, aid: str, ad: str, ozet: str) -> bool:
        if ad in self._izinli:
            return True
        ev, sonuc = threading.Event(), [False]
        self._onaylar[aid] = (ev, sonuc)
        self._onay_adlari[aid] = ad
        self._gonder({"tip": "onay", "id": aid, "ad": ad, "ozet": ozet})
        while not ev.wait(0.2):
            if self._iptal.is_set():
                return False
        return sonuc[0]

    def onay_cevap(self, aid: str, kabul: bool, hep: bool = False):
        bekleyen = self._onaylar.pop(aid, None)
        ad = self._onay_adlari.pop(aid, "")
        if bekleyen is None:
            return   # bitmiş ya da durdurulmuş turdan kalan düğme: hiçbir şeyi onaylamaz
        if kabul and hep and ad:
            self._izinli.add(ad)
        ev, sonuc = bekleyen
        sonuc[0] = bool(kabul)
        ev.set()

    # ——— model yönetimi ———
    def model_indir(self, ad: str) -> dict:
        ad = (ad or "").strip()
        if not ad:
            return {"hata": "Model adı boş"}
        self._indirme_iptal.clear()

        def is_():
            try:
                self._ollama.indir(ad, lambda v: self._gonder({"tip": "indirme", "ad": ad, **v}), self._indirme_iptal)
                self._gonder({"tip": "indirme_bitti", "ad": ad})
            except Durduruldu:
                self._gonder({"tip": "indirme_bitti", "ad": ad, "hata": "İptal edildi"})
            except Exception as e:
                self._gonder({"tip": "indirme_bitti", "ad": ad, "hata": str(e)})

        threading.Thread(target=is_, daemon=True).start()
        return {"tamam": True}

    def indirme_iptal(self):
        self._indirme_iptal.set()

    def model_sil(self, ad: str) -> dict:
        try:
            self._ollama.sil(ad)
        except Exception as e:
            return {"hata": str(e)}
        return self.modeller()

    # ——— bellek ———
    def bellek_listesi(self) -> list[dict]:
        return bellek.kayitlar()

    def bellek_sil(self, no: int) -> list[dict]:
        bellek.sil(no)
        return bellek.kayitlar()

    def bellek_ekle(self, bilgi: str) -> list[dict]:
        bellek.kaydet(bilgi)
        return bellek.kayitlar()

    def bellegi_bosalt(self):
        """Modeli VRAM/RAM'den hemen çıkarır (bir sonraki mesajda yeniden yüklenir)."""
        if not self._calisiyor:
            self._ollama.bosalt()

    def izinleri_sifirla(self):
        self._izinli.clear()

    # ——— sistem paneli ———
    def sistem(self) -> dict:
        return {**sistem.olcum(self._ayar["ollama_adresi"]), "izinli": sorted(self._izinli),
                "sigan_baglam": self._sigan_baglam.get(self._ayar["model"])}

    def tam_ekran(self, ac: bool):
        """OLED modunda pencere tam ekran: görev çubuğu ve pencere başlığı (sabit öğeler) da kaybolur.
        pywebview'in toggle_fullscreen'i yüksek DPI'da pencereyi bozuyordu; tam_ekran.py Windows'un kendisiyle yapar."""
        if self._pencere:
            self._tam.ayarla(tam_ekran_mod.pencere_bul(self._pencere.title), bool(ac))

    # ——— diğer ———
    def disari_ac(self, adres: str):
        if str(adres).startswith(("http://", "https://")):
            webbrowser.open(adres)

    def sensor_kur(self) -> dict:
        """İşlemci sıcaklığı görevini bir kez kurar (Windows yönetici onayı ister)."""
        return {"tamam": sensor.kur(), "durum": sensor.durum()}

    def _kapaniyor(self):
        self._iptal.set()
        sensor.durdur()
        self._ollama.kapat()


def _dpi_farkinda():
    """Windows yüksek DPI'da pencereyi bitmap olarak büyütmesin (bulanık görüntü); her monitörde keskin çizim."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # PROCESS_PER_MONITOR_DPI_AWARE
    except (AttributeError, OSError):
        pass


def _pencere_boyutu() -> tuple[int, int, int, int]:
    """Görev çubuğu hariç çalışma alanının ~%86'sı, ortalanmış; (genişlik, yükseklik, x, y) mantıksal pikselde.

    pywebview boyutu ölçekli (mantıksal) birim alır; çalışma alanı DPI farkında süreçte fiziksel pikseldir.
    Eskiden fiziksel boyuttan hesaplanıyordu: %150 ölçekli 2560x1600 ekranda pencere ekrandan taşıyordu.
    """
    try:
        import ctypes
        from ctypes import wintypes
        alan = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(alan), 0)   # SPI_GETWORKAREA
        olcek = ctypes.windll.user32.GetDpiForSystem() / 96
        g, y = (alan.right - alan.left) / olcek, (alan.bottom - alan.top) / olcek
        gen, yuk = int(max(900, min(1680, g * 0.86))), int(max(600, min(1080, y * 0.88)))
        return gen, yuk, int(alan.left / olcek + (g - gen) / 2), int(alan.top / olcek + (y - yuk) / 2)
    except (AttributeError, OSError, ZeroDivisionError):
        return 1320, 880, None, None


def main():
    _dpi_farkinda()
    api = Api()
    genislik, yukseklik, x, y = _pencere_boyutu()
    pencere = webview.create_window(ayarlar.AD, str(ARAYUZ), js_api=api, width=genislik, height=yukseklik, x=x, y=y,
                                    min_size=(900, 600), background_color="#000000", text_select=True)
    api._pencere = pencere
    pencere.events.closed += api._kapaniyor
    webview.start(debug=False, icon=str(SIMGE) if SIMGE.exists() else None)


if __name__ == "__main__":
    main()
