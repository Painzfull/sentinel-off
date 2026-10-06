"""Sahte modelle testler (Ollama'ya istek yok): .venv\\Scripts\\python.exe -m pytest testler -q"""
import json
import threading

import pytest

from asistan import ajan as ajan_mod, araclar as araclar_mod, ayarlar, bellek
from asistan.llm import AracCagrisi, Yanit


class SahteOllama:
    """Sırayla hazır yanıtlar döndürür; gelen mesajları kaydeder."""

    def __init__(self, yanitlar):
        self.yanitlar, self.gelen = list(yanitlar), []

    def sohbet(self, model, mesajlar, araclar, dusunme, baglam, parca, iptal, **_):
        self.gelen.append(mesajlar)
        y = self.yanitlar.pop(0)
        if y.icerik:
            parca("icerik", y.icerik)
        return y


@pytest.fixture(autouse=True)
def gecici_veri(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path / "veri")
    monkeypatch.setattr(ayarlar, "BELLEK_DOSYASI", tmp_path / "veri" / "bellek.json")


def _ajan(sahte, klasor, onay=lambda *a: True, **ek):
    ayar = {**ayarlar.VARSAYILAN, "model": "sahte", "calisma_klasoru": str(klasor), "internet": False, **ek}
    olaylar = []
    a = ajan_mod.Ajan(sahte, ayar, olaylar.append, onay, threading.Event(), gorsel=False)
    return a, olaylar


def test_arac_cagrisi_ve_cevap(tmp_path):
    (tmp_path / "not.txt").write_text("merhaba dünya", encoding="utf-8")
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("dosya_oku", {"yol": "not.txt"})]), Yanit(icerik="İçinde 'merhaba dünya' yazıyor.")])
    a, olaylar = _ajan(sahte, tmp_path)
    gecmis = [{"role": "user", "content": "not.txt'de ne var?"}]
    ozet = a.calistir(gecmis)
    assert ozet["adim"] == 2
    arac_sonucu = next(m for m in gecmis if m["role"] == "tool")
    assert "merhaba dünya" in arac_sonucu["content"]
    assert gecmis[-1]["content"].startswith("İçinde")
    assert [o["tip"] for o in olaylar if o["tip"].startswith("arac")] == ["arac_basladi", "arac_bitti"]


def test_reddedilen_komut_calismaz(tmp_path):
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("dosya_yaz", {"yol": "x.txt", "icerik": "a"})]), Yanit(icerik="Tamam.")])
    sorulan = []
    a, _ = _ajan(sahte, tmp_path, onay=lambda aid, ad, ozet: sorulan.append(ad) or False)
    gecmis = [{"role": "user", "content": "x.txt yaz"}]
    a.calistir(gecmis)
    assert sorulan == ["dosya_yaz"]
    assert not (tmp_path / "x.txt").exists()
    assert "reddetti" in next(m for m in gecmis if m["role"] == "tool")["content"]


def test_otomatik_onayda_sorulmaz(tmp_path):
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("dosya_yaz", {"yol": "x.txt", "icerik": "a"})]), Yanit(icerik="Yazdım.")])
    a, _ = _ajan(sahte, tmp_path, onay=lambda *x: pytest.fail("sorulmamalıydı"), otomatik_onay=True)
    a.calistir([{"role": "user", "content": "yaz"}])
    assert (tmp_path / "x.txt").read_text(encoding="utf-8") == "a"


def test_disaridaki_dosyayi_okumak_onayli(tmp_path):
    ic = tmp_path / "ic"
    ic.mkdir()
    (tmp_path / "gizli.txt").write_text("sır", encoding="utf-8")
    a = araclar_mod.Araclar(str(ic), internet=False, gorsel=False)
    assert a._onay_okuma("../gizli.txt") is not None
    assert a._onay_okuma("dosya.txt") is None


