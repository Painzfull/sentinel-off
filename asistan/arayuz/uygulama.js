"use strict";
// SENTINEL arayüzü. Python'a: api.<metot>() (Promise). Python'dan: window.olaylar([...]).

const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);
const el = (etiket, sinif, metin) => {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  if (metin != null) e.textContent = metin;
  return e;
};
let api = null;
let ayar = {};
let onerilen = [];
let yukluAdlar = [];
let sonModeller = [];
let sonDonanim = null;
let calisiyor = false;
let aktifSohbet = null;
let sonHiz = null;
let profiller = {};

const ARAC = {
  web_ara: ["◍", "Web araması", (a) => a.sorgu],
  sayfa_oku: ["◍", "Sayfa okuma", (a) => a.adres],
  dosya_listele: ["▤", "Klasör", (a) => a.yol || "."],
  dosya_oku: ["▤", "Dosya okuma", (a) => a.yol],
  dosya_ara: ["▤", "Dosyalarda arama", (a) => `${a.aranan}  ${a.yol || ""}`],
  dosya_yaz: ["✎", "Dosya yazma", (a) => a.yol],
  dosya_duzenle: ["✎", "Dosya düzenleme", (a) => a.yol],
  komut_calistir: ["⌘", "Komut", (a) => a.komut],
  ac: ["↗", "Açma", (a) => a.hedef],
  ekran_goruntusu: ["▣", "Ekran görüntüsü", () => ""],
  bellek_kaydet: ["◎", "Belleğe kaydet", (a) => a.bilgi],
  bellek_sil: ["◎", "Bellekten sil", (a) => `#${a.no}`],
};

// ——— markdown ———
marked.setOptions({ gfm: true, breaks: true });
function md(metin, grafikler = true) {
  const kap = el("div", "md");
  kap.innerHTML = DOMPurify.sanitize(marked.parse(metin || ""), { FORBID_TAGS: ["style", "form", "input", "img"] });
  kap.querySelectorAll("pre").forEach((pre) => {
    const kod = pre.querySelector("code");
    if (kod && /language-(grafik|chart)\b/.test(kod.className)) {
      if (grafikler) { grafikKur(pre, kod.textContent); return; }
      pre.classList.add("grafik-bekliyor");   // akış sürerken JSON yarım: grafik cevap bitince çizilir
    }
    const b = el("button", "kopyala", "Kopyala");
    b.onclick = () => { navigator.clipboard.writeText(kod?.innerText || pre.innerText); b.textContent = "Kopyalandı ✓"; };
    pre.appendChild(b);
  });
  return kap;
}

// ——— grafik: modelin ```grafik bloğundaki Chart.js JSON'u (yalnız veri; işlev/kod çalıştırılmaz) ———
const GRAFIK_TURLERI = ["line", "bar", "pie", "doughnut", "radar", "polarArea", "scatter", "bubble"];
const GRAFIK_RENK = ["#FFDC01", "#64d2ff", "#30d158", "#ff9f0a", "#bf5af2", "#ff453a", "#8e9cff", "#ffd60a"];
if (window.Chart) {
  // Arayüz ölçeği body.style.zoom ile uygulanıyor (olcekUygula); Chart.js fare konumunu zoom'lu sayfada yanlış
  // hesaplıyor (ölçek 0,8'de fare %97'deyken %62 sanıyordu: sağ uçtaki değerlere ulaşılamıyordu). Konumu tarayıcının
  // ham koordinatından ve tuvalin ekrandaki gerçek boyutundan yeniden hesapla.
  Chart.register({
    id: "zoomDuzelt",
    beforeEvent(c, args) {
      const e = args.event, n = e.native;
      if (!n || n.clientX == null) return;
      const r = c.canvas.getBoundingClientRect();
      if (!r.width || !r.height) return;
      e.x = ((n.clientX - r.left) * c.width) / r.width;
      e.y = ((n.clientY - r.top) * c.height) / r.height;
      // eksen etiketlerinin üstüne taşsa da en yakın uçtaki noktaya kilitlensin (son tarih kolay okunsun)
      const a = c.chartArea;
      if (a && e.type !== "mouseout" && e.x >= 0 && e.x <= c.width && e.y >= 0 && e.y <= c.height) {
        e.x = Math.min(Math.max(e.x, a.left), a.right);
        e.y = Math.min(Math.max(e.y, a.top), a.bottom);
        args.inChartArea = true;
      } else {
        args.inChartArea = c.isPointInArea(e);
      }
    },
  });
  Chart.defaults.color = "#a1a1a6";
  Chart.defaults.borderColor = "rgba(255,255,255,.08)";
  Chart.defaults.font.family = getComputedStyle(document.documentElement).getPropertyValue("--yazi") || "Segoe UI";
  Chart.defaults.animation.duration = 900;
}
// Modellerin sık JSON hataları: eksik kapanış parantezi, sondaki virgül, fazladan kapanış. Dize içine dokunmadan onarır.
function jsonOnar(metin) {
  let cikti = "", dizede = false, kacis = false;
  const yigin = [];
  for (const c of metin.trim()) {
    if (dizede) {
      cikti += c;
      if (kacis) kacis = false; else if (c === "\\") kacis = true; else if (c === '"') dizede = false;
      continue;
    }
    if (c === '"') { dizede = true; cikti += c; continue; }
    if (c === "{" || c === "[") { yigin.push(c === "{" ? "}" : "]"); cikti += c; continue; }
    if (c === "}" || c === "]") {
      if (yigin[yigin.length - 1] !== c) continue;   // eşi olmayan kapanış: at
      yigin.pop();
      cikti = cikti.replace(/,\s*$/, "") + c;        // "...,}" -> "...}"
      continue;
    }
    cikti += c;
  }
  if (dizede) cikti += '"';
  cikti = cikti.replace(/,\s*$/, "");
  while (yigin.length) cikti += yigin.pop();
  return cikti;
}
function grafikKur(pre, metin) {
  let ayar;
  try {
    try { ayar = JSON.parse(metin); } catch (_) { ayar = JSON.parse(jsonOnar(metin)); }
    if (ayar.type === "line" && (ayar.data?.labels?.length || 0) <= 1) ayar.type = "bar";   // tek nokta çizgide görünmez
    if (!GRAFIK_TURLERI.includes(ayar.type)) throw new Error(`desteklenmeyen tür: ${ayar.type}`);
    const ds = ayar.data?.datasets;
    if (!Array.isArray(ds) || !ds.length || ds.length > 20) throw new Error("datasets 1-20 seri olmalı");
    if (ds.some((d) => !Array.isArray(d.data) || d.data.length > 5000)) throw new Error("her seride data dizisi (en çok 5000)");
  } catch (e) {
    pre.appendChild(el("div", "grafik-hata", `Grafik çizilemedi: ${e.message}`));
    return;
  }
  const vurgu = (getComputedStyle(document.body).getPropertyValue("--sari").trim() || GRAFIK_RENK[0]).toUpperCase();
  let renkler = /^#[0-9A-F]{6}$/.test(vurgu) ? [vurgu, ...GRAFIK_RENK.filter((x) => x.toUpperCase() !== vurgu)] : GRAFIK_RENK;   // ilk seri vurgu renginde
  if (document.body.dataset.tema === "beyaz")   // açık zeminde soluk kalan renklerin koyu tonları
    renkler = renkler.map((x) => ({ "#FFDC01": "#C9A000", "#FFD60A": "#B88A00", "#64D2FF": "#0088C2", "#F5F5F7": "#3A3A3C" })[x.toUpperCase()] || x);
  const tekRenkli = ["line", "radar", "scatter", "bubble"].includes(ayar.type) || ayar.data.datasets.length > 1;
  ayar.data.datasets.forEach((d, i) => {
    const r = renkler[i % renkler.length];
    if (tekRenkli) {
      d.borderColor ??= r;
      d.backgroundColor ??= ayar.type === "line" || ayar.type === "radar" ? r + "33" : r + "cc";
    } else {
      d.backgroundColor ??= d.data.map((_, j) => renkler[j % renkler.length] + "cc");   // pasta/tek seri sütun
      d.borderColor ??= "#000";
    }
    if (ayar.type === "line") {
      d.tension ??= 0.3; d.pointRadius ??= d.data.length > 60 ? 0 : 3;
      d.pointHoverRadius ??= 7; d.pointHoverBorderWidth ??= 2; d.pointHoverBackgroundColor ??= "#000";
    }
    if (ayar.type === "bar") d.hoverBackgroundColor ??= Array.isArray(d.backgroundColor) ? d.backgroundColor.map((c) => c.slice(0, 7)) : r;
  });
  // ——— etkileşim: fare grafiğin her yerinde o noktadaki TÜM serilerin değerini gösteren açılır kutu ———
  const pastaMi = ["pie", "doughnut", "polarArea"].includes(ayar.type);
  const sayilar = (d) => d.data.map((x) => (x && typeof x === "object" ? x.y : x)).filter((x) => typeof x === "number" && isFinite(x));
  const ondalikli = ayar.data.datasets.some((d) => sayilar(d).some((x) => !Number.isInteger(x)));
  const sayiTr = (v) => (typeof v === "number"
    ? v.toLocaleString("tr-TR", { minimumFractionDigits: ondalikli && Math.abs(v) < 1e5 ? 2 : 0, maximumFractionDigits: 2 })
    : v ?? "–");
  ayar.options = { responsive: true, maintainAspectRatio: false, locale: "tr-TR", ...(ayar.options || {}) };
  // okunabilirlik: ölçekleri ayrık iki seri (ör. USD ~49, EUR ~56) ayrı eksenlerde; yoksa biri düz çizgi gibi görünür
  const eksenli = ["line", "bar"].includes(ayar.type);
  if (eksenli && ayar.data.datasets.length === 2 && !ayar.options.scales?.y1) {
    const [a, b] = ayar.data.datasets.map(sayilar);
    const [amin, amax, bmin, bmax] = [Math.min(...a), Math.max(...a), Math.min(...b), Math.max(...b)];
    if (a.length && b.length && (amax < bmin || bmax < amin)) {
      const [d0, d1] = ayar.data.datasets;
      d1.yAxisID = "y1";
      ayar.options.scales = { ...(ayar.options.scales || {}),
        y: { ...(ayar.options.scales?.y || {}), position: "left", ticks: { color: d0.borderColor }, title: { display: true, text: d0.label, color: d0.borderColor } },
        y1: { position: "right", grid: { drawOnChartArea: false }, ticks: { color: d1.borderColor }, title: { display: true, text: d1.label, color: d1.borderColor } } };
    }
  }
  if (eksenli) {   // tarih etiketleri yatay ve seyrek
    ayar.options.scales = ayar.options.scales || {};
    ayar.options.scales.x = { ...(ayar.options.scales.x || {}), ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10, ...(ayar.options.scales.x?.ticks || {}) } };
  }
  ayar.options.interaction = pastaMi ? { mode: "nearest", intersect: true } : { mode: "index", intersect: false, axis: "x" };
  ayar.options.hover = ayar.options.interaction;
  ayar.options.plugins = { legend: { labels: { usePointStyle: true } }, ...(ayar.options.plugins || {}) };
  const modelIpucu = { ...(ayar.options.plugins.tooltip || {}) };
  delete modelIpucu.callbacks; delete modelIpucu.enabled; delete modelIpucu.external;   // JSON'dan işlev gelemez; kapatılamaz
  ayar.options.plugins.tooltip = {
    ...modelIpucu,
    enabled: true, backgroundColor: "rgba(18,18,20,.96)", borderColor: "rgba(255,220,1,.45)", borderWidth: 1,
    padding: 12, cornerRadius: 10, titleColor: "#fff", bodyColor: "#e6e6ea", titleFont: { weight: "600", size: 13 },
    bodyFont: { size: 13 }, bodySpacing: 6, usePointStyle: true, boxPadding: 6, caretSize: 6,
    callbacks: {   // işlevleri arayüz verir; modelin JSON'undan işlev gelmez
      label: (c) => {
        const v = c.raw && typeof c.raw === "object" ? (c.raw.y ?? c.raw.r ?? c.raw) : c.raw;
        let metin = `${c.dataset.label || c.label}: ${sayiTr(v)}`;
        if (pastaMi) {
          const top = c.dataset.data.reduce((t, x) => t + (Number(x) || 0), 0);
          metin = `${c.label}: ${sayiTr(v)}` + (top ? ` (%${((100 * v) / top).toLocaleString("tr-TR", { maximumFractionDigits: 1 })})` : "");
        }
        return metin;
      },
    },
  };
  ayar.plugins = ayar.type === "line" ? [DIKEY_KILAVUZ] : [];
  const kap = el("div", "grafik");
  const tuval = el("canvas");
  kap.appendChild(tuval);
  const ham = el("details", "grafik-veri");
  ham.append(el("summary", null, "Veri (JSON)"), el("pre", null, metin.trim()));
  const sarici = el("div", "grafik-kap");
  sarici.dataset.json = metin;   // tema/vurgu değişince yeniden çizmek için
  sarici.append(kap);
  // özet: her seri için ilk → son, değişim, en düşük/en yüksek (fareyle gezmeden okunabilsin)
  if (eksenli && ayar.data.labels?.length > 1) {
    const ozet = el("div", "grafik-ozet");
    ayar.data.datasets.forEach((d) => {
      const s = d.data.map((x) => (x && typeof x === "object" ? x.y : x));
      const gecerli = s.map((v, i) => [v, i]).filter(([v]) => typeof v === "number" && isFinite(v));
      if (gecerli.length < 2) return;
      const [ilk, ilkI] = gecerli[0], [son, sonI] = gecerli[gecerli.length - 1];
      const enAz = gecerli.reduce((m, x) => (x[0] < m[0] ? x : m)), enCok = gecerli.reduce((m, x) => (x[0] > m[0] ? x : m));
      const yuzde = ilk ? ((son - ilk) / Math.abs(ilk)) * 100 : null;
      const satir = el("div", "grafik-ozet-satir");
      const renk = el("i"); renk.style.background = Array.isArray(d.borderColor) ? d.borderColor[0] : d.borderColor;
      const etiket = (i) => ayar.data.labels[i] ?? "";
      satir.append(renk, el("b", null, d.label || "Değer"),
        el("span", null, `${etiket(ilkI)} ${sayiTr(ilk)} → ${etiket(sonI)} ${sayiTr(son)}`),
        el("span", yuzde == null ? "" : yuzde >= 0 ? "artis" : "azalis",
           yuzde == null ? "" : `${yuzde >= 0 ? "▲ +" : "▼ "}%${Math.abs(yuzde).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}`),
        el("span", "soluk", `en düşük ${sayiTr(enAz[0])} (${etiket(enAz[1])}) · en yüksek ${sayiTr(enCok[0])} (${etiket(enCok[1])})`));
      ozet.appendChild(satir);
    });
    if (ozet.children.length) sarici.appendChild(ozet);
  }
  sarici.appendChild(ham);
  pre.replaceWith(sarici);
  requestAnimationFrame(() => { try { new Chart(tuval, ayar); } catch (e) { kap.replaceWith(el("div", "grafik-hata", `Grafik çizilemedi: ${e.message}`)); } });
}
// çizgi grafikte farenin olduğu x'te ince dikey kılavuz çizgisi
const DIKEY_KILAVUZ = {
  id: "dikeyKilavuz",
  afterDatasetsDraw(c) {
    const a = c.tooltip?.getActiveElements?.();
    if (!a?.length) return;
    const x = a[0].element.x, { top, bottom } = c.chartArea, g = c.ctx;
    g.save(); g.beginPath(); g.moveTo(x, top); g.lineTo(x, bottom);
    g.lineWidth = 1; g.strokeStyle = "rgba(255,220,1,.35)"; g.setLineDash([4, 4]); g.stroke(); g.restore();
  },
};
function grafikleriTemizle() {
  if (window.Chart) Object.values(Chart.instances).forEach((c) => { if (!document.body.contains(c.canvas)) c.destroy(); });
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[href]");
  if (a) { e.preventDefault(); if (/^https?:/.test(a.href)) api.disari_ac(a.href); }
});

