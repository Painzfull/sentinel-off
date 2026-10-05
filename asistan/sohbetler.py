"""Sohbet kayıtları: her sohbet veri/sohbetler/<id>.json (başlık, model, mesajlar)."""
import json
import re
import time
import uuid
from datetime import datetime

from asistan import ayarlar


def _dosya(sid: str):
    if not re.fullmatch(r"[0-9a-f]{12}", sid):
        raise ValueError("Geçersiz sohbet kimliği")
    return ayarlar.SOHBETLER / f"{sid}.json"


def yeni() -> dict:
    return {"id": uuid.uuid4().hex[:12], "baslik": "Yeni sohbet", "olusturma": time.time(), "guncelleme": time.time(),
            "mesajlar": []}


def kaydet(s: dict):
    ayarlar.SOHBETLER.mkdir(parents=True, exist_ok=True)
    s["guncelleme"] = time.time()
    if s["baslik"] == "Yeni sohbet":
        ilk = next((m["content"] for m in s["mesajlar"] if m["role"] == "user" and not m.get("_gizli")), "")
        if ilk:
            s["baslik"] = (ilk[:48] + "…") if len(ilk) > 48 else ilk
    mesajlar = [{k: v for k, v in m.items() if k != "images"} for m in s["mesajlar"]]
    _dosya(s["id"]).write_text(json.dumps({**s, "mesajlar": mesajlar}, ensure_ascii=False, indent=1), encoding="utf-8")


def yukle(sid: str) -> dict:
    return json.loads(_dosya(sid).read_text(encoding="utf-8"))


def sil(sid: str):
    _dosya(sid).unlink(missing_ok=True)


def liste() -> list[dict]:
    if not ayarlar.SOHBETLER.exists():
        return []
    sonuc = []
    for p in ayarlar.SOHBETLER.glob("*.json"):
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
            sonuc.append({"id": s["id"], "baslik": s["baslik"], "guncelleme": s["guncelleme"],
                          "tarih": datetime.fromtimestamp(s["guncelleme"]).strftime("%d.%m %H:%M")})
        except (OSError, json.JSONDecodeError, KeyError):
            continue
    return sorted(sonuc, key=lambda s: -s["guncelleme"])
