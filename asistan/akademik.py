"""Literatür araması (anahtar gerektirmeyen açık API'ler).

  semantic  Semantic Scholar: genel, alıntı sayısı ve açık erişim PDF bağlantısı (yoğunlukta 429 verebilir)
  pubmed    NCBI E-utilities: tıp / biyoloji, özetlerle
  arxiv     arXiv: bilgisayar, fizik, matematik ön baskıları
  crossref  Crossref: DOI'li bütün yayınlar (özet çoğu zaman yok); diğerleri boş dönerse yedek
"""
import re
import xml.etree.ElementTree as ET

import requests

ZAMAN = 20
UA = {"User-Agent": "SENTINEL-yerel-asistan/1.0 (kisisel arastirma)"}


def _ozet(metin: str, n: int = 700) -> str:
    metin = re.sub(r"<[^>]+>", " ", metin or "")
    metin = re.sub(r"\s+", " ", metin).strip()
    return metin if len(metin) <= n else metin[:n] + "…"


def _semantic(sorgu: str, adet: int) -> list[dict]:
    r = requests.get("https://api.semanticscholar.org/graph/v1/paper/search", headers=UA, timeout=ZAMAN, params={
        "query": sorgu, "limit": adet,
        "fields": "title,year,authors,venue,abstract,citationCount,externalIds,url,openAccessPdf"})
    r.raise_for_status()
    sonuc = []
    for p in r.json().get("data", []):
        doi = (p.get("externalIds") or {}).get("DOI")
        sonuc.append({"baslik": p.get("title"), "yil": p.get("year"), "yazarlar": [a["name"] for a in (p.get("authors") or [])[:4]],
                      "dergi": p.get("venue") or "", "atif": p.get("citationCount"), "doi": doi,
                      "adres": f"https://doi.org/{doi}" if doi else p.get("url"),
                      "pdf": (p.get("openAccessPdf") or {}).get("url"), "ozet": _ozet(p.get("abstract")), "kaynak": "Semantic Scholar"})
    return sonuc


def _pubmed(sorgu: str, adet: int) -> list[dict]:
    taban = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    ids = requests.get(f"{taban}/esearch.fcgi", headers=UA, timeout=ZAMAN, params={
        "db": "pubmed", "term": sorgu, "retmax": adet, "retmode": "json", "sort": "relevance"}).json()["esearchresult"]["idlist"]
    if not ids:
        return []
    kok = ET.fromstring(requests.get(f"{taban}/efetch.fcgi", headers=UA, timeout=ZAMAN, params={
        "db": "pubmed", "id": ",".join(ids), "retmode": "xml"}).content)
    sonuc = []
    for m in kok.findall(".//PubmedArticle"):
        a = m.find(".//Article")
        pmid = m.findtext(".//PMID")
        doi = next((e.text for e in m.findall(".//ArticleId") if e.get("IdType") == "doi"), None)
        yazar = [f"{x.findtext('LastName', '')} {x.findtext('Initials', '')}".strip() for x in a.findall(".//Author")[:4]]
        ozet = " ".join("".join(x.itertext()) for x in a.findall(".//AbstractText"))
        sonuc.append({"baslik": "".join(a.find("ArticleTitle").itertext()) if a.find("ArticleTitle") is not None else "",
                      "yil": m.findtext(".//PubDate/Year") or m.findtext(".//PubDate/MedlineDate", "")[:4],
                      "yazarlar": yazar, "dergi": a.findtext(".//Journal/Title", ""), "doi": doi,
                      "adres": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "ozet": _ozet(ozet), "kaynak": "PubMed"})
    return sonuc


def _arxiv(sorgu: str, adet: int) -> list[dict]:
    r = requests.get("https://export.arxiv.org/api/query", headers=UA, timeout=ZAMAN, params={
        "search_query": f"all:{sorgu}", "start": 0, "max_results": adet, "sortBy": "relevance"})
    ns = {"a": "http://www.w3.org/2005/Atom"}
    sonuc = []
    for e in ET.fromstring(r.content).findall("a:entry", ns):
        adres = e.findtext("a:id", "", ns)
        sonuc.append({"baslik": _ozet(e.findtext("a:title", "", ns), 300), "yil": e.findtext("a:published", "", ns)[:4],
                      "yazarlar": [x.findtext("a:name", "", ns) for x in e.findall("a:author", ns)[:4]], "dergi": "arXiv",
                      "adres": adres, "pdf": adres.replace("/abs/", "/pdf/"), "ozet": _ozet(e.findtext("a:summary", "", ns)),
                      "kaynak": "arXiv"})
    return sonuc


def _crossref(sorgu: str, adet: int) -> list[dict]:
    r = requests.get("https://api.crossref.org/works", headers=UA, timeout=ZAMAN, params={
        "query": sorgu, "rows": adet, "select": "title,author,issued,container-title,DOI,abstract,is-referenced-by-count"})
    r.raise_for_status()
    sonuc = []
    for w in r.json()["message"]["items"]:
        yil = ((w.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        sonuc.append({"baslik": (w.get("title") or [""])[0], "yil": yil,
                      "yazarlar": [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in (w.get("author") or [])[:4]],
                      "dergi": (w.get("container-title") or [""])[0], "atif": w.get("is-referenced-by-count"),
                      "doi": w.get("DOI"), "adres": f"https://doi.org/{w.get('DOI')}", "ozet": _ozet(w.get("abstract")),
                      "kaynak": "Crossref"})
    return sonuc


KAYNAKLAR = {"semantic": _semantic, "pubmed": _pubmed, "arxiv": _arxiv, "crossref": _crossref}


def makale_ara(sorgu: str, kaynak: str = "otomatik", adet: int = 5) -> dict:
    adet = max(1, min(int(adet or 5), 8))
    sira = [kaynak] if kaynak in KAYNAKLAR else ["semantic", "crossref"]
    hatalar = []
    for k in sira:
        try:
            sonuc = KAYNAKLAR[k](sorgu, adet)
        except Exception as e:   # ağ, 429 (yoğunluk), ayrıştırma
            hatalar.append(f"{k}: {type(e).__name__} {str(e)[:80]}")
            continue
        if sonuc:
            return {"sorgu": sorgu, "kaynak": k, "makaleler": sonuc,
                    "not": "Atıf verirken başlık, yazar, yıl ve DOI/adresi kullan; özette olmayanı uydurma."}
    return {"hata": "Makale bulunamadı. " + ("; ".join(hatalar) if hatalar else "Sorguyu İngilizce anahtar kelimelerle dene.")}