def test_bilinmeyen_arac_ve_dongu_uyarisi(tmp_path):
    ayni = AracCagrisi("dosya_listele", {"yol": "."})
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("yok_boyle", {})]), Yanit(arac_cagrilari=[ayni]),
                         Yanit(arac_cagrilari=[ayni]), Yanit(arac_cagrilari=[ayni]), Yanit(icerik="bitti")])
    a, _ = _ajan(sahte, tmp_path)
    gecmis = [{"role": "user", "content": "?"}]
    a.calistir(gecmis)
    araclar = [m["content"] for m in gecmis if m["role"] == "tool"]
    assert "adlı araç yok" in araclar[0]
    assert ajan_mod.DONGU_UYARISI in araclar[-1]


def test_adim_siniri(tmp_path):
    sonsuz = [Yanit(arac_cagrilari=[AracCagrisi("dosya_listele", {"yol": str(i)})]) for i in range(3)]
    sahte = SahteOllama(sonsuz + [Yanit(icerik="özet")])
    monkeypatch_profil = {**ayarlar.PROFILLER["dusuk"], "max_adim": 3}
    ayarlar.PROFILLER["_test"] = monkeypatch_profil
    a, olaylar = _ajan(sahte, tmp_path, profil="_test")
    gecmis = [{"role": "user", "content": "?"}]
    a.calistir(gecmis)
    assert gecmis[-1]["content"] == "özet"
    assert any(o["tip"] == "bilgi" for o in olaylar)


def test_dosya_duzenle_benzersiz_olmali(tmp_path):
    (tmp_path / "k.py").write_text("a = 1\na = 1\n", encoding="utf-8")
    a = araclar_mod.Araclar(str(tmp_path), internet=False, gorsel=False)
    assert "hata" in a.dosya_duzenle("k.py", "a = 1", "a = 2")
    assert "duzenlendi" in a.dosya_duzenle("k.py", "a = 1\na = 1", "a = 2")


def test_baglam_kirpma_kullanici_mesajiyla_baslar():
    mesajlar = []
    for i in range(30):
        mesajlar += [{"role": "user", "content": "x" * 300}, {"role": "assistant", "content": "", "tool_calls": [{}]},
                     {"role": "tool", "content": "y" * 300}, {"role": "assistant", "content": "z" * 300}]
    kirpik = ajan_mod.baglama_sigdir(mesajlar, 1000)
    assert kirpik[0]["role"] == "user"
    assert kirpik[-1] == mesajlar[-1]
    assert len(kirpik) < len(mesajlar)


def test_bellek_istemde_gorunur():
    bellek.kaydet("Kullanıcı kısa cevap sever.")
    bellek.kaydet("Kullanıcı kısa cevap sever.")   # tekrar eklenmez
    assert len(bellek.kayitlar()) == 1
    assert "kısa cevap" in ajan_mod.sistem_istemi({**ayarlar.VARSAYILAN, "model": "m"}, True)
    assert "silindi" in bellek.sil(1)


def test_bulut_modeli_listelenmez(monkeypatch):
    from asistan import llm

    class R:
        ok = True
        def raise_for_status(self): pass
        def json(self):
            return {"models": [{"name": "qwen3.5:9b", "size": 6.6e9, "details": {}},
                               {"name": "gpt-oss:120b-cloud", "size": 0, "details": {}, "remote_host": "https://ollama.com"}]}

    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: R())
    assert [m["ad"] for m in llm.Ollama("http://x").modeller()] == ["qwen3.5:9b"]


