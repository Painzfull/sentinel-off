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


GECMIS_ADRES = "https://api.frankfurter.dev/v1"   # ECB referans kurları; anahtarsız, ücretsiz (TRY dahil)


def doviz_gecmis(kodlar: str = "USD", hedef: str = "TRY", gun: int = 30, aralik: int = 1) -> dict:
    """Geçmiş döviz kurları (Avrupa Merkez Bankası günlük referans kuru, iş günleri). Grafiğe hazır JSON da döner."""
    from datetime import date, timedelta
    kodlar_l = [k.strip().upper() for k in str(kodlar).replace(";", ",").split(",") if k.strip()][:5]
    hedef = (hedef or "TRY").strip().upper()
    gun = max(2, min(int(gun), 3650))
    aralik = max(1, min(int(aralik), 365))
    bas = date.today() - timedelta(days=gun)
    seriler: dict[str, dict[str, float]] = {}
    for k in kodlar_l:
        if k == hedef:
            continue
        r = requests.get(f"{GECMIS_ADRES}/{bas.isoformat()}..", params={"base": k, "symbols": hedef}, timeout=20)
        if r.status_code != 200:
            return {"hata": f"{k}/{hedef} alınamadı (HTTP {r.status_code}). Geçerli kodlar: USD, EUR, GBP, CHF, JPY, TRY..."}
        oranlar = r.json().get("rates", {})
        seriler[f"{k}/{hedef}"] = {t: v[hedef] for t, v in sorted(oranlar.items()) if hedef in v}
    if not seriler:
        return {"hata": "Kod verilmedi. Ör. kodlar='USD,EUR', hedef='TRY'."}
    tarihler = sorted({t for s in seriler.values() for t in s})
    if aralik > 1:   # her 'aralik' günde bir: o güne en yakın iş günü (sonuncu her zaman dahil)
        secili, sonraki = [], date.fromisoformat(tarihler[0])
        for t in tarihler:
            if date.fromisoformat(t) >= sonraki:
                secili.append(t)
                sonraki = date.fromisoformat(t) + timedelta(days=aralik)
        if secili[-1] != tarihler[-1]:
            secili.append(tarihler[-1])
        tarihler = secili
    etiketler = [f"{t[8:10]}.{t[5:7]}" for t in tarihler]
    veri = {ad: [s.get(t) for t in tarihler] for ad, s in seriler.items()}
    grafik = {"type": "line", "data": {"labels": etiketler,
                                       "datasets": [{"label": ad, "data": d} for ad, d in veri.items()]},
              "options": {"plugins": {"title": {"display": True,
                                                "text": f"{', '.join(veri)} ({etiketler[0]}–{etiketler[-1]}.{tarihler[-1][:4]}, ECB)"}}}}
    return {"kaynak": "Avrupa Merkez Bankası (ECB) günlük referans kurları, frankfurter.dev",
            "not": "İş günleri; ECB kuru her gün ~16:00 CET'te belirlenir, piyasadaki anlık kurdan biraz farklı olabilir.",
            "tarihler": tarihler, "seriler": veri, "grafikler": [grafik],
            "ipucu": "Grafik kullanıcıya araç kartında gösterildi. Cevabında grafiği tekrar yazma; değişimi kısaca "
                     "yorumla (ilk-son değer, yüzde değişim) ve kaynağı belirt."}