// ——— akış ———
const akis = $("#akis");
let tur = null;   // aktif asistan turu
let asama = null; // aktif plan/denetim kartı
let sonPlanKart = null; // "plan gerekmiyor" kararında kaldırılacak kart

function enAlta(zorla) {
  if (zorla || akis.scrollHeight - akis.scrollTop - akis.clientHeight < 180) akis.scrollTop = akis.scrollHeight;
}
function kullaniciEkle(metin, ekler = [], sirada = false) {
  $("#bos")?.remove();
  const t = el("div", "tur kullanici" + (sirada ? " sirada" : ""));
  if (ekler?.length) {
    const k = el("div", "balon-ekler");
    ekler.forEach((e) => {
      if (e.tur === "gorsel" && e.onizleme) {
        const i = el("img");
        i.src = e.onizleme.startsWith("data:") ? e.onizleme : "data:image/jpeg;base64," + e.onizleme;
        i.title = e.ad || "görsel";
        k.appendChild(i);
      } else k.appendChild(el("span", "ek-rozet", "📄 " + (e.ad || "dosya")));
    });
    t.appendChild(k);
  }
  if (metin) t.appendChild(el("div", "balon", metin));
  if (sirada) t.appendChild(el("div", "sira-rozet", "sırada · model bir sonraki adımda görecek"));
  akis.appendChild(t);
  if (!sirada) tur = null;   // çalışma sürerken akan tur bozulmasın
  return t;
}
function turAc() {
  if (tur) return tur;
  $("#bos")?.remove();
  const kap = el("div", "tur asistan");
  akis.appendChild(kap);
  tur = { kap, metin: "", metinEl: null, dusunce: "", dusunceEl: null, kartlar: {}, bekleyenKartlar: [] };
  return tur;
}
let cizimBekliyor = false;
function metinCiz() {
  if (cizimBekliyor) return;
  cizimBekliyor = true;
  requestAnimationFrame(() => {
    cizimBekliyor = false;
    if (asama?.metinEl) {
      const yeni = md(asama.metin);
      asama.metinEl.replaceWith(yeni); asama.metinEl = yeni;
    }
    if (tur?.metinEl) {
      const yeni = md(tur.metin, !calisiyor);
      if (calisiyor) yeni.classList.add("imlec");
      tur.metinEl.replaceWith(yeni); tur.metinEl = yeni;
    }
    enAlta();
  });
}
function icerikEkle(metin) {
  const t = turAc();
  if (!t.metinEl) { t.metin = ""; t.metinEl = el("div", "md imlec"); t.kap.appendChild(t.metinEl); }
  t.metin += metin;
  metinCiz();
}
function dusunceEkle(metin) {
  const t = turAc();
  if (!t.dusunceEl) {
    const d = el("details", "dusunce akiyor");
    d.appendChild(el("summary", null, "Düşünüyor"));
    d.appendChild(el("div", "ic"));
    (asama?.kap || t.kap).appendChild(d);
    if (asama) asama.kap.insertBefore(d, asama.metinEl);
    t.dusunceEl = d; t.dusunce = ""; t.dusunceT0 = performance.now();
  }
  t.dusunce += metin;
  t.dusunceEl.querySelector(".ic").textContent = t.dusunce;
  enAlta();
}
function parcalariKapat() {
  if (!tur) return;
  if (tur.dusunceEl) {
    const sn = tur.dusunceT0 ? ((performance.now() - tur.dusunceT0) / 1000).toFixed(1) : null;
    tur.dusunceEl.classList.remove("akiyor");
    tur.dusunceEl.querySelector("summary").textContent = sn ? `${sn} saniye düşündü` : "Düşündü";
  }
  if (tur.metinEl) {
    tur.metinEl.classList.remove("imlec");
    if (/```(grafik|chart)/.test(tur.metin)) {   // metin tamamlandı: bekleyen grafikleri çiz
      const yeni = md(tur.metin);
      tur.metinEl.replaceWith(yeni);
    }
  }
  tur.metinEl = null; tur.dusunceEl = null;
}

// ajan modu aşamaları (plan / denetim)
function asamaAc(tip, metin) {
  const t = turAc();
  parcalariKapat();
  const kap = el("div", "asama " + tip);
  const ust = el("div", "asama-ust");
  ust.append(el("span", "etiket", tip === "plan" ? "Plan" : "Denetim"),
             el("span", null, tip === "plan" ? "Görev adımlara bölünüyor" : "Cevap istekle karşılaştırılıyor"),
             el("span", "rozet", "…"));
  const metinEl = el("div", "md");
  kap.append(ust, metinEl);
  t.kap.appendChild(kap);
  asama = { tip, kap, metinEl, metin: metin || "" };
  if (tip === "plan") sonPlanKart = kap;
  if (metin) asamaBitir();
  enAlta();
}
function asamaBitir() {
  if (!asama) return;
  parcalariKapat();
  const rozet = asama.kap.querySelector(".rozet");
  const ilk = (asama.metin.trim().split("\n")[0] || "").toUpperCase();
  if (asama.tip === "denetim") {
    const eksik = ilk.includes("EKSİK") || ilk.includes("EKSIK");
    rozet.textContent = eksik ? "Eksik bulundu, düzeltiliyor" : "Tamam ✓";
    rozet.className = "rozet " + (eksik ? "eksik" : "tamam");
    asama.kap.querySelector(".asama-ust span:nth-child(2)").textContent = eksik ? "Sorun bulundu" : "Cevap istekle uyumlu";
  } else {
    const adim = (asama.metin.match(/^\s*\d+[.)]/gm) || []).length;
    rozet.textContent = adim ? `${adim} adım` : "hazır";
    asama.kap.querySelector(".asama-ust span:nth-child(2)").textContent = "Uygulanacak plan";
  }
  const yeni = md(asama.metin);
  asama.metinEl.replaceWith(yeni);
  asama = null;
}

// ——— çoklu ajan: plan listesi ve ajan şeritleri ———
const ROL_AD = { arastirmaci: "Araştırmacı", uygulayici: "Uygulayıcı" };
let disTur = null, aktifSerit = null;
function cokluPlanCiz(plan) {
  if (!asama) return;
  const kap = asama.kap, rozet = kap.querySelector(".rozet");
  kap.querySelector(".asama-ust span:nth-child(2)").textContent = plan.length ? "Görev uzman ajanlara dağıtıldı" : "Doğrudan cevaplanacak";
  rozet.textContent = plan.length ? `${plan.length} ajan` : "araç gerekmiyor";
  const ol = el("ol", "coklu-plan");
  plan.forEach((g) => { const li = el("li", g.ajan); li.append(el("span", "rol", ROL_AD[g.ajan] || g.ajan), el("span", null, g.gorev)); ol.appendChild(li); });
  asama.metinEl.replaceWith(ol);
  parcalariKapat();
  asama = null;
}
function seritAc(no, rol, ad, gorev, rapor) {
  const t = turAc();
  parcalariKapat();
  const s = el("div", `serit ${rol}`);
  const ust = el("div", "serit-ust");
  ust.append(el("span", "dur"), el("span", "rol", ad), el("span", "gorev", gorev), el("span", "no", `#${no}`));
  ust.onclick = () => s.classList.toggle("kapali");
  const govde = el("div", "serit-govde");
  s.append(ust, govde);
  t.kap.appendChild(s);
  if (rapor != null) { govde.appendChild(md(rapor)); s.classList.add("bitti", "kapali"); return; }
  // ajanın düşüncesi, araç kartları ve raporu şeridin içine aksın
  disTur = t; aktifSerit = s;
  tur = { kap: govde, metin: "", metinEl: null, dusunce: "", dusunceEl: null, kartlar: t.kartlar, bekleyenKartlar: [] };
  enAlta();
}
function seritKapat() {
  parcalariKapat();
  const s = aktifSerit;   // sonraki ajan 600 ms dolmadan başlayabilir: kapanacak şeridi sabitle
  if (s) { s.classList.add("bitti"); setTimeout(() => s.classList.add("kapali"), 600); }
  if (disTur) tur = disTur;
  disTur = null;
  aktifSerit = null;
}

// araç kartları
function kartOlustur(id, ad, arg) {
  const t = turAc();
  parcalariKapat();
  const [simge, baslik, ozet] = ARAC[ad] || ["⚙", ad, (a) => JSON.stringify(a)];
  const k = el("div", "kart");
  const ust = el("div", "kart-ust");
  ust.append(el("span", "dur"), el("span", "simge", simge), el("span", "baslik", baslik), el("span", "arg", ozet(arg || {}) || ""), el("span", "sure"));
  ust.onclick = () => k.classList.toggle("acik");
  k.append(ust, el("div", "kart-govde"));
  t.kap.appendChild(k);
  t.kartlar[id] = k;
  enAlta();
  return k;
}
function kartBitir(k, basarili, sonuc, gorsel, sure, grafikler) {
  if (grafikler?.length) {   // araç (python grafik(), doviz_gecmis) grafik üretti: kartın altına, açık çiz
    const kap = el("div", "md arac-grafik");
    grafikler.slice(0, 5).forEach((gr) => { const pre = el("pre"); kap.appendChild(pre); grafikKur(pre, JSON.stringify(gr)); });
    k.after(kap);
  }
  k.classList.add(basarili ? "tamam" : "basarisiz");
  k.querySelector(".onay")?.remove();
  k.classList.remove("onay-bekliyor");
  if (sure != null) k.querySelector(".sure").textContent = `${sure} sn`;
  const g = k.querySelector(".kart-govde");
  g.innerHTML = "";
  if (gorsel) { const i = el("img"); i.src = "data:image/jpeg;base64," + gorsel; g.appendChild(i); }
  let metin = sonuc || "";
  try { metin = JSON.stringify(JSON.parse(metin), null, 2); } catch (_) {}
  g.appendChild(el("pre", null, metin));
  if (!basarili) k.classList.add("acik");
}
function onayGoster(id, ad, ozet) {
  const k = tur?.kartlar[id];
  if (!k) return;
  k.classList.add("onay-bekliyor");
  const o = el("div", "onay");
  o.appendChild(el("pre", null, ozet));
  const b = el("div", "butonlar");
  const evet = el("button", "dugme kucuk", "Onayla");
  const hep = el("button", "dugme hayalet kucuk", "Bu araca hep izin ver");
  const hayir = el("button", "dugme tehlike kucuk", "Reddet");
  const cevap = (kabul, hepsi) => { api.onay_cevap(id, kabul, !!hepsi); o.remove(); k.classList.remove("onay-bekliyor"); };
  evet.onclick = () => cevap(true);
  hep.onclick = () => cevap(true, true);
  hayir.onclick = () => cevap(false);
  hep.title = `${(ARAC[ad] || [, ad])[1]} uygulama kapanana kadar sorulmadan yapılır`;
  b.append(evet, hep, el("span", "bosluk"), hayir);
  o.appendChild(b);
  k.appendChild(o);
  enAlta(true);
  evet.focus();
}

// ——— Python'dan gelen olaylar ———
window.olaylar = (liste) => liste.forEach(isle);
function isle(o) {
  switch (o.tip) {
    case "icerik": icerikEkle(o.metin); break;
    case "dusunce": dusunceEkle(o.metin); break;
    case "plan_basladi": asamaAc("plan"); break;
    case "denetim_basladi": asamaAc("denetim"); break;
    case "plan": case "denetim":
      if (asama) { asama.metin += o.metin; if (!(asama.tip === "plan" && ayar.mod === "coklu")) metinCiz(); }
      break;
    case "plan_bitti": if (o.coklu_plan) cokluPlanCiz(o.coklu_plan); else asamaBitir(); break;
    case "plan_atlandi": sonPlanKart?.remove(); sonPlanKart = null; break;   // model "plan gerekmiyor" dedi
    case "denetim_bitti": asamaBitir(); break;
    case "alt_ajan_basladi": seritAc(o.no, o.rol, o.ad, o.gorev); break;
    case "alt_ajan_bitti": seritKapat(o.no); break;
    case "adim_sonu": parcalariKapat(); break;
    case "arac_basladi": kartOlustur(o.id, o.ad, o.argumanlar); break;
    case "onay": onayGoster(o.id, o.ad, o.ozet); break;
    case "arac_bitti": { const k = tur?.kartlar[o.id]; if (k) kartBitir(k, o.basarili, o.sonuc, o.gorsel, o.sure_sn, o.grafikler); break; }
    case "bilgi": turAc().kap.appendChild(el("div", "not", o.metin)); break;
    case "vram": bildirim(o.metin); break;
    case "hata": parcalariKapat(); turAc().kap.appendChild(el("div", "hata-kutu", o.metin)); calismaBitti(); break;
    case "bitti": {
      parcalariKapat();
      if (o.ozet) {
        const z = o.ozet;
        sonHiz = z.hiz;
        const s = el("div", "istatistik");
        [z.profil, `${z.sure_sn} sn`, `${z.adim} model çağrısı`, z.arac ? `${z.arac} araç` : null,
         `${(z.girdi_token + z.cikti_token).toLocaleString("tr")} token`, `${z.hiz} token/sn`].filter(Boolean)
          .forEach((x) => s.appendChild(el("span", null, x)));
        s.appendChild(el("span", "ucretsiz", "0 ₺"));
        turAc().kap.appendChild(s);
      }
      calismaBitti();
      break;
    }
    case "sohbetler": aktifSohbet = o.aktif; sohbetleriCiz(o.liste); break;
    case "ara_mesaj_alindi": araMesajIletildi(false); break;   // ajan çalışırken gelen mesajı aldı
    case "yeni_tur": araMesajIletildi(true); break;            // iş bitmişti: sıradakiler yeni tur olarak başladı
    case "indirme": indirmeGuncelle(o); break;
    case "indirme_bitti": indirmeBitti(o); break;
  }
}

// ——— gönderme ———
const kutu = $("#mesaj");
const gonderBtn = $("#gonder");
kutu.addEventListener("input", () => { kutu.style.height = "auto"; kutu.style.height = Math.min(kutu.scrollHeight, 260) + "px"; });
kutu.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); gonder(); } });
gonderBtn.onclick = () => (calisiyor ? api.durdur() : gonder());
function onerileriBagla() {
  $$(".oneriler button").forEach((b) => (b.onclick = () => { kutu.value = b.querySelector("span").lastChild.textContent; gonder(); }));
}

