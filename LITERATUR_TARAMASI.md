# Yerel LLM çıkarımında güç ve ısı: kaynak taraması (6 Ekim 2026)

Kapsam: Ollama 0.35.1 (llama.cpp b11232), RTX 5070 Laptop 8 GB, Core Ultra 7 255HX, Windows 11, Dengeli güç modu.
Yöntem: dokümanlar, Ollama/llama.cpp kaynak kodu, GitHub issue/PR, akademik yayınlar. Model çalıştırılmadı.
Etiketler: **[D]** kaynak/kodla doğrulandı · **[Ç]** çıkarım · **ÖLÇ** kendi ölçümümüzle doğrulanmalı.
Yerelde doğrulanan: `ollama/lib/ollama/libomp.dll` mevcut (OpenMP derlemesi).

## En önemli bulgular
1. **[D] Ollama 0.35.1 llama-server'a ortamı olduğu gibi geçiriyor** (`os.Environ()`) [R1, R6]. `LLAMA_ARG_*` ve
   `KMP_BLOCKTIME` gibi değişkenler `ollama serve` ortamına konunca llama-server'a ulaşır. Komut satırı bayrağı ortam
   değişkenini ezer [R8]; yalnız Ollama'nın geçirmediği bayraklar için işe yarar.
2. **[D] Ölçtüğümüz boşa dönen iş parçacıklarının kaynağı büyük olasılıkla OpenMP.** Windows CPU backend'i
   `GGML_OPENMP=ON` [R5]; ggml kullanıcı ayarlamadıysa `KMP_BLOCKTIME=200` ms koyar [R11]: işçi thread'ler her CPU alt
   grafiğinden sonra 200 ms spin eder (token başına ~22 ms'de hiç uyumazlar). `--poll` bu derlemede etkisiz.
   **[Ç] `KMP_BLOCKTIME=0` (ya da `OMP_WAIT_POLICY=PASSIVE`) spin'i kaldırabilir. ÖLÇ — en yüksek getirili deney.**
   Ayrıca CUDA `cudaDeviceScheduleAuto` modunda bir host thread'i sync'te busy-poll yapar [R17]; CC 12.0 için
   değiştirilemiyor [R12] — 1 thread'deki ~28 W'ın bir kısmı bu olabilir.
3. **[D] llama.cpp `--fit` (varsayılan açık) MoE modellerde expert tensörlerini RAM'e, attention'ı GPU'ya koyar**
   (otomatik `--n-cpu-moe`) [R9]. `num_gpu` gönderilirse fit iptal olur. SENTINEL'in "gpu" modu (`num_gpu=999`) ve
   `model_olc.py`'nin katman yüzdeli ölçümleri fit'i kapatır. ("oto" ölçümleri num_gpu göndermez: temsilî.)
4. **[D] MTP spekülatif çözümleme Ollama 0.35.1'de otomatik** (GGUF'ta MTP tensörü varsa) [R1, R3]; seçenek
   `draft_num_predict` (varsayılan 4, 0 kapatır). 8 GB için aday: `qwen3.5:4b-mtp-q4_K_M` (4,1 GB);
   `9b-mtp` (9,0 GB) sığmaz [R27].

## Konu konu
1. **Thread / busy-wait.** llama.cpp önerisi: GPU'da `-t` küçük; "yavaşsa 1, sonra ikiye katla" [R18, R19]. Ollama
   yalnız `num_thread` sunar; varsayılan Windows'ta fiziksel çekirdek sayısı (20, E-çekirdekler dahil), P/E ayrımı
   yalnız Linux'ta [R10]. `--poll`, `--threads-batch`, `--cpu-mask`, `--prio` Ollama'dan ayarlanamaz. Prompt işleme
   batch'li ve tam offload'da GPU'da; CPU thread sayısı PP'yi etkilemez.
2. **P/E çekirdek, EcoQoS, güç planı.** Ollama llama-server'ı `ABOVE_NORMAL_PRIORITY_CLASS` ile başlatır [R4].
   EcoQoS frekansı düşürür / E-çekirdeğe taşır [R33]; `powercfg /powerthrottling disable /path <exe>` ile muafiyet [R34].
   Dengeli'den kopya plan: `PERFBOOSTMODE` 0/3, `PERFEPP` 50–80, `PROCTHROTTLEMAX` 99 [R35]. LLM'e özgü ölçüm yok;
   Lenovo Legion Toolkit planı ezebilir [R31]. Güven düşük–orta, ÖLÇ.
3. **GPU güç/saat.** Dizüstünde `nvidia-smi -pl` genelde desteklenmez [R30]; `nvidia-smi -lgc` (yönetici, `-rgc` geri
   alır) denenebilir [R37b]. Decode bant genişliği sınırlı olduğundan güç/frekans düşürmek J/token'ı iyileştirir, hız
   kaybı küçük: RTX 5060 Ti 180→150 W, güç −%17, tok/s < −%1 [R29]; V100/A100 güç sınırı enerji −%23 [A1]; SM
   frekansı düşünce enerji ~%42'ye kadar azalır [A2]. LLT Custom modunda cTGP ve V/F eğrisi [R31] (Dengeli'yle çelişir).
