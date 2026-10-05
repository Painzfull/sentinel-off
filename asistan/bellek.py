"""Uzun süreli bellek: sohbetler arası hatırlanan kısa bilgiler (veri/bellek.json).

Küçük modeller arama aracını unutabildiği için kayıtlar her sohbette sistem istemine doğrudan eklenir.
"""
import json
import threading
from datetime import datetime

from asistan import ayarlar

AZAMI_KAYIT = 60
_kilit = threading.Lock()


def kayitlar() -> list[dict]:
    try:
        return json.loads(ayarlar.BELLEK_DOSYASI.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def _yaz(liste: list[dict]):
    ayarlar.VERI.mkdir(exist_ok=True)
    ayarlar.BELLEK_DOSYASI.write_text(json.dumps(liste, ensure_ascii=False, indent=2), encoding="utf-8")


def kaydet(bilgi: str) -> dict:
    bilgi = " ".join(bilgi.split())
    if not bilgi:
        return {"hata": "Boş bilgi kaydedilemez."}
    with _kilit:
        liste = kayitlar()
        if any(k["bilgi"].lower() == bilgi.lower() for k in liste):
            return {"zaten_kayitli": bilgi}
        liste.append({"bilgi": bilgi[:400], "tarih": datetime.now().strftime("%Y-%m-%d %H:%M")})
        _yaz(liste[-AZAMI_KAYIT:])
    return {"bellege_kaydedildi": bilgi, "no": min(len(liste), AZAMI_KAYIT)}


def sil(no: int) -> dict:
    with _kilit:
        liste = kayitlar()
        if not 1 <= int(no) <= len(liste):
            return {"hata": f"{no} numaralı kayıt yok (1-{len(liste)})."}
        silinen = liste.pop(int(no) - 1)
        _yaz(liste)
    return {"silindi": silinen["bilgi"]}


def istem_metni() -> str:
    liste = kayitlar()
    if not liste:
        return "(henüz kayıt yok)"
    return "\n".join(f"{i}. {k['bilgi']}" for i, k in enumerate(liste, 1))
