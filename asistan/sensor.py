"""İşlemci sıcaklığı ve gücü: LibreHardwareMonitor + PawnIO sürücüsü (yönetici yetkisi gerekir).

Windows işlemci sıcaklığını sürücüsüz vermez. Bir kerelik kurulumda (UAC) "SENTINEL Sensor" zamanlanmış görevi
en yüksek yetkiyle kaydedilir; sonra SENTINEL açılışta görevi onaysız başlatır (schtasks /run), kapanışta durdurur.
Görev olcum/sensor_kaydedici.ps1'i çalıştırır: son okuma veri/sensor_son.json'a saniyede bir yazılır (üzerine).
"""
import json
import subprocess
import tempfile
import time
from pathlib import Path

from asistan import ayarlar

GOREV = "SENTINEL Sensor"
BETIK = ayarlar.KOK / "olcum" / "sensor_kaydedici.ps1"
LHM = ayarlar.KOK / "olcum" / "lhm" / "LibreHardwareMonitorLib.dll"
SON = ayarlar.VERI / "sensor_son.json"
DUR = ayarlar.VERI / "sensor.dur"
_GIZLI = subprocess.CREATE_NO_WINDOW


def _schtasks(*arg) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *arg], capture_output=True, text=True, timeout=15, creationflags=_GIZLI)


def durum() -> str:
    """yok (LibreHardwareMonitor ya da PawnIO yok) | kurulu_degil | kurulu | calisiyor"""
    if not (LHM.exists() and BETIK.exists()):
        return "yok"
    if son() is not None:
        return "calisiyor"
    try:
        return "kurulu" if _schtasks("/query", "/tn", GOREV).returncode == 0 else "kurulu_degil"
    except (subprocess.SubprocessError, OSError):
        return "kurulu_degil"


def baslat() -> bool:
    DUR.unlink(missing_ok=True)
    try:
        return _schtasks("/run", "/tn", GOREV).returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False


def durdur():
    try:
        ayarlar.VERI.mkdir(exist_ok=True)
        DUR.touch()
    except OSError:
        pass


def kur() -> bool:
    """Görevi yönetici yetkisiyle kaydeder (UAC penceresi çıkar) ve başlatır."""
    ayarlar.VERI.mkdir(exist_ok=True)
    arguman = (f'-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{BETIK}" '
               f'-Son "{SON}" -Dur "{DUR}"')
    betik = (
        f"$a = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '{arguman}'\n"
        "$p = New-ScheduledTaskPrincipal -UserId \"$env:USERDOMAIN\\$env:USERNAME\" -LogonType Interactive -RunLevel Highest\n"
        "$s = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries "
        "-DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew\n"
        f"Register-ScheduledTask -TaskName '{GOREV}' -Action $a -Principal $p -Settings $s -Force | Out-Null\n")
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as f:
        f.write(betik)
        yol = f.name
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
                        f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"{yol}\"'"],
                       capture_output=True, timeout=180, creationflags=_GIZLI)
    except (subprocess.SubprocessError, OSError):
        return False
    finally:
        Path(yol).unlink(missing_ok=True)
    return durum() != "kurulu_degil" and baslat()


def son() -> dict | None:
    """Son okuma (5 sn'den eskiyse None): paket sıcaklığı, çekirdeklerin en sıcağı, paket gücü."""
    try:
        if time.time() - SON.stat().st_mtime > 5:
            return None
        d = json.loads(SON.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return {"paket_c": d.get("Cpu|Temperature|CPU Package"), "cekirdek_enb_c": d.get("Cpu|Temperature|Core Max"),
            "paket_w": d.get("Cpu|Power|CPU Package")}
