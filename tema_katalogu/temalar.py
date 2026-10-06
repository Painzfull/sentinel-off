import json

def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def hx(t):
    return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in t)

def mix(a, b, p):  # p: a orani
    A, B = rgb(a), rgb(b)
    return hx(tuple(A[i]*p + B[i]*(1-p) for i in range(3)))

def lum(h):
    def c(v):
        v /= 255
        return v/12.92 if v <= 0.03928 else ((v+0.055)/1.055)**2.4
    r, g, b = (c(v) for v in rgb(h))
    return 0.2126*r + 0.7152*g + 0.0722*b

def kontrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb)+0.05)/(min(la, lb)+0.05)

def rgba(h, a):
    r, g, b = rgb(h)
    return f'rgba({r},{g},{b},{a})'

# ad, aile, sema, zemin, panel, kod, kenar, metin, ikincil, soluk, ayrac, vurgu, vurgu_metin, kirmizi, yesil, turuncu, mavi, grafik, kaynak/not
T = [
 ("one-dark-pro","Editor: One Dark Pro","dark","#282c34","#2c313a","#1d1f23","#21252b","#abb2bf","#9da5b4","#7f848e","#3e4452","#61afef",None,"#e06c75","#98c379","#d19a66","#61afef",["#61afef","#98c379","#e5c07b","#c678dd","#e06c75","#56b6c2","#d19a66","#be5046"]),
 ("dracula","Editor: Dracula","dark","#282a36","#343746","#191a21","#21222c","#f8f8f2",None,"#6272a4","#44475a","#bd93f9",None,"#ff5555","#50fa7b","#ffb86c","#8be9fd",["#bd93f9","#50fa7b","#ff79c6","#8be9fd","#ffb86c","#f1fa8c","#ff5555","#6272a4"]),
 ("tokyo-night","Editor: Tokyo Night","dark","#1a1b26","#24283b","#16161e","#16161e","#c0caf5","#a9b1d6","#737aa2","#414868","#7aa2f7",None,"#f7768e","#9ece6a","#ff9e64","#7dcfff",["#7aa2f7","#9ece6a","#bb9af7","#ff9e64","#7dcfff","#e0af68","#f7768e","#1abc9c"]),
 ("catppuccin-mocha","Editor: Catppuccin","dark","#1e1e2e","#313244","#11111b","#181825","#cdd6f4","#bac2de","#7f849c","#45475a","#cba6f7",None,"#f38ba8","#a6e3a1","#fab387","#89b4fa",["#89b4fa","#a6e3a1","#f9e2af","#cba6f7","#fab387","#94e2d5","#f38ba8","#f5c2e7"]),
 ("catppuccin-latte","Editor: Catppuccin","light","#eff1f5","#e6e9ef","#dce0e8","#e6e9ef","#4c4f69","#5c5f77","#7c7f93","#bcc0cc","#8839ef",None,"#d20f39","#40a02b","#fe640b","#1e66f5",["#1e66f5","#40a02b","#df8e1d","#8839ef","#fe640b","#179299","#d20f39","#ea76cb"]),
 ("nord","Editor: Nord","dark","#2e3440","#3b4252","#272c36","#292e39","#d8dee9",None,"#7b88a1","#434c5e","#88c0d0",None,"#bf616a","#a3be8c","#d08770","#81a1c1",["#88c0d0","#a3be8c","#ebcb8b","#b48ead","#d08770","#5e81ac","#bf616a","#8fbcbb"]),
 ("solarized-dark","Editor: Solarized","dark","#002b36","#073642","#00212b","#00252f","#93a1a1","#839496","#657b83","#0e4553","#b58900",None,"#dc322f","#859900","#cb4b16","#268bd2",["#268bd2","#859900","#b58900","#d33682","#cb4b16","#2aa198","#6c71c4","#dc322f"]),
 ("solarized-light","Editor: Solarized","light","#fdf6e3","#eee8d5","#eee8d5","#f5efdc","#586e75","#657b83","#93a1a1","#e0d9c3","#268bd2",None,"#dc322f","#859900","#cb4b16","#268bd2",["#268bd2","#859900","#b58900","#d33682","#cb4b16","#2aa198","#6c71c4","#dc322f"]),
 ("gruvbox-dark","Editor: Gruvbox","dark","#282828","#3c3836","#1d2021","#32302f","#ebdbb2","#d5c4a1","#928374","#504945","#fabd2f",None,"#fb4934","#b8bb26","#fe8019","#83a598",["#83a598","#b8bb26","#fabd2f","#d3869b","#fe8019","#8ec07c","#fb4934","#928374"]),
 ("gruvbox-light","Editor: Gruvbox","light","#fbf1c7","#f2e5bc","#ebdbb2","#f9f5d7","#3c3836","#504945","#7c6f64","#d5c4a1","#af3a03",None,"#9d0006","#79740e","#af3a03","#076678",["#076678","#79740e","#b57614","#8f3f71","#af3a03","#427b58","#9d0006","#928374"]),
 ("monokai-pro","Editor: Monokai Pro","dark","#2d2a2e","#403e41","#221f22","#19181a","#fcfcfa","#c1c0c0","#939293","#5b595c","#ffd866",None,"#ff6188","#a9dc76","#fc9867","#78dce8",["#ffd866","#a9dc76","#78dce8","#ab9df2","#fc9867","#ff6188","#c1c0c0","#727072"]),
 ("rose-pine","Editor: Rose Pine","dark","#191724","#26233a","#1f1d2e","#1f1d2e","#e0def4","#908caa","#6e6a86","#403d52","#ebbcba",None,"#eb6f92","#9ccfd8","#f6c177","#c4a7e7",["#ebbcba","#9ccfd8","#f6c177","#c4a7e7","#eb6f92","#31748f","#908caa","#6e6a86"]),
 ("rose-pine-dawn","Editor: Rose Pine","light","#faf4ed","#fffaf3","#f2e9e1","#f2e9e1","#464261","#797593","#9893a5","#dfdad9","#d7827e",None,"#b4637a","#56949f","#ea9d34","#286983",["#d7827e","#286983","#ea9d34","#907aa9","#b4637a","#56949f","#797593","#9893a5"]),
 ("night-owl","Editor: Night Owl","dark","#011627","#0b253a","#010e1a","#01111d","#d6deeb",None,"#5f7e97","#122d42","#82aaff",None,"#ef5350","#22da6e","#f78c6c","#82aaff",["#82aaff","#22da6e","#ecc48d","#c792ea","#f78c6c","#7fdbca","#ef5350","#ffeb95"]),
 ("github-dark","Editor: GitHub (Primer)","dark","#0d1117","#151b23","#010409","#010409","#f0f6fc","#9198a1","#6e7681","#3d444d","#4493f8",None,"#f85149","#3fb950","#db6d28","#4493f8",["#4493f8","#3fb950","#d29922","#ab7df8","#db6d28","#db61a2","#f85149","#9198a1"]),
 ("github-light","Editor: GitHub (Primer)","light","#ffffff","#f6f8fa","#f6f8fa","#f6f8fa","#1f2328","#59636e","#818b98","#d1d9e0","#0969da",None,"#d1242f","#1a7f37","#bc4c00","#0969da",["#0969da","#1a7f37","#9a6700","#8250df","#bc4c00","#bf3989","#d1242f","#59636e"]),
 ("ayu-dark","Editor: Ayu","dark","#0d1017","#131721","#0b0e14","#0b0e14","#bfbdb6",None,"#5c6773","#2d3640","#e6b450",None,"#f07178","#aad94c","#ff8f40","#59c2ff",["#e6b450","#aad94c","#59c2ff","#d2a6ff","#ff8f40","#95e6cb","#f07178","#39bae6"]),
 ("ayu-light","Editor: Ayu","light","#fcfcfc","#f3f4f5","#f3f4f5","#f8f9fa","#5c6166",None,"#8a9199","#d8d8d7","#ffaa33",None,"#f07171","#86b300","#fa8d3e","#399ee6",["#399ee6","#86b300","#ffaa33","#a37acc","#fa8d3e","#4cbf99","#f07171","#55b4d4"]),
 ("kanagawa","Editor: Kanagawa (wave)","dark","#1f1f28","#2a2a37","#16161d","#181820","#dcd7ba","#c8c093","#727169","#363646","#7e9cd8",None,"#e46876","#98bb6c","#ffa066","#7fb4ca",["#7e9cd8","#98bb6c","#e6c384","#957fb8","#ffa066","#7aa89f","#e46876","#d27e99"]),
 ("everforest-dark","Editor: Everforest (medium)","dark","#2d353b","#343f44","#232a2e","#232a2e","#d3c6aa","#9da9a0","#859289","#475258","#a7c080",None,"#e67e80","#a7c080","#e69875","#7fbbb3",["#a7c080","#7fbbb3","#dbbc7f","#d699b6","#e69875","#83c092","#e67e80","#9da9a0"]),
 ("palenight","Editor: Material Palenight","dark","#292d3e","#313850","#242837","#282c3d","#bfc7d5","#a6accd","#676e95","#3a3f58","#c792ea",None,"#ff5572","#c3e88d","#f78c6c","#82aaff",["#82aaff","#c3e88d","#ffcb6b","#c792ea","#f78c6c","#89ddff","#ff5572","#676e95"]),
 ("synthwave-84","Editor: Synthwave '84","dark","#262335","#2a2139","#171520","#241b2f","#ffffff",None,"#848bbd","#34294f","#ff7edb",None,"#fe4450","#72f1b8","#ff8b39","#36f9f6",["#ff7edb","#72f1b8","#fede5d","#36f9f6","#ff8b39","#fe4450","#848bbd","#03edf9"]),
 ("cobalt2","Editor: Cobalt2","dark","#193549","#1f4662","#15232d","#15232d","#ffffff",None,None,"#0d3a58","#ffc600",None,"#ff628c","#3ad900","#ff9d00","#0088ff",["#ffc600","#3ad900","#0088ff","#fb94ff","#ff9d00","#80fcff","#ff628c","#a5ff90"]),
 ("fluent-mica-dark","Ilke: Fluent 2 / Mica","dark","#202020","#2d2d2d","#1c1c1c","#1c1c1c","#ffffff","#c5c5c5","#9d9d9d","#3a3a3a","#60cdff",None,"#ff99a4","#6ccb5f","#fce100","#60cdff",["#60cdff","#6ccb5f","#fce100","#d59dff","#ff99a4","#4fe0d6","#f7a35c","#a5a5a5"]),
 ("fluent-mica-light","Ilke: Fluent 2 / Mica","light","#f3f3f3","#fbfbfb","#eeeeee","#ebebeb","#1a1a1a","#5d5d5d","#8a8a8a","#e0e0e0","#005fb8",None,"#c42b1c","#0f7b0f","#9d5d00","#005fb8",["#005fb8","#0f7b0f","#9d5d00","#8764b8","#c42b1c","#038387","#ca5010","#5c2e91"]),
 ("material-you-dark","Ilke: Material 3 (seed #6750A4)","dark","#141218","#211f26","#0f0d13","#1d1b20","#e6e0e9","#cac4d0","#938f99","#49454f","#d0bcff","#381e72","#f2b8b5","#9ad58f","#ffb68b","#a8c7fa",["#d0bcff","#a8c7fa","#9ad58f","#ffb68b","#efb8c8","#80d5d0","#f2b8b5","#ccc2dc"]),
 ("material-you-light","Ilke: Material 3 (seed #6750A4)","light","#fef7ff","#f3edf7","#ece6f0","#f7f2fa","#1d1b20","#49454f","#79747e","#cac4d0","#6750a4","#ffffff","#b3261e","#2e6b27","#8b5000","#0b57d0",["#6750a4","#0b57d0","#2e6b27","#8b5000","#7d5260","#006a6a","#b3261e","#625b71"]),
 ("neumorphism","Ilke: Neumorphism (soft UI)","light","#e6e7ee","#e6e7ee","#dcdde5","#e6e7ee","#31344b","#44476a","#5f6382","#d1d9e6","#4c5bd4",None,"#c0392b","#18634b","#a15c07","#2f55c2",["#4c5bd4","#18634b","#a15c07","#8e44ad","#c0392b","#16a085","#d35400","#44476a"]),
 ("neo-brutalism","Ilke: Neo-brutalism","light","#fff4e0","#ffffff","#fffaf0","#ffffff","#000000","#1f1f1f","#4a4a4a","#000000","#ff90e8","#000000","#e63946","#2bb673","#ff9f1c","#3a86ff",["#ff90e8","#ffc900","#23a094","#3a86ff","#ff6b35","#90e0ef","#e63946","#000000"]),
 ("crt-yesil","Ilke: Retro CRT (P1 fosfor)","dark","#050a05","#0a140a","#030603","#040804","#33ff33","#26c026","#1c8f1c","#0f3d0f","#33ff33","#000000","#ff4f4f","#33ff33","#ffb000","#5ff5ff",["#33ff33","#ffb000","#5ff5ff","#b4ff9e","#1fbf1f","#ffd27f","#ff4f4f","#8cff8c"]),
 ("cyberpunk","Ilke: Cyberpunk / neon","dark","#0a0a12","#12121f","#07070d","#0d0d18","#eaeaff","#a9acd6","#6b6f99","#2a2a4a","#00f0ff",None,"#ff2a6d","#05ffa1","#ff9e00","#00b3ff",["#00f0ff","#ff2a6d","#fcee0a","#05ffa1","#b967ff","#ff9e00","#01cdfe","#ff71ce"]),
 ("yuksek-kontrast-koyu","Ilke: Yuksek kontrast (WCAG AAA)","dark","#000000","#000000","#000000","#000000","#ffffff","#ffffff","#d0d0d0","#ffffff","#ffff00","#000000","#ff8080","#3ff23f","#ffa500","#1aebff",["#1aebff","#ffff00","#3ff23f","#ff80ff","#ffa500","#ffffff","#ff8080","#a0a0ff"]),
 ("yuksek-kontrast-acik","Ilke: Yuksek kontrast (WCAG AAA)","light","#ffffff","#ffffff","#ffffff","#ffffff","#000000","#000000","#333333","#000000","#0f4a85","#ffffff","#b5200d","#006400","#8a4b00","#00009f",["#00009f","#b5200d","#006400","#6a0dad","#8a4b00","#005f5f","#000000","#9f005f"]),
 ("sepya","Ilke: Kagit / okuma","light","#f4ecd8","#faf5e8","#ebe1c8","#efe5cd","#5b4636","#6f5a48","#8a7660","#d9cbb0","#a0522d",None,"#a4262c","#4a6b2f","#b5651d","#2f5d8a",["#a0522d","#2f5d8a","#4a6b2f","#b5651d","#7b4b94","#3a7d7c","#a4262c","#8a7660"]),
 ("sari-lacivert","Kimlik: Sari-Lacivert","dark","#151937","#2e3561","#0e1129","#10132b","#f5f5f7","#b8bce0","#7d84b8","#434d8c","#ffdc01","#2e3561","#ff453a","#30d158","#ff9f0a","#64d2ff",["#ffdc01","#64d2ff","#30d158","#ff9f0a","#bf5af2","#ff453a","#8e96d8","#f5f5f7"]),
]

