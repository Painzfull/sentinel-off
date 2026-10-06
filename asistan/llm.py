"""Ollama istemcisi: sunucuyu başlatma, model listeleme/indirme/silme, akışlı sohbet (araç çağrılı).

Ollama'nın kendi API'si kullanılır (hazır SDK yok, istek `requests` ile):
  POST /api/chat  {"model", "messages", "tools", "stream": true, "think", "options": {"num_ctx"}}
  dönen satırlar: {"message": {"content", "thinking", "tool_calls"}, "done": false} ... {"done": true, "eval_count", ...}
"""
import json
import os
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

import psutil
import requests

from asistan import ayarlar


TUTMA = "30m"   # model son kullanımdan sonra 30 dk ekran kartında kalır (yeniden yükleme beklemesi olmaz)


class ModelHatasi(RuntimeError):
    pass


class Durduruldu(Exception):
    """Kullanıcı durdur düğmesine bastı."""


@dataclass
class AracCagrisi:
    ad: str
    argumanlar: dict


@dataclass
class Yanit:
    icerik: str = ""
    dusunce: str = ""
    arac_cagrilari: list[AracCagrisi] = field(default_factory=list)
    girdi_token: int = 0
    cikti_token: int = 0
    sure_sn: float = 0.0

    def asistan_mesaji(self) -> dict:
        mesaj = {"role": "assistant", "content": self.icerik}
        if self.arac_cagrilari:
            mesaj["tool_calls"] = [{"function": {"name": c.ad, "arguments": c.argumanlar}} for c in self.arac_cagrilari]
        return mesaj