async function gonder() {
  const metin = kutu.value.trim();
  if (!metin && !ekler.length) return;
  const gidecek = ekler.map(({ tur: t, ad, base64, yol }) => ({ tur: t, ad, base64, yol }));
  const gosterim = ekler.map((e) => ({ tur: e.tur, ad: e.ad, onizleme: e.onizleme }));
  ekler = []; eklerCiz();
  kutu.value = ""; kutu.style.height = "auto";
  if (calisiyor) {   // çalışırken: mesaj sıraya girer, ajan bir sonraki adımda görür
    const balon = kullaniciEkle(metin, gosterim, true);
    enAlta(true);
    const r = await api.gonder(metin, gidecek);
    if (r.hata) { balon.querySelector(".sira-rozet")?.remove(); balon.appendChild(el("div", "hata-kutu", r.hata)); }
    return;
  }
  kullaniciEkle(metin, gosterim);
  turAc();
  calisiyor = true;
  gonderBtn.classList.add("durdur"); gonderBtn.title = "Durdur";
  kutu.placeholder = "Çalışırken de yazabilirsin; mesajın bir sonraki adımda iletilir…";
  enAlta(true);
  const r = await api.gonder(metin, gidecek);
  if (r.hata) { tur.kap.appendChild(el("div", "hata-kutu", r.hata)); calismaBitti(); }
}