out = []
rapor = []
for (ad, aile, sema, zemin, panel, kod, kenar, metin, ikincil, soluk, ayrac, vurgu, vm, kir, yes, tur, mav, graf) in T:
    koyu = sema == 'dark'
    if ikincil is None: ikincil = mix(metin, zemin, .72)
    if soluk is None: soluk = mix(metin, zemin, .50)
    if vm is None:
        aday = [zemin, '#000000', '#ffffff'] if koyu else ['#ffffff', '#000000', metin]
        vm = max(aday, key=lambda c: kontrast(c, vurgu))
    if koyu:
        a = (.035, .06, .09, .08, .14, .07)
        cukur = 'rgba(0,0,0,.3)'
    else:
        a = (.03, .055, .085, .09, .16, .08)
        cukur = rgba(metin, .04)
    d = {
        'ad': ad, 'aile': aile, 'color-scheme': sema,
        '--zemin': zemin, '--panel': panel, '--kod-zemin': kod, '--kenar-zemin': kenar,
        '--ust-zemin': rgba(zemin, .8),
        '--yuzey': rgba(metin, a[0]), '--yuzey2': rgba(metin, a[1]), '--yuzey3': rgba(metin, a[2]),
        '--cizgi': rgba(metin, a[3]), '--cizgi2': rgba(metin, a[4]),
        '--cukur': cukur, '--iz': rgba(metin, a[5]), '--ayrac': ayrac,
        '--metin': metin, '--ikincil': ikincil, '--soluk': soluk,
        '--sari': vurgu, '--vurgu-metin': vm,
        '--kirmizi': kir, '--yesil': yes, '--turuncu': tur, '--mavi': mav,
        'grafik': graf,
    }
    out.append(d)
    k = lambda x, y: round(kontrast(x, y), 1)
    rapor.append((ad, k(metin, zemin), k(metin, panel), k(ikincil, zemin), k(soluk, zemin), k(vm, vurgu), k(vurgu, zemin),
                  min(k(c, zemin) for c in (kir, yes, tur, mav)), min(k(c, kod) for c in graf)))

with open(__file__.replace('temalar.py', 'temalar.json'), 'w', encoding='utf-8') as f:
    for d in out:
        f.write(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n')
print('ad | metin/zemin | metin/panel | ikincil | soluk | vurguMetin/vurgu | vurgu/zemin | semantik_min | grafik_min')
for r in rapor:
    print(' | '.join(str(x) for x in r))
