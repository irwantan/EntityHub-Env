"""
qc_json_analyzer.py — Analisis kualitas output JSON Tahap 2
Membaca semua JSON dari PINYIN_JSON_REPLIT dan membuat laporan QC.
"""
import os, json, re
from pathlib import Path
from collections import defaultdict

BASE_DIR   = r"D:\PROJECT-15"
JSON_DIR   = r"OUTPUT\PINYIN_JSON_REPLIT"

# Pola pinyin "南無" yang salah — seharusnya nā mó
# Tanda nada nā = nada 1, tapi sering muncul ná (nada 2) atau nán
NANWU_NA_WRONG = {"ná", "nán", "nǎ", "nà"}   # seharusnya nā
NANWU_MO_WRONG = {"mò", "mǒ", "mō", "mǔ"}   # seharusnya mó

def analyze_json(json_path: Path):
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    issues = []
    n_pinyin = data.get("n_pinyin", 0)
    n_null   = data.get("n_koordinat_null", 0)
    warning  = data.get("warning", "")

    if n_pinyin == 0 and warning:
        n_boxes = int(re.search(r'kotak \((\d+)\)', warning).group(1)) if warning else 0
        if n_boxes > 20:
            issues.append(f"PERIKSA: 0 pinyin tapi {n_boxes} box Rekognition → kemungkinan Qwen gagal")
        else:
            issues.append("INFO: Halaman tanpa pinyin (halaman dekoratif/judul)")

    if n_null > 0:
        issues.append(f"WARN: {n_null} entri koordinat null")

    # CATATAN: buku ini menggunakan "ná mó" (BUKAN "nā mó") — sudah dikonfirmasi dari foto asli.
    # Deteksi NADA SALAH dihapus karena seluruhnya false positive.
    pinyin_list = [e["text"] for e in data.get("pinyin", [])]

    # Cek "mǒ" yang berulang (bug Qwen)
    mo3_count = sum(1 for t in pinyin_list if t == "mǒ")
    if mo3_count >= 5:
        issues.append(f"BUG QWEN: '{mo3_count}x mǒ' → kemungkinan salah baca karakter 摩/無")

    # Cek pinyin dengan huruf kapital (halaman judul)
    kapital = [t for t in pinyin_list if t and t[0].isupper()]
    if kapital:
        issues.append(f"INFO: Ada {len(kapital)} pinyin kapital (halaman judul/bab): {kapital[:5]}")

    # Cek koordinat ekstrem (sangat kecil atau x1<0)
    for e in data.get("pinyin", []):
        if e.get("x1") is None:
            continue
        w = e["x2"] - e["x1"]
        h = e["y2"] - e["y1"]
        if w < 5 or h < 5:
            issues.append(f"WARN: idx {e['index']} '{e['text']}' kotak sangat kecil {w}x{h}px")

    return {
        "file":     json_path.name,
        "katern":   json_path.parent.name,
        "n_pinyin": n_pinyin,
        "n_null":   n_null,
        "issues":   issues,
        "status":   "OK" if not issues else ("WARN" if all("INFO" in x or "NADA" in x for x in issues) else "MASALAH"),
    }

def main():
    root = Path(BASE_DIR) / JSON_DIR
    if not root.exists():
        print(f"Folder tidak ada: {root}")
        return

    all_results = []
    katern_dirs = sorted(root.iterdir())

    total = ok = warn = masalah = 0
    for kdir in katern_dirs:
        if not kdir.is_dir():
            continue
        json_files = sorted(kdir.glob("*.json"))
        katern_results = []
        for jf in json_files:
            r = analyze_json(jf)
            all_results.append(r)
            katern_results.append(r)
            total += 1
            if r["status"] == "OK":       ok += 1
            elif r["status"] == "WARN":   warn += 1
            else:                          masalah += 1

        # Ringkasan per katern
        m_count = sum(1 for x in katern_results if x["status"] == "MASALAH")
        w_count = sum(1 for x in katern_results if x["status"] == "WARN")
        print(f"\n{'='*60}")
        print(f"  {kdir.name}: {len(json_files)} file | MASALAH={m_count} WARN={w_count}")
        for r in katern_results:
            if r["issues"]:
                print(f"    [{r['status']}] {r['file']} (n={r['n_pinyin']})")
                for isu in r["issues"]:
                    print(f"       → {isu}")

    print(f"\n{'='*60}")
    print(f"TOTAL: {total} file | OK={ok} | WARN={warn} | MASALAH={masalah}")

    # Simpan CSV
    import csv
    csv_path = Path(BASE_DIR) / "LOGS" / "qc_json_tahap2.csv"
    csv_path.parent.mkdir(exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["katern","file","n_pinyin","n_null","status","issues"])
        w.writeheader()
        for r in all_results:
            w.writerow({**r, "issues": " | ".join(r["issues"])})
    print(f"CSV: {csv_path}")

if __name__ == "__main__":
    main()