function araMesajIletildi(yeniTur) {
  $$(".tur.kullanici.sirada").forEach((b) => {
    b.classList.remove("sirada");
    const r = b.querySelector(".sira-rozet");
    if (r) { r.textContent = "iletildi ✓"; r.classList.add("iletildi"); setTimeout(() => r.remove(), 2500); }
  });
  if (yeniTur) {
    turAc(); calisiyor = true;
    gonderBtn.classList.add("durdur"); gonderBtn.title = "Durdur";
    kutu.placeholder = "Çalışırken de yazabilirsin; mesajın bir sonraki adımda iletilir…";
    return;
  }
  if (disTur) return;   // çoklu ajan şeridi içinde: akışa dokunma
  // ajanın bundan sonraki çıktısı yeni mesajın altında aksın; açık araç kartları eşleşmeye devam etsin
  const eski = tur;
  parcalariKapat();
  tur = null;
  const t = turAc();
  if (eski) Object.assign(t.kartlar, eski.kartlar);
}

// ——— ekler: 📎, sürükle-bırak, Ctrl+V ———
let ekler = [];   // {tur: gorsel|dosya, ad, base64?, yol?, onizleme?}
const EK_SINIR = 20 * 1024 * 1024;
function eklerCiz() {
  const k = $("#ekCubugu");
  k.innerHTML = "";
  k.classList.toggle("gizli", !ekler.length);
  ekler.forEach((e, i) => {
    const o = el("div", "ek");
    if (e.tur === "gorsel") { const im = el("img"); im.src = e.onizleme; o.appendChild(im); }
    else o.appendChild(el("span", "ek-simge", "📄"));
    o.appendChild(el("span", "ek-ad", e.ad));
    const x = el("button", "ek-sil", "✕");
    x.title = "Kaldır";
    x.onclick = () => { ekler.splice(i, 1); eklerCiz(); };
    o.appendChild(x);
    k.appendChild(o);
  });
  const secili = sonModeller.find((m) => m.ad === ayar.model);
  if (ekler.some((e) => e.tur === "gorsel") && secili?.yetenek && !secili.yetenek.includes("vision"))
    k.appendChild(el("div", "ek-uyari", `⚠ ${secili.ad} görsel okuyamıyor; model seçiciden "görsel" yazan bir model seç (ör. qwen3.5:9b).`));
}
function dosyaOku(f) {
  return new Promise((tamam) => {
    if (f.size > EK_SINIR) { bildirim(`${f.name || "dosya"} 20 MB'tan büyük; eklenmedi.`); return tamam(null); }
    const r = new FileReader();
    const gorsel = (f.type || "").startsWith("image/");
    r.onload = () => tamam({ tur: gorsel ? "gorsel" : "dosya", ad: f.name || (gorsel ? "yapıştırılan-görsel.png" : "dosya"),
                             base64: r.result, onizleme: gorsel ? r.result : null });
    r.onerror = () => tamam(null);
    r.readAsDataURL(f);
  });
}
async function dosyalariEkle(liste) {
  for (const f of liste) { const e = await dosyaOku(f); if (e && ekler.length < 10) ekler.push(e); }
  eklerCiz();
  kutu.focus();
}
kutu.addEventListener("paste", (ev) => {
  const dosyalar = [...(ev.clipboardData?.files || [])];
  if (dosyalar.length) { ev.preventDefault(); dosyalariEkle(dosyalar); }
});
let surukleSayac = 0;
document.addEventListener("dragenter", (ev) => {
  if (![...(ev.dataTransfer?.types || [])].includes("Files")) return;
  surukleSayac++; $("#birakAlani").classList.remove("gizli");
});
document.addEventListener("dragleave", () => { if (--surukleSayac <= 0) { surukleSayac = 0; $("#birakAlani").classList.add("gizli"); } });
document.addEventListener("dragover", (ev) => { if ([...(ev.dataTransfer?.types || [])].includes("Files")) ev.preventDefault(); });
document.addEventListener("drop", (ev) => {
  ev.preventDefault();
  surukleSayac = 0; $("#birakAlani").classList.add("gizli");
  const dosyalar = [...(ev.dataTransfer?.files || [])];
  if (dosyalar.length) dosyalariEkle(dosyalar);
});
$("#ekle").onclick = async () => {
  const secilen = await api.dosya_sec();
  (secilen || []).forEach((e) => {
    if (e.tur === "gorsel") e.onizleme = "data:image/*;base64," + e.base64;
    if (ekler.length < 10) ekler.push(e);
  });
  eklerCiz();
};
function calismaBitti() {
  calisiyor = false;
  asama = null;
  // durdurulan/biten turda cevapsız kalan onaylar: düğmeler kalırsa sonraki turu onaylıyormuş gibi görünür
  $$(".onay").forEach((o) => { o.closest(".kart")?.classList.remove("onay-bekliyor"); o.remove(); });
  if (disTur) { tur = disTur; disTur = null; }
  tur = null;
  gonderBtn.classList.remove("durdur"); gonderBtn.title = "Gönder (Enter)";
  kutu.placeholder = "SENTINEL'e bir şey sor ya da bir iş ver…";
  kutu.focus();
}

// ——— sohbet listesi ———
function sohbetleriCiz(liste) {
  const kap = $("#sohbetListesi");
  kap.innerHTML = "";
  liste.forEach((s) => {
    const d = el("div", "sohbet" + (s.id === aktifSohbet ? " aktif" : ""));
    d.title = s.tarih;
    d.appendChild(el("span", "ad", s.baslik));
    const sil = el("button", "sil", "✕");
    sil.title = "Sil";
    sil.onclick = async (e) => {
      e.stopPropagation();
      if (!confirm(`"${s.baslik}" silinsin mi?`)) return;
      sohbetleriCiz(await api.sohbet_sil(s.id));
      if (s.id === aktifSohbet) temizle();
    };
    d.appendChild(sil);
    d.onclick = () => sohbetAc(s.id);
    kap.appendChild(d);
  });
}
const bosSablon = $("#bos").cloneNode(true);
function gecis(is) {
  akis.classList.add("cikis");
  return new Promise((bitti) => setTimeout(() => {
    try { is(); }
    catch (e) { console.error(e); }   // çizim hatası akışı görünmez (opacity 0) bırakmasın
    finally { requestAnimationFrame(() => akis.classList.remove("cikis")); bitti(); }
  }, 170));
}
function temizle() { return gecis(temizleHemen); }
function temizleHemen() {
  akis.innerHTML = "";
  grafikleriTemizle();
  akis.appendChild(bosSablon.cloneNode(true));
  onerileriBagla();
  tur = null;
  bosBilgisi();
}
async function yeniSohbet() {
  const r = await api.yeni_sohbet();
  if (r.hata) return;
  aktifSohbet = r.id;
  temizle();
  sohbetleriCiz(await api.sohbet_listesi());
  kutu.focus();
}
$("#yeniSohbet").onclick = yeniSohbet;
document.addEventListener("keydown", (e) => { if (e.ctrlKey && e.key.toLowerCase() === "n") { e.preventDefault(); yeniSohbet(); } });

async function sohbetAc(id) {
  const s = await api.sohbet_ac(id);
  if (s.hata) return;
  aktifSohbet = s.id;
  await gecis(() => sohbetiCiz(s));
  sohbetleriCiz(await api.sohbet_listesi());
}
function sohbetiCiz(s) {
  akis.innerHTML = "";
  grafikleriTemizle();
  tur = null;
  for (const m of s.mesajlar) {
    if (m.role === "user") {
      if (!m._gizli && !m._arac_gorseli) kullaniciEkle((m.content || "").replace(/\s*\[Ekli dosyalar: [^\]]*\]\s*$/, ""), m._ekler || []);
      continue;
    }
    if (m.role === "assistant") {
      if (m._plan || m._denetim) { asamaAc(m._plan ? "plan" : "denetim", m.content || "-"); continue; }
      if (m._coklu) { m._coklu.forEach((r, i) => seritAc(i + 1, r.rol, r.ad, r.gorev, r.rapor)); continue; }
      if (m.content) icerikEkle(m.content);
      parcalariKapat();
      if (!m.tool_calls?.length) continue;
      const t = turAc();   // içeriksiz, yalnız tool_calls olan mesajda tur henüz açılmamış olabilir
      m.tool_calls.forEach((c) => {
        t.bekleyenKartlar.push(kartOlustur("g" + Math.random().toString(36).slice(2), c.function.name, c.function.arguments));
      });
    } else if (m.role === "tool") {
      const k = tur?.bekleyenKartlar.shift();
      if (k) kartBitir(k, !m.content.startsWith('{"hata"'), m.content, null, null, m._grafikler);
    }
  }
  parcalariKapat();
  tur = null;
  akis.scrollTop = akis.scrollHeight;
}

