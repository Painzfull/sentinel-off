# Tema araştırması (6 Ekim 2026)

Henüz uygulanmadı; kullanıcı birkaç gün SENTINEL'i kullanacak, sonra tema motoru + katalog eklenecek (DURUM.md madde 1).
Etiketler: **[D]** kaynakla doğrulandı · **[Ö]** öneri/çıkarım.

---

## Bölüm 1 — Liquid Glass (web/Chromium/WebView2 için)

### 0. Mevcut `cam` temasının sorunları (stil.css sonundaki body[data-tema="cam"] bloğu)
1. **[D] Backdrop Root:** `.acilir` menüler `.giris`'in içinde; `.giris`'e `backdrop-filter` verilince menüler arkadaki
   sohbeti değil yalnız `.giris`'i görür (https://drafts.csswg.org/filter-effects-2/). **[Ö]** Camı öğenin kendisine
   değil `::before` sözde öğesine ver (menüler `::before`'un kardeşi olur; `position:fixed` alt öğeler de bozulmaz).
2. **[Ö]** `backdrop-filter` 17 seçicide; içerik öğelerinde (balon, kart, pre) gereksiz ve HIG'e aykırı. Apple camı
   yalnız gezinme/kontrol katmanında kullanır; arka plan zaten bulanık ve durağan, içerikte yarı saydam dolgu yeter.
3. **[Ö]** Sonsuz animasyonlar (`.imlec`, `details.dusunce.akiyor`, `.serit .dur`, `.kart .dur`) cam içinde: filtre
   her karede yeniden hesaplanabilir.
4. **[Ö]** `body::before { filter: blur(30px) }` gereksiz (radyal gradyan zaten yumuşak); blur yalnız resimde gerekli.
5. **[D/Ö]** `header`/`footer` üzerindeki `filter 3s` geçişi: filter alınca Backdrop Root olurlar, 3 sn yeniden çizim.

### 1. Apple'a göre Liquid Glass [D]
Kaynaklar: https://developer.apple.com/videos/play/wwdc2025/219/ · https://developer.apple.com/videos/play/wwdc2025/356/ ·
https://developer.apple.com/design/human-interface-guidelines/materials · https://wwdcnotes.com/documentation/wwdc25-219-meet-liquid-glass/
- **Kırılma (lensing):** ışığı gerçek zamanlı büker; arkadaki içerik özellikle kenarlarda bükülür.
- **Speküler parlama:** geometriye uygun parlamalar silueti tanımlar; bazen cihaz hareketine tepki verir.
- **Uyarlanır gölge:** metin üstünde gölge koyulaşır, düz açık zeminde azalır.
- **Etkileşimde içten aydınlanma:** dokunulan noktadan yayılır; öğe "jel gibi" esner.
- **Renklendirme (tint):** seçilen renkten ton aralığı, alttaki parlaklığa eşlenir; yalnız birincil eylemlerde.
- **Boyuta bağlı kalınlık:** büyük cam daha kalın, gölge daha derin, kırılma daha belirgin.
- **Açık/koyu dönüşümü:** küçük öğeler arka plana göre açık ↔ koyu.
- **Regular / Clear:** Regular uyarlanır, çoğu durumda. Clear kalıcı daha saydam, okunurluk için karartma katmanı
  gerekir; yalnız zengin medya arka planında. İkisi karıştırılmaz.
- **Katman kuralları:** cam içeriğin üstünde yüzen işlevsel katman; içerikte kullanılmaz; "glass on glass" yok.
- **Eşmerkezlilik:** Fixed / Capsule (yarıçap = yükseklik/2) / Concentric (iç yarıçap = dış − dolgu).
- **Scroll edge effect:** Soft (varsayılan, içerik camın altında solar) / Hard (daha opak sınır, macOS).
- **Erişilebilirlik:** Reduce Transparency → daha buzlu; Increase Contrast → siyah/beyaz + kenarlık; Reduce Motion.
- Bileşenler: (a) bulanıklık + doygunluk, (b) kenarda kırılma, (c) ışık açısına bağlı kenar parlaması, (d) renk/karartma,
  (e) uyarlanır gölge, (f) etkileşimde parlama, (g) eşmerkezli/kapsül köşe, (h) kaydırma kenarında yumuşak solma.

### 2. Web/CSS teknikleri
- **Temel buzlu cam (ucuz) [D]:** `backdrop-filter: blur(16px) saturate(180%)` + yarı saydam zemin + ince kenarlık
  (https://dev.to/devyatov/liquid-glass-on-the-web-6-ways-to-build-it-with-css-and-svg-3m07).
- **SVG kırılma `backdrop-filter: url(#id)` [D]:** yalnız Chromium (WebView2'de çalışır; Safari/Firefox çizmez,
  `@supports` yakalayamaz). Kenar kırılması için `feImage` yer değiştirme haritası: R = x kayması, G = y, 128 = yok.
  kube.io haritayı Snell yasasıyla hesaplar; boyut değişince harita yeniden üretilmeli
  (https://kube.io/blog/liquid-glass-css-svg/, https://www.buildmvpfast.com/blog/liquid-glass-css-backdrop-filter-recipes-2026).
- **Renk sapması [D]:** R/G/B için üç `feDisplacementMap` (ör. −148/−150/−152) + `feColorMatrix` + `feBlend screen`
  (https://gist.github.com/rebane2001/8ba35ad6e1b17c4cb5b2b2431d9e992c); maliyet ~3 kat.
- **Turbulence [D]:** boyuttan bağımsız ama organik dalga; Apple'daki kenar merceği değil; filtre bölgesi taşma payı ister.
- **Kenar parlaması [D/Ö]:** inset box-shadow (üst 1 px beyaz, alt 1 px koyu) + `mask-composite: exclude` ile gradyan
  kenarlık (Chrome 120+; https://benfrain.com/how-to-create-rounded-gradient-borders-with-any-background-in-css/). Ucuz.
- **Squircle [D]:** `corner-shape: squircle` Chrome/Edge 139+ (https://squircle.js.org/blog/squircles-in-css);
  backdrop kırpmasıyla uyumu test edilmeli.
- **[D]** `prefers-reduced-transparency` Chrome/Edge 118+, Windows "Saydamlık efektleri"ne bağlı
  (https://developer.chrome.com/blog/css-prefers-reduced-transparency).
- `feDisplacementMap` içinde `color-interpolation-filters="sRGB"` verilmezse 128 kayar (yaygın bilgi, doğrulanmadı).
- **Ucuz:** gradyan, inset gölge, maske, durağan gürültü dokusu, durağan zemin üstünde tek blur.
  **Pahalı:** kayan içerik üstünde blur, SVG displacement (özellikle RGB üçlüsü), üst üste cam, blur animasyonu.

### 3. Performans
- **[D]** Durağan zemin üstündeki panel ~bedava; içerik kayarken filtre her karede yeniden hesaplanır. Ekranda en çok
  3-4 cam; blur animasyonu yok (opacity/transform kullan); `will-change` VRAM yer ve Backdrop Root oluşturur.
- **[Ö] Kademeler:** Ağır cam (kırılma + ışık + gölge) yalnız `.giris`, `.acilir`, `.pencere`. Hafif cam (yalnız blur)
  `#yan`, `header`, `.sistem`. İçerik: `backdrop-filter` yok, yarı saydam dolgu.
- **[Ö] Boşta yeniden çizimi önle:** cam içinde sonsuz animasyon yok; hover `@property` ile 300 ms geçiş; yanıt akarken
  (`body.akiyor`) kırılmayı kapat (LLM de GPU kullanıyor); eski mesajlara `content-visibility: auto;
  contain-intrinsic-size: auto 120px`; listeye `contain: layout style` (paint değil, menüleri kırpar).
- **[Ö] Doğrulama:** `webview.start(debug=True)` → DevTools Rendering: Paint flashing, Layer borders, Frame Rendering
  Stats; 10 sn boşta kayıtta kare üretilmemeli; textarea imleci `.giris` filtresini tetikliyor mu bakılmalı.

### 4. Önerilen ayar seti [Ö]
| Ayar | Değişken / öznitelik | Varsayılan | Aralık |
|---|---|---|---|
| Cam türü | `data-cam-stil` normal/seffaf | normal | — |
| Ton | `data-cam-ton` koyu/acik/sistem | koyu | — |
| Bulanıklık | `--cam-blur` | 18px | 0–40px |
| Dolgu opaklığı | `--cam-saydam` | .16 (seffaf .06) | .03–.9 |
| Vurgu karışımı | `--cam-vurgu` | 6% | 0–30% |
| Doygunluk | `--cam-doyum` | 170% | 100–220% |
| Parlaklık | `--cam-parlak` | 1.05 | .8–1.3 |
| Kırılma | `data-cam-kirilma` / `--cam-kirilma` | açık / 30 | 0–80 px |
| Kenar (bezel) | `--cam-bezel` | 16px | 6–32px |
| Renk sapması | `data-cam-rgb` | kapalı | 0–6 |
| Işık yoğunluğu / açısı | `--cam-isik` / `--cam-isik-aci` | .6 / 135deg | 0–1 / 0–360 |
| Gölge | `--cam-golge` | .45 | 0–1 |
| Köşe yarıçapı / şekli | `--yaricap` / `data-kose` | 22px / round | 8–32px; round/squircle |
| Arka plan | `data-cam-arka` aurora/gece/okyanus/duz/resim | aurora | — |
| Duvar kâğıdı bulanıklık / karartma | `--cam-arka-blur` / `--cam-karartma` | 24px / .35 | 0–60px / 0–.7 |
| Hover ışıması | `data-cam-hareket` | açık | Reduce Motion'da kapalı |
| Saydamlığı azalt | `data-azalt` otomatik/acik/kapali | otomatik | — |
| Kontrastı artır | `data-kontrast` | kapalı | — |
| Kaydırma kenarı | `data-kenar` yumusak/sert/kapali | yumusak | — |
| Kalite | `data-kalite` tam/dengeli/hafif | dengeli | — |
| Yanıt akarken sadeleştir | `data-akis-sade` | açık | — |
| Yazı boyutu / yoğunluk | `--yazi-boy` / `data-yogunluk` | 15px / normal | 13–18px; sıkı/normal/ferah |

Kalite: **Tam** = kırılma `.giris`/`.acilir`/`.pencere` (+ isteğe bağlı renk sapması); **Dengeli** = kırılma yalnız
`.giris`/`.pencere`; **Hafif** = backdrop-filter yok, bulanık zemin üstünde dolgu.

### 5. Uygulama taslağı (Chromium 154) [Ö]
```css
@property --cam-parla { syntax: "<number>"; inherits: true; initial-value: 0; }
body[data-tema="cam"] {
  --cam-blur: 18px; --cam-doyum: 170%; --cam-parlak: 1.05;
  --cam-saydam: .16; --cam-renk: 24 24 30; --cam-vurgu: 6%;
  --cam-isik: .6; --cam-isik-aci: 135deg; --cam-golge: .45; --yaricap: 22px;
  --cam-dolgu: rgb(from color-mix(in srgb, var(--sari) var(--cam-vurgu), rgb(var(--cam-renk))) r g b / var(--cam-saydam));
  --cam-arka: radial-gradient(38% 34% at 18% 22%, color-mix(in srgb, var(--sari) 42%, transparent), transparent 72%),
              radial-gradient(36% 40% at 84% 18%, rgb(94 92 230 / .42), transparent 72%),
              radial-gradient(44% 40% at 62% 88%, rgb(191 90 242 / .32), transparent 72%), #07070c;
  background: transparent;
}
body[data-tema="cam"][data-cam-ton="acik"] { --cam-renk: 250 250 252; --cam-saydam: .24; --cam-parlak: 1.1; }
body[data-tema="cam"][data-cam-stil="seffaf"] { --cam-saydam: .06; --cam-doyum: 140%; --cam-blur: 8px; }
body[data-tema="cam"]::before { content: ""; position: fixed; inset: 0; z-index: -1; pointer-events: none; background: var(--cam-arka); }
body[data-tema="cam"][data-cam-arka="resim"]::before {
  inset: -4%; background: center / cover no-repeat var(--cam-resim);
  filter: blur(var(--cam-arka-blur, 24px)) brightness(calc(1 - var(--cam-karartma, .35)));
}
/* cam ::before'da (Backdrop Root ve fixed sorununu önler) */
body[data-tema="cam"] :is(.giris, .acilir, .pencere, #yan, header, .sistem) {
  position: relative; isolation: isolate; background: transparent; backdrop-filter: none;
  box-shadow: 0 12px 36px rgb(0 0 0 / calc(.6 * var(--cam-golge))); transition: --cam-parla .3s ease;
}
body[data-tema="cam"] .acilir { position: absolute; }
body[data-tema="cam"] :is(.giris, .acilir, .pencere) { border-radius: var(--yaricap); border-color: transparent; }
body[data-tema="cam"] :is(.giris, .acilir, .pencere, #yan, header, .sistem)::before {
  content: ""; position: absolute; inset: 0; z-index: -1; border-radius: inherit; pointer-events: none;
  background: var(--cam-dolgu);
  backdrop-filter: blur(calc(var(--cam-blur) * .7)) saturate(var(--cam-doyum)) brightness(var(--cam-parlak));
}
body[data-tema="cam"] :is(.giris, .acilir, .pencere)::before {
  backdrop-filter: var(--cam-url,) blur(var(--cam-blur)) saturate(var(--cam-doyum)) brightness(var(--cam-parlak));
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 .06 0 0 0 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
body[data-cam-kirilma="kapali"] :is(.giris, .acilir, .pencere)::before,
body.akiyor[data-akis-sade="acik"] :is(.giris, .acilir, .pencere)::before {
  backdrop-filter: blur(var(--cam-blur)) saturate(var(--cam-doyum)) brightness(var(--cam-parlak));
}
body[data-tema="cam"] :is(.giris, .acilir, .pencere)::after {   /* speküler kenar */
  content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; padding: 1px;
  background: linear-gradient(var(--cam-isik-aci),
    rgb(255 255 255 / calc((.55 + .3 * var(--cam-parla)) * var(--cam-isik))) 0%,
    rgb(255 255 255 / calc(.06 * var(--cam-isik))) 30% 70%,
    rgb(255 255 255 / calc((.25 + .2 * var(--cam-parla)) * var(--cam-isik))) 100%);
  mask-image: linear-gradient(#000 0 0), linear-gradient(#000 0 0);
  mask-clip: content-box, border-box; mask-composite: exclude;
  box-shadow: inset 0 1px 0 rgb(255 255 255 / calc(.3 * var(--cam-isik))), inset 0 -1px 0 rgb(0 0 0 / .25);
}
body[data-tema="cam"]:not([data-cam-hareket="kapali"]) :is(.giris, .acilir, .pencere):is(:hover, :focus-within) { --cam-parla: 1; }
body[data-tema="cam"] :is(.balon, .kart, .md pre, .serit, .asama, .grafik-kap, .oneriler button, .olcer, .sicaklik, .kucuk-kartlar div, .liste, .sekmeler) {
  backdrop-filter: none; background: rgb(255 255 255 / .05); border: 1px solid rgb(255 255 255 / .08);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / calc(.12 * var(--cam-isik)));
}
body[data-tema="cam"] .giris .secici { border-radius: 999px; }
body[data-tema="cam"] .acilir .secenek { border-radius: max(6px, calc(var(--yaricap) - 6px)); }
body[data-kose="squircle"] :is(.giris, .acilir, .pencere) { corner-shape: squircle; }
body[data-tema="cam"][data-azalt="1"] { --cam-saydam: .88; --cam-doyum: 100%; }
body[data-tema="cam"][data-azalt="1"] :is(.giris, .acilir, .pencere, #yan, header, .sistem)::before { backdrop-filter: blur(var(--cam-blur)); }
body[data-tema="cam"][data-kontrast="yuksek"] :is(.giris, .acilir, .pencere)::after { background: rgb(255 255 255 / .6); }
@media (prefers-reduced-motion: reduce) { body[data-tema="cam"] * { transition-duration: 0s !important; } }
body[data-tema="cam"][data-kalite="hafif"] *::before { backdrop-filter: none !important; }
body[data-tema="cam"][data-kalite="hafif"] { --cam-saydam: .5; }
```
```html
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs id="camDefs">
  <filter id="cam-k" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
    <feImage x="0" y="0" width="1" height="1" preserveAspectRatio="none" result="h"/>
    <feDisplacementMap in="SourceGraphic" in2="h" scale="-30" xChannelSelector="R" yChannelSelector="G"/>
  </filter>
</defs></svg>
```
```js
// Kenar merceği haritası: kenarda R/G gradyanı, ortada nötr 128. Negatif scale içeriği içeri doğru örnekler.
function camHarita(w, h, r, b) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
  let g = x.createLinearGradient(0, 0, w, 0); g.addColorStop(0, '#000'); g.addColorStop(1, '#f00'); x.fillStyle = g; x.fillRect(0, 0, w, h);
  x.globalCompositeOperation = 'lighter';
  g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#000'); g.addColorStop(1, '#0f0'); x.fillStyle = g; x.fillRect(0, 0, w, h);
  x.globalCompositeOperation = 'source-over'; x.filter = `blur(${b / 2}px)`; x.fillStyle = 'rgb(128,128,0)';
  x.beginPath(); x.roundRect(b, b, w - 2 * b, h - 2 * b, Math.max(0, r - b)); x.fill();
  return c.toDataURL();
}
const camBagli = [];
function camKirilmaBagla(el, i) {
  const f = document.getElementById('cam-k').cloneNode(true); f.id = 'cam-k-' + i;
  document.getElementById('camDefs').appendChild(f);
  const img = f.querySelector('feImage'), dm = f.querySelector('feDisplacementMap');
  const guncelle = () => {
    const w = el.offsetWidth, h = el.offsetHeight; if (!w || !h) return;
    const s = getComputedStyle(document.body);
    const r = parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0;
    const b = parseFloat(s.getPropertyValue('--cam-bezel')) || 16;
    img.setAttribute('width', w); img.setAttribute('height', h);
    img.setAttribute('href', camHarita(w, h, r, b));
    dm.setAttribute('scale', -(parseFloat(s.getPropertyValue('--cam-kirilma')) || 30));
  };
  let t; new ResizeObserver(() => { clearTimeout(t); t = setTimeout(guncelle, 120); }).observe(el);
  el.style.setProperty('--cam-url', `url(#${f.id})`); guncelle(); camBagli.push(guncelle);
}
const camKirilmaYenile = () => camBagli.forEach(f => f());
document.querySelectorAll('.giris, .acilir, .pencere').forEach(camKirilmaBagla);
```
- **Renk sapması (isteğe bağlı):** tek `feDisplacementMap` yerine üç geçiş (−30/−32/−34, result dr/dg/db), her biri
  `feColorMatrix` ile tek kanala, `feBlend mode="screen"` ile birleştir; yalnız "Tam" kalitede ve `.giris` için.
- **Yumuşak kaydırma kenarı:** `mask-image: linear-gradient(transparent, #000 24px, #000 calc(100% - 32px), transparent);`
- **DevTools'ta denenmeli:** `isolation:isolate` + `::before` z-index −1 ile backdrop doğru mu; `feImage` öğenin sol üst
  köşesine oturuyor mu; `corner-shape` + backdrop kırpması; imleç filtreyi yeniden tetikliyor mu.
- Ek kaynaklar: https://blog.logrocket.com/how-create-liquid-glass-effects-css-and-svg/ ·
  https://github.com/mfreed7/backdrop-filter-feature

---

## Bölüm 2 — IDE temaları ve tasarım sistemleri kataloğu

35 temanın tüm değişkenleri (22 değişken + color-scheme + 8 renkli grafik paleti) açılmış hâlde:
`tema_katalogu/temalar.json` (satır başına bir tema); türetme ve WCAG kontrast denetimi: `tema_katalogu/temalar.py`.

### 1. IDE/editör/terminal görünüm özellikleri
- **VS Code [D]:** renk teması, dosya/ürün simge teması, `workbench.colorCustomizations` (`"[Tema Adı]": {...}` ile temaya
  özel), token/semantik renk özelleştirme, OS ile eşleşme (`window.autoDetectColorScheme`, preferredDark/Light/HighContrast),
  "Custom CSS and JS Loader" eklentisi (Synthwave '84 neon parlaması böyle).
- **JetBrains [D]:** Islands (2025.3'ten beri varsayılan; yuvarlak adacık paneller), açık/koyu/yüksek kontrast, Sync with
  OS, arayüz yazı tipi/boyutu, Zoom, Compact mode, renk körlüğü ayarı, kontrastlı kaydırma çubuğu, arka plan resmi.
- **Windows Terminal [D]:** açık/koyu çift şema, yazı tipi + OpenType özellikleri (`liga: 0`) + değişken eksenler,
  `retroTerminalEffect` (CRT), HLSL gölgelendirici, `opacity` + `useAcrylic` (Win11'de Mica), arka plan resmi (+ masaüstü
  duvar kâğıdı), imleç şekli, `adjustIndistinguishableColors`, odak dışı görünüm.
- **Warp [D]:** YAML tema, gradyan arka plan, `background_image` + opaklık, pencere opaklığı/bulanıklığı.
- **Zed [D]:** system/light/dark, `theme_overrides`, arayüz/editör/terminal/markdown için ayrı yazı tipleri, ligatür,
  `background.appearance` opaque/transparent/blurred.
- **Fluent [D]:** Mica uzun ömürlü pencerenin tabanı; odak dışında nötre düşer; saydamlık kapalı/pil tasarrufu/yüksek
  kontrastta düz yedek renk.
- Bellekten (doğrulanmadı): Sublime (color scheme + UI theme, `no_liga`), Cursor (VS Code altyapısı), Obsidian (vurgu,
  CSS snippet, ayrı yazı tipleri, translucent window), Notion (açık/koyu/sistem, Default/Serif/Mono).

**Sohbet uygulaması için öncelik [Ö]:**
- **P1:** tema galerisi + sistemle senkron açık/koyu çift · vurgu rengi (var) · arayüz/mesaj/kod için ayrı yazı tipi ·
  yazı boyutu, zoom, satır yüksekliği · ligatür aç/kapa (`font-feature-settings: "liga" 0, "calt" 0`) · yoğunluk
  (kompakt/normal/rahat) · yüksek kontrast + hareketi azalt.
- **P2:** seçili temanın üstüne değişken ezme (VS Code `[Tema]`, Zed `theme_overrides`) · arka plan resmi (opaklık, konum,
  sığdırma) · gradyan zemin · cam/akrilik yoğunluğu · odak dışında sadeleşme · tema JSON içe/dışa aktarma · kullanıcı CSS.
- **P3:** CRT/tarama çizgisi · imleç şekli · zen/okuma modu · kod blokları için ayrı sözdizimi teması · simge seti.

### 2. Tasarım aileleri
- **Liquid Glass:** Bölüm 1.
- **Fluent 2 [D]:** Mica opak taban (duvar kâğıdını bir kez örnekler); Acrylic geçici yüzeyler (menü/flyout), 5 katman:
  arka plan, bulanıklık, exclusion, ton, gürültü. Büyük zemine acrylic yok, acrylic üstünde vurgu renkli metin yok.
  Bizde: `--zemin` = Mica yedek rengi; `.acilir`/`.pencere` için `blur(30px) saturate(125%)` + %2 gürültü; kontrol 4px,
  katman 8px köşe.
- **Material 3 / You:** tek tohum renkten HCT ile 5 tonal palet (material-color-utilities `themeFromSourceColor`);
  derinlik gölgeyle değil surface-container seviyeleriyle. Eşleme: zemin=surface, kenar-zemin=container-low,
  panel=container, kod-zemin=container-lowest/high, ayrac=outline-variant, soluk=outline, ikincil=on-surface-variant,
  vurgu-metin=on-primary. Durum katmanı hover %8, focus/pressed %10 (bellekten).
- **Glassmorphism:** renkli gradyan lekeler; panel `rgba(255,255,255,.08–.25)`, `blur(12–20px)`, kenar
  `1px rgba(255,255,255,.18)`, gölge `0 8px 32px rgba(0,0,0,.35)` (mevcut `cam` teması).
- **Neumorphism [D eleştiri]:** panel = zemin; çift zıt gölge `6px 6px 12px #b8b9be, -6px -6px 12px #fff`; girdide inset.
  Düşük kontrast: kenar çizgisi + etiket şart (https://axesslab.com/neumorphism/).
- **Neo-brutalism:** 2–5px siyah kenar, `4px 4px 0 #000` kaydırılmış gölge, doygun düz dolgular, kalın grotesk yazı.
- **Skeuomorfizm:** gradyan, bevel, doku; yalnız sepya/kâğıt temasında hafif gren önerilir.
- **Retro CRT:** P1 yeşil ≈ `#33ff33`, P3 kehribar ≈ `#ffb000`; `text-shadow: 0 0 2px currentColor`; tarama çizgisi
  `repeating-linear-gradient(to bottom, rgba(0,0,0,.25) 0 1px, transparent 1px 3px)`; vinyet; titreme (reduced-motion'da
  kapalı); monospace (VT323, Cascadia Mono).
- **Cyberpunk:** mor-lacivert zemin, camgöbeği/magenta/sarı neon, `box-shadow: 0 0 6px accent, 0 0 20px accent/40%`,
  `clip-path` kesik köşe, ızgara zemin, Orbitron/Rajdhani.
- **Yüksek kontrast [D WCAG]:** AA metin 4.5:1, büyük 3:1; AAA 7:1 / 4.5:1; metin dışı (1.4.11) 3:1. `--cizgi` düz renk,
  saydamlık/bulanıklık/gölge yok, 3px odak çerçevesi, altı çizili bağlantı, `@media (forced-colors: active)`.

### 3. Katalog (35 tema)
Türetilen değişkenler (her tema yalnız 17 temel değer tanımlar; kodda `color-mix(in srgb, var(--metin) 3.5%, transparent)`):

| Değişken | Koyu | Açık |
|---|---|---|
| `--ust-zemin` | `rgba(zemin, .8)` | `rgba(zemin, .8)` |
| `--yuzey` / `2` / `3` | `rgba(metin, .035/.06/.09)` | `rgba(metin, .03/.055/.085)` |
| `--cizgi` / `2` | `rgba(metin, .08/.14)` | `rgba(metin, .09/.16)` |
| `--iz` | `rgba(metin, .07)` | `rgba(metin, .08)` |
| `--cukur` | `rgba(0,0,0,.3)` | `rgba(metin, .04)` |

Sütunlar: `ad | şema | zemin | panel | kod-zemin | kenar-zemin | metin | ikincil | soluk | ayrac | vurgu | vurgu-metin |
kirmizi | yesil | turuncu | mavi || grafik×8`

**Editör temaları**
```
one-dark-pro      |dark |#282c34|#2c313a|#1d1f23|#21252b|#abb2bf|#9da5b4|#7f848e|#3e4452|#61afef|#000|#e06c75|#98c379|#d19a66|#61afef|| #61afef #98c379 #e5c07b #c678dd #e06c75 #56b6c2 #d19a66 #be5046
dracula           |dark |#282a36|#343746|#191a21|#21222c|#f8f8f2|#bebebd*|#6272a4|#44475a|#bd93f9|#000|#ff5555|#50fa7b|#ffb86c|#8be9fd|| #bd93f9 #50fa7b #ff79c6 #8be9fd #ffb86c #f1fa8c #ff5555 #6272a4
tokyo-night       |dark |#1a1b26|#24283b|#16161e|#16161e|#c0caf5|#a9b1d6|#737aa2|#414868|#7aa2f7|#000|#f7768e|#9ece6a|#ff9e64|#7dcfff|| #7aa2f7 #9ece6a #bb9af7 #ff9e64 #7dcfff #e0af68 #f7768e #1abc9c
catppuccin-mocha  |dark |#1e1e2e|#313244|#11111b|#181825|#cdd6f4|#bac2de|#7f849c|#45475a|#cba6f7|#000|#f38ba8|#a6e3a1|#fab387|#89b4fa|| #89b4fa #a6e3a1 #f9e2af #cba6f7 #fab387 #94e2d5 #f38ba8 #f5c2e7
catppuccin-latte  |light|#eff1f5|#e6e9ef|#dce0e8|#e6e9ef|#4c4f69|#5c5f77|#7c7f93|#bcc0cc|#8839ef|#fff|#d20f39|#40a02b|#fe640b|#1e66f5|| #1e66f5 #40a02b #df8e1d #8839ef #fe640b #179299 #d20f39 #ea76cb
nord              |dark |#2e3440|#3b4252|#272c36*|#292e39*|#d8dee9|#a8aeba*|#7b88a1*|#434c5e|#88c0d0|#000|#bf616a|#a3be8c|#d08770|#81a1c1|| #88c0d0 #a3be8c #ebcb8b #b48ead #d08770 #5e81ac #bf616a #8fbcbb
solarized-dark    |dark |#002b36|#073642|#00212b*|#00252f*|#93a1a1|#839496|#657b83|#0e4553*|#b58900|#000|#dc322f|#859900|#cb4b16|#268bd2|| #268bd2 #859900 #b58900 #d33682 #cb4b16 #2aa198 #6c71c4 #dc322f
solarized-light   |light|#fdf6e3|#eee8d5|#eee8d5|#f5efdc*|#586e75|#657b83|#93a1a1|#e0d9c3*|#268bd2|#000|#dc322f|#859900|#cb4b16|#268bd2|| (solarized-dark ile aynı)
gruvbox-dark      |dark |#282828|#3c3836|#1d2021|#32302f|#ebdbb2|#d5c4a1|#928374|#504945|#fabd2f|#000|#fb4934|#b8bb26|#fe8019|#83a598|| #83a598 #b8bb26 #fabd2f #d3869b #fe8019 #8ec07c #fb4934 #928374
gruvbox-light     |light|#fbf1c7|#f2e5bc|#ebdbb2|#f9f5d7|#3c3836|#504945|#7c6f64|#d5c4a1|#af3a03|#fff|#9d0006|#79740e|#af3a03|#076678|| #076678 #79740e #b57614 #8f3f71 #af3a03 #427b58 #9d0006 #928374
monokai-pro (≈)   |dark |#2d2a2e|#403e41|#221f22|#19181a|#fcfcfa|#c1c0c0|#939293|#5b595c|#ffd866|#000|#ff6188|#a9dc76|#fc9867|#78dce8|| #ffd866 #a9dc76 #78dce8 #ab9df2 #fc9867 #ff6188 #c1c0c0 #727072
rose-pine         |dark |#191724|#26233a|#1f1d2e|#1f1d2e|#e0def4|#908caa|#6e6a86|#403d52|#ebbcba|#000|#eb6f92|#9ccfd8†|#f6c177|#c4a7e7†|| #ebbcba #9ccfd8 #f6c177 #c4a7e7 #eb6f92 #31748f #908caa #6e6a86
rose-pine-dawn    |light|#faf4ed|#fffaf3|#f2e9e1|#f2e9e1|#464261|#797593|#9893a5|#dfdad9|#d7827e|#000|#b4637a|#56949f†|#ea9d34|#286983|| #d7827e #286983 #ea9d34 #907aa9 #b4637a #56949f #797593 #9893a5
night-owl         |dark |#011627|#0b253a|#010e1a*|#01111d*|#d6deeb|#9aa6b4*|#5f7e97≈|#122d42|#82aaff|#000|#ef5350|#22da6e|#f78c6c|#82aaff|| #82aaff #22da6e #ecc48d #c792ea #f78c6c #7fdbca #ef5350 #ffeb95
github-dark       |dark |#0d1117|#151b23|#010409|#010409|#f0f6fc|#9198a1|#6e7681≈|#3d444d|#4493f8|#000|#f85149|#3fb950|#db6d28|#4493f8|| #4493f8 #3fb950 #d29922 #ab7df8 #db6d28 #db61a2 #f85149 #9198a1
github-light      |light|#ffffff|#f6f8fa|#f6f8fa|#f6f8fa|#1f2328|#59636e|#818b98≈|#d1d9e0|#0969da|#fff|#d1242f|#1a7f37|#bc4c00|#0969da|| #0969da #1a7f37 #9a6700 #8250df #bc4c00 #bf3989 #d1242f #59636e
ayu-dark (≈)      |dark |#0d1017|#131721|#0b0e14|#0b0e14|#bfbdb6|#8d8d89*|#5c6773|#2d3640|#e6b450|#000|#f07178|#aad94c|#ff8f40|#59c2ff|| #e6b450 #aad94c #59c2ff #d2a6ff #ff8f40 #95e6cb #f07178 #39bae6
ayu-light (≈)     |light|#fcfcfc|#f3f4f5*|#f3f4f5*|#f8f9fa|#5c6166|#898c90*|#8a9199|#d8d8d7|#ffaa33|#000|#f07171|#86b300|#fa8d3e|#399ee6|| #399ee6 #86b300 #ffaa33 #a37acc #fa8d3e #4cbf99 #f07171 #55b4d4
kanagawa (wave)   |dark |#1f1f28|#2a2a37|#16161d|#181820|#dcd7ba|#c8c093|#727169|#363646|#7e9cd8|#000|#e46876|#98bb6c|#ffa066|#7fb4ca|| #7e9cd8 #98bb6c #e6c384 #957fb8 #ffa066 #7aa89f #e46876 #d27e99
everforest-dark   |dark |#2d353b|#343f44|#232a2e|#232a2e|#d3c6aa|#9da9a0|#859289|#475258|#a7c080|#000|#e67e80|#a7c080|#e69875|#7fbbb3|| #a7c080 #7fbbb3 #dbbc7f #d699b6 #e69875 #83c092 #e67e80 #9da9a0
palenight         |dark |#292d3e|#313850|#242837*|#282c3d|#bfc7d5|#a6accd|#676e95|#3a3f58*|#c792ea|#000|#ff5572|#c3e88d|#f78c6c|#82aaff|| #82aaff #c3e88d #ffcb6b #c792ea #f78c6c #89ddff #ff5572 #676e95
synthwave-84      |dark |#262335|#2a2139|#171520|#241b2f|#ffffff|#c2c1c6*|#848bbd|#34294f≈|#ff7edb|#000|#fe4450|#72f1b8|#ff8b39|#36f9f6|| #ff7edb #72f1b8 #fede5d #36f9f6 #ff8b39 #fe4450 #848bbd #03edf9
cobalt2           |dark |#193549|#1f4662≈|#15232d|#15232d|#ffffff|#bfc6cc*|#8c9aa4*|#0d3a58|#ffc600|#000|#ff628c|#3ad900|#ff9d00|#0088ff|| #ffc600 #3ad900 #0088ff #fb94ff #ff9d00 #80fcff #ff628c #a5ff90
```
**Tasarım ilkesi temaları + kimlik teması**
```
fluent-mica-dark  |dark |#202020|#2d2d2d|#1c1c1c|#1c1c1c|#ffffff|#c5c5c5|#9d9d9d|#3a3a3a|#60cdff|#000|#ff99a4|#6ccb5f|#fce100|#60cdff|| #60cdff #6ccb5f #fce100 #d59dff #ff99a4 #4fe0d6 #f7a35c #a5a5a5
fluent-mica-light |light|#f3f3f3|#fbfbfb|#eeeeee|#ebebeb|#1a1a1a|#5d5d5d|#8a8a8a|#e0e0e0|#005fb8|#fff|#c42b1c|#0f7b0f|#9d5d00|#005fb8|| #005fb8 #0f7b0f #9d5d00 #8764b8 #c42b1c #038387 #ca5010 #5c2e91
material-you-dark |dark |#141218|#211f26|#0f0d13|#1d1b20|#e6e0e9|#cac4d0|#938f99|#49454f|#d0bcff|#381e72|#f2b8b5|#9ad58f†|#ffb68b†|#a8c7fa†|| #d0bcff #a8c7fa #9ad58f #ffb68b #efb8c8 #80d5d0 #f2b8b5 #ccc2dc
material-you-light|light|#fef7ff|#f3edf7|#ece6f0|#f7f2fa|#1d1b20|#49454f|#79747e|#cac4d0|#6750a4|#fff|#b3261e|#2e6b27†|#8b5000†|#0b57d0†|| #6750a4 #0b57d0 #2e6b27 #8b5000 #7d5260 #006a6a #b3261e #625b71
neumorphism       |light|#e6e7ee|#e6e7ee|#dcdde5|#e6e7ee|#31344b|#44476a|#5f6382|#d1d9e6|#4c5bd4†|#fff|#c0392b|#18634b|#a15c07|#2f55c2|| #4c5bd4 #18634b #a15c07 #8e44ad #c0392b #16a085 #d35400 #44476a
neo-brutalism     |light|#fff4e0|#ffffff|#fffaf0|#ffffff|#000000|#1f1f1f|#4a4a4a|#000000|#ff90e8|#000|#e63946|#2bb673|#ff9f1c|#3a86ff|| #ff90e8 #ffc900 #23a094 #3a86ff #ff6b35 #90e0ef #e63946 #000000
crt-yesil         |dark |#050a05|#0a140a|#030603|#040804|#33ff33|#26c026|#1c8f1c|#0f3d0f|#33ff33|#000|#ff4f4f|#33ff33|#ffb000|#5ff5ff|| #33ff33 #ffb000 #5ff5ff #b4ff9e #1fbf1f #ffd27f #ff4f4f #8cff8c
cyberpunk         |dark |#0a0a12|#12121f|#07070d|#0d0d18|#eaeaff|#a9acd6|#6b6f99|#2a2a4a|#00f0ff|#000|#ff2a6d|#05ffa1|#ff9e00|#00b3ff|| #00f0ff #ff2a6d #fcee0a #05ffa1 #b967ff #ff9e00 #01cdfe #ff71ce
yuksek-kontrast-k |dark |#000000|#000000|#000000|#000000|#ffffff|#ffffff|#d0d0d0|#ffffff|#ffff00|#000|#ff8080|#3ff23f|#ffa500|#1aebff|| #1aebff #ffff00 #3ff23f #ff80ff #ffa500 #ffffff #ff8080 #a0a0ff   (--cizgi:#6fc3df; --cizgi2:#f38518; düz)
yuksek-kontrast-a |light|#ffffff|#ffffff|#ffffff|#ffffff|#000000|#000000|#333333|#000000|#0f4a85|#fff|#b5200d|#006400|#8a4b00|#00009f|| #00009f #b5200d #006400 #6a0dad #8a4b00 #005f5f #000000 #9f005f   (--cizgi:#0f4a85; --cizgi2:#006bbd)
sepya             |light|#f4ecd8|#faf5e8|#ebe1c8|#efe5cd|#5b4636|#6f5a48|#8a7660|#d9cbb0|#a0522d|#fff|#a4262c|#4a6b2f|#b5651d|#2f5d8a|| #a0522d #2f5d8a #4a6b2f #b5651d #7b4b94 #3a7d7c #a4262c #8a7660
sari-lacivert     |dark |#151937|#2e3561|#0e1129|#10132b|#f5f5f7|#b8bce0|#7d84b8|#434d8c|#ffdc01|#2e3561|#ff453a|#30d158|#ff9f0a|#64d2ff|| #ffdc01 #64d2ff #30d158 #ff9f0a #bf5af2 #ff453a #8e96d8 #f5f5f7
```
İşaretler: `*` türetildi (temanın paletinde o rol yok; ikincil = metin %72 + zemin) · `≈` bellekten/topluluk kaynağından ·
`†` öneri (paletinde o anlamsal renk yok). Vurgu-metin en yüksek kontrastı verecek biçimde seçildi.

**Kontrast denetimi (betikle):** metin/zemin tüm temalarda ≥ 5.0:1. Zayıf noktalar: `--soluk` < 3:1 (Rosé Pine Dawn 2.7,
Solarized Light 2.5, Palenight 2.8; yalnız dekoratif metinde kullanılmalı); açık temalarda vurgu metin olarak zayıf
(Ayu Light 1.9, Rosé Pine Dawn 2.6, Neo-brutalism 1.9) → ayrı `--vurgu-yazi`
(`color-mix(in oklab, var(--sari) 55%, var(--metin))`); açık temaların grafik paletlerinde sarı/pembe < 3:1
(Latte 2.0, Dawn 1.9, Ayu Light 1.7, Neo-brutal 1.4) → grafik öğelerine 1px `--metin` kenarlığı ya da sarıyı sona al.

**Doğrulama:** Resmî kaynaktan birebir: Catppuccin, Tokyo Night, Dracula, Rosé Pine (Dawn metni güncel `#464261`), Nord,
Solarized, Gruvbox, Kanagawa, Everforest, Night Owl, Synthwave '84, Cobalt2, Palenight, One Dark Pro arayüz renkleri,
GitHub Primer, Fluent web gri tokenları. Kısmen: One Dark sözdizimi renkleri, Monokai Pro (kapalı kaynak), Ayu v8,
Material 3 baseline (bir kısmı bellekten), WinUI değerleri. Öneri: sepya, yüksek kontrast, neumorphism, neo-brutalism
pembesi (Gumroad), CRT, cyberpunk, Sarı-Lacivert zeminleri.

### 4. Ek stil bayrakları (renk dışı) [Ö]
Değişkenler: `--yaricap` (var), `--yaricap-kucuk`, `--kenar-kalinlik`, `--golge`, `--cam-bulanik`, `--cam-doygunluk`,
`--doku-opaklik`, `--parlama`, `--satir`, `--harf-araligi` (+ var olan `--yazi`, `--baslik`, `--kod`). Body sınıfları:
`.efekt-cam`, `.efekt-mica`, `.efekt-kabartma`, `.efekt-brutal`, `.efekt-tarama`, `.efekt-neon`, `.efekt-kagit`;
hepsi `prefers-reduced-transparency`, `prefers-reduced-motion`, `prefers-contrast: more`, `forced-colors`'a uymalı.

| Aile | Yarıçap | Kenar | Gölge | Yazı tipi | Efekt |
|---|---|---|---|---|---|
| Editör / Apple | 12–16px | 1px rgba | `0 8px 30px rgba(0,0,0,.35)` | sistem; kod Cascadia/JetBrains Mono | yok |
| Liquid Glass | 20–28px; kontrol 999px | 1px `rgba(255,255,255,.18)` | `inset 0 1px 0 rgba(255,255,255,.35)` | SF / Segoe Variable | `blur(24px) saturate(180%)` + SVG kırılma |
| Fluent / Mica | kontrol 4px, katman 8px | 1px ~%8 | Fluent elevation 2/4/8/16/28/64 | Segoe UI Variable | bulanık gradyan taban; menüde acrylic `blur(30px) saturate(125%)` + %2 gürültü; odak dışı nötr |
| Material 3 | 4/8/12/16/28px + tam | yok / outline-variant | gölge yok, tonal surface | Roboto Flex / Google Sans | durum katmanı %8/%10; tohumdan palet |
| Glassmorphism | 16–20px | 1px `rgba(255,255,255,.18)` | `0 8px 32px rgba(0,0,0,.35)` | sistem | `blur(12–20px)`, renkli lekeler |
| Neumorphism | 16–24px | yok (erişilebilirlik için 1px) | çift gölge; çukurda inset | yuvarlak sans | panel = zemin |
| Neo-brutalism | 0–6px | 3px `#000` | `4px 4px 0 #000`; hover `translate(-2px,-2px)` | Space Grotesk / Archivo Black | blur/saydamlık yok |
| CRT | 0 | 1px fosfor %25 | yok | VT323 / IBM Plex Mono | parlama, tarama çizgisi, vinyet, titreme (hareket azaltılmışsa kapalı) |
| Cyberpunk | 0, `clip-path` kesik köşe | 1px vurgu | neon `0 0 6px` + `0 0 20px` | Orbitron / Rajdhani | ızgara zemin, isteğe bağlı glitch |
| Yüksek kontrast | değişmez | 2px düz | yok | sistem, kalın odak | blur/saydamlık/doku kapalı; 3px odak; `forced-colors` |
| Sepya / kâğıt | 8–12px | 1px | çok hafif | serif (Charter, Iowan, Georgia); satır 1.7, ~70 karakter | hafif kâğıt greni |

### Kaynaklar
VS Code https://code.visualstudio.com/docs/configure/themes · JetBrains https://www.jetbrains.com/help/idea/settings-appearance.html ,
https://blog.jetbrains.com/platform/2025/12/meet-the-islands-theme-the-new-default-look-for-jetbrains-ides/ · Windows Terminal
https://learn.microsoft.com/en-us/windows/terminal/customize-settings/profile-appearance · Warp
https://docs.warp.dev/terminal/appearance/custom-themes · Zed https://zed.dev/docs/themes , https://zed.dev/docs/visual-customization ·
Mica https://learn.microsoft.com/en-us/windows/apps/design/style/mica · Acrylic https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic ·
Fluent tokenları https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/alias/darkColor.ts · Material 3
https://developer.android.com/reference/kotlin/androidx/compose/material3/ColorScheme ,
https://github.com/material-foundation/material-color-utilities · WCAG https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html ·
Neumorphism https://axesslab.com/neumorphism/ · Neo-brutalism https://freefrontend.com/css-neobrutalism/ · Paletler: catppuccin/palette,
folke/tokyonight.nvim, draculatheme.com/spec, rose-pine/palette, nordtheme.com, ethanschoonover.com/solarized, morhetz/gruvbox,
rebelot/kanagawa.nvim, sainnhe/everforest, sdras/night-owl-vscode-theme, Binaryify/OneDark-Pro, robb0wen/synthwave-vscode,
wesbos/cobalt2-vscode, whizkydee/vscode-material-palenight-theme, @primer/primitives, helix ayu_dark.toml, Monokai/monokai-pro-vscode.
