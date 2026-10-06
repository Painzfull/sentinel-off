"""Çoklu ajan: Yönetici görevi alt görevlere böler, uzman ajanlar sırayla çalışır, Yönetici sentezler, Denetçi denetler.

  Yönetici     araçsız; plan (JSON alt görev listesi) ve sentez (son cevap)
  Araştırmacı  yalnız okuma: web_ara, sayfa_oku, dosya_listele/oku/ara
  Uygulayıcı   değiştirir: dosya_yaz/duzenle, komut_calistir, ac, ekran_goruntusu (+ okuma)
  Denetçi      araçsız; son cevabı istekle karşılaştırır (TAMAM / EKSİK), eksikse Uygulayıcı düzeltir

Tek ekran kartında ajanlar sırayla çalışır (paralel istek VRAM'i böler, hepsi yavaşlar).
Ortak pano: her alt ajan önceki ajanların raporlarını görür. Alt ajanların iç mesajları sohbet geçmişine girmez;
geçmişe yalnız raporların özeti (_coklu) ve son cevap yazılır.
"""
import json
import re
import threading
import time
from typing import Callable

from asistan.ajan import DENETIM_ISTEMI, Ajan
from asistan.llm import Ollama

OKUMA = {"web_ara", "sayfa_oku", "dosya_listele", "dosya_oku", "dosya_ara"}
ROLLER = {
    "arastirmaci": {
        "ad": "Araştırmacı", "araclar": OKUMA,
        "istem": ("ROLÜN: Araştırmacı ajan. Yalnız bilgi toplarsın (web, sayfa, dosya okuma); hiçbir şeyi değiştirmezsin. "
                  "Görevin bitince bulduklarını kısa, maddeli bir RAPOR olarak yaz; kaynak adreslerini ve dosya yollarını ekle. "
                  "Bulamadığın şeyi uydurma, 'bulunamadı' de."),
    },
    "uygulayici": {
        "ad": "Uygulayıcı", "araclar": OKUMA | {"dosya_yaz", "dosya_duzenle", "komut_calistir", "ac", "ekran_goruntusu"},
        "istem": ("ROLÜN: Uygulayıcı ajan. Dosya yazar/düzenler, komut çalıştırır, program açarsın. Önce bak, sonra değiştir; "
                  "değişikliği doğrula (dosyayı oku ya da komutu çalıştır). Görevin bitince ne yaptığını ve sonucu "
                  "kısa bir RAPOR olarak yaz (değişen dosyalar, komut çıktısı)."),
    },
}
PLAN_ISTEMI = (
    "ÇOKLU AJAN, yönetici: Kullanıcının son isteğini uzman ajanlara dağıt. Ajanlar: "
    "'arastirmaci' (web ve dosyalardan bilgi toplar, değiştirmez), 'uygulayici' (dosya yazar, komut çalıştırır). "
    "En fazla 4 alt görev; sıra önemli (sonraki ajan öncekinin raporunu görür). Her görev tek cümle, somut ve kendi başına "
    "anlaşılır olsun. Araç gerektirmeyen basit bir soru ya da sohbetse boş liste ver.\n"
    'YALNIZCA şu biçimde JSON yaz, başka hiçbir şey yazma: [{"ajan": "arastirmaci", "gorev": "..."}]'
)
SENTEZ_ISTEMI = (
    "ÇOKLU AJAN, yönetici (sentez): Uzman ajanların raporları aşağıda. Bunlara dayanarak kullanıcıya son cevabı yaz. "
    "Raporda olmayan bilgiyi uydurma; kaynak adreslerini ve dosya yollarını koru. Ajanlardan ya da bu süreçten söz etme, "
    "doğrudan cevabı ver.\n\nRAPORLAR:\n{}"
)
YONETICI_ISTEMI = (
    "ROLÜN: Çoklu ajan sisteminin YÖNETİCİSİ. Kendin araç kullanmazsın; ama ekibindeki ajanlar bu bilgisayarda gerçekten "
    "çalışır: Araştırmacı web'de arar, web sayfası ve dosya okur; Uygulayıcı dosya yazar/düzenler ve PowerShell komutu "
    "çalıştırır. Çalışma klasörü: {kok}. Dosya, klasör, komut ya da güncel bilgi gerektiren her isteği mutlaka ajanlara "
    "ver; asla 'erişimim yok' deme ve kullanıcıya elle yapacağı kod verme."
)
RAPOR_ISTEMI = "Görevin bitti. Araç çağırmadan, bulduklarını ve yaptıklarını kısa, maddeli bir RAPOR olarak şimdi yaz."
DUZELT_GOREV = "Denetçi son cevapta şu eksiği buldu, gider: {}"