// ——— üst çubuk ———
async function ayarla(anahtar, deger) { ayar = await api.ayar_degistir(anahtar, deger); ustCiz(); }
function ustCiz() {
  // araçlar menüsü
  [["#tBellek", "uzun_bellek"], ["#tAraclar", "araclar"], ["#tInternet", "internet"], ["#tOtomatik", "otomatik_onay"]]
    .forEach(([id, k]) => ($(id).checked = !!ayar[k]));
  ["#tInternet", "#tOtomatik"].forEach((id) => $(id).closest(".anahtar-satir").classList.toggle("pasif", !ayar.araclar));
  $("#aOtomatik").checked = !!ayar.otomatik_onay;
  $("#aUzun").checked = !!ayar.uzun_bellek;
  const acik = ayar.araclar ? ["araclar", "internet", "uzun_bellek"].filter((k) => ayar[k]).length : (ayar.uzun_bellek ? 1 : 0);
  const aracDugme = $('[data-acilir="aracMenu"]');
  $("#aracYazi").textContent = !ayar.araclar ? "Araçsız" : ayar.otomatik_onay ? "⚡ Otomatik" : !ayar.internet ? "Çevrimdışı" : "Araçlar";
  aracDugme.classList.toggle("riskli", !!(ayar.araclar && ayar.otomatik_onay));
  aracDugme.title = `Araçlar ve izinler (${acik} açık)`;
  // mod
  $("#modYazi").textContent = { ajan: "Ajan", coklu: "Çoklu ajan" }[ayar.mod] || "Sohbet";
  $("#modIsaret").classList.toggle("ajan", ayar.mod === "ajan");
  $("#modIsaret").classList.toggle("coklu", ayar.mod === "coklu");
  $$("#modMenu [data-mod]").forEach((b) => b.classList.toggle("secili", b.dataset.mod === ayar.mod));
  // profil
  const p = profiller[ayar.profil];
  const sira = ["dusuk", "orta", "yuksek", "maks"].indexOf(ayar.profil) + 1;
  $("#profilYazi").textContent = p ? p.ad : "Orta";
  $("#profilCubuk").classList.toggle("maks", ayar.profil === "maks");
  $$("#profilCubuk i").forEach((i, n) => i.classList.toggle("dolu", n < sira));
  $$("#profilSecenekleri [data-profil]").forEach((b) => b.classList.toggle("secili", b.dataset.profil === ayar.profil));
  profilTablosuCiz();
  // klasör
  const kl = ayar.calisma_klasoru;
  $("#klasorAdi").textContent = kl ? kl.split(/[\\/]/).filter(Boolean).slice(-2).join("\\") : "Klasör seç";
  $("#klasorSec").title = kl || "Dosya araçlarının çalışacağı klasör (seçilmezse kullanıcı klasörü)";
  $("#klasorTam").textContent = kl || "Seçilmedi (kullanıcı klasörü)";
}

// açılır menüler (giriş kutusundaki seçiciler)
function menuleriKapat(haric) {
  $$(".acilir.acik").forEach((m) => { if (m !== haric) { m.classList.remove("acik"); $(`[data-acilir="${m.id}"]`)?.classList.remove("acik"); } });
}
$$("[data-acilir]").forEach((b) => (b.onclick = (e) => {
  e.stopPropagation();
  const m = $("#" + b.dataset.acilir);
  menuleriKapat(m);
  b.classList.toggle("acik", m.classList.toggle("acik"));
}));
$$(".acilir").forEach((m) => m.addEventListener("click", (e) => e.stopPropagation()));
document.addEventListener("click", () => menuleriKapat());
document.addEventListener("keydown", (e) => { if (e.key === "Escape") menuleriKapat(); });
function profilSecenekleriCiz() {
  const kap = $("#profilSecenekleri");
  kap.innerHTML = "";
  ["dusuk", "orta", "yuksek", "maks"].forEach((k, n) => {
    const p = profiller[k];
    if (!p) return;
    const b = el("button", "secenek");
    b.dataset.profil = k;
    const cubuk = el("span", "profil-cubuk" + (k === "maks" ? " maks" : ""));
    for (let i = 0; i < 4; i++) cubuk.appendChild(el("i", i <= n ? "dolu" : ""));
    const metin = el("span");
    metin.append(el("b", null, p.ad), el("small", null, p.not),
                 el("div", "detay", `bağlam ${p.baglam.toLocaleString("tr")} · en çok ${p.max_adim} adım · ${p.duzeltme ? p.duzeltme + " denetim turu" : "denetim yok"}`));
    b.append(cubuk, metin);
    b.onclick = async () => { await ayarla("profil", k); setTimeout(menuleriKapat, 180); };
    kap.appendChild(b);
  });
}
$("#tBellek").onchange = (e) => ayarla("uzun_bellek", e.target.checked);
$("#aUzun").onchange = (e) => ayarla("uzun_bellek", e.target.checked);
function profilTablosuCiz() {
  const kap = $("#profilTablosu");
  if (!kap) return;
  kap.innerHTML = "";
  const dusunme = { kapali: "düşünme yok", low: "az düşünür", medium: "orta düşünür", high: "çok düşünür" };
  Object.entries(profiller).filter(([k]) => !k.startsWith("_")).forEach(([k, p]) => {
    const s = el("div", "profil-satir" + (k === ayar.profil ? " secili" : ""));
    s.append(el("b", null, p.ad), el("span", null, dusunme[p.dusunme]), el("span", null, `bağlam ${p.baglam.toLocaleString("tr")}`),
             el("span", null, `${p.max_adim} adım`), el("span", null, p.duzeltme ? `${p.duzeltme} düzeltme` : "denetim yok"), el("small", null, p.not));
    kap.appendChild(s);
  });
}
$("#tAraclar").onchange = (e) => ayarla("araclar", e.target.checked);
$("#tInternet").onchange = (e) => ayarla("internet", e.target.checked);
async function otomatikDegistir(ac) {
  if (ac && !confirm("Otomatik onay açılırsa SENTINEL dosya yazma, komut çalıştırma ve açma işlemlerini sormadan yapar.\n\nEmin misin?")) { ustCiz(); return; }
  await ayarla("otomatik_onay", ac);
}
$("#tOtomatik").onchange = (e) => otomatikDegistir(e.target.checked);
$("#aOtomatik").onchange = (e) => otomatikDegistir(e.target.checked);
$$("#modMenu [data-mod]").forEach((b) => (b.onclick = async () => { await ayarla("mod", b.dataset.mod); setTimeout(menuleriKapat, 180); }));
async function klasorSec() { menuleriKapat(); await api.klasor_sec(); ayar = (await api.baslangic()).ayar; ustCiz(); }
$("#klasorSec").onclick = klasorSec;
$("#klasorSec2").onclick = klasorSec;
$("#modelYonet").onclick = () => { menuleriKapat(); panelAc("modeller"); };

// ——— model seçici: bu bilgisayara uygunluk (donanımdan hesap) + varsa burada ölçülmüş değerler ———
const YETENEK_AD = { tools: "araç", thinking: "düşünme", vision: "görsel", audio: "ses" };
const sayi = (x, b = 1) => Number(x).toLocaleString("tr", { maximumFractionDigits: b });
function uygunlukYazi(u) {
  if (!u) return "";
  return u.etiket + (u.kaynak === "tahmin" ? " (tahmin)" : "");
}
function olculenYazi(o) {
  if (!o) return "";
  return `Ölçüldü: ${sayi(o.tok_s)} token/sn · işlemci ${sayi(o.cpu_w, 0)} W` + (o.cpu_c ? `, en çok ${sayi(o.cpu_c, 0)} °C` : "");
}
function donanimYazi(d) {
  if (!d) return "";
  return d.vram_gib ? `${d.gpu || "Ekran kartı"} ${sayi(d.vram_gib)} GB + ${sayi(d.ram_gib, 0)} GB RAM` : `Ekran kartı yok · ${sayi(d.ram_gib, 0)} GB RAM`;
}
function modelSeciciCiz(modeller) {
  const kap = $("#modelSecenekleri");
  kap.innerHTML = "";
  $("#modelBaslik").textContent = sonDonanim ? `Model · ${donanimYazi(sonDonanim)}` : "Model";
  const secili = modeller.find((m) => m.ad === ayar.model);
  $("#modelYazi").textContent = secili ? secili.ad : modeller.length ? "Model seç" : "Model yok";
  $("#modelIsaret").className = "isaret uygun u-" + (secili?.uygunluk?.seviye || "");
  $("#modelDugme").title = secili ? `${secili.ad} · ${secili.uygunluk?.etiket || ""}` : "Model";
  if (!modeller.length) { kap.appendChild(el("div", "aciklama", "Yüklü model yok. Aşağıdan indir.")); return; }
  modeller.forEach((m) => {
    const b = el("button", "secenek" + (m.ad === ayar.model ? " secili" : ""));
    const metin = el("span");
    const yet = (m.yetenek || []).map((y) => YETENEK_AD[y]).filter(Boolean).join(" · ");
    metin.append(el("b", null, m.ad),
                 el("small", null, `${uygunlukYazi(m.uygunluk)} · ${sayi(m.boyut_gb)} GB${yet ? " · " + yet : ""}`));
    if (m.olculen) metin.appendChild(el("div", "detay", olculenYazi(m.olculen)));
    b.append(el("span", "isaret uygun u-" + (m.uygunluk?.seviye || "")), metin);
    b.onclick = async () => {
      if (m.uygunluk?.seviye === "kismen" &&
          !confirm(`${m.ad}: ${m.uygunluk.etiket}.\nModelin bir kısmı RAM'de çalışır; işlemci daha çok ısınır.\n\nYine de seçilsin mi?`)) return;
      await ayarla("model", m.ad);
      modelSeciciCiz(sonModeller); modelPaneliCiz(); bosBilgisi();
      setTimeout(menuleriKapat, 180);
    };
    kap.appendChild(b);
  });
}
function bosBilgisi() {
  const bos = $("#bos");
  if (!bos) return;
  bos.querySelector(".uyari-bant")?.remove();
  const bilgi = bos.querySelector("#bosBilgi");
  if (yukluAdlar.length) {
    if (bilgi) bilgi.textContent = `${ayar.model} bu bilgisayarda hazır. Token yok, hesap yok, ücret yok.`;
    return;
  }
  const b = el("div", "uyari-bant");
  b.appendChild(el("span", null, "Henüz model yok. Başlamak için bir model indir (önerilen: qwen3.5:9b, ~6 GB)."));
  const d = el("button", "dugme", "Model indir");
  d.onclick = () => panelAc("modeller");
  b.appendChild(d);
  bos.appendChild(b);
}

