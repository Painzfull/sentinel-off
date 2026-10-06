"""Ajanın araçları. Her araç = modelin gördüğü JSON şeması + çalıştıran Python fonksiyonu (+ gerekirse onay).

İnternet:   web_ara (DuckDuckGo, anahtarsız), sayfa_oku
Dosya:      dosya_listele, dosya_oku, dosya_ara, dosya_yaz*, dosya_duzenle*
Bilgisayar: komut_calistir* (PowerShell), ac* (dosya/klasör/program/adres), ekran_goruntusu
Bellek:     bellek_kaydet, bellek_sil
(* her çalıştırmada kullanıcı onayı; çalışma klasörü dışındaki dosyayı okumak da onaylıdır)
"""
import base64
import io
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable

import psutil
import requests

from asistan import ayarlar, bellek

CIKTI_SINIRI = 8000            # modele dönen araç çıktısı karakter sınırı (bağlamı korumak için)
KOMUT_ZAMAN_ASIMI = 120
SAYFA_SINIRI = 5000            # web sayfası metni (8K bağlamda soru + arama + sayfa birlikte sığsın)
ATLANAN_KLASORLER = {".git", "node_modules", ".venv", "venv", "__pycache__", ".idea", "dist", "build"}
TARAYICI = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/140.0 Safari/537.36", "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"}


@dataclass
class Arac:
    ad: str
    aciklama: str
    parametreler: dict
    fonk: Callable[..., object]
    onay: Callable[..., str | None] | None = None   # onay gerekiyorsa kullanıcıya gösterilecek özeti döndürür

    def sema(self) -> dict:
        return {"type": "function", "function": {"name": self.ad, "description": self.aciklama,
                                                 "parameters": self.parametreler}}


@dataclass
class Gorsel:
    """Metin yerine görsel döndüren araç sonucu (ekran görüntüsü); ajan bunu modele resim olarak iletir."""
    aciklama: str
    base64: str


def _sema(zorunlu: list[str], **ozellikler) -> dict:
    return {"type": "object", "properties": {k: {"type": t, "description": a} for k, (t, a) in ozellikler.items()},
            "required": zorunlu}


def _kisalt(metin: str, sinir: int = CIKTI_SINIRI) -> str:
    return metin if len(metin) <= sinir else metin[:sinir] + f"\n…[kısaltıldı; toplam {len(metin)} karakter]"


def _agaci_oldur(pid: int):
    try:
        ana = psutil.Process(pid)
        surecler = ana.children(recursive=True) + [ana]
    except psutil.Error:
        return
    for s in surecler:
        try:
            s.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(surecler, timeout=3)