def test_ajan_modu_plan_denetim_duzeltme(tmp_path):
    (tmp_path / "a.txt").write_text("42", encoding="utf-8")
    sahte = SahteOllama([
        Yanit(icerik="1. a.txt'yi dosya_oku ile oku\n2. Sayıyı söyle"),                 # plan
        Yanit(arac_cagrilari=[AracCagrisi("dosya_oku", {"yol": "a.txt"})]),             # uygula
        Yanit(icerik="Dosyada bir sayı var."),                                         # eksik cevap
        Yanit(icerik="EKSİK\nSayının kendisi söylenmedi."),                             # denetim
        Yanit(icerik="Dosyadaki sayı 42."),                                            # düzeltme
    ])
    a, olaylar = _ajan(sahte, tmp_path, mod="ajan")
    gecmis = [{"role": "user", "content": "a.txt'deki sayı ne?"}]
    ozet = a.calistir(gecmis)
    assert gecmis[-1]["content"] == "Dosyadaki sayı 42."
    assert any(m.get("_plan") for m in gecmis) and any(m.get("_denetim") for m in gecmis)
    assert ozet["adim"] == 5 and ozet["arac"] == 1
    tipler = [o["tip"] for o in olaylar]
    assert tipler.index("plan_basladi") < tipler.index("arac_basladi") < tipler.index("denetim_basladi")
    assert sahte.yanitlar == []


def test_ajan_modu_denetim_tamamsa_bitirir(tmp_path):
    sahte = SahteOllama([Yanit(icerik="1. Dosyaları listele"), Yanit(icerik="3 dosya var."), Yanit(icerik="TAMAM")])
    a, _ = _ajan(sahte, tmp_path, mod="ajan")
    gecmis = [{"role": "user", "content": "klasörde kaç dosya var, say"}]
    a.calistir(gecmis)
    son_asistan = [m for m in gecmis if m["role"] == "assistant" and not m.get("_plan") and not m.get("_denetim")]
    assert son_asistan[-1]["content"] == "3 dosya var." and any(m.get("_denetim") for m in gecmis)


def test_ajan_modu_selamda_plan_yapmaz(tmp_path):
    sahte = SahteOllama([Yanit(icerik="Merhaba! Nasıl yardımcı olabilirim?")])   # tek çağrı: plan/denetim yok
    a, olaylar = _ajan(sahte, tmp_path, mod="ajan")
    gecmis = [{"role": "user", "content": "merhaba"}]
    a.calistir(gecmis)
    assert len(sahte.gelen) == 1 and not any(o["tip"] == "plan_basladi" for o in olaylar)
    assert gecmis[-1]["content"].startswith("Merhaba!")   # soruyla bitti: "yapmadın" dürtmesi de yok


def test_ajan_modu_plan_gerekmiyorsa_dogrudan_cevaplar(tmp_path):
    sahte = SahteOllama([Yanit(icerik="PLAN GEREKMİYOR"), Yanit(icerik="Python bir programlama dilidir.")])
    a, olaylar = _ajan(sahte, tmp_path, mod="ajan")
    gecmis = [{"role": "user", "content": "Python nedir?"}]
    a.calistir(gecmis)
    assert gecmis[-1]["content"] == "Python bir programlama dilidir." and len(sahte.gelen) == 2   # denetim yok
    assert not any(m.get("_plan") for m in gecmis)   # "PLAN GEREKMİYOR" geçmişte iz bırakmaz
    assert any(o["tip"] == "plan_atlandi" for o in olaylar)


def test_ajan_modu_gorevde_plan_zorunlu(tmp_path):
    # model "plan gerekmiyor" dese de grafik isteği görevdir: uygula + denetle yapılır
    sahte = SahteOllama([Yanit(icerik="PLAN GEREKMİYOR"), Yanit(icerik="Grafik hazır."), Yanit(icerik="TAMAM")])
    a, _ = _ajan(sahte, tmp_path, mod="ajan")
    gecmis = [{"role": "user", "content": "nüfusları grafikle karşılaştır"}]
    a.calistir(gecmis)
    assert any(m.get("content") == ajan_mod.UYGULA_ISTEMI for m in gecmis) and any(m.get("_denetim") for m in gecmis)