// ——— sistem paneli ———
const tarihce = { cpu: [], gpu: [], vram: [] };
let sistemZamanlayici = null;
$("#sistemAc").onclick = () => sistemPaneli(!$("#sistem").classList.contains("acik"));
$("#sistemKapat").onclick = () => sistemPaneli(false);
function sistemPaneli(ac) {
  $("#sistem").classList.toggle("acik", ac);
  document.body.classList.toggle("sistem-acik", ac);
  if (ac) { $("#sistem").scrollTop = 0; $(".sistem-ic").scrollTop = 0; }
  $("#sistemAc").classList.toggle("acik", ac);
  try { localStorage.setItem("sistemPaneli", ac ? "1" : "0"); } catch (_) {}
  clearInterval(sistemZamanlayici);
  if (ac) { sistemOlc(); sistemZamanlayici = setInterval(sistemOlc, 1000); }
}
function olcerCiz(id, yuzde, metin) {
  const e = $(id);
  e.querySelector(".dolu").style.strokeDashoffset = 264 * (1 - Math.min(100, yuzde || 0) / 100);
  e.querySelector("b").textContent = metin;
}
async function sistemOlc() {
  let s;
  try { s = await api.sistem(); } catch (_) { return; }
  const g = s.gpu || {};
  const vramYuzde = g.vram_toplam_gb ? (100 * g.vram_gb) / g.vram_toplam_gb : 0;
  olcerCiz("#oCpu", s.cpu, `${Math.round(s.cpu)}%`);
  olcerCiz("#oGpu", g.kullanim, g.kullanim != null ? `${Math.round(g.kullanim)}%` : "–");
  $("#bRam").style.width = (100 * s.ram_gb) / s.ram_toplam_gb + "%";
  $("#tRam").textContent = `${s.ram_gb} / ${s.ram_toplam_gb} GB`;
  // VRAM: model ve diğer uygulamalar ayrı renkte; Model satırı: modelin ekran kartındaki ve RAM'e taşan kısmı
  const mVram = s.modeller.reduce((t, m) => t + (m.vram_gb || 0), 0);
  const mRam = s.modeller.reduce((t, m) => t + (m.ram_gb || 0), 0);
  const top = g.vram_toplam_gb || 1;
  $("#bVramModel").style.width = Math.min(100, (100 * mVram) / top) + "%";
  $("#bVram").style.width = Math.max(0, vramYuzde - (100 * mVram) / top) + "%";
  $("#tVram").textContent = g.vram_toplam_gb ? `${g.vram_gb.toFixed(1)} / ${g.vram_toplam_gb.toFixed(1)} GB` : "–";
  const mTop = mVram + mRam;
  $("#bModelGpu").style.width = mTop ? (100 * mVram) / mTop + "%" : "0";
  $("#bModelRam").style.width = mTop ? (100 * mRam) / mTop + "%" : "0";
  $("#tModel").textContent = mTop ? `${mVram.toFixed(1)} VRAM` + (mRam > 0.05 ? ` + ${mRam.toFixed(1)} RAM` : "") : "yüklü değil";
  $("#tModel").title = mTop ? `Model ekran kartında ${mVram.toFixed(2)} GB, RAM'de ${mRam.toFixed(2)} GB. Diğer uygulamalar: ${Math.max(0, g.vram_gb - mVram).toFixed(2)} GB VRAM` : "";
  sicaklikCiz("#sGpu", g.sicaklik, g.ad ? null : "NVIDIA kartı yok");
  // işlemci: LibreHardwareMonitor görevi (sensor.py) çalışıyorsa paket sıcaklığı + güç; kurulmamışsa kurulum düğmesi
  const cpuYok = s.sensor === "kurulu_degil" ? "Sıcaklık için sensör kurulmalı"
               : s.sensor === "kurulu" ? "Sensör başlatılıyor…"
               : s.cpu_sicaklik_destek === false ? "Bu bilgisayar Windows'a işlemci sıcaklığı vermiyor" : null;
  sicaklikCiz("#sCpu", s.cpu_sicaklik, cpuYok);
  $("#sCpu small").textContent = s.cpu_w != null ? `İşlemci · ${Math.round(s.cpu_w)} W` : "İşlemci";
  $("#sCpu").title = s.cpu_cekirdek_enb_c != null ? `Paket ${sayi(s.cpu_sicaklik, 0)} °C · en sıcak çekirdek ${sayi(s.cpu_cekirdek_enb_c, 0)} °C · paket gücü ${sayi(s.cpu_w)} W (LibreHardwareMonitor)` : "";
  $("#sensorKur").classList.toggle("gizli", s.sensor !== "kurulu_degil");
  $("#tGuc").textContent = g.guc_w != null ? `${Math.round(g.guc_w)} W` : "–";
  $("#tHiz").textContent = sonHiz != null ? `${sonHiz} t/s` : "–";
  $("#gpuAdi").textContent = g.ad || "NVIDIA ekran kartı bulunamadı";
  for (const [k, v] of [["cpu", s.cpu], ["gpu", g.kullanim || 0], ["vram", vramYuzde]]) {
    tarihce[k].push(v); if (tarihce[k].length > 60) tarihce[k].shift();
  }
  grafikCiz();
  const ym = $("#yukluModel");
  ym.innerHTML = "";
  if (!s.modeller.length) ym.textContent = "Model yüklü değil (ilk mesajda yüklenir, 5 dk boşta kalınca bellekten çıkar).";
  s.modeller.forEach((m) => {
    ym.appendChild(el("b", null, m.ad));
    const bol = el("div", "bolunme");
    const gp = el("div", "g"); gp.style.width = m.gpu_yuzde + "%";
    const cp = el("div", "c"); cp.style.width = 100 - m.gpu_yuzde + "%";
    bol.append(gp, cp);
    ym.appendChild(bol);
    ym.appendChild(el("small", null, `${m.boyut_gb} GB · %${m.gpu_yuzde} ekran kartında, %${100 - m.gpu_yuzde} RAM'de · bağlam ${m.baglam?.toLocaleString("tr") || "?"}`));
    if (s.sigan_baglam && ayar.vram_oto) ym.appendChild(el("small", "vram-not", `✓ VRAM optimizasyonu: bağlam ${s.sigan_baglam.toLocaleString("tr")} ile sınırlandı`));
    if (m.gpu_yuzde < 100) ym.appendChild(el("small", null, "Bir kısmı RAM'de çalıştığı için yavaşlar. Düşük profil, diğer uygulamaları (tarayıcı, oyun başlatıcı) kapatmak ya da Ayarlar > Genel > Ekran kartı kullanımı: Tamamı ekran kartında seçeneği hızlandırır."));
  });
  $(".izin-baslik").classList.toggle("gizli", !s.izinli.length);
  const iz = $("#izinliler");
  iz.innerHTML = "";
  s.izinli.forEach((a) => iz.appendChild(el("span", null, (ARAC[a] || [, a])[1])));
}
function sicaklikCiz(id, derece, yokMetni) {
  const e = $(id), b = e.querySelector("b");
  e.classList.remove("ilik", "sicak");
  if (derece == null) {
    b.textContent = yokMetni || "ölçülüyor…"; b.className = "yok";
    e.querySelector(".ince").style.display = "none";
    return;
  }
  b.className = ""; b.textContent = `${Math.round(derece)}°C`;
  e.querySelector(".ince").style.display = "";
  e.querySelector(".ince div").style.width = Math.min(100, derece) + "%";
  if (derece >= 85) e.classList.add("sicak"); else if (derece >= 70) e.classList.add("ilik");
}
$("#sensorKur").onclick = async () => {
  const b = $("#sensorKur");
  b.disabled = true; b.textContent = "Windows onayı bekleniyor…";
  const r = await api.sensor_kur();
  b.disabled = false; b.textContent = "Sensörü kur";
  if (!r.tamam) bildirim("Sensör kurulamadı ya da onay verilmedi.");
};
$("#bosalt").onclick = async () => { const b = $("#bosalt"); b.disabled = true; b.textContent = "Boşaltılıyor…"; await api.bellegi_bosalt(); b.textContent = "VRAM'i boşalt"; b.disabled = false; };
function grafikCiz() {
  const c = $("#grafik"), x = c.getContext("2d");
  const W = c.width, H = c.height;
  x.clearRect(0, 0, W, H);
  x.strokeStyle = "rgba(255,255,255,.05)"; x.lineWidth = 1;
  [0.25, 0.5, 0.75].forEach((p) => { x.beginPath(); x.moveTo(0, H * p); x.lineTo(W, H * p); x.stroke(); });
  for (const [k, renk] of [["vram", "#bf5af2"], ["gpu", "#64d2ff"], ["cpu", "#FFDC01"]]) {
    const d = tarihce[k];
    if (d.length < 2) continue;
    x.beginPath();
    d.forEach((v, i) => { const px = W - (d.length - 1 - i) * (W / 59), py = H - 6 - (v / 100) * (H - 12); i ? x.lineTo(px, py) : x.moveTo(px, py); });
    x.strokeStyle = renk; x.lineWidth = Math.max(1.5, H / 46); x.lineJoin = "round"; x.stroke();
  }
}

// ——— ayarlar penceresi ———
function panelAc(sekme) {
  $("#perde").classList.remove("gizli");
  $$(".sekmeler [data-sekme]").forEach((b) => b.classList.toggle("secili", b.dataset.sekme === sekme));
  $$(".sekme").forEach((s) => s.classList.toggle("gizli", s.id !== "s-" + sekme));
  if (sekme === "bellek") api.bellek_listesi().then(bellekCiz);
  if (sekme === "modeller") modelleriYenile();
  if (sekme === "gorunum") gorunumCiz();
}

// ——— görünüm: tema + vurgu rengi (veri/ayarlar.json'a kaydedilir, açılışta uygulanır) ———
const TEMALAR = [
  { ad: "siyah", baslik: "Siyah", not: "OLED, saf siyah", zemin: "#000", panel: "#1c1c1e", cizgi: "#2c2c2e" },
  { ad: "gri", baslik: "Gri", not: "Yumuşak koyu", zemin: "#1e1f22", panel: "#2b2d31", cizgi: "#3a3c42" },
  { ad: "beyaz", baslik: "Beyaz", not: "Açık tema", zemin: "#f5f5f7", panel: "#ffffff", cizgi: "#d8d8dc" },
  { ad: "cam", baslik: "Cam", not: "Liquid glass", zemin: "linear-gradient(135deg,#3a2f12,#1b1a4a 55%,#3a1450)", panel: "rgba(255,255,255,.14)", cizgi: "rgba(255,255,255,.3)" },
];
const VURGULAR = [["Sarı", "#FFDC01"], ["Mavi", "#0A84FF"], ["Turkuaz", "#64D2FF"], ["Yeşil", "#30D158"], ["Turuncu", "#FF9F0A"],
                  ["Kırmızı", "#FF453A"], ["Pembe", "#FF375F"], ["Mor", "#BF5AF2"], ["Lacivert", "#5E5CE6"], ["Beyaz", "#F5F5F7"]];
