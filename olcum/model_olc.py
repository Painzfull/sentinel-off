"""Model ölçümü: hız, güç, sıcaklık, bellek. Her yapılandırma için sürekli üretim + 1 sn'lik örnekleme.

Kullanım (YerelAsistan klasöründe, SENTINEL kapalıyken):
    .venv\\Scripts\\python.exe -m olcum.model_olc qwen3.5:9b
    .venv\\Scripts\\python.exe -m olcum.model_olc qwen3.5:9b --katman oto,100,75,50,25,0 --sure 40

--katman: ekran kartına konan katman yüzdesi ("oto" = Ollama karar verir). RAM'e taşmanın etkisini ölçmek için.
Ölçülenler: üretim ve istem token/sn (Ollama'nın kendi süreleri), GPU kullanımı/güç/sıcaklık/saat/kısma nedeni
(nvidia-smi), işlemci paket ve çekirdek gücü (Intel RAPL, Windows Enerji Ölçer), işlemci kullanımı, RAM,
modelin ekran kartındaki payı (/api/ps). Enerji/token = (GPU + CPU paket gücü) / token/sn.
İşlemci sıcaklığı Windows'ta yönetici sürücüsü olmadan okunamıyor; ısının kaynağı olan güç ölçülüyor.
Sonuç: olcum/sonuclar/<tarih>_<model>.json (özet + tüm örnekler).
"""
import argparse
import ctypes
import json
import shutil
import statistics as ist
import subprocess
import threading
import time
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

import psutil
import requests

from asistan import ayarlar, sensor
from asistan.llm import Ollama

SONUC = Path(__file__).resolve().parent / "sonuclar"
NVIDIA = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"
ISTEMLER = [
    "Türkiye'nin coğrafi bölgelerini ve her birinin iklim özelliklerini ayrıntılı anlat.",
    "Python'da bir CSV dosyasını okuyup sayısal sütunların ortalamasını hesaplayan, hataları yakalayan bir fonksiyon yaz ve açıkla.",
    "Lenfoma tedavisinde PET/BT'nin rolünü bir tıp öğrencisine anlatır gibi açıkla.",
]
CIKTI_TOKEN = 256


# ——— Windows performans sayaçları (İngilizce adla; Türkçe Windows'ta da çalışır) ———
class _Deger(ctypes.Structure):
    _fields_ = [("durum", wintypes.DWORD), ("deger", ctypes.c_double)]


class Sayaclar:
    YOLLAR = {
        "cpu_paket_w": r"\Energy Meter(RAPL_Package0_PKG)\Power",      # mW
        "cpu_cekirdek_w": r"\Energy Meter(RAPL_Package0_PP0)\Power",   # mW
        "cpu_performans_yuzde": r"\Processor Information(_Total)\% Processor Performance",
        "cpu_sinir_yuzde": r"\Processor Information(_Total)\% Performance Limit",
    }

    def __init__(self):
        self.pdh = ctypes.WinDLL("pdh")
        self.sorgu = wintypes.HANDLE()
        self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.sorgu))
        self.tut = {}
        for ad, yol in self.YOLLAR.items():
            h = wintypes.HANDLE()
            if self.pdh.PdhAddEnglishCounterW(self.sorgu, yol, 0, ctypes.byref(h)) == 0:
                self.tut[ad] = h
        self.pdh.PdhCollectQueryData(self.sorgu)

    def oku(self) -> dict:
        self.pdh.PdhCollectQueryData(self.sorgu)
        sonuc = {}
        for ad, h in self.tut.items():
            d = _Deger()
            if self.pdh.PdhGetFormattedCounterValue(h, 0x200, None, ctypes.byref(d)) == 0:
                sonuc[ad] = d.deger / 1000 if ad.endswith("_w") else d.deger
        return sonuc