def test_onceki_turun_gizli_istemleri_modele_gitmez(tmp_path):
    sahte = SahteOllama([Yanit(icerik="Tamam.")])
    a, _ = _ajan(sahte, tmp_path)
    gecmis = [{"role": "user", "content": "eski soru"},
              {"role": "user", "content": ajan_mod.PLAN_ISTEMI, "_gizli": True},
              {"role": "assistant", "content": "1. plan", "_plan": True},
              {"role": "assistant", "content": "eski cevap"},
              {"role": "tool", "tool_name": "x", "content": "{}", "_grafikler": [{"type": "bar"}]},
              {"role": "user", "content": "yeni soru"}]
    a.calistir(gecmis)
    giden = sahte.gelen[0]
    icerikler = [m.get("content") for m in giden]
    assert ajan_mod.PLAN_ISTEMI not in icerikler and "1. plan" not in icerikler and "eski cevap" in icerikler
    assert all(not k.startswith("_") for m in giden for k in m)


def test_grafik_ciz_araci(tmp_path):
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("grafik_ciz", {
        "tur": "bar", "etiketler": ["2023", "2024"], "kaynak": "TÜİK",
        "seriler": [{"ad": "Türkiye", "degerler": ["85,3", 85.7]}, {"ad": "Almanya", "degerler": [84.5, 84.6]}]})]),
        Yanit(icerik="Türkiye biraz daha kalabalık.")])
    a, olaylar = _ajan(sahte, tmp_path)
    a.calistir([{"role": "user", "content": "nüfusları karşılaştır"}])
    g = next(o for o in olaylar if o["tip"] == "arac_bitti")["grafikler"][0]
    assert g["data"]["datasets"][0]["data"] == [85.3, 85.7] and "TÜİK" in g["options"]["plugins"]["subtitle"]["text"]
    # eksik değer: modele açıklayıcı hata döner, grafik çizilmez
    assert "değer var" in araclar_mod.grafik_ciz("line", ["a", "b"], [{"ad": "x", "degerler": [1]}])["hata"]


def test_python_elle_yazilan_grafik_json_yakalanir_ornek_veri_damgalanir(tmp_path):
    a = araclar_mod.Araclar(str(tmp_path), internet=False, gorsel=False)
    kod = ("import json\n# For demonstration we will create dummy data\n"
           "print(json.dumps({'type':'line','data':{'labels':['a','b'],'datasets':[{'label':'x','data':[1,2]}]}}))")
    s = a.python_calistir(kod)
    g = s["grafikler"][0]
    assert g["type"] == "line" and "Örnek veri" in g["options"]["plugins"]["subtitle"]["text"] and "ÖRNEK" in s["uyari"]
    assert "[grafik üretildi]" in s["cikti"]


def test_kur_gecmisi_aramasinda_dogru_arac_onerilir():
    assert araclar_mod.KUR_GECMIS.search("USDTRY 30 gün fiyatlar")
    assert araclar_mod.KUR_GECMIS.search("dolar kuru geçmiş grafik")
    assert not araclar_mod.KUR_GECMIS.search("Türkiye nüfusu 2019 2023")


def test_calisirken_gelen_mesaj_sonraki_adimda_modele_gider(tmp_path):
    sira = [[], [{"role": "user", "content": "EUR'yu da ekle"}]]   # 1. çağrıda boş, 2. çağrıda bir mesaj
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("dosya_listele", {"yol": "."})]), Yanit(icerik="İkisi de eklendi.")])
    a, _ = _ajan(sahte, tmp_path, _ara_mesaj=lambda: [dict(m, _ara=True) for m in (sira.pop(0) if sira else [])])
    gecmis = [{"role": "user", "content": "dolar grafiği"}]
    a.calistir(gecmis)
    ikinci = sahte.gelen[1]
    ara = [m for m in ikinci if "EUR'yu da ekle" in (m.get("content") or "")]
    assert ara and ara[0]["content"].startswith("[Kullanıcı sen çalışırken")
    assert ajan_mod.onceki_turlari_sadele(gecmis)[0]["content"] == "dolar grafiği"   # ara mesaj yeni tur başlatmaz