function vurguMetinRengi(hex) {   // açık vurguda siyah, koyuda beyaz yazı
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || "");
  if (!m) return "#000";
  const n = parseInt(m[1], 16), r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? "#000" : "#fff";
}
function temaUygula() {
  document.body.dataset.tema = ayar.tema || "siyah";
  const v = /^#[0-9a-f]{6}$/i.test(ayar.vurgu || "") ? ayar.vurgu : "#FFDC01";
  document.body.style.setProperty("--sari", v);
  document.body.style.setProperty("--vurgu-metin", vurguMetinRengi(v));
  if (window.Chart) {   // grafik yazıları ve ızgarası temaya uysun; açık grafikler yeniden çizilir
    const s = getComputedStyle(document.body);
    Chart.defaults.color = s.getPropertyValue("--ikincil").trim() || "#a1a1a6";
    Chart.defaults.borderColor = s.getPropertyValue("--cizgi").trim() || "rgba(255,255,255,.08)";
    // açık grafikler yeni renklerle yeniden çizilsin (seri renkleri ve eksen yazıları çizimde belirleniyor)
    $$(".grafik-kap[data-json]").forEach((k) => { const pre = el("pre"); k.replaceWith(pre); grafikKur(pre, k.dataset.json); });
    grafikleriTemizle();
    setTimeout(() => Object.values(Chart.instances).forEach((g) => g.resize()), 60);   // yerleşim oturunca tam genişlik
  }
}
function gorunumCiz() {
  const tk = $("#temaSecenekleri");
  tk.innerHTML = "";
  TEMALAR.forEach((t) => {
    const b = el("button", "tema-kart" + ((ayar.tema || "siyah") === t.ad ? " secili" : ""));
    const on = el("div", "tema-onizleme");
    on.style.background = t.zemin;
    [[18, 30], [42, 60]].forEach(([ust, gen], i) => {
      const c = el("i");
      c.style.cssText = `top:${ust}px;background:${i ? t.panel : t.cizgi};${i ? "" : `width:${gen}%;right:auto;`}`;
      on.appendChild(c);
    });
    const nokta = el("i");
    nokta.style.cssText = `top:auto;bottom:8px;left:auto;right:10%;width:14px;height:14px;border-radius:50%;background:${ayar.vurgu || "#FFDC01"}`;
    on.appendChild(nokta);
    b.append(on, document.createTextNode(t.baslik), el("small", null, t.not));
    b.onclick = async () => { await ayarla("tema", t.ad); temaUygula(); gorunumCiz(); };
    tk.appendChild(b);
  });
  const vk = $("#vurguSecenekleri");
  vk.innerHTML = "";
  VURGULAR.forEach(([ad, renk]) => {
    const b = el("button", "vurgu-renk" + ((ayar.vurgu || "").toUpperCase() === renk ? " secili" : ""));
    b.style.background = renk;
    b.title = ad;
    b.onclick = async () => { await ayarla("vurgu", renk); temaUygula(); gorunumCiz(); };
    vk.appendChild(b);
  });
  const ozel = el("label", "vurgu-ozel");
  const girdi = el("input");
  girdi.type = "color";
  girdi.value = /^#[0-9a-f]{6}$/i.test(ayar.vurgu || "") ? ayar.vurgu : "#FFDC01";
  girdi.oninput = () => { document.body.style.setProperty("--sari", girdi.value); document.body.style.setProperty("--vurgu-metin", vurguMetinRengi(girdi.value)); };
  girdi.onchange = async () => { await ayarla("vurgu", girdi.value.toUpperCase()); temaUygula(); gorunumCiz(); };
  ozel.append(girdi, document.createTextNode("Özel renk"));
  vk.appendChild(ozel);
}
$$("[data-panel]").forEach((b) => (b.onclick = () => panelAc(b.dataset.panel)));
$$("[data-sekme]").forEach((b) => (b.onclick = () => panelAc(b.dataset.sekme)));
function panelKapat() {
  const p = $("#perde");
  if (p.classList.contains("gizli") || p.classList.contains("kapaniyor")) return;
  p.classList.add("kapaniyor");
  setTimeout(() => { p.classList.add("gizli"); p.classList.remove("kapaniyor"); }, 210);
}
$("#kapat").onclick = panelKapat;
$("#perde").onclick = (e) => { if (e.target.id === "perde") panelKapat(); };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") panelKapat(); });

async function modelleriYenile() {
  const r = await api.modeller();
  if (r.hata) { durumYaz(false, r.hata); return; }
  sonModeller = r.modeller;
  sonDonanim = r.donanim || sonDonanim;
  if (r.onerilen) onerilen = r.onerilen;
  yukluAdlar = r.modeller.map((m) => m.ad);
  ayar.model = r.secili;
  modelSeciciCiz(r.modeller);
  modelPaneliCiz();
  bosBilgisi();
}
function modelPaneliCiz() {
  const y = $("#yukluModeller");
  y.innerHTML = "";
  if (!sonModeller.length) y.appendChild(el("div", "aciklama", "Yüklü model yok."));
  sonModeller.forEach((m) => {
    const o = el("div", "oge" + (m.ad === ayar.model ? " secili" : ""));
    const b = el("div", "bilgi");
    b.append(el("b", null, m.ad), el("small", null, `${m.parametre} · ${m.nicemleme} · ${sayi(m.boyut_gb)} GB · ${uygunlukYazi(m.uygunluk)}`));
    if (m.olculen) b.appendChild(el("small", "olculen", olculenYazi(m.olculen) + ` · ${m.olculen.tarih}`));
    o.prepend(el("span", "isaret uygun u-" + (m.uygunluk?.seviye || "")));
    const sec = el("button", "dugme lacivert kucuk", m.ad === ayar.model ? "Kullanılıyor" : "Kullan");
    sec.disabled = m.ad === ayar.model;
    sec.onclick = async () => { await ayarla("model", m.ad); modelleriYenile(); };
    const sil = el("button", "dugme tehlike kucuk", "Sil");
    sil.onclick = async () => { if (confirm(`${m.ad} silinsin mi? (${m.boyut_gb} GB yer açılır)`)) { await api.model_sil(m.ad); modelleriYenile(); } };
    o.append(b, sec, sil);
    y.appendChild(o);
  });
  const on = $("#onerilenModeller");
  on.innerHTML = "";
  $("#onerilenBaslik").textContent = sonDonanim ? `Önerilen · bu bilgisayar: ${donanimYazi(sonDonanim)}` : "Önerilen";
  onerilen.forEach((m) => {
    const o = el("div", "oge");
    const b = el("div", "bilgi");
    b.append(el("b", null, m.ad), el("small", null, `${sayi(m.boyut_gb)} GB · ${uygunlukYazi(m.uygunluk)}`), el("small", null, m.not));
    o.appendChild(el("span", "isaret uygun u-" + (m.uygunluk?.seviye || "")));
    const var_ = yukluAdlar.includes(m.ad);
    const d = el("button", var_ ? "dugme hayalet kucuk" : "dugme kucuk", var_ ? "Yüklü ✓" : "İndir");
    d.disabled = var_ || indiriliyor;
    d.onclick = () => indir(m.ad);
    o.append(b, d);
    on.appendChild(o);
  });
}
let indiriliyor = false;
async function indir(ad) {
  if (indiriliyor) return;
  const r = await api.model_indir(ad);
  if (r.hata) return alert(r.hata);
  indiriliyor = true;
  $("#indirme").classList.remove("gizli");
  $("#indirmeMetni").textContent = `${ad}: başlıyor…`;
  $("#indirmeCubuk").style.width = "0";
  modelPaneliCiz();
}
$("#ozelIndir").onclick = () => { const ad = $("#ozelModel").value.trim(); if (ad) indir(ad); };
$("#indirmeIptal").onclick = () => api.indirme_iptal();
function indirmeGuncelle(o) {
  const yuzde = o.toplam ? Math.floor((o.tamam / o.toplam) * 100) : null;
  const gb = (x) => (x / 1e9).toFixed(2);
  $("#indirmeMetni").textContent = yuzde != null ? `${o.ad} · %${yuzde} · ${gb(o.tamam)} / ${gb(o.toplam)} GB` : `${o.ad} · ${o.durum}`;
  if (yuzde != null) $("#indirmeCubuk").style.width = yuzde + "%";
}
function indirmeBitti(o) {
  indiriliyor = false;
  $("#indirmeMetni").textContent = o.hata ? `${o.ad}: ${o.hata}` : `${o.ad} indirildi ✓`;
  if (!o.hata) $("#indirmeCubuk").style.width = "100%";
  modelleriYenile();
}

// genel ayarlar
function genelBagla() {
  $("#aKisa").value = String(ayar.kisa_bellek);
  $("#aGpu").value = ayar.gpu_kullanimi;
  $("#aTutma").value = ayar.tutma;
  $("#aKisa").onchange = (e) => ayarla("kisa_bellek", parseInt(e.target.value, 10));
  $("#aGpu").onchange = (e) => ayarla("gpu_kullanimi", e.target.value);
  $("#aTutma").onchange = (e) => ayarla("tutma", e.target.value);
  $("#aOled").checked = !!ayar.oled;
  $("#aOled").onchange = async (e) => { await ayarla("oled", e.target.checked); oledUygula(); };
  $("#aOledMod").onchange = (e) => oledModu(e.target.checked);
  $("#aKoruyucu").value = String(ayar.koruyucu_dk);
  $("#aKoruyucu").onchange = (e) => ayarla("koruyucu_dk", parseInt(e.target.value, 10));
  $("#aKv").value = ayar.kv_onbellek || "q8_0";
  $("#aKv").onchange = async (e) => { const r = await api.ayar_degistir("kv_onbellek", e.target.value); if (r._hata) { bildirim(r._hata); e.target.value = ayar.kv_onbellek; } else ayar = r; };
  $("#aVram").checked = !!ayar.vram_oto;
  $("#aVram").onchange = (e) => ayarla("vram_oto", e.target.checked);
  $("#aAdres").value = ayar.ollama_adresi;
  $("#aOlcek").value = String(ayar.olcek || 0);
  $("#aOlcek").onchange = async (e) => { await ayarla("olcek", parseFloat(e.target.value)); olcekUygula(); };
  $("#aAdres").onchange = (e) => ayarla("ollama_adresi", e.target.value.trim());
  $("#izinSifirla").onclick = async () => { await api.izinleri_sifirla(); $("#izinSifirla").textContent = "Sıfırlandı ✓"; };
}

