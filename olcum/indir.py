"""Modelleri sırayla indirir (SENTINEL'in Ollama'sı ve modeller/ klasörü). Ollama'yı açık bırakır: SENTINEL bağlanabilsin.
    .venv\\Scripts\\python.exe -u -m olcum.indir qwen3.5:4b gemma4:e4b-it-qat
"""
import sys
import threading
import time

from asistan import ayarlar
from asistan.llm import Ollama


def main():
    ayar = ayarlar.yukle()
    ol = Ollama(ayar["ollama_adresi"], ayar["kv_onbellek"])
    if not ol.baslat():
        raise SystemExit("Ollama başlatılamadı")
    iptal = threading.Event()
    for model in sys.argv[1:]:
        t0, son = time.monotonic(), [-10]

        def ilerleme(v, model=model, son=son, t0=t0):
            if v["toplam"]:
                yuzde = int(100 * v["tamam"] / v["toplam"])
                if yuzde >= son[0] + 10:
                    son[0] = yuzde - yuzde % 10
                    hiz = v["tamam"] / 1e6 / max(1, time.monotonic() - t0)
                    print(f"{model}: %{son[0]} · {v['tamam'] / 1e9:.1f}/{v['toplam'] / 1e9:.1f} GB · ~{hiz:.0f} MB/sn", flush=True)

        print(f"BAŞLADI {model}", flush=True)
        try:
            ol.indir(model, ilerleme, iptal)
            print(f"BİTTİ {model} · {round(time.monotonic() - t0)} sn", flush=True)
        except Exception as e:
            print(f"HATA {model}: {e}", flush=True)
    print("TÜMÜ BİTTİ", flush=True)


if __name__ == "__main__":
    main()