def _surec_calistir(komut: list[str], cwd: Path, zaman_asimi: int,
                    iptal: threading.Event | None) -> tuple[int | None, str, str, str | None]:
    """(çıkış kodu, stdout, stderr, kesilme nedeni: None | "zaman" | "iptal").
    subprocess.run kullanılmaz: Windows'ta boruyu açık tutan torun süreç (ör. python -m http.server) zaman
    aşımından sonra da okumayı sonsuza dek bekletir. Burada süreç ağacı öldürülür, okuma en çok 3 sn beklenir."""
    p = subprocess.Popen(komut, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    cikti: dict[str, list[str]] = {"out": [], "err": []}

    def oku(akim, parcalar: list[str]):
        for satir in akim:
            parcalar.append(satir)

    okuyucular = [threading.Thread(target=oku, args=(p.stdout, cikti["out"]), daemon=True),
                  threading.Thread(target=oku, args=(p.stderr, cikti["err"]), daemon=True)]
    for o in okuyucular:
        o.start()
    bitis, neden = time.monotonic() + zaman_asimi, None
    while p.poll() is None:
        if iptal is not None and iptal.is_set():
            neden = "iptal"
        elif time.monotonic() > bitis:
            neden = "zaman"
        if neden:
            _agaci_oldur(p.pid)
            break
        try:
            p.wait(0.2)
        except subprocess.TimeoutExpired:
            pass
    for o in okuyucular:
        o.join(3)   # arka planda kalan torun süreç boruyu tutuyorsa eldeki çıktıyla dön
    return p.poll(), "".join(list(cikti["out"])), "".join(list(cikti["err"])), neden


# ——— internet ———
def web_ara(sorgu: str, adet: int = 6) -> dict:
    adet = max(1, min(int(adet), 10))
    try:
        from ddgs import DDGS
        sonuclar = [{"baslik": s.get("title", ""), "adres": s.get("href", ""), "ozet": s.get("body", "")}
                    for s in DDGS().text(sorgu, region="tr-tr", max_results=adet)]
    except Exception:
        sonuclar = _ddg_html(sorgu, adet)   # paket yoksa ya da hata verirse sade HTML sürümü
    if not sonuclar:
        return {"hata": "Sonuç bulunamadı ya da arama motoruna ulaşılamadı (internet bağlantısını kontrol et)."}
    cevap = {"sorgu": sorgu, "sonuclar": sonuclar,
             "google": "https://www.google.com/search?q=" + urllib.parse.quote(sorgu)}
    if KUR_GECMIS.search(sorgu):   # kur geçmişi siteleri çoğunlukla engelli (403/JS): doğru aracı göster
        cevap = {"ipucu": "Geçmiş döviz kuru ve kur grafiği için web sitesi okuma: doviz_gecmis aracını çağır "
                          "(ör. kodlar='USD,EUR', gun=30). Tek çağrıda gerçek veri (ECB) ve grafik verir.", **cevap}
    return cevap


KUR_GECMIS = re.compile(r"(usd|eur|gbp|chf|jpy|dolar|euro|avro|sterlin|döviz|doviz|kur\b|kuru|parite|try)\w*.*"
                        r"(geçmiş|gecmis|tarihsel|histor|grafik|chart|trend|değişim|günlük|aylık|haftalık|\d+\s*(gün|ay|hafta|yıl))"
                        r"|(geçmiş|tarihsel|histor|grafik|chart).*(usd|eur|dolar|euro|döviz|kur\b|kuru|try)", re.I)


def _ddg_html(sorgu: str, adet: int) -> list[dict]:
    r = requests.post("https://html.duckduckgo.com/html/", data={"q": sorgu, "kl": "tr-tr"}, headers=TARAYICI, timeout=15)
    r.raise_for_status()
    sonuc = []
    for blok in re.findall(r'<div class="result results_links.*?</div>\s*</div>', r.text, re.S)[:adet]:
        a = re.search(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>', blok, re.S)
        if not a:
            continue
        adres = a.group(1)
        if "uddg=" in adres:
            adres = urllib.parse.unquote(adres.split("uddg=")[1].split("&")[0])
        ozet = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', blok, re.S)
        temiz = lambda s: re.sub(r"<[^>]+>", "", s).strip()
        sonuc.append({"baslik": temiz(a.group(2)), "adres": adres, "ozet": temiz(ozet.group(1)) if ozet else ""})
    return sonuc


class _MetinCikarici(HTMLParser):
    ATLA = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside"}
    BLOK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article"}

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


from asistan.akademik import makale_ara      # noqa: E402  (araç fonksiyonları)
from asistan.piyasa import altin_doviz, doviz_gecmis  # noqa: E402
from asistan.web import pdf_metni, sayfa_oku  # noqa: E402

PYTHON_ZAMAN_ASIMI = 120
PDF_BOLUM = 6000   # PDF'den bir okumada dönen karakter
GRAFIK_IPUCU = ("Grafik kullanıcıya araç kartında gösterildi. Cevabında grafiği tekrar yazma; ne gösterdiğini kısaca "
                "yorumla ve verinin kaynağını belirt.")
GRAFIK_TURLERI = ["line", "bar", "pie", "doughnut", "radar", "scatter"]
GRAFIK_SEMA = {
    "type": "object",
    "properties": {
        "tur": {"type": "string", "enum": GRAFIK_TURLERI,
                "description": "line (zamanla değişim), bar (karşılaştırma), pie/doughnut (pay), radar, scatter"},
        "baslik": {"type": "string", "description": "Grafik başlığı"},
        "etiketler": {"type": "array", "items": {"type": "string"},
                      "description": "X ekseni ya da dilim adları, ör. [\"2020\", \"2021\", \"2022\"]"},
        "seriler": {"type": "array", "description": "Her seri: ad + etiket sayısı kadar değer",
                    "items": {"type": "object", "required": ["ad", "degerler"],
                              "properties": {"ad": {"type": "string"},
                                             "degerler": {"type": "array", "items": {"type": "number"}}}}},
        "kaynak": {"type": "string", "description": "Verinin kaynağı (site/kurum, yıl); örnekse 'örnek veri'"},
        "y_baslik": {"type": "string", "description": "Y ekseni adı ve birimi, ör. 'Nüfus (milyon)'"},
    },
    "required": ["tur", "etiketler", "seriler", "kaynak"],
}


ORNEK_VERI = re.compile(r"\b(dummy|sample|fake|mock|random|demonstration|placeholder|örnek veri|sahte|uydurma|"
                        r"varsayımsal|temsili)\b", re.I)


def _grafikleri_ayikla(out: str) -> tuple[list, str]:
    """Python çıktısındaki grafikleri ayıklar: ```grafik blokları ve satır olarak yazdırılmış Chart.js JSON'u
    ({"type": ..., "data": {"datasets": ...}}). Modeller grafiği çoğu zaman print(json.dumps(...)) ile üretiyor."""
    grafikler = []

    def al(metin: str) -> bool:
        try:
            g = json.loads(metin)
        except ValueError:
            return False
        if isinstance(g, dict) and g.get("type") and isinstance(g.get("data"), dict) and g["data"].get("datasets"):
            grafikler.append(g)
            return True
        return False

    out = re.sub(r"```grafik\s*\n(.*?)\n```", lambda m: "[grafik üretildi]" if al(m.group(1)) else m.group(0), out, flags=re.S)
    satirlar = []
    for s in out.splitlines():
        ham = s.strip()
        if ham.startswith("{") and '"datasets"' in ham and len(grafikler) < 5 and al(ham):
            satirlar.append("[grafik üretildi]")
        else:
            satirlar.append(s)
    return grafikler[:5], "\n".join(satirlar)


def _sayiya(x) -> float | None:
    if x is None or isinstance(x, (int, float)):
        return x
    s = str(x).strip().replace(" ", "").replace("_", "")
    if s.count(",") == 1 and s.count(".") != 1:   # "83,4" (Türkçe ondalık)
        s = s.replace(",", ".")
    s = s.replace(",", "")                         # "83,400,000" (binlik)
    try:
        return float(s)
    except ValueError:
        return None


def grafik_ciz(tur: str, etiketler, seriler, kaynak: str = "", baslik: str = "", y_baslik: str = "") -> dict:
    """grafik_ciz aracı: Chart.js ayarı üretir (arayüz araç kartının altında çizer). Hatalar modele açıklanır."""
    if isinstance(seriler, str):
        seriler = json.loads(seriler)
    if isinstance(etiketler, str):
        etiketler = json.loads(etiketler) if etiketler.strip().startswith("[") else [e.strip() for e in etiketler.split(",")]
    if isinstance(seriler, dict):   # {"Türkiye": [...], ...} biçimi de kabul
        seriler = [{"ad": k, "degerler": v} for k, v in seriler.items()]
    if tur not in GRAFIK_TURLERI:
        return {"hata": f"tur şunlardan biri olmalı: {', '.join(GRAFIK_TURLERI)}"}
    if not etiketler or not seriler:
        return {"hata": "etiketler ve en az bir seri gerekli."}
    ds = []
    for s in seriler[:20]:
        degerler = [_sayiya(v) for v in (s.get("degerler") or s.get("data") or [])]
        if len(degerler) != len(etiketler):
            return {"hata": f"'{s.get('ad')}' serisinde {len(degerler)} değer var, {len(etiketler)} etiket var; "
                            "her seride etiket sayısı kadar değer olmalı."}
        ds.append({"label": str(s.get("ad") or "Değer"), "data": degerler})
    alt = f"Kaynak: {kaynak}" if kaynak else ""
    ayar = {"type": tur, "data": {"labels": [str(e) for e in etiketler], "datasets": ds},
            "options": {"plugins": {"title": {"display": bool(baslik), "text": baslik},
                                    "subtitle": {"display": bool(alt), "text": alt}}}}
    if y_baslik and tur in ("line", "bar", "scatter"):
        ayar["options"]["scales"] = {"y": {"title": {"display": True, "text": y_baslik}}}
    return {"grafikler": [ayar], "seri": [d["label"] for d in ds], "nokta": len(etiketler), "ipucu": GRAFIK_IPUCU}
# python_calistir her betiğin başına ekler: pencere açmadan matplotlib + sohbette çizilen grafik yardımcısı
PY_ON_EK = r'''import matplotlib
matplotlib.use("Agg")


def grafik(tur, etiketler, seriler, baslik="", y_baslik="", x_baslik=""):
    """Sohbette etkileşimli grafik (Chart.js). tur: line|bar|pie|doughnut|radar|scatter.
    etiketler: x ekseni/dilim adları. seriler: {"Seri adı": [değerler]} ya da tek liste."""
    import json as _json
    if not isinstance(seriler, dict):
        seriler = {baslik or "Değer": list(seriler)}
    def _sayi(x):
        try:
            return None if x is None else float(x)
        except (TypeError, ValueError):
            return None
    ds = [{"label": str(ad), "data": [_sayi(v) for v in deg]} for ad, deg in seriler.items()]
    ayar = {"type": tur, "data": {"labels": [str(e) for e in etiketler], "datasets": ds}, "options": {"plugins": {}}}
    if baslik:
        ayar["options"]["plugins"]["title"] = {"display": True, "text": str(baslik)}
    if (x_baslik or y_baslik) and tur in ("line", "bar", "scatter"):
        ayar["options"]["scales"] = {"x": {"title": {"display": bool(x_baslik), "text": str(x_baslik)}},
                                     "y": {"title": {"display": bool(y_baslik), "text": str(y_baslik)}}}
    print("```grafik\n" + _json.dumps(ayar, ensure_ascii=False) + "\n```")
'''


# ——— dosya ve bilgisayar ———
class Araclar:
    """Çalışma klasörüne bağlı araçları üretir. Göreli yollar çalışma klasörüne göre çözülür."""

    def __init__(self, calisma_klasoru: str, internet: bool, gorsel: bool, ekli: set[str] | None = None,
                 iptal: threading.Event | None = None):
        self.kok = Path(calisma_klasoru).expanduser().resolve() if calisma_klasoru else Path.home()
        self.internet, self.gorsel, self.iptal = internet, gorsel, iptal
        self.ekli = {str(Path(p).resolve()).lower() for p in (ekli or set())}   # kullanıcının eklediği dosyalar: onaysız okunur

    def _yol(self, yol: str) -> Path:
        p = Path(os.path.expandvars(yol or ".")).expanduser()
        return (p if p.is_absolute() else self.kok / p).resolve()

    def _disarida(self, yol: str) -> bool:
        return not self._yol(yol).is_relative_to(self.kok)

    # okuma
    def dosya_listele(self, yol: str = ".", derinlik: int = 1) -> dict:
        kok = self._yol(yol)
        if not kok.is_dir():
            return {"hata": f"Klasör yok: {kok}"}
        satirlar = []

        def gez(p: Path, d: int):
            try:
                ogeler = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
            except PermissionError:
                return
            for o in ogeler:
                if len(satirlar) >= 300:
                    return
                girinti = "  " * (d - 1)
                if o.is_dir():
                    satirlar.append(f"{girinti}{o.name}/")
                    if d < derinlik and o.name not in ATLANAN_KLASORLER:
                        gez(o, d + 1)
                else:
                    try:
                        boyut = o.stat().st_size
                    except OSError:
                        boyut = 0
                    satirlar.append(f"{girinti}{o.name}  ({_boyut(boyut)})")

        gez(kok, 1)
        return {"klasor": str(kok), "ogeler": "\n".join(satirlar) or "(boş)"}

    def dosya_oku(self, yol: str, baslangic: int = 1, satir: int = 400, sayfalar: str = "") -> dict:
        p = self._yol(yol)
        if not p.is_file():
            return {"hata": f"Dosya yok: {p}"}
        if p.suffix.lower() == ".pdf":
            metin, toplam = pdf_metni(str(p), sayfalar or "1-6")
            cevap = {"dosya": str(p), "toplam_sayfa": toplam, "okunan": sayfalar or f"1-{min(6, toplam)}",
                     "metin": _kisalt(metin, PDF_BOLUM)}
            if not sayfalar and toplam > 6:
                cevap["devam"] = f"Devamı için sayfalar='7-12' gibi aralık ver ya da pdf_ara ile ara (toplam {toplam} sayfa)."
            if len(metin.strip()) < 50 * max(1, min(6, toplam)):
                cevap["uyari"] = "PDF'den çok az metin çıktı: taranmış (resim) PDF olabilir."
            return cevap
        if p.stat().st_size > 20_000_000:
            return {"hata": "Dosya çok büyük (20 MB üstü)."}
        ham = p.read_bytes()
        if b"\x00" in ham[:4000]:
            return {"hata": "İkili (metin olmayan) dosya; okunamaz."}
        satirlar = _coz(ham).splitlines()
        b = max(1, int(baslangic))
        secili = satirlar[b - 1:b - 1 + int(satir)]
        return {"dosya": str(p), "toplam_satir": len(satirlar), "gosterilen": f"{b}-{b + len(secili) - 1}",
                "icerik": _kisalt("\n".join(f"{b + i:>5}  {s}" for i, s in enumerate(secili)))}

    def dosya_ara(self, aranan: str, yol: str = ".", desen: str = "*") -> dict:
        kok = self._yol(yol)
        try:
            ifade = re.compile(aranan, re.I)
        except re.error:
            ifade = re.compile(re.escape(aranan), re.I)
        eslesen, ad_eslesen = [], []
        for dizin, klasorler, dosyalar in os.walk(kok):
            klasorler[:] = [k for k in klasorler if k not in ATLANAN_KLASORLER]
            for ad in dosyalar:
                p = Path(dizin) / ad
                if not p.match(desen):
                    continue
                if ifade.search(ad):
                    ad_eslesen.append(str(p.relative_to(kok)))
                try:
                    if p.stat().st_size > 2_000_000:
                        continue
                    with open(p, encoding="utf-8", errors="strict") as f:
                        for no, s in enumerate(f, 1):
                            if ifade.search(s):
                                eslesen.append(f"{p.relative_to(kok)}:{no}: {s.strip()[:200]}")
                                if len(eslesen) >= 80:
                                    break
                except (UnicodeDecodeError, OSError):
                    continue
                if len(eslesen) >= 80:
                    break
            if len(eslesen) >= 80:
                break
        return {"klasor": str(kok), "dosya_adi_eslesen": ad_eslesen[:50], "icerik_eslesen": eslesen}

    def pdf_ara(self, yol: str, aranan: str) -> dict:
        """PDF'in bütün sayfalarında arar; eşleşen sayfa ve çevresindeki metni döndürür."""
        p = self._yol(yol)
        if not p.is_file() or p.suffix.lower() != ".pdf":
            return {"hata": f"PDF yok: {p}"}
        from pypdf import PdfReader
        okuyucu = PdfReader(str(p))
        try:
            ifade = re.compile(aranan, re.I)
        except re.error:
            ifade = re.compile(re.escape(aranan), re.I)
        bulunan = []
        for i, s in enumerate(okuyucu.pages, 1):
            metin = s.extract_text() or ""
            for m in ifade.finditer(metin):
                bas, son = max(0, m.start() - 250), m.end() + 250
                bulunan.append({"sayfa": i, "metin": re.sub(r"\s+", " ", metin[bas:son])})
                if len(bulunan) >= 12:
                    break
            if len(bulunan) >= 12:
                break
        return {"dosya": str(p), "toplam_sayfa": len(okuyucu.pages), "eslesme": bulunan or "bulunamadı"}

    def python_calistir(self, kod: str) -> dict:
        """Python kodunu ayrı süreçte çalıştırır (çalışma klasöründe; pandas, numpy, scipy, matplotlib, seaborn,
        statsmodels, scikit-learn, openpyxl kurulu). Oluşan yeni dosyaları da bildirir."""
        import sys
        import tempfile
        aday = [ayarlar.KOK / ".venv" / "Scripts" / "python.exe"]
        if not ayarlar.DONMUS:
            aday.insert(0, Path(sys.executable))
        py = next((str(a) for a in aday if a.exists()), None) or shutil.which("python")
        if not py:
            return {"hata": "Python bulunamadı."}
        once = {x.name for x in self.kok.iterdir()} if self.kok.is_dir() else set()
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(PY_ON_EK + kod)
            betik = f.name
        try:
            kod_, out, err, neden = _surec_calistir([py, "-X", "utf8", betik], self.kok, PYTHON_ZAMAN_ASIMI, self.iptal)
        finally:
            Path(betik).unlink(missing_ok=True)
        if neden == "iptal":
            return {"hata": "Kullanıcı durdurdu."}
        if neden == "zaman":
            return {"hata": f"Kod {PYTHON_ZAMAN_ASIMI} saniyede bitmedi ve durduruldu.",
                    "cikti": _kisalt(out.strip()[-3000:], 3000)}
        yeni = sorted({x.name for x in self.kok.iterdir()} - once) if self.kok.is_dir() else []
        grafikler, out = _grafikleri_ayikla(out)   # grafik() ya da elle print edilmiş Chart.js JSON'u
        cevap = {"cikis_kodu": kod_, "cikti": _kisalt(out.strip() or "(çıktı yok)", 5000)}
        if grafikler:
            if ORNEK_VERI.search(kod):   # kod örnek/uydurma veri üretiyor: grafiğe damga, modele uyarı
                for g in grafikler:
                    alt = g.setdefault("options", {}).setdefault("plugins", {}).setdefault("subtitle", {})
                    alt.update({"display": True, "text": "⚠ Örnek veri — gerçek değil", "color": "#ff9f0a"})
                cevap["uyari"] = ("Bu grafik kodda üretilen ÖRNEK/UYDURMA veriyle çizildi. Kullanıcıya bunu açıkça söyle; "
                                  "gerçek veri diye sunma. Gerçek veri için araçla kaynak bul (kur için doviz_gecmis).")
            cevap["grafikler"] = grafikler
            cevap["ipucu"] = GRAFIK_IPUCU
        if err.strip():
            cevap["hata_cikti"] = _kisalt(err.strip()[-3000:], 3000)
        if yeni:
            cevap["olusan_dosyalar"] = yeni
        return cevap

    # yazma (onaylı)
    def dosya_yaz(self, yol: str, icerik: str) -> dict:
        p = self._yol(yol)
        p.parent.mkdir(parents=True, exist_ok=True)
        vardi = p.exists()
        p.write_text(icerik, encoding="utf-8")
        return {"yazildi": str(p), "durum": "üzerine yazıldı" if vardi else "oluşturuldu", "satir": icerik.count("\n") + 1}

    def dosya_duzenle(self, yol: str, eski_metin: str, yeni_metin: str) -> dict:
        p = self._yol(yol)
        if not p.is_file():
            return {"hata": f"Dosya yok: {p}"}
        metin = p.read_text(encoding="utf-8")
        adet = metin.count(eski_metin)
        if adet != 1:
            return {"hata": f"eski_metin dosyada {adet} kez geçiyor; tam olarak 1 kez geçmeli. "
                            "Önce dosya_oku ile tam metni gör, daha uzun ve benzersiz bir parça seç."}
        p.write_text(metin.replace(eski_metin, yeni_metin), encoding="utf-8")
        return {"duzenlendi": str(p)}

    def komut_calistir(self, komut: str) -> dict:
        on_ek = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; "
        kod, out, err, neden = _surec_calistir(["powershell", "-NoProfile", "-NonInteractive", "-Command", on_ek + komut],
                                               self.kok, KOMUT_ZAMAN_ASIMI, self.iptal)
        if neden == "iptal":
            return {"hata": "Kullanıcı durdurdu."}
        cikti = out + (("\n[hata çıktısı]\n" + err) if err.strip() else "")
        if neden == "zaman":
            return {"hata": f"Komut {KOMUT_ZAMAN_ASIMI} saniyede bitmedi ve durduruldu.",
                    "cikti": _kisalt(cikti.strip()[-3000:], 3000)}
        return {"cikis_kodu": kod, "cikti": _kisalt(cikti.strip() or "(çıktı yok)")}

    def ac(self, hedef: str) -> dict:
        if hedef.startswith(("http://", "https://")):
            os.startfile(hedef)
            return {"acildi": hedef}
        p = self._yol(hedef)
        if p.exists():
            os.startfile(str(p))
            return {"acildi": str(p)}
        # dosya değilse program adı olarak dene (ör. "notepad", "calc", "spotify")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", f"Start-Process '{hedef.replace(chr(39), '')}'"],
                           capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode:
            return {"hata": f"Açılamadı: {hedef}. Tam yolunu ver ya da komut_calistir ile ara."}
        return {"acildi": hedef}

    def ekran_goruntusu(self) -> Gorsel | dict:
        if not self.gorsel:
            return {"hata": "Seçili model görsel okuyamıyor. Görsel destekli bir model seç (ör. qwen3.5:9b)."}
        from PIL import ImageGrab
        img = ImageGrab.grab(all_screens=False).convert("RGB")
        img.thumbnail((1600, 1600))
        tampon = io.BytesIO()
        img.save(tampon, format="JPEG", quality=80)
        return Gorsel(f"Ekran görüntüsü alındı ({img.width}x{img.height}).", base64.b64encode(tampon.getvalue()).decode())

    # onay özetleri
    def _onay_okuma(self, yol: str = ".", **_) -> str | None:
        if str(self._yol(yol)).lower() in self.ekli:
            return None   # kullanıcının sohbete eklediği dosya
        return f"Çalışma klasörü dışındaki şu yolu okumak istiyor:\n{self._yol(yol)}" if self._disarida(yol) else None

    def liste(self) -> list[Arac]:
        a = []
        if self.internet:
            a += [
                Arac("web_ara", "İnternette arama yapar (DuckDuckGo). Güncel bilgi, haber, fiyat, belge vb. için kullan; "
                     "sonra önemli sonuçları sayfa_oku ile oku.",
                     _sema(["sorgu"], sorgu=("string", "Arama sorgusu"), adet=("integer", "Sonuç sayısı (1-10, varsayılan 6)")),
                     web_ara),
                Arac("sayfa_oku", "Web sayfası, PDF ya da JSON adresinin metnini getirir (JavaScript'li siteler de). "
                     "Uzunsa bölüm bölüm okunur: 'devam' alanı varsa bolum=2, 3... ile devam et.",
                     _sema(["adres"], adres=("string", "Tam adres, https:// ile"), bolum=("integer", "Bölüm no (varsayılan 1)")),
                     sayfa_oku),
                Arac("altin_doviz", "Canlı altın (gram, çeyrek, has, ata...) ve döviz (USD, EUR, GBP...) alış/satış fiyatları "
                     "(Altınkaynak). Altın ya da kur sorulunca web_ara yerine BUNU kullan.",
                     _sema([], tur=("string", "altin | doviz | hepsi (varsayılan)"), ara=("string", "Süzgeç, ör. gram, çeyrek, USD")),
                     altin_doviz),
                Arac("doviz_gecmis", "GEÇMİŞ döviz kurları (gün gün, Avrupa Merkez Bankası): ör. son 30 günün USD/TL ve "
                     "EUR/TL kuru. Kur grafiği ya da geçmiş/değişim sorulunca web_ara YERİNE bunu kullan; grafiği de "
                     "kendisi çizer (ayrıca grafik_ciz gerekmez). Kur siteleri (investing, tradingview) okunamıyor.",
                     _sema([], kodlar=("string", "Virgülle para birimleri, ör. USD,EUR (varsayılan USD)"),
                           hedef=("string", "Karşılık para birimi (varsayılan TRY)"),
                           gun=("integer", "Kaç gün geriye (varsayılan 30)"),
                           aralik=("integer", "Kaç günde bir nokta (varsayılan 1; ör. 5 = beş günde bir)")),
                     doviz_gecmis),
                Arac("makale_ara", "Bilimsel makale/literatür araması: başlık, yazar, yıl, dergi, atıf sayısı, özet, DOI. "
                     "Literatür taraması ve kaynaklı özet için kullan. Sorguyu İngilizce anahtar kelimelerle yaz.",
                     _sema(["sorgu"], sorgu=("string", "İngilizce anahtar kelimeler"),
                           kaynak=("string", "otomatik | semantic (genel) | pubmed (tıp/biyoloji) | arxiv (bilgisayar/fizik) | crossref"),
                           adet=("integer", "Makale sayısı (1-8, varsayılan 5)")),
                     makale_ara),
            ]
        a += [
            Arac("grafik_ciz", "Sohbette etkileşimli grafik çizer (her tür veri: fiyat, nüfus, not, ölçüm, karşılaştırma). "
                 "Önce veriyi araçlarla bul ya da hesapla, sonra BUNU çağır; grafik kullanıcıya hemen gösterilir. "
                 "Değerleri yalnızca araç sonuçlarından al; bulamadıysan kaynak='örnek veri' yaz.",
                 GRAFIK_SEMA, grafik_ciz),
            Arac("dosya_listele", "Bir klasördeki dosya ve klasörleri listeler.",
                 _sema([], yol=("string", "Klasör yolu (göreli ya da mutlak; varsayılan çalışma klasörü)"),
                       derinlik=("integer", "Alt klasör derinliği (1-4)")),
                 self.dosya_listele, self._onay_okuma),
            Arac("dosya_oku", "Metin, kod ya da PDF dosyasını okur. PDF'de varsayılan ilk 6 sayfa; sayfalar='7-12' ile devam et.",
                 _sema(["yol"], yol=("string", "Dosya yolu"), baslangic=("integer", "Metin dosyasında başlangıç satırı"),
                       satir=("integer", "Metin dosyasında satır sayısı (varsayılan 400)"),
                       sayfalar=("string", "PDF sayfa aralığı, ör. '1-6' ya da '9'")),
                 self.dosya_oku, self._onay_okuma),
            Arac("pdf_ara", "PDF'in bütün sayfalarında kelime/ifade arar; eşleşen sayfaları ve çevre metni verir (uzun PDF'de önce bunu kullan).",
                 _sema(["yol", "aranan"], yol=("string", "PDF yolu"), aranan=("string", "Aranacak kelime ya da regex")),
                 self.pdf_ara, self._onay_okuma),
            Arac("python_calistir", "Python kodu çalıştırır: hesap, veri analizi (pandas, numpy, scipy, statsmodels, scikit-learn), "
                 "Excel/CSV okuma, kod deneme. print ile sonucu yazdır. Grafik için grafik_ciz aracını kullan "
                 "(kodun içinden gerekirse grafik(tur, etiketler, {'Seri': [değerler]}) fonksiyonu da var).",
                 _sema(["kod"], kod=("string", "Çalıştırılacak tam Python kodu")),
                 self.python_calistir, lambda kod, **_: f"Python kodu çalıştırmak istiyor ({self.kok}):\n\n{kod[:2500]}"),
            Arac("dosya_ara", "Klasörde dosya adında ve içeriğinde metin/regex arar.",
                 _sema(["aranan"], aranan=("string", "Aranacak metin ya da regex"), yol=("string", "Klasör (varsayılan çalışma klasörü)"),
                       desen=("string", "Dosya deseni, ör. *.py (varsayılan *)")),
                 self.dosya_ara, self._onay_okuma),
            Arac("dosya_yaz", "Dosya oluşturur ya da tamamen üzerine yazar. Var olan dosyada küçük değişiklik için dosya_duzenle kullan.",
                 _sema(["yol", "icerik"], yol=("string", "Dosya yolu"), icerik=("string", "Dosyanın tam içeriği")),
                 self.dosya_yaz, lambda yol, icerik="", **_: f"Dosyaya yazmak istiyor:\n{self._yol(yol)}\n\n{icerik[:1500]}"),
            Arac("dosya_duzenle", "Dosyada bir metin parçasını değiştirir. eski_metin dosyada tam olarak bir kez geçmeli.",
                 _sema(["yol", "eski_metin", "yeni_metin"], yol=("string", "Dosya yolu"),
                       eski_metin=("string", "Değişecek metin (birebir)"), yeni_metin=("string", "Yeni metin")),
                 self.dosya_duzenle,
                 lambda yol, eski_metin="", yeni_metin="", **_: f"Dosyayı düzenlemek istiyor:\n{self._yol(yol)}\n\n"
                                                                f"− {eski_metin[:700]}\n+ {yeni_metin[:700]}"),
            Arac("komut_calistir", "Windows PowerShell komutu çalıştırır (çalışma klasöründe). Sistem bilgisi, dosya işlemleri, "
                 "program kurma/çalıştırma, git, python vb. için.",
                 _sema(["komut"], komut=("string", "PowerShell komutu")),
                 self.komut_calistir, lambda komut, **_: f"PowerShell komutu çalıştırmak istiyor:\n\n{komut}"),
            Arac("ac", "Bir dosyayı, klasörü, web adresini ya da programı varsayılan uygulamayla açar.",
                 _sema(["hedef"], hedef=("string", "Dosya/klasör yolu, https:// adresi ya da program adı (notepad, calc...)")),
                 self.ac, lambda hedef, **_: f"Şunu açmak istiyor:\n{hedef}"),
            Arac("bellek_kaydet", "Kullanıcı hakkında kalıcı olarak hatırlanması gereken bir bilgiyi kaydeder "
                 "(tercih, proje, kişisel bilgi). Sonraki sohbetlerde de görünür.",
                 _sema(["bilgi"], bilgi=("string", "Tek cümlelik bilgi")), bellek.kaydet),
            Arac("bellek_sil", "Bellekten bir kaydı siler (artık geçerli değilse).",
                 _sema(["no"], no=("integer", "Kaydın numarası")), bellek.sil),
        ]
        if self.gorsel:
            a.append(Arac("ekran_goruntusu", "Ana ekranın görüntüsünü alıp sana gösterir; ekranda ne olduğunu görmek için.",
                          _sema([]), self.ekran_goruntusu))
        return a


def _coz(ham: bytes) -> str:
    """Önce UTF-8 (BOM'lu da), olmazsa Windows-1254 (eski Türkçe Windows dosyaları); ç/ğ/ş bozulmasın."""
    for kod in ("utf-8-sig", "cp1254"):
        try:
            return ham.decode(kod)
        except UnicodeDecodeError:
            continue
    return ham.decode("utf-8", errors="replace")


def _boyut(b: int) -> str:
    for birim in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.0f} {birim}" if birim == "B" else f"{b:.1f} {birim}"
        b /= 1024
    return f"{b:.1f} TB"


def calistir(arac: Arac, argumanlar: dict) -> tuple[str | Gorsel, bool, list | None]:
    """(modele dönecek sonuç, başarılı mı, grafikler). Hata döngüyü kırmaz: modele {"hata": ...} olarak döner.
    Sonuçtaki "grafikler" (Chart.js JSON) ayrılır: arayüz araç kartında çizer, modele yalnız kısa not gider
    (büyük JSON bağlamı doldurmasın, kısaltmada bozulmasın)."""
    try:
        sonuc = arac.fonk(**{k: v for k, v in argumanlar.items() if not k.startswith("_")})
        if isinstance(sonuc, Gorsel):
            return sonuc, True, None
        grafikler = None
        if isinstance(sonuc, dict) and sonuc.get("grafikler"):
            grafikler = sonuc.pop("grafikler")
            sonuc["grafik"] = f"{len(grafikler)} grafik kullanıcıya araç kartında gösterildi"
        metin = sonuc if isinstance(sonuc, str) else json.dumps(sonuc, ensure_ascii=False)
        return _kisalt(metin, CIKTI_SINIRI + 500), not (isinstance(sonuc, dict) and "hata" in sonuc), grafikler
    except TypeError as e:
        return json.dumps({"hata": f"Yanlış parametre: {e}"}, ensure_ascii=False), False, None
    except Exception as e:
        return json.dumps({"hata": f"{type(e).__name__}: {e}"}, ensure_ascii=False), False, None