// bellek
function bellekCiz(liste) {
  const kap = $("#bellekListesi");
  kap.innerHTML = "";
  if (!liste.length) kap.appendChild(el("div", "aciklama", "Henüz kayıt yok."));
  liste.forEach((k, i) => {
    const o = el("div", "oge");
    const b = el("div", "bilgi");
    b.append(el("span", null, k.bilgi), el("small", null, k.tarih));
    const sil = el("button", "dugme tehlike kucuk", "Sil");
    sil.onclick = async () => bellekCiz(await api.bellek_sil(i + 1));
    o.append(b, sil);
    kap.appendChild(o);
  });
}
$("#bellekEkle").onclick = async () => {
  const v = $("#bellekYeni").value.trim();
  if (!v) return;
  bellekCiz(await api.bellek_ekle(v));
  $("#bellekYeni").value = "";
};

// sağ altta kısa süreli bildirim (VRAM optimizasyonu vb.)
function bildirim(metin) {
  const b = el("div", "bildirim", metin);
  document.body.appendChild(b);
  requestAnimationFrame(() => b.classList.add("gorunur"));
  setTimeout(() => { b.classList.remove("gorunur"); setTimeout(() => b.remove(), 400); }, 6500);
}
function durumYaz(hazir, metin) {
  $("#durum").className = "durum " + (hazir ? "hazir" : "hata");
  $("#durumMetni").textContent = metin;
}

// ——— ölçek: pencere boyutuna göre otomatik ya da sabit (Ayarlar > Genel) ———
const TASARIM = { g: 1380, y: 860 };   // arayüzün %100 göründüğü pencere boyutu (CSS px)
let olcek = 1;
function olcekUygula() {
  const otomatik = Math.min(innerWidth / TASARIM.g, innerHeight / TASARIM.y);
  olcek = ayar.olcek > 0 ? ayar.olcek : Math.round(Math.min(1.4, Math.max(0.85, otomatik)) * 20) / 20;
  document.body.style.zoom = olcek;
  const etkin = innerWidth / olcek;   // ölçek sonrası kullanılabilir genişlik
  document.body.classList.toggle("dar", etkin < 1240);
  document.body.classList.toggle("cok-dar", etkin < 860);
  const c = $("#grafik");
  const dpr = (window.devicePixelRatio || 1) * olcek;   // grafik her ölçekte keskin
  if (c.width !== Math.round(280 * dpr)) { c.width = Math.round(280 * dpr); c.height = Math.round(70 * dpr); grafikCiz(); }
  ustCiz();
}
window.addEventListener("resize", olcekUygula);
document.addEventListener("keydown", (e) => {
  if (!e.ctrlKey) return;
  const adim = { "+": 0.1, "=": 0.1, "-": -0.1, "0": 0 }[e.key];
  if (adim === undefined) return;
  e.preventDefault();
  const yeni = adim === 0 ? 0 : Math.round(Math.min(1.8, Math.max(0.7, olcek + adim)) * 10) / 10;
  ayarla("olcek", yeni).then(() => { $("#aOlcek").value = String(yeni); olcekUygula(); });
});

// ——— OLED koruması: piksel kaydırma, boşta karartma, ekran koruyucu ———
const KAYMA = [[0, 0], [1, 0], [2, 1], [1, 2], [0, 2], [-1, 1], [-2, 0], [-1, -1], [0, -2], [1, -1]];   // ±2 px yörünge
let kaymaSira = 0, sonHareket = Date.now(), kaymaZamanlayici = null;
function oledUygula() {
  document.body.classList.toggle("oled", !!ayar.oled);
  clearInterval(kaymaZamanlayici);
  if (ayar.oled) {
    kaymaZamanlayici = setInterval(() => {
      kaymaSira = (kaymaSira + 1) % KAYMA.length;
      const [x, y] = KAYMA[kaymaSira];
      document.body.style.translate = `${x}px ${y}px`;
    }, 60000);
  } else {
    document.body.style.translate = "";
    document.body.classList.remove("bosta");
  }
}
function hareketVar() {
  sonHareket = Date.now();
  document.body.classList.remove("bosta");
  if ($("#koruyucu").classList.contains("acik")) koruyucuKapat();
}
["mousemove", "mousedown", "keydown", "wheel", "touchstart"].forEach((o) => window.addEventListener(o, hareketVar, { passive: true }));
let koruyucuZamanlayici = null;
function koruyucuAc() {
  const k = $("#koruyucu");
  k.classList.add("acik");
  const tasi = () => {
    const i = k.querySelector(".koruyucu-isaret");
    const s = new Date();
    $("#koruyucuSaat").textContent = s.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
    i.style.left = 10 + Math.random() * 70 + "%";
    i.style.top = 10 + Math.random() * 65 + "%";
  };
  tasi();
  koruyucuZamanlayici = setInterval(tasi, 8000);   // işaret hiçbir yerde uzun durmaz
}
function koruyucuKapat() {
  $("#koruyucu").classList.remove("acik");
  clearInterval(koruyucuZamanlayici);
}
// ——— OLED modu: tam ekran, bütün kenarlar gizli; fare gelince kayarak görünür, 2,5 sn sonra gizlenir ———
let gizleZamanlayici = null, kenarUstunde = false, sonFare = 0;
const UZERINDE_AZAMI_MS = 6000;   // fare panelin üstünde hareketsizse en fazla bu kadar açık kalır
function oledModu(ac) {
  ayarla("oled_mod", ac);
  ayar.oled_mod = ac;
  api.tam_ekran(ac);
  document.body.classList.toggle("oled-mod", ac);
  $("#oledAc").classList.toggle("acik", ac);
  $("#aOledMod").checked = ac;
  kenarUstunde = false;            // ◐'ye tıklayan fare üst çubukta kalınca çubuk kilitlenmesin
  if (ac) kenarlariGoster(1600);   // önce görünür, sonra kayarak çekilir: giriş de animasyonlu olsun
  else document.body.classList.remove("goster", "yaziyor");
}
function kenarlariGoster(sure = 2500) {
  if (!ayar.oled_mod) return;
  document.body.classList.add("goster");
  clearTimeout(gizleZamanlayici);
  gizleZamanlayici = setTimeout(kenarlariGizle, sure);
}
function kenarlariGizle() {
  const menuAcik = $(".acilir.acik") || !$("#perde").classList.contains("gizli");
  const yaziVar = document.activeElement === kutu && kutu.value.trim();
  const uzerinde = kenarUstunde && Date.now() - sonFare < UZERINDE_AZAMI_MS;
  if (uzerinde || menuAcik || yaziVar) { gizleZamanlayici = setTimeout(kenarlariGizle, 1000); return; }
  document.body.classList.remove("goster", "yaziyor");
}
["#yan", "header", "footer", "#sistem"].forEach((s) => {
  $(s).addEventListener("mouseenter", () => (kenarUstunde = true));
  // gizlenen panel imlecin altından çekilince de mouseleave gelir; burada yeniden gösterme (döngü olur)
  $(s).addEventListener("mouseleave", () => (kenarUstunde = false));
});
// Chromium, imleç durduğu hâlde altındaki içerik kayınca sahte mousemove üretir; gizlenen çubuk imlecin
// altından çekilirken bu olay onu geri çağırıp döngüye sokar. Yalnız gerçek hareketi (>3 px) say.
let fareX = null, fareY = null;
window.addEventListener("mousemove", (e) => {
  if (fareX !== null && Math.abs(e.screenX - fareX) + Math.abs(e.screenY - fareY) <= 3) return;
  fareX = e.screenX; fareY = e.screenY;
  sonFare = Date.now();
  kenarlariGoster();
}, { passive: true });
document.addEventListener("keydown", (e) => {
  if (e.key === "F11") { e.preventDefault(); oledModu(!ayar.oled_mod); return; }
  if (!ayar.oled_mod) return;
  // OLED modunda yazmaya başlayınca yalnız yazı kutusu gelir ve odaklanır
  if (e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.target.closest("input, textarea, select")) kutu.focus();
  if (document.activeElement === kutu) {
    document.body.classList.add("yaziyor");
    clearTimeout(gizleZamanlayici);
    gizleZamanlayici = setTimeout(kenarlariGizle, 4000);
  }
});
$("#oledAc").onclick = () => oledModu(!ayar.oled_mod);

// ——— kenar çubuğu daraltma (animasyonlu) ———
function yanCiz() { document.body.classList.toggle("yan-kapali", !!ayar.yan_kapali); $("#yanAc").classList.toggle("acik", !ayar.yan_kapali); }
$("#yanAc").onclick = async () => { await ayarla("yan_kapali", !ayar.yan_kapali); yanCiz(); };
document.addEventListener("keydown", (e) => { if (e.ctrlKey && e.key.toLowerCase() === "b") { e.preventDefault(); $("#yanAc").click(); } });

setInterval(() => {
  const bosSn = (Date.now() - sonHareket) / 1000;
  if (ayar.oled && !calisiyor && bosSn > 60) document.body.classList.add("bosta");
  const dk = Number(ayar.koruyucu_dk) || 0;
  if (dk && !calisiyor && bosSn > dk * 60 && !$("#koruyucu").classList.contains("acik")) koruyucuAc();
}, 5000);

// ——— başlangıç ———
window.addEventListener("pywebviewready", async () => {
  api = window.pywebview.api;
  const b = await api.baslangic();
  ayar = b.ayar; onerilen = b.onerilen; profiller = b.profiller;
  profilSecenekleriCiz();
  olcekUygula();
  oledUygula();
  temaUygula();
  yanCiz();
  if (ayar.oled_mod) oledModu(true);
  genelBagla();
  onerileriBagla();
  sohbetleriCiz(b.sohbetler);
  let panel = "1";
  try { panel = localStorage.getItem("sistemPaneli") ?? "1"; } catch (_) {}
  sistemPaneli(panel === "1");
  const r = await api.ollama_hazirla();
  if (r.hata) { durumYaz(false, r.hata); return; }
  durumYaz(true, "Yerel · çevrimdışı çalışabilir");
  sonModeller = r.modeller; yukluAdlar = r.modeller.map((m) => m.ad); ayar.model = r.secili;
  sonDonanim = r.donanim || null;
  if (r.onerilen) onerilen = r.onerilen;
  modelSeciciCiz(r.modeller);
  bosBilgisi();
  requestAnimationFrame(ustCiz);
  kutu.focus();
});