4. **MoE kısmen RAM'de (gpt-oss).** `--fit` zaten expertleri RAM'e koyar (num_gpu gönderilmemeli). Elle:
   `LLAMA_ARG_N_CPU_MOE`, `LLAMA_ARG_OVERRIDE_TENSOR` (fit'i iptal eder) [R8]. Thread sayısı burada hız demek;
   `num_batch` 2048 prompt işlemeyi hızlandırabilir [R21]. ÖLÇ: num_thread 4/8/12/20 × num_batch 512/2048.
5. **KV nicemleme.** q8_0 anlamlı kayıp yok (ΔPPL +0,005), K, V'den hassas [R22]. KL ölçümü: Qwen toleranslı
   (q8_0 < 0,04), Gemma 4 hassas (26B-A4B q8_0 0,377) [R25]. Asimetrik ayar `LLAMA_ARG_CACHE_TYPE_K/V` ile. [Ç] Gemma
   için f16, Qwen için q8_0. ÖLÇ: araç çağırma başarısı.
6. **MTP / spekülatif.** Çıktı dağılımını değiştirmez [A8, A9]. Qwen3.6-27B MTP RTX 4090'da 2,4× [R26]; cihaz üstünde
   spekülatif + DVFS enerji −%50,9'a kadar [A7]. N-gram spekülasyonu `LLAMA_ARG_SPEC_TYPE` (VRAM maliyetsiz) [R8].
7. **NVFP4/MXFP4/QAT.** Blackwell'de FP4 prefill'i hızlandırır (+%26–68), decode'u değil [R23, R24]. 9b-nvfp4 (7,2 GB)
   8 GB'a daha kötü sığar. QAT faydası boyut/kalite [R28].
8. **Enerji literatürü.** Decode bant genişliği sınırlı → güç/frekans sınırlama J/token'ı iyileştirir [A1–A3]. Enerjiyi
   yanıt uzunluğu belirler [A4]; agent iş yükünde GPU telemetrisi sistem enerjisinin %41–45'ini kaçırır, düşünme modu
   token başına enerjiyi değil token sayısını artırır [A5]. CPU'yu RAPL ile ölçmek doğru.
9. **Intel NPU (13 TOPS).** OpenVINO GenAI gerekir; Ollama/llama.cpp kullanmaz [A12]. [Ç] 3–4B INT4'te ~8–20 tok/s,
   birkaç W; araç çağırma ayrıştırması yok. Ana ajan için değmez, öncelik düşük.
10. **Diğer.** `OLLAMA_NUM_PARALLEL=1` (varsayılan) [R2]; `OLLAMA_MAX_LOADED_MODELS=1`; `keep_alive` uzunken dGPU
    uyuyamaz (ÖLÇ boşta güç); NVIDIA "CUDA Sysmem Fallback Policy → Prefer No Sysmem Fallback" (llama-server.exe) [R36];
    WebView2/Edge/WhatsApp'ı iGPU'ya ata, NVIDIA Broadcast'i kapat (VRAM kazanımı); `LLAMA_ARG_FIT_TARGET` 512–768;
    istem başını sabit tut (prompt cache) [R7, R8]; llama-server logunu dosyaya yaz (fit kararları, KV boyutu, MTP).

## Öncelikli deney listesi
1. `KMP_BLOCKTIME=0` (alt.: `OMP_WAIT_POLICY=PASSIVE`): varsayılan, t=4, t=2 ile karşılaştır. Beklenen: CPU W/°C ↓,
   tok/s aynı. Risk çok düşük.
2. gpt-oss:20b, num_gpu göndermeden: num_thread 4/8/12/20 × num_batch 512/2048. Risk: ısı (koruma açık).
3. qwen3.5:4b vs 4b-mtp-q4_K_M, `draft_num_predict` 0/2/4/6. Risk düşük (+0,8 GB VRAM).
4. Windows güç kısması: llama-server.exe muafiyeti + t=1–2; ya da verimlilik modu.
5. CPU güç planı (Dengeli kopyası): PERFBOOSTMODE, PERFEPP, PROCTHROTTLEMAX.
6. GPU: `nvidia-smi -lgc 0,1500/1700/1900` taraması; J/token.
7. KV türü model bazında (Gemma f16/q8_0, Qwen q8_0/q4_0) + değerlendirme setinde kalite.
8. VRAM temizliği + `LLAMA_ARG_FIT_TARGET` 768: gemma4:12b GPU payı.

Doğrulanamayanlar: KMP_BLOCKTIME etkisinin büyüklüğü; NPU hızı/gücü; `-lgc`'nin bu dizüstünde çalışması; Windows
build'inde native FP4 yolunun kullanıldığı (koddan çıkarım).

## Kaynaklar
**Ollama v0.35.1:** R1 https://github.com/ollama/ollama/blob/v0.35.1/llm/llama_server.go ·
R2 https://github.com/ollama/ollama/blob/v0.35.1/envconfig/config.go ·
R3 https://github.com/ollama/ollama/blob/v0.35.1/api/types.go ·
R4 https://github.com/ollama/ollama/blob/v0.35.1/llm/llm_windows.go ·
R5 https://github.com/ollama/ollama/blob/v0.35.1/llama/server/CMakePresets.json ·
R6 https://github.com/ollama/ollama/blob/v0.35.1/LLAMA_CPP_VERSION · R7 https://github.com/ollama/ollama/releases ·
R27 https://ollama.com/library/qwen3.5/tags

**llama.cpp b11232:** R8 https://github.com/ggml-org/llama.cpp/blob/b11232/common/arg.cpp ·
R9 https://github.com/ggml-org/llama.cpp/blob/b11232/common/fit.cpp ·
R10 https://github.com/ggml-org/llama.cpp/blob/b11232/common/common.cpp ·
R11 https://github.com/ggml-org/llama.cpp/blob/b11232/ggml/src/ggml-cpu/ggml-cpu.c ·
R12 https://github.com/ggml-org/llama.cpp/blob/b11232/ggml/src/ggml-cuda/ggml-cuda.cu ·
R13 https://github.com/ggml-org/llama.cpp/blob/b11232/ggml/src/ggml-cuda/CMakeLists.txt

**llama.cpp PR/issue/tartışma:** R14 https://github.com/ggml-org/llama.cpp/pull/8672 ·
R15 https://github.com/ggml-org/llama.cpp/pull/27026 · R16 https://github.com/ggml-org/llama.cpp/issues/29858 ·
R17 https://github.com/ggml-org/llama.cpp/discussions/22238 · R18 https://github.com/ggml-org/llama.cpp/discussions/3210 ·
R19 https://github.com/ggml-org/llama.cpp/blob/master/docs/development/token_generation_performance_tips.md ·
R20 https://github.com/ggml-org/llama.cpp/discussions/572 · R21 https://github.com/ggml-org/llama.cpp/discussions/15396 ·
R22 https://github.com/ggml-org/llama.cpp/pull/7412 · R23 https://github.com/ggml-org/llama.cpp/pull/17906

**Topluluk ölçümleri:** R24 https://insiderllm.com/guides/fp4-inference-llamacpp-nvfp4-mxfp4/ ·
R25 https://localbench.substack.com/p/kv-cache-quantization-benchmark ·
R26 https://www.pedroalonso.net/blog/qwen-mtp-speculative-decoding-4090/ ·
R29 https://inventivehq.com/blog/gpu-power-limit-tokens-per-watt ·
R36 https://runaihome.com/blog/shared-gpu-memory-slow-local-ai-sysmem-fallback-fix-2026/

**Üretici/Windows:** R28 https://blog.google/innovation-and-ai/technology/developers-tools/quantization-aware-training-gemma-4/ ·
R30 https://forums.developer.nvidia.com/t/rtx-5090-on-lenovo-legion-pro-7i-gen-10-stuck-at-95w-nvidia-powerd-fails-with-autofl-1-cpu-package-although-kernel-topology-shows-one-cpu-package/365709 ·
R31 https://newreleases.io/project/github/LenovoLegionToolkit-Team/LenovoLegionToolkit/release/v2.35.4.5 ·
R32 https://www.msi.com/blog/rtx-5070-5060ti-overclocking-undervolting-guide-with-msi-afterburner-part-2 ·
R33 https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-setprocessinformation ·
R34 https://www.comsol.com/support/knowledgebase/1329 ·
R35 https://learn.microsoft.com/en-us/answers/questions/3966055/set-processor-performance-energy-preference-policy ·
R37 https://www.notebookcheck.com/Intel-Core-Ultra-7-255HX-Prozessor-Benchmarks-und-Specs.943332.0.html ·
R37b https://docs.nvidia.com/nim/wsl2/latest/benchmarking.html

**Akademik:** A1 Samsi ve ark., HPEC 2023, arXiv:2310.03003 · A2 Maliakel, Ilager, Brandic, arXiv:2501.08219 ·
A3 Patel ve ark., POLCA, ASPLOS 2024 · A4 Husom ve ark., arXiv:2407.16893 · A5 Luo ve ark., arXiv:2609.29707 ·
A6 Zähl ve ark., arXiv:2608.00008 · A7 PELM, arXiv:2609.09662 · A8 Leviathan ve ark., ICML 2023, arXiv:2211.17192 ·
A9 Gloeckle ve ark., arXiv:2404.19737 · A10 KIVI arXiv:2402.02750, KVQuant arXiv:2401.18079 ·
A11 Chen ve ark., ACL 2026, arXiv:2510.00231 · A12 NITRO, arXiv:2412.11053 · A13 Alvarez ve ark., arXiv:2512.16531