def test_python_grafik_yardimcisi_karta_gider(tmp_path):
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("python_calistir", {
        "kod": "grafik('bar', ['A', 'B'], {'Seri': [1, 2.5]}, baslik='Deneme')\nprint('bitti')"})]),
        Yanit(icerik="Grafikte B daha büyük.")])
    a, olaylar = _ajan(sahte, tmp_path, otomatik_onay=True)
    gecmis = [{"role": "user", "content": "grafik çiz"}]
    a.calistir(gecmis)
    bitti = next(o for o in olaylar if o["tip"] == "arac_bitti")
    assert bitti["grafikler"][0]["type"] == "bar" and bitti["grafikler"][0]["data"]["datasets"][0]["data"] == [1.0, 2.5]
    arac = next(m for m in gecmis if m["role"] == "tool")
    assert "```grafik" not in arac["content"] and "gösterildi" in arac["content"] and arac["_grafikler"]


def test_kisa_bellek_son_mesajlar():
    m = []
    for i in range(6):
        m += [{"role": "user", "content": f"s{i}"}, {"role": "assistant", "content": f"c{i}"}]
    assert ajan_mod.kisa_bellek(m, 0) == m
    assert [x["content"] for x in ajan_mod.kisa_bellek(m, 2)] == ["s4", "c4", "s5", "c5"]
    assert ajan_mod.kisa_bellek(m, 1)[0]["content"] == "s5"


def test_uzun_bellek_kapaliyken_okunmaz_yazilmaz(tmp_path):
    bellek.kaydet("Gizli tercih")
    ayar = {**ayarlar.VARSAYILAN, "model": "m", "uzun_bellek": False}
    assert "Gizli tercih" not in ajan_mod.sistem_istemi(ayar, True)
    a, _ = _ajan(SahteOllama([]), tmp_path, uzun_bellek=False)
    assert not any(ad.startswith("bellek_") for ad in a.araclar)


def test_coklu_plan_cozumleme():
    from asistan.coklu import plani_coz
    assert plani_coz('Plan:\n```json\n[{"ajan": "arastirmaci", "gorev": "Kuru bul"}]\n```') == [{"ajan": "arastirmaci", "gorev": "Kuru bul"}]
    assert plani_coz("[]") == [] and plani_coz("anlamsız") == []
    tek = plani_coz('{"ajan": "uygulayici", "gorev": "a"}\n{"ajan": "arastirmaci", "gorev": "b"}')   # köşeli parantezsiz
    assert [g["ajan"] for g in tek] == ["uygulayici", "arastirmaci"]
    assert plani_coz('[{"ajan": "hacker", "gorev": "x"}, {"ajan": "uygulayici", "gorev": "y"}]') == [{"ajan": "uygulayici", "gorev": "y"}]


def test_coklu_ajan_akisi(tmp_path):
    from asistan.coklu import CokluAjan
    (tmp_path / "veri.txt").write_text("sıcaklık 21", encoding="utf-8")
    sahte = SahteOllama([
        Yanit(icerik='[{"ajan": "arastirmaci", "gorev": "veri.txt oku"}, {"ajan": "uygulayici", "gorev": "rapor.txt yaz"}]'),  # plan
        Yanit(arac_cagrilari=[AracCagrisi("dosya_oku", {"yol": "veri.txt"})]),          # araştırmacı
        Yanit(icerik="RAPOR: sıcaklık 21"),
        Yanit(arac_cagrilari=[AracCagrisi("dosya_yaz", {"yol": "rapor.txt", "icerik": "21"})]),   # uygulayıcı
        Yanit(icerik="RAPOR: rapor.txt yazıldı"),
        Yanit(icerik="Sıcaklık 21; rapor.txt'ye yazdım."),                               # sentez
        Yanit(icerik="TAMAM"),                                                          # denetim
    ])
    ayar = {**ayarlar.VARSAYILAN, "model": "sahte", "calisma_klasoru": str(tmp_path), "internet": False,
            "mod": "coklu", "otomatik_onay": True}
    olaylar = []
    c = CokluAjan(sahte, ayar, olaylar.append, lambda *a: True, threading.Event(), gorsel=False)
    gecmis = [{"role": "user", "content": "veri.txt'deki sıcaklığı rapor.txt'ye yaz"}]
    ozet = c.calistir(gecmis)
    assert (tmp_path / "rapor.txt").read_text(encoding="utf-8") == "21"
    assert gecmis[-1]["content"].startswith("Sıcaklık 21")
    assert [r["rol"] for r in gecmis[-2]["_coklu"]] == ["arastirmaci", "uygulayici"]
    assert ozet["ajan_sayisi"] == 2 and ozet["arac"] == 2 and sahte.yanitlar == []
    tipler = [o["tip"] for o in olaylar]
    assert tipler.count("alt_ajan_basladi") == 2 and "denetim_basladi" in tipler