def plani_coz(metin: str) -> list[dict]:
    """Modelin yazdığı JSON plandan geçerli alt görevleri çıkarır.

    Küçük modeller bazen metin/kod bloğu ekler ya da köşeli parantezi unutup tek tek nesne yazar; ikisi de kabul edilir.
    """
    metin = metin or ""
    liste = None
    eslesme = re.search(r"\[.*\]", metin, re.S)
    if eslesme:
        try:
            liste = json.loads(eslesme.group(0))
        except json.JSONDecodeError:
            liste = None
    if liste is None:
        liste = []
        for parca in re.findall(r"\{[^{}]*\}", metin):
            try:
                liste.append(json.loads(parca))
            except json.JSONDecodeError:
                continue
    plan = []
    for g in liste if isinstance(liste, list) else []:
        if isinstance(g, dict) and g.get("ajan") in ROLLER and str(g.get("gorev", "")).strip():
            plan.append({"ajan": g["ajan"], "gorev": str(g["gorev"]).strip()[:400]})
    return plan[:4]


class CokluAjan:
    def __init__(self, ollama: Ollama, ayar: dict, dinleyici: Callable[[dict], None],
                 onay_iste: Callable[[str, str, str], bool], iptal: threading.Event, gorsel: bool):
        self.ollama, self.olay, self.onay_iste, self.iptal, self.gorsel = ollama, dinleyici, onay_iste, iptal, gorsel
        # alt ajanlar tek döngü çalışır; plan/denetimi burası yapar. Ara mesajlar alt ajanların iç panosuna değil,
        # iş bitince yeni tur olarak sohbete gider (uygulama._calistir).
        self.ayar = {**ayar, "mod": "sohbet", "_ara_mesaj": None}
        kok = ayar.get("calisma_klasoru") or "kullanıcının ana klasörü"
        self.yonetici = Ajan(ollama, self.ayar, dinleyici, onay_iste, iptal, gorsel,
                             rol_istemi=YONETICI_ISTEMI.format(kok=kok), arac_filtresi=set(), onek="y")
        self.ajanlar: list[Ajan] = [self.yonetici]

    def _alt_ajan(self, rol: str, gorev: str, ana_istek: str, raporlar: list[dict], no: int) -> str:
        r = ROLLER[rol]
        self.olay({"tip": "alt_ajan_basladi", "no": no, "rol": rol, "ad": r["ad"], "gorev": gorev})
        a = Ajan(self.ollama, self.ayar, self.olay, self.onay_iste, self.iptal, self.gorsel,
                 rol_istemi=r["istem"], arac_filtresi=set(r["araclar"]), onek=f"c{no}_")
        # Uzman ajanların görevi dar ve somut; 16K altı bağlamda uzun düşünme pencereyi doldurup cevabı kesiyor
        # (sistem istemi + araç şemaları + pano ~3-4K token). Bu yüzden orada düşünme kapalı; yönetici düşünür.
        if a.profil["baglam"] < 16384:
            a.profil["dusunme"] = "kapali"
        self.ajanlar.append(a)
        pano = "\n\n".join(f"[{x['ad']}] {x['gorev']}\n{x['rapor']}" for x in raporlar) or "(henüz rapor yok)"
        gecmis = [{"role": "user", "content": f"Kullanıcının ana isteği: {ana_istek}\n\nSENİN GÖREVİN: {gorev}\n\n"
                                              f"Önceki ajanların raporları (ortak pano):\n{pano}"}]
        a._dongu(gecmis)
        rapor = next((m["content"] for m in reversed(gecmis) if m["role"] == "assistant" and m.get("content")), "")
        if not rapor.strip():   # model araçlardan sonra metin yazmadan bitirdiyse bir kez rapor iste
            gecmis.append({"role": "user", "content": RAPOR_ISTEMI})
            a.profil["dusunme"] = "kapali"
            rapor = a._sor(gecmis, araclarla=False).icerik
        rapor = rapor.strip() or "(rapor yazılmadı)"
        self.olay({"tip": "alt_ajan_bitti", "no": no, "rapor": rapor[:4000]})
        return rapor

    def calistir(self, gecmis: list[dict]) -> dict:
        t0 = time.perf_counter()
        ana_istek = next((m["content"] for m in reversed(gecmis) if m["role"] == "user" and not m.get("_gizli")), "")
        # 1) plan
        self.olay({"tip": "plan_basladi"})
        y = self.yonetici._sor(gecmis + [{"role": "user", "content": PLAN_ISTEMI}], araclarla=False, tur="plan")
        plan = plani_coz(y.icerik)
        self.olay({"tip": "plan_bitti", "coklu_plan": plan})
        if not plan:   # plan çıkmadı (basit soru ya da model planı yazamadı): bütün araçlı tek ajan cevaplar
            tek = Ajan(self.ollama, self.ayar, self.olay, self.onay_iste, self.iptal, self.gorsel, onek="t")
            self.ajanlar.append(tek)
            tek._dongu(gecmis)
            return self._ozet(t0, plan)
        # 2) uzmanlar sırayla, ortak panoyla
        raporlar = []
        for no, g in enumerate(plan, 1):
            rapor = self._alt_ajan(g["ajan"], g["gorev"], ana_istek, raporlar, no)
            raporlar.append({"ad": ROLLER[g["ajan"]]["ad"], "rol": g["ajan"], "gorev": g["gorev"], "rapor": rapor})
        # 3) sentez + 4) denetim (profile göre; eksikse Uygulayıcı düzeltir, yeniden sentez)
        for tur in range(self.yonetici.profil["duzeltme"] + 1):
            pano = "\n\n".join(f"### {r['ad']}: {r['gorev']}\n{r['rapor']}" for r in raporlar)
            gecmis_sentez = gecmis + [{"role": "user", "content": SENTEZ_ISTEMI.format(pano), "_gizli": True}]
            cevap = self.yonetici._sor(gecmis_sentez, araclarla=False)
            if tur == self.yonetici.profil["duzeltme"]:
                break
            self.olay({"tip": "adim_sonu"})
            self.olay({"tip": "denetim_basladi"})
            kayit = [k for a in self.ajanlar for k in a.arac_kaydi] or ["(hiçbir araç çalışmadı)"]
            kanit = ("\n\nGERÇEKTE ÇALIŞAN ARAÇLAR (kanıt; cevap bununla çelişiyorsa EKSİK yaz, ör. dosya yazıldı deniyor "
                     "ama dosya_yaz yoksa):\n" + "\n".join(f"- {k}" for k in kayit))
            d = self.yonetici._sor(gecmis_sentez + [cevap.asistan_mesaji(), {"role": "user", "content": DENETIM_ISTEMI + kanit}],
                                   araclarla=False, tur="denetim")
            self.olay({"tip": "denetim_bitti"})
            ilk = (d.icerik.strip().splitlines() or ["TAMAM"])[0].upper()
            if "EKSİK" not in ilk and "EKSIK" not in ilk:
                break
            eksik = "\n".join(d.icerik.strip().splitlines()[1:]).strip() or d.icerik
            no = len(raporlar) + 1
            rapor = self._alt_ajan("uygulayici", DUZELT_GOREV.format(eksik), ana_istek, raporlar, no)
            raporlar.append({"ad": "Uygulayıcı", "rol": "uygulayici", "gorev": DUZELT_GOREV.format(eksik), "rapor": rapor})
        # geçmişe yalnız raporların özeti (sonraki mesajlarda bağlam) + son cevap
        ozet = "\n\n".join(f"[{r['ad']}] {r['gorev']}\n{r['rapor'][:1200]}" for r in raporlar)
        gecmis.append({"role": "assistant", "content": f"(Çoklu ajan çalışma notları)\n{ozet}", "_coklu": raporlar})
        gecmis.append(cevap.asistan_mesaji())
        return self._ozet(t0, plan)

    def _ozet(self, t0: float, plan: list[dict]) -> dict:
        girdi = sum(a._girdi for a in self.ajanlar)
        cikti = sum(a._cikti for a in self.ajanlar)
        uretim = sum(a._uretim_sn for a in self.ajanlar)
        return {"sure_sn": round(time.perf_counter() - t0, 1), "girdi_token": girdi, "cikti_token": cikti,
                "adim": sum(a._cagri for a in self.ajanlar), "arac": sum(a._arac_no for a in self.ajanlar),
                "hiz": round(cikti / max(0.1, uretim), 1), "mod": "coklu", "profil": self.yonetici.profil["ad"],
                "ajan_sayisi": len(plan)}
