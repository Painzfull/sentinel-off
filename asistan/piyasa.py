"""Canlı altın ve döviz fiyatları: Altınkaynak'ın sitesinin kullandığı açık veri (static.altinkaynak.com).

altinkaynak.com içeriği JavaScript ile bu adreslerden çeker; düz sayfa okuması boş döner. Burada doğrudan veri okunur.
Biçim: altın tutarları binlik ayırıcılı ("6.498" = 6.498 TL), döviz ondalık virgüllü ("49,051" = 49,051 TL).
"""
import requests

ADRES = {"altin": "https://static.altinkaynak.com/public/Gold", "doviz": "https://static.altinkaynak.com/public/Currency"}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140.0", "Referer": "https://www.altinkaynak.com/"}


def altin_doviz(tur: str = "hepsi", ara: str = "") -> dict:
    turler = ["altin", "doviz"] if tur not in ADRES else [tur]
    ara = (ara or "").strip().lower()
    satirlar, zaman = [], ""
    for t in turler:
        r = requests.get(ADRES[t], headers=UA, timeout=15)
        r.raise_for_status()
        for x in r.json():
            ad = (x.get("Aciklama") or "").strip()
            if ara and ara not in ad.lower() and ara not in (x.get("Kod") or "").lower():
                continue
            zaman = x.get("GuncellenmeZamani") or zaman
            satirlar.append({"tur": t, "ad": ad, "kod": x.get("Kod"), "alis_tl": x.get("Alis"), "satis_tl": x.get("Satis")})
    if not satirlar:
        return {"hata": f"'{ara}' bulunamadı. Örnek: gram, çeyrek, has, USD, EUR."}
    return {"kaynak": "Altınkaynak (altinkaynak.com, canlı)", "guncelleme": zaman, "fiyatlar": satirlar[:30],
            "not": "Alış = Altınkaynak'ın alış fiyatı, Satış = satış fiyatı (TL). Cevapta kaynağı ve saati belirt."}