def test_arastirmaci_yazamaz(tmp_path):
    from asistan.coklu import ROLLER
    a, _ = _ajan(SahteOllama([]), tmp_path)
    kisitli = ajan_mod.Ajan(SahteOllama([]), {**a.ayar}, lambda o: None, lambda *x: True, threading.Event(), False,
                            arac_filtresi=set(ROLLER["arastirmaci"]["araclar"]))
    assert "dosya_yaz" not in kisitli.araclar and "komut_calistir" not in kisitli.araclar and "dosya_oku" in kisitli.araclar


def test_niyet_yazip_birakan_ajan_durtulur(tmp_path):
    sahte = SahteOllama([Yanit(icerik="Şimdi x.txt dosyasını yazacağım."),
                         Yanit(arac_cagrilari=[AracCagrisi("dosya_yaz", {"yol": "x.txt", "icerik": "a"})]),
                         Yanit(icerik="x.txt yazıldı.")])
    a, _ = _ajan(sahte, tmp_path, otomatik_onay=True)
    gecmis = [{"role": "user", "content": "x.txt yaz"}]
    a.calistir(gecmis)
    assert (tmp_path / "x.txt").exists() and gecmis[-1]["content"] == "x.txt yazıldı."
    assert a.arac_kaydi == ["dosya_yaz(x.txt) -> başarılı"]


def test_uzun_sayfa_okununca_soru_baglamdan_dusmez():
    """Gerçek hata: dolar kuru sorusu + arama + uzun sayfa 8K bağlamı aşınca soru düşüyor, model cevap yazmıyordu."""
    gecmis = [{"role": "user", "content": "eski soru " * 200}, {"role": "assistant", "content": "eski cevap " * 200},
              {"role": "user", "content": "Bugün dolar/TL kuru kaç?"},
              {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "web_ara", "arguments": {}}}]},
              {"role": "tool", "content": "arama " * 600},
              {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "sayfa_oku", "arguments": {}}}]},
              {"role": "tool", "content": "sayfa " * 2000}]
    kirpik = ajan_mod.baglama_sigdir(gecmis, 2000)
    assert any(m["content"] == "Bugün dolar/TL kuru kaç?" for m in kirpik)
    assert "kısaltıldı" in kirpik[-1]["content"] or "kısaltıldı" in kirpik[-3]["content"]
    assert len(gecmis[-1]["content"]) == len("sayfa " * 2000)   # asıl geçmiş değişmedi


def test_bos_cevapta_yeniden_istenir(tmp_path):
    sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("dosya_listele", {"yol": "."})]),
                         Yanit(icerik="", dusunce="uzun düşünce"),
                         Yanit(icerik="Klasör boş.")])
    a, _ = _ajan(sahte, tmp_path)
    gecmis = [{"role": "user", "content": "klasörde ne var?"}]
    a.calistir(gecmis)
    assert gecmis[-1]["content"] == "Klasör boş." and any(m.get("content") == ajan_mod.BOS_ISTEMI for m in gecmis)


