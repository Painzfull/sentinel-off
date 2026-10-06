"""olcum/sonuclar/*.json -> Markdown karşılaştırma tablosu.
    .venv\\Scripts\\python.exe -m olcum.rapor [dosya_deseni]
"""
import json
import sys
from pathlib import Path

SONUC = Path(__file__).resolve().parent / "sonuclar"
SUTUN = [
    ("Model", lambda d, s: d["model"]), ("KV", lambda d, s: d["kv"]),
    ("Katman GPU", lambda d, s: s["katman_yuzde"] if s["katman_yuzde"] == "oto" else f"%{s['katman_yuzde']}"),
    ("İş parçacığı", lambda d, s: s.get("num_thread", "oto")),
    ("GPU payı", lambda d, s: f"%{s.get('gpu_payi_yuzde')}"), ("RAM GiB", lambda d, s: s.get("ram_gib")),
    ("Üretim tok/s", lambda d, s: s.get("uretim_tok_sn")), ("İstem tok/s", lambda d, s: s.get("istem_tok_sn")),
    ("GPU W", lambda d, s: s.get("gpu_w_ort")), ("GPU °C (baş→en çok)", lambda d, s: f"{s.get('gpu_c_bas')}→{s.get('gpu_c_enb')}"),
    ("CPU W", lambda d, s: s.get("cpu_paket_w_ort")), ("CPU °C (baş→en çok)", lambda d, s: f"{s.get('cpu_c_bas')}→{s.get('cpu_c_enb')}"),
    ("CPU %", lambda d, s: s.get("cpu_yuzde_ort")), ("Toplam W", lambda d, s: s.get("toplam_w_ort")),
    ("J/token", lambda d, s: s.get("joule_token")), ("Soğuma sn", lambda d, s: s.get("soguma_sn")),
    ("Isı koruması", lambda d, s: s.get("isi_korumasi") or "–"),
]


def main():
    desen = sys.argv[1] if len(sys.argv) > 1 else "*.json"
    satirlar = ["| " + " | ".join(a for a, _ in SUTUN) + " |", "|" + "---|" * len(SUTUN)]
    for f in sorted(SONUC.glob(desen)):
        d = json.loads(f.read_text(encoding="utf-8"))
        if "sonuclar" not in d:
            continue
        for s in d["sonuclar"]:
            if "hata" in s:
                satirlar.append(f"| {d['model']} | {d['kv']} | %{s.get('katman_yuzde')} | HATA: {s['hata'][:80]} |")
                continue
            satirlar.append("| " + " | ".join(str(fn(d, s)) for _, fn in SUTUN) + " |")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(satirlar))


if __name__ == "__main__":
    main()
