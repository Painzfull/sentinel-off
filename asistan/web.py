"""Web sayfası okuma: HTML, JSON, PDF; JavaScript ile dolan sayfalar için Edge (görünmez) ile işleme; bölüm bölüm okuma.

Birçok site (ör. altinkaynak.com) sunucudan boş bir <div id="root"> gönderir, içeriği sonra JavaScript ile çeker.
Düz istekle okununca metin boş kalır; o zaman bilgisayardaki Edge görünmez kipte sayfayı çalıştırıp son hâlini verir.
"""
import io
import json
import re
import subprocess
import time
from html.parser import HTMLParser
from pathlib import Path

import requests

from asistan import ayarlar

BOLUM = 4500            # bir bölümde modele dönen karakter (8K bağlamda soru + arama + sayfa sığsın)
TARAYICI = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/140.0 Safari/537.36", "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"}
EDGE = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]
_onbellek: dict[str, tuple[float, dict]] = {}   # adres -> (zaman, tam sonuç); bölüm geçişlerinde yeniden indirme yok


class _MetinCikarici(HTMLParser):
    ATLA = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside", "template"}
    BLOK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "tr", "section", "article", "table", "pre", "blockquote"}

    def __init__(self):
        super().__init__()
        self.parcalar, self._derinlik, self.baslik, self._baslikta = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.ATLA:
            self._derinlik += 1
        elif tag == "title":
            self._baslikta = True
        elif tag in self.BLOK:
            self.parcalar.append("\n")
        elif tag in ("td", "th"):
            self.parcalar.append(" | ")

    def handle_endtag(self, tag):
        if tag in self.ATLA and self._derinlik:
            self._derinlik -= 1
        elif tag == "title":
            self._baslikta = False

    def handle_data(self, data):
        if self._baslikta:
            self.baslik += data
        elif not self._derinlik:
            self.parcalar.append(data)


def html_metni(html: str) -> tuple[str, str]:
    c = _MetinCikarici()
    c.feed(html)
    metin = re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\r\f\v]+", " ", "".join(c.parcalar))).strip()
    return c.baslik.strip(), metin


def pdf_metni(kaynak, sayfalar: str = "") -> tuple[str, int]:
    """(metin, toplam sayfa). sayfalar: '3' | '2-5' | '' (hepsi, en çok 80 sayfa)."""
    from pypdf import PdfReader
    okuyucu = PdfReader(kaynak)
    toplam = len(okuyucu.pages)
    bas, son = 1, min(toplam, 80)
    if sayfalar:
        m = re.match(r"\s*(\d+)\s*(?:-\s*(\d+))?\s*$", str(sayfalar))
        if m:
            bas = max(1, int(m.group(1)))
            son = min(toplam, int(m.group(2) or m.group(1)))
    metin = "\n\n".join(f"[Sayfa {i}]\n{(okuyucu.pages[i - 1].extract_text() or '').strip()}" for i in range(bas, son + 1))
    return metin, toplam


def _edge_isle(adres: str) -> str | None:
    """Sayfayı görünmez Edge'de çalıştırıp JavaScript sonrası HTML'i döndürür (yaklaşık 10-35 sn)."""
    exe = next((e for e in EDGE if e.exists()), None)
    if not exe:
        return None
    profil = ayarlar.VERI / "edge_profil"
    profil.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run([str(exe), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                            f"--user-data-dir={profil}", "--virtual-time-budget=7000", "--dump-dom", adres],
                           capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
        return r.stdout.decode("utf-8", errors="replace") or None
    except (subprocess.SubprocessError, OSError):
        return None


def _json_metni(veri) -> str:
    return json.dumps(veri, ensure_ascii=False, indent=1)[:60000]


def _getir(adres: str) -> dict:
    r = requests.get(adres, headers=TARAYICI, timeout=25)
    r.raise_for_status()
    tur = r.headers.get("content-type", "").lower()
    if "pdf" in tur or adres.lower().endswith(".pdf"):
        metin, toplam = pdf_metni(io.BytesIO(r.content))
        return {"adres": r.url, "tur": "pdf", "baslik": "", "metin": metin, "pdf_sayfa": toplam}
    if "json" in tur:
        return {"adres": r.url, "tur": "json", "baslik": "", "metin": _json_metni(r.json())}
    if "html" not in tur and "text" not in tur and "xml" not in tur:
        return {"hata": f"Bu içerik türü okunamıyor: {tur or 'bilinmiyor'}"}
    baslik, metin = html_metni(r.text)
    js_sayfasi = len(metin) < 400 and (re.search(r'id="(root|app|__next)"', r.text) or r.text.count("<script") >= 2)
    if js_sayfasi:
        islenmis = _edge_isle(adres)
        if islenmis:
            b2, m2 = html_metni(islenmis)
            if len(m2) > len(metin):
                return {"adres": r.url, "tur": "html (JavaScript ile işlendi)", "baslik": b2 or baslik, "metin": m2}
    return {"adres": r.url, "tur": "html", "baslik": baslik, "metin": metin}


def sayfa_oku(adres: str, bolum: int = 1) -> dict:
    """Web sayfası / PDF / JSON metni. Uzun metin bölümlere ayrılır; devamı için bolum=2, 3..."""
    if not str(adres).startswith(("http://", "https://")):
        return {"hata": "Adres http:// ya da https:// ile başlamalı."}
    simdi = time.time()
    if adres in _onbellek and simdi - _onbellek[adres][0] < 600:
        sonuc = _onbellek[adres][1]
    else:
        sonuc = _getir(adres)
        if "hata" in sonuc:
            return sonuc
        _onbellek[adres] = (simdi, sonuc)
    metin = sonuc["metin"]
    toplam = max(1, -(-len(metin) // BOLUM))
    b = min(max(1, int(bolum or 1)), toplam)
    parca = metin[(b - 1) * BOLUM: b * BOLUM]
    cevap = {"adres": sonuc["adres"], "baslik": sonuc.get("baslik", ""), "tur": sonuc["tur"],
             "bolum": f"{b}/{toplam}", "metin": parca or "(sayfada okunabilir metin bulunamadı)"}
    if sonuc.get("pdf_sayfa"):
        cevap["pdf_sayfa"] = sonuc["pdf_sayfa"]
    if b < toplam:
        cevap["devam"] = f"Sayfanın devamı var: sayfa_oku(adres, bolum={b + 1})"
    return cevap