def test_onay_kimlikleri_calistirmalar_arasinda_benzersiz(tmp_path):
    kimlikler = []
    for _ in range(2):
        sahte = SahteOllama([Yanit(arac_cagrilari=[AracCagrisi("dosya_yaz", {"yol": "x.txt", "icerik": "a"})]),
                             Yanit(icerik="Tamam.")])
        a, _ = _ajan(sahte, tmp_path, onay=lambda aid, ad, ozet: kimlikler.append(aid) or True)
        a.calistir([{"role": "user", "content": "yaz"}])
    assert len(kimlikler) == 2 and kimlikler[0] != kimlikler[1]


def test_is_parcacigi_yalniz_ekran_kartinda_sinirlanir():
    from asistan.llm import _secenekler
    assert _secenekler(8192, "otomatik", 4)["num_thread"] == 4
    assert _secenekler(8192, "gpu", 4)["num_thread"] == 4
    assert "num_thread" not in _secenekler(8192, "cpu", 4)        # yalnız işlemcide iş parçacığı = hız
    assert "num_thread" not in _secenekler(8192, "otomatik", 0)   # 0 = Ollama karar verir


def test_uygunluk_donanima_gore():
    from asistan.sistem import uygunluk
    from asistan.sistem import uygunluk_olculen
    bu = {"vram_gib": 8.0, "ram_gib": 31.4}     # RTX 5070 Laptop + 32 GB (6 Ekim ölçümleriyle kalibre, temkinli tahmin)
    assert uygunluk(3.3, bu, gorsel=True)["seviye"] == "tam"      # qwen3.5:4b ölçüm: %100
    assert uygunluk(7.2, bu, gorsel=True)["seviye"] == "kismen"   # gemma4:12b-qat ölçüm: %74, 2,04 GiB RAM
    assert uygunluk(13.8, bu)["seviye"] == "kismen"               # gpt-oss:20b ölçüm: %43
    # ölçülmüş modelde etiket ölçümden: qwen3.5:9b %88 ama RAM'deki 0,73 GiB görsel kodlayıcı
    assert uygunluk_olculen({"gpu_pay": 88, "ram_gib": 0.73})["seviye"] == "tam"
    assert uygunluk_olculen({"gpu_pay": 74, "ram_gib": 2.04})["seviye"] == "kismen"
    assert uygunluk(60, bu)["seviye"] == "sigmaz"
    assert uygunluk(6.6, {"vram_gib": 12.0, "ram_gib": 16})["seviye"] == "tam"
    assert uygunluk(6.6, {"vram_gib": 6.0, "ram_gib": 16}, gorsel=True)["seviye"] == "kismen"
    assert uygunluk(3.3, {"vram_gib": None, "ram_gib": 16})["seviye"] == "cpu"


def _torunlu_komut(saniye: int) -> str:
    """PowerShell -> python: torun süreç boruyu açık tutar (eski subprocess.run burada sonsuza dek bekliyordu)."""
    import sys
    return f"& '{sys.executable}' -c 'import time; time.sleep({saniye})'"


def test_komut_zaman_asiminda_takilmaz(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(araclar_mod, "KOMUT_ZAMAN_ASIMI", 3)
    a = araclar_mod.Araclar(str(tmp_path), internet=False, gorsel=False)
    t0 = time.monotonic()
    sonuc = a.komut_calistir(_torunlu_komut(60))
    assert "bitmedi" in sonuc["hata"] and time.monotonic() - t0 < 20


def test_durdur_komutu_keser(tmp_path):
    import time
    iptal = threading.Event()
    a = araclar_mod.Araclar(str(tmp_path), internet=False, gorsel=False, iptal=iptal)
    threading.Timer(2, iptal.set).start()
    t0 = time.monotonic()
    sonuc = a.komut_calistir(_torunlu_komut(60))
    assert sonuc["hata"] == "Kullanıcı durdurdu." and time.monotonic() - t0 < 20
