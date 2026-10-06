"""Sistem kullanımı: CPU, RAM (psutil), ekran kartı (nvidia-smi), yüklü model (Ollama /api/ps), sıcaklıklar.

İşlemci sıcaklığı Windows'ta yönetici izni olmadan yalnızca ACPI ısı bölgesi sayacından okunabilir;
birçok dizüstünün donanım yazılımı bunu vermez. O zaman None döner ve arayüz nedenini yazar.
"""
import shutil
import subprocess
import threading
import time

import psutil
import requests

_NVIDIA = shutil.which("nvidia-smi")
_gpu_onbellek: tuple[float, dict] = (0.0, {})


def _gpu() -> dict:
    """nvidia-smi her çağrıda ~100 ms sürer; 1 sn önbellek."""
    global _gpu_onbellek
    if not _NVIDIA:
        return {}
    if time.monotonic() - _gpu_onbellek[0] < 1.0:
        return _gpu_onbellek[1]
    try:
        r = subprocess.run([_NVIDIA, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        ad, kul, vram, vram_top, sic, guc = [x.strip() for x in r.stdout.splitlines()[0].split(",")]
        sonuc = {"ad": ad.replace("NVIDIA GeForce ", ""), "kullanim": float(kul), "vram_gb": float(vram) / 1024,
                 "vram_toplam_gb": float(vram_top) / 1024, "sicaklik": float(sic),
                 "guc_w": float(guc) if guc.replace(".", "").isdigit() else None}
    except (subprocess.SubprocessError, ValueError, IndexError, OSError):
        sonuc = {}
    _gpu_onbellek = (time.monotonic(), sonuc)
    return sonuc


_cpu_sicaklik: dict = {"deger": None, "destek": None}   # destek: None (bilinmiyor) | True | False


def _cpu_sicaklik_oku():
    komut = ("Get-CimInstance Win32_PerfFormattedData_Counters_ThermalZoneInformation | "
             "ForEach-Object { $_.HighPrecisionTemperature }")
    while True:
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, text=True,
                               timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            degerler = [int(x) / 10 - 273.15 for x in r.stdout.split() if x.strip().isdigit() and int(x) > 0]
            degerler = [d for d in degerler if 5 < d < 120]
        except (subprocess.SubprocessError, OSError, ValueError):
            degerler = []
        if not degerler and _cpu_sicaklik["destek"] is None:
            _cpu_sicaklik["destek"] = False
            return   # bu bilgisayar vermiyor; tekrar deneme
        _cpu_sicaklik.update(deger=round(max(degerler), 1) if degerler else None, destek=True)
        time.sleep(5)


threading.Thread(target=_cpu_sicaklik_oku, daemon=True).start()


def _modeller(adres: str) -> list[dict]:
    try:
        r = requests.get(f"{adres}/api/ps", timeout=1.5)
        sonuc = []
        for m in r.json().get("models", []):
            boyut, vram = m.get("size", 0), m.get("size_vram", 0)
            sonuc.append({"ad": m["name"], "boyut_gb": round(boyut / 1e9, 1), "gpu_yuzde": round(100 * vram / boyut) if boyut else 0,
                          "baglam": m.get("context_length"), "vram_gb": round(vram / 2**30, 2),
                          "ram_gb": round(max(0, boyut - vram) / 2**30, 2)})
        return sonuc
    except (requests.RequestException, ValueError):
        return []


def donanim() -> dict:
    """Model seçicideki uygunluk etiketi için: ekran kartı adı, VRAM ve RAM (GiB)."""
    g = _gpu()
    return {"gpu": g.get("ad"), "vram_gib": round(g["vram_toplam_gb"], 1) if g.get("vram_toplam_gb") else None,
            "ram_gib": round(psutil.virtual_memory().total / 2**30, 1)}


# Uygunluk TAHMİNİ (ölçülmemiş modeller için), 6 Ekim ölçümleriyle kalibre (DONANIM_ANALIZI.md, 8 GB kart, 8K bağlam):
# yüklenen boyut / dosya boyutu: qwen3.5:4b 0,98 · qwen3.5:9b 0,95 · gpt-oss:20b 1,02 · gemma4:12b-qat 1,15 ·
# gemma4:e4b-qat 0,50 (katman gömmeleri kartta tutulmuyor). Dosya boyutu tek başına iyi bir öngörücü değil; temkinli
# taraf seçildi (1,15). Modele kalan VRAM ölçümlerde 5,1–5,7 GiB (8,0 − 1,2 diğer − ~1,4 CUDA/hesap tamponu).
# Ölçülmüş modelde etiket ölçümden gelir (uygunluk_olculen).
DIGER_VRAM = 1.2      # GiB: Windows ve açık uygulamalar
CUDA_PAYI = 1.4       # GiB: CUDA bağlamı ve hesap tamponları (8K bağlam)


def _ram_yazi(gib: float) -> str:
    return f"{gib:.1f}".replace(".", ",")


def uygunluk_olculen(o: dict) -> dict:
    """Bu bilgisayarda ölçülmüş GPU payı ve RAM'e taşan boyuttan etiket (görsel kodlayıcı ≤1 GiB RAM'de sayılmaz)."""
    pay, ram = o.get("gpu_pay") or 0, o.get("ram_gib") or 0
    if pay >= 99:
        return {"seviye": "tam", "etiket": "Tamamen ekran kartında", "gpu_pay": pay, "kaynak": "olcum"}
    if ram <= 1.0:
        return {"seviye": "tam", "etiket": "Ekran kartında (görsel kodlayıcı RAM'de)", "gpu_pay": pay, "kaynak": "olcum"}
    seviye = "cogu" if pay >= 80 else "kismen"
    return {"seviye": seviye, "etiket": f"%{pay} ekran kartında, {_ram_yazi(ram)} GB RAM'de" +
            (": işlemci çalışır" if seviye == "kismen" else ""), "gpu_pay": pay, "kaynak": "olcum"}


def uygunluk(boyut_gb: float, d: dict, gorsel: bool = False) -> dict:
    """Model bu bilgisayarda nerede çalışır (tahmin)? seviye: tam | cogu | kismen | sigmaz | cpu."""
    yuklu = boyut_gb * 1e9 / 2**30 * 1.15
    metin = yuklu - (min(1.2, yuklu * 0.12) if gorsel else 0)
    if not d.get("vram_gib"):
        return {"seviye": "cpu", "etiket": "Ekran kartı algılanmadı: işlemcide çalışır", "gpu_pay": 0, "kaynak": "tahmin"}
    kalan = max(0.0, d["vram_gib"] - DIGER_VRAM - CUDA_PAYI)
    pay = min(1.0, kalan / metin) if metin else 1.0
    ram_gerek = max(0.0, yuklu - kalan)
    if ram_gerek > d["ram_gib"] - 8:
        sonuc = {"seviye": "sigmaz", "etiket": "Bu bilgisayara sığmaz (RAM yetmez)"}
    elif pay >= 0.99:
        sonuc = {"seviye": "tam", "etiket": "Tamamen ekran kartında"}
    elif pay >= 0.8:
        sonuc = {"seviye": "cogu", "etiket": f"%{pay * 100:.0f} ekran kartında"}
    else:
        sonuc = {"seviye": "kismen", "etiket": f"%{pay * 100:.0f} ekran kartında, {_ram_yazi(ram_gerek)} GB RAM'de: işlemci çalışır"}
    return {**sonuc, "gpu_pay": round(pay * 100), "kaynak": "tahmin"}


def olculen(model: str, is_parcacigi: int) -> dict | None:
    """Bu bilgisayarda olcum/model_olc.py ile ölçülmüş değerler (yerleşimi Ollama yapmış, hatasız). Tercih sırası:
    uygulamanın iş parçacığı ayarıyla aynı > KMP_BLOCKTIME=0 ile ölçülmüş (SENTINEL böyle çalışır) > en yeni."""
    from asistan import ayarlar
    import json
    istenen = str(is_parcacigi) if is_parcacigi else "oto"
    en_iyi, en_iyi_puan = None, None
    for f in sorted((ayarlar.KOK / "olcum" / "sonuclar").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("model") != model:
            continue
        kmp = "KMP_BLOCKTIME=0" in d.get("ortam", [])
        for s in d.get("sonuclar", []):
            if s.get("katman_yuzde") != "oto" or "hata" in s or s.get("isi_korumasi"):
                continue
            puan = (str(s.get("num_thread")) == istenen, kmp, s.get("sure_sn", 0) >= 60)
            if en_iyi_puan is None or puan >= en_iyi_puan:
                en_iyi_puan = puan
                en_iyi = {"tok_s": s["uretim_tok_sn"], "cpu_w": s.get("cpu_paket_w_ort"), "gpu_w": s.get("gpu_w_ort"),
                          "cpu_c": s.get("cpu_c_enb"), "j_token": s.get("joule_token"), "sure_sn": s.get("sure_sn"),
                          "gpu_pay": s.get("gpu_payi_yuzde"), "ram_gib": s.get("ram_gib"),
                          "tarih": d.get("tarih", "")[:10]}
    return en_iyi


def olcum(ollama_adresi: str) -> dict:
    from asistan import sensor
    ram = psutil.virtual_memory()
    s = sensor.son()   # LibreHardwareMonitor görevi çalışıyorsa işlemci sıcaklığı ve gücü oradan
    return {"cpu": psutil.cpu_percent(interval=None), "ram_gb": round(ram.used / 2**30, 1),
            "ram_toplam_gb": round(ram.total / 2**30, 1), "gpu": _gpu(), "modeller": _modeller(ollama_adresi),
            "cpu_sicaklik": s["paket_c"] if s else _cpu_sicaklik["deger"],
            "cpu_sicaklik_destek": True if s else _cpu_sicaklik["destek"],
            "cpu_cekirdek_enb_c": s and s["cekirdek_enb_c"], "cpu_w": s and s["paket_w"],
            "sensor": "calisiyor" if s else _sensor_durum()}


_sensor_onbellek: tuple[float, str] = (0.0, "")


def _sensor_durum() -> str:
    """schtasks sorgusu ~100 ms: 10 sn önbellek (panel saniyede bir sorar)."""
    global _sensor_onbellek
    from asistan import sensor
    if time.monotonic() - _sensor_onbellek[0] > 10:
        _sensor_onbellek = (time.monotonic(), sensor.durum())
    return _sensor_onbellek[1]