class Ollama:
    def __init__(self, adres: str, kv: str = "q8_0"):
        self.adres = adres.rstrip("/")
        self.kv = kv if kv in ("f16", "q8_0", "q4_0") else "q8_0"
        self._surec: subprocess.Popen | None = None

    # ——— sunucu ———
    def calisiyor_mu(self) -> bool:
        try:
            return requests.get(f"{self.adres}/api/version", timeout=2).ok
        except requests.RequestException:
            return False

    def baslat(self) -> bool:
        """Taşınabilir ollama.exe'yi bu klasörün modeller/ dizinini kullanacak şekilde arka planda açar."""
        if self.calisiyor_mu():
            return True
        if not ayarlar.OLLAMA_EXE.exists():
            return False
        _artiklari_kapat()   # önceki çalıştırmadan asılı kalmış model süreci VRAM'i tutmasın
        ayarlar.MODELLER.mkdir(exist_ok=True)
        # flash attention + 8 bit KV önbelleği: bağlam belleği yarıya iner, model 8 GB karta daha çok sığar (daha hızlı)
        ortam = {**os.environ, "OLLAMA_MODELS": str(ayarlar.MODELLER), "OLLAMA_HOST": self.adres.split("//")[-1],
                 "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": self.kv}
        # Ollama'nın Windows CPU motoru OpenMP'li; ggml varsayılanı KMP_BLOCKTIME=200 ms: işçi iş parçacıkları her
        # token'da GPU'yu beklerken boşa döner (LITERATUR_TARAMASI.md). 6 Ekim A/B ölçümü (qwen3.5:9b, varsayılan
        # thread): 200 ms → 44,3 tok/s · işlemci 80 W · 43 sn'de 90 °C; 0 → 45,4 tok/s · 37 W · en çok 83 °C.
        ortam.setdefault("KMP_BLOCKTIME", "0")
        self._surec = subprocess.Popen([str(ayarlar.OLLAMA_EXE), "serve"], env=ortam,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(40):
            if self.calisiyor_mu():
                return True
            time.sleep(0.25)
        return False

    def kapat(self):
        """Ollama'yı ve modeli çalıştıran alt süreçlerini (llama-server) kapatır; VRAM boşalır."""
        if self._surec and self._surec.poll() is None:
            try:
                for c in psutil.Process(self._surec.pid).children(recursive=True):
                    c.kill()
            except psutil.Error:
                pass
            self._surec.kill()

    def yeniden_baslat(self, kv: str) -> bool:
        """KV önbellek türü yalnız sunucu açılırken okunur: bu klasörün Ollama'sını kapatıp yeni türle açar."""
        self.kv = kv if kv in ("f16", "q8_0", "q4_0") else "q8_0"
        self.kapat()
        _artiklari_kapat()
        for _ in range(20):
            if not self.calisiyor_mu():
                break
            time.sleep(0.25)
        return self.baslat()

    def isit(self, model: str, baglam: int, gpu: str = "otomatik", tutma: str = TUTMA, is_parcacigi: int = 0):
        """Modeli önceden belleğe yükler; ilk mesaj model yüklenmesini beklemez (seçenekler sohbetle aynı olmalı,
        yoksa Ollama modeli yeniden yükler)."""
        if tutma == "0":
            return
        try:
            requests.post(f"{self.adres}/api/generate", json={"model": model, "keep_alive": _tutma(tutma),
                                                               "options": _secenekler(baglam, gpu, is_parcacigi)},
                          timeout=120)
        except requests.RequestException:
            pass

    def bosalt(self):
        """Yüklü bütün modelleri bellekten çıkarır (VRAM/RAM hemen boşalır)."""
        try:
            for m in requests.get(f"{self.adres}/api/ps", timeout=3).json().get("models", []):
                requests.post(f"{self.adres}/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=30)
        except (requests.RequestException, ValueError):
            pass

    # ——— modeller ———
    def modeller(self) -> list[dict]:
        r = requests.get(f"{self.adres}/api/tags", timeout=5)
        r.raise_for_status()
        sonuc = []
        for m in r.json().get("models", []):
            if m.get("remote_host") or m["name"].endswith(("-cloud", ":cloud")):
                continue   # bulut modeli: yerelde çalışmaz, ücretli olabilir
            d = m.get("details", {})
            sonuc.append({"ad": m["name"], "boyut_gb": round(m.get("size", 0) / 1e9, 1),
                          "parametre": d.get("parameter_size", ""), "nicemleme": d.get("quantization_level", "")})
        return sorted(sonuc, key=lambda m: m["ad"])

    def yetenekler(self, model: str) -> list[str]:
        try:
            r = requests.post(f"{self.adres}/api/show", json={"model": model}, timeout=10)
            return r.json().get("capabilities", []) if r.ok else []
        except requests.RequestException:
            return []

    def indir(self, model: str, ilerleme: Callable[[dict], None], iptal: threading.Event):
        if model.endswith(("-cloud", ":cloud")):
            raise ModelHatasi("Bulut modelleri indirilemez; yalnızca yerel modeller kullanılır.")
        with requests.post(f"{self.adres}/api/pull", json={"model": model, "stream": True}, stream=True, timeout=30) as r:
            for satir in r.iter_lines():
                if iptal.is_set():
                    raise Durduruldu()
                if not satir:
                    continue
                v = json.loads(satir)
                if "error" in v:
                    raise ModelHatasi(v["error"])
                ilerleme({"durum": v.get("status", ""), "toplam": v.get("total", 0), "tamam": v.get("completed", 0)})

    def sil(self, model: str):
        requests.delete(f"{self.adres}/api/delete", json={"model": model}, timeout=30).raise_for_status()

    # ——— sohbet ———
    def sohbet(self, model: str, mesajlar: list[dict], araclar: list[dict] | None, dusunme: str, baglam: int,
               parca: Callable[[str, str], None], iptal: threading.Event, gpu: str = "otomatik",
               tutma: str = TUTMA, is_parcacigi: int = 0) -> Yanit:
        """Akışlı sohbet. parca(tur, metin): tur 'icerik' ya da 'dusunce'; arayüze canlı yazdırmak için.

        dusunme: 'kapali' | 'low' | 'medium' | 'high'. gpt-oss seviyeyi kullanır (kapatamaz, en az 'low');
        diğer modeller yalnızca açık/kapalı bilir.
        """
        govde = {"model": model, "messages": mesajlar, "stream": True, "keep_alive": _tutma(tutma),
                 "options": _secenekler(baglam, gpu, is_parcacigi)}
        if araclar:
            govde["tools"] = araclar
        if model.startswith("gpt-oss"):
            govde["think"] = "low" if dusunme == "kapali" else dusunme
        else:
            govde["think"] = dusunme != "kapali"
        t0 = time.perf_counter()
        y = Yanit()
        r = requests.post(f"{self.adres}/api/chat", json=govde, stream=True, timeout=(10, 600))
        if r.status_code == 400 and "think" in r.text and govde.get("think"):
            govde.pop("think")   # model düşünme desteklemiyor: düşünmesiz tekrar dene
            r = requests.post(f"{self.adres}/api/chat", json=govde, stream=True, timeout=(10, 600))
        if not r.ok:
            raise ModelHatasi(_hata_metni(r))
        with r:
            for satir in r.iter_lines():
                if iptal.is_set():
                    raise Durduruldu()
                if not satir:
                    continue
                v = json.loads(satir)
                if "error" in v:
                    raise ModelHatasi(v["error"])
                m = v.get("message", {})
                if m.get("thinking"):
                    y.dusunce += m["thinking"]
                    parca("dusunce", m["thinking"])
                if m.get("content"):
                    y.icerik += m["content"]
                    parca("icerik", m["content"])
                for c in m.get("tool_calls") or []:
                    f = c.get("function", {})
                    arg = f.get("arguments") or {}
                    if isinstance(arg, str):
                        try:
                            arg = json.loads(arg)
                        except json.JSONDecodeError:
                            arg = {"_ham": arg}
                    y.arac_cagrilari.append(AracCagrisi(f.get("name", ""), arg))
                if v.get("done"):
                    y.girdi_token, y.cikti_token = v.get("prompt_eval_count", 0), v.get("eval_count", 0)
        y.sure_sn = round(time.perf_counter() - t0, 2)
        return y


def _secenekler(baglam: int, gpu: str, is_parcacigi: int = 0) -> dict:
    """num_ctx + num_gpu (ekran kartına konan katman sayısı; 999 = hepsi, 0 = hiçbiri, yoksa Ollama karar verir)
    + num_thread. Model ekran kartındayken Ollama'nın varsayılan iş parçacıkları GPU'yu beklerken boşa döner:
    6 Ekim ölçümü (qwen3.5:9b, RTX 5070 Laptop): varsayılan 42,8 tok/s · işlemci 80 W; 4 iş parçacığı 42,4 tok/s ·
    46 W (3 dk sürekli: 46,8 tok/s · 49 W). Yalnız işlemci modunda sınırlanmaz (orada iş parçacığı = hız)."""
    s = {"num_ctx": baglam}
    if gpu == "gpu":
        s["num_gpu"] = 999
    elif gpu == "cpu":
        s["num_gpu"] = 0
    if is_parcacigi > 0 and gpu != "cpu":
        s["num_thread"] = is_parcacigi
    return s


def _tutma(tutma: str):
    return int(tutma) if tutma in ("0", "-1") else tutma


def _artiklari_kapat():
    """Bu klasördeki ollama/ altından çalışan, sahipsiz kalmış süreçleri kapatır."""
    klasor = str(ayarlar.OLLAMA_EXE.parent).lower()
    for p in psutil.process_iter(["exe"]):
        try:
            if (p.info["exe"] or "").lower().startswith(klasor):
                p.kill()
        except psutil.Error:
            pass


def _hata_metni(r: requests.Response) -> str:
    try:
        metin = r.json().get("error", r.text)
    except ValueError:
        metin = r.text
    if "does not support tools" in metin:
        return "Bu model araç kullanmayı desteklemiyor. Üstten araçları kapat ya da başka model seç."
    if "not found" in metin:
        return "Model bulunamadı. Ayarlar > Modeller'den indir."
    if "memory" in metin.lower():
        return f"Bellek yetmedi ({metin}). Ayarlardan bağlam uzunluğunu düşür ya da daha küçük model seç."
    return f"Ollama hatası (HTTP {r.status_code}): {metin}"