def gpu_oku() -> dict:
    alan = "utilization.gpu,memory.used,temperature.gpu,power.draw,clocks.gr,clocks.mem,clocks_event_reasons.active"
    try:
        r = subprocess.run([NVIDIA, f"--query-gpu={alan}", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW)
        k, m, s, g, c, cm, neden = [x.strip() for x in r.stdout.strip().split(",")]
        return {"gpu_yuzde": float(k), "vram_mib": float(m), "gpu_c": float(s), "gpu_w": float(g),
                "gpu_mhz": float(c), "bellek_mhz": float(cm), "gpu_kisma": neden}
    except (subprocess.SubprocessError, ValueError, OSError):
        return {}


SENSOR = SONUC / "sensor.jsonl"   # sensor_kaydedici.ps1 (yönetici + PawnIO) çıktısı


def sensor_oku() -> dict:
    """İşlemci sıcaklığı: elle başlatılan geçmiş kaydedicisinin (sensor.jsonl) son satırı; yoksa SENTINEL Sensor
    görevinin son okuması (veri/sensor_son.json, onaysız başlar). 3 sn'den eskiyse yok sayılır."""
    son = {}
    try:
        with open(SENSOR, "rb") as f:
            f.seek(max(0, f.seek(0, 2) - 8192))
            son = json.loads(f.read().decode("utf-8", "ignore").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError):
        pass
    if time.time() - son.get("t", 0) > 3:
        try:
            son = json.loads(sensor.SON.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}
    if time.time() - son.get("t", 0) > 3:
        return {}
    al = {"cpu_c": "Cpu|Temperature|CPU Package", "cpu_c_cekirdek_enb": "Cpu|Temperature|Core Max",
          "cpu_mhz_p1": "Cpu|Clock|P-Core #1"}
    return {k: son[v] for k, v in al.items() if v in son}


class Ornekleyici(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.sayac, self.ornekler, self.dur = Sayaclar(), [], threading.Event()
        self.t0 = time.monotonic()
        psutil.cpu_percent(None)

    def run(self):
        while not self.dur.is_set():
            o = {"t": round(time.monotonic() - self.t0, 2), **gpu_oku(), **self.sayac.oku(), **sensor_oku(),
                 "cpu_yuzde": psutil.cpu_percent(None), "ram_gb": round(psutil.virtual_memory().used / 1e9, 2)}
            self.ornekler.append(o)
            self.dur.wait(1.0)

    def aralik(self, bas: float, bit: float) -> list[dict]:
        return [o for o in self.ornekler if bas <= o["t"] <= bit]

    def simdi(self) -> float:
        return time.monotonic() - self.t0


def _ort(liste, k):
    v = [o[k] for o in liste if k in o]
    return round(ist.mean(v), 1) if v else None


def _enb(liste, k):
    v = [o[k] for o in liste if k in o]
    return round(max(v), 1) if v else None


def katman_sayisi(ol: Ollama, model: str) -> int:
    bilgi = requests.post(f"{ol.adres}/api/show", json={"model": model}, timeout=30).json().get("model_info", {})
    blok = next((v for k, v in bilgi.items() if k.endswith(".block_count")), 0)
    return int(blok) + 1   # + çıkış katmanı (Ollama num_gpu sayımı)


def sogu(orn: Ornekleyici, taban: dict, en_cok: int = 120):
    """GPU sıcaklığı tabana +3 °C'ye ve işlemci paket gücü tabana +5 W'a inene kadar bekle (en çok en_cok sn)."""
    bas = time.monotonic()
    while time.monotonic() - bas < en_cok:
        time.sleep(3)
        son = orn.ornekler[-3:]
        cpu_c = _ort(son, "cpu_c")
        if son and _ort(son, "gpu_c") <= taban["gpu_c"] + 3 and (_ort(son, "cpu_paket_w") or 0) <= taban["cpu_paket_w"] + 5 \
                and (cpu_c is None or taban.get("cpu_c") is None or cpu_c <= taban["cpu_c"] + 5):
            return round(time.monotonic() - bas)
    return round(time.monotonic() - bas)


def sinirda(orn: Ornekleyici, cpu_sinir: float, gpu_sinir: float) -> str | None:
    """Son 3 örnekte işlemci ya da GPU sıcaklığı sınırdaysa nedeni döndürür (ısı koruması)."""
    son = orn.ornekler[-3:]
    if len(son) == 3 and all(o.get("cpu_c", 0) >= cpu_sinir for o in son):
        return f"işlemci {cpu_sinir:.0f} °C"
    if len(son) == 3 and all(o.get("gpu_c", 0) >= gpu_sinir for o in son):
        return f"GPU {gpu_sinir:.0f} °C"
    return None


def uret(ol: Ollama, orn: Ornekleyici, model: str, istem: str, secenek: dict, sinir: tuple) -> tuple[dict, str | None]:
    """Akışlı üretim; ısı sınırında bağlantı kesilir (Ollama üretimi durdurur). (istatistik, kesilme nedeni)"""
    ilk = token = 0
    with requests.post(f"{ol.adres}/api/generate", json={"model": model, "prompt": istem, "think": False, "stream": True,
                                                          "keep_alive": "5m", "options": secenek},
                       stream=True, timeout=900) as r:
        for satir in r.iter_lines():
            if not satir:
                continue
            p = json.loads(satir)
            if "error" in p:
                raise RuntimeError(p["error"])
            if p.get("done"):
                return p, None
            if p.get("response"):
                token += 1
                ilk = ilk or time.monotonic()
            neden = sinirda(orn, *sinir)
            if neden:
                gecen = time.monotonic() - ilk if ilk else 0
                return {"eval_count": token, "eval_duration": gecen * 1e9}, neden
    return {"eval_count": token, "eval_duration": (time.monotonic() - ilk) * 1e9 if ilk else 0}, "bağlantı koptu"


def olc(ol: Ollama, orn: Ornekleyici, model: str, num_gpu: int | None, num_thread: int | None, baglam: int, sure: int,
        sinir: tuple) -> dict:
    secenek = {"num_ctx": baglam, "temperature": 0, "seed": 1, "num_predict": CIKTI_TOKEN}
    if num_gpu is not None:
        secenek["num_gpu"] = num_gpu
    if num_thread is not None:
        secenek["num_thread"] = num_thread
    t_yuk = orn.simdi()
    r = requests.post(f"{ol.adres}/api/generate", json={"model": model, "prompt": "", "keep_alive": "5m",
                                                         "options": secenek}, timeout=600).json()
    yukleme_sn = round(r.get("load_duration", 0) / 1e9, 1)
    ps = next((m for m in requests.get(f"{ol.adres}/api/ps", timeout=5).json().get("models", []) if m["name"] == model), {})
    boyut, vram = ps.get("size", 0), ps.get("size_vram", 0)
    yukleme_ornek = orn.aralik(t_yuk, orn.simdi())

    bas, cagrilar, i, kesildi = orn.simdi(), [], 0, None
    while (orn.simdi() - bas < sure or not cagrilar) and not kesildi:
        y, kesildi = uret(ol, orn, model, ISTEMLER[i % len(ISTEMLER)], secenek, sinir)
        cagrilar.append(y)
        i += 1
    bit = orn.simdi()
    o = orn.aralik(bas, bit)
    sn = sum(c["eval_duration"] for c in cagrilar) / 1e9
    uretim = sum(c["eval_count"] for c in cagrilar) / sn if sn else 0
    istem = sum(c.get("prompt_eval_count", 0) for c in cagrilar) / max(1e-9, sum(c.get("prompt_eval_duration", 0) for c in cagrilar) / 1e9)
    gpu_w, cpu_w = _ort(o, "gpu_w") or 0, _ort(o, "cpu_paket_w") or 0
    return {
        "num_gpu": "oto" if num_gpu is None else num_gpu, "num_thread": num_thread or "oto",
        "isi_korumasi": f"{kesildi}: {round(bit - bas)} sn'de kesildi" if kesildi else None,
        "gpu_payi_yuzde": round(100 * vram / boyut) if boyut else None,
        "model_bellek_gib": round(boyut / 2**30, 2), "vram_gib": round(vram / 2**30, 2),
        "ram_gib": round((boyut - vram) / 2**30, 2), "yukleme_sn": yukleme_sn,
        "uretim_tok_sn": round(uretim, 1), "istem_tok_sn": round(istem, 1),
        "cagri": len(cagrilar), "uretilen_token": sum(c["eval_count"] for c in cagrilar), "sure_sn": round(bit - bas, 1),
        "gpu_yuzde_ort": _ort(o, "gpu_yuzde"), "gpu_w_ort": gpu_w, "gpu_w_enb": _enb(o, "gpu_w"),
        "gpu_c_bas": o[0].get("gpu_c") if o else None, "gpu_c_enb": _enb(o, "gpu_c"), "gpu_mhz_ort": _ort(o, "gpu_mhz"),
        "gpu_kisma": sorted({x.get("gpu_kisma") for x in o if x.get("gpu_kisma")}),
        "cpu_paket_w_ort": cpu_w, "cpu_paket_w_enb": _enb(o, "cpu_paket_w"), "cpu_cekirdek_w_ort": _ort(o, "cpu_cekirdek_w"),
        "cpu_c_bas": o[0].get("cpu_c") if o else None, "cpu_c_ort": _ort(o, "cpu_c"), "cpu_c_enb": _enb(o, "cpu_c"),
        "cpu_c_cekirdek_enb": _enb(o, "cpu_c_cekirdek_enb"),
        "cpu_yuzde_ort": _ort(o, "cpu_yuzde"), "cpu_performans_ort": _ort(o, "cpu_performans_yuzde"),
        "cpu_sinir_enaz": min((x["cpu_sinir_yuzde"] for x in o if "cpu_sinir_yuzde" in x), default=None),
        "ram_gb_enb": _enb(o, "ram_gb"), "vram_mib_enb": _enb(o, "vram_mib"),
        "yukleme_vram_mib_enb": _enb(yukleme_ornek, "vram_mib"),
        "toplam_w_ort": round(gpu_w + cpu_w, 1),
        "joule_token": round((gpu_w + cpu_w) / uretim, 2) if uretim else None,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--yap", default="oto",
                   help="virgülle yapılandırmalar: GPU katman yüzdesi[:t iş parçacığı], ör. oto,100,100:t4,100:t1,50")
    p.add_argument("--sure", type=int, default=40, help="her yapılandırmada sürekli üretim süresi (sn)")
    p.add_argument("--baglam", type=int, default=8192)
    p.add_argument("--kv", choices=["f16", "q8_0", "q4_0"], help="KV önbellek türü (Ollama yeniden başlatılır)")
    p.add_argument("--ortam", action="append", default=[],
                   help="Ollama/llama-server ortam değişkeni AD=DEĞER (ör. KMP_BLOCKTIME=0); --kv ile birlikte verilmeli")
    p.add_argument("--cpu-sinir", type=float, default=90, help="ısı koruması: işlemci °C (3 sn üst üste)")
    p.add_argument("--gpu-sinir", type=float, default=85, help="ısı koruması: GPU °C (3 sn üst üste)")
    a = p.parse_args()
    import os
    for ad, _, deger in (x.partition("=") for x in a.ortam):
        os.environ[ad] = deger   # Ollama.baslat os.environ'u kopyalar; Ollama da llama-server'a geçirir
    if a.ortam and not a.kv:
        raise SystemExit("--ortam için Ollama yeniden başlatılmalı: --kv de verin")
    if sensor.durum() == "kurulu":
        sensor.baslat()   # SENTINEL Sensor görevi (onaysız)
        time.sleep(4)
    if not sensor_oku():
        print("UYARI: sensör okunmuyor; işlemci sıcaklığı ve ısı koruması (işlemci) devre dışı", flush=True)

    ayar = ayarlar.yukle()
    ol = Ollama(ayar["ollama_adresi"], ayar["kv_onbellek"])
    biz_actik = not ol.calisiyor_mu()
    if a.kv:
        biz_actik = True
        if not ol.yeniden_baslat(a.kv):
            raise SystemExit("Ollama başlatılamadı")
    elif not ol.baslat():
        raise SystemExit("Ollama başlatılamadı")
    try:
        ol.bosalt()
        katman = katman_sayisi(ol, a.model)
        orn = Ornekleyici()
        orn.start()
        print(f"{a.model}: {katman} katman · bağlam {a.baglam} · KV {ol.kv} · yapılandırma başına {a.sure} sn · "
              f"ısı koruması işlemci {a.cpu_sinir:.0f} °C / GPU {a.gpu_sinir:.0f} °C", flush=True)
        time.sleep(12)
        taban_o = orn.ornekler[2:]
        taban = {"gpu_c": _ort(taban_o, "gpu_c"), "gpu_w": _ort(taban_o, "gpu_w"), "cpu_paket_w": _ort(taban_o, "cpu_paket_w"),
                 "cpu_c": _ort(taban_o, "cpu_c"),
                 "cpu_yuzde": _ort(taban_o, "cpu_yuzde"), "vram_mib": _ort(taban_o, "vram_mib"), "ram_gb": _ort(taban_o, "ram_gb")}
        print("boşta:", taban, flush=True)

        SONUC.mkdir(exist_ok=True)
        ek = "".join("_" + x.replace("=", "") for x in a.ortam)
        dosya = SONUC / f"{datetime.now():%Y%m%d_%H%M}_{a.model.replace(':', '_').replace('/', '_')}_{ol.kv}{ek}.json"
        sonuclar = []
        for y in a.yap.split(","):
            k, _, t = y.partition(":t")
            num_gpu = None if k == "oto" else round(katman * int(k) / 100)
            num_thread = int(t) if t else None
            try:
                s = olc(ol, orn, a.model, num_gpu, num_thread, a.baglam, a.sure, (a.cpu_sinir, a.gpu_sinir))
            except Exception as e:
                s = {"num_gpu": num_gpu, "num_thread": num_thread, "hata": str(e)}
            s["katman_yuzde"] = k
            sonuclar.append(s)
            print(json.dumps(s, ensure_ascii=False), flush=True)
            ol.bosalt()
            s["soguma_sn"] = sogu(orn, taban)
            # her yapılandırmadan sonra kaydet: ölçüm yarıda kesilse de veri kalır
            dosya.write_text(json.dumps({"model": a.model, "tarih": datetime.now().isoformat(timespec="seconds"),
                                         "katman": katman, "baglam": a.baglam, "kv": ol.kv, "sure_sn": a.sure,
                                         "ortam": a.ortam, "bosta": taban, "sonuclar": sonuclar, "ornekler": orn.ornekler},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
        orn.dur.set()
        print("kaydedildi:", dosya, flush=True)
    finally:
        ol.bosalt()
        if biz_actik:
            ol.kapat()


if __name__ == "__main__":
    main()
