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


def olcum(ollama_adresi: str) -> dict:
    ram = psutil.virtual_memory()
    return {"cpu": psutil.cpu_percent(interval=None), "ram_gb": round(ram.used / 2**30, 1),
            "ram_toplam_gb": round(ram.total / 2**30, 1), "gpu": _gpu(), "modeller": _modeller(ollama_adresi),
            "cpu_sicaklik": _cpu_sicaklik["deger"], "cpu_sicaklik_destek": _cpu_sicaklik["destek"]}
