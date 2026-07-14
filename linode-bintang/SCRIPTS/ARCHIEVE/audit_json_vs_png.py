"""
audit_json_vs_png.py — Audit jumlah JSON vs PNG per katern
Membandingkan file di DESKEW (PNG input) dengan PINYIN_JSON_REPLIT (JSON output).
"""
from pathlib import Path

BASE_DIR    = r"D:\PROJECT-15"
PNG_DIR     = r"OUTPUT\DESKEW"
JSON_DIR    = r"OUTPUT\PINYIN_JSON_REPLIT"

def audit():
    png_root  = Path(BASE_DIR) / PNG_DIR
    json_root = Path(BASE_DIR) / JSON_DIR

    if not png_root.exists():
        print(f"Folder PNG tidak ada: {png_root}")
        return
    if not json_root.exists():
        print(f"Folder JSON tidak ada: {json_root}")
        return

    katern_dirs = sorted(png_root.iterdir())

    total_png  = 0
    total_json = 0
    total_ok   = 0
    total_kurang = 0
    total_lebih  = 0

    masalah_rows = []

    print("=" * 72)
    print(f"{'KATERN':<14} {'PNG':>5} {'JSON':>5} {'SELISIH':>8}  STATUS")
    print("=" * 72)

    for kdir in katern_dirs:
        if not kdir.is_dir():
            continue
        katern = kdir.name

        png_files  = set(p.stem for p in kdir.glob("*.png"))
        json_kdir  = json_root / katern
        json_files = set(j.stem for j in json_kdir.glob("*.json")) if json_kdir.exists() else set()

        n_png  = len(png_files)
        n_json = len(json_files)
        diff   = n_json - n_png

        total_png  += n_png
        total_json += n_json

        if diff == 0:
            status = "OK"
            total_ok += 1
        elif diff < 0:
            status = f"KURANG {abs(diff)} JSON"
            total_kurang += 1
        else:
            status = f"LEBIH {diff} JSON"
            total_lebih += 1

        flag = "✓" if diff == 0 else "✗"
        print(f"{flag} {katern:<12} {n_png:>5} {n_json:>5} {diff:>+8}  {status}")

        # Detail file yang kurang (PNG ada tapi JSON belum ada)
        missing_json = sorted(png_files - json_files)
        extra_json   = sorted(json_files - png_files)

        if missing_json or extra_json:
            masalah_rows.append({
                "katern":       katern,
                "n_png":        n_png,
                "n_json":       n_json,
                "missing_json": missing_json,
                "extra_json":   extra_json,
            })

    print("=" * 72)
    print(f"  {'TOTAL':<12} {total_png:>5} {total_json:>5} {total_json - total_png:>+8}")
    print(f"\n  OK={total_ok} | KURANG={total_kurang} | LEBIH={total_lebih}")
    print("=" * 72)

    if masalah_rows:
        print("\n--- DETAIL MASALAH ---")
        for m in masalah_rows:
            print(f"\n{m['katern']}:")
            if m["missing_json"]:
                print(f"  PNG tanpa JSON ({len(m['missing_json'])} file) — belum diproses:")
                for stem in m["missing_json"]:
                    print(f"    {stem}.png")
            if m["extra_json"]:
                print(f"  JSON tanpa PNG ({len(m['extra_json'])} file) — file aneh/sisa:")
                for stem in m["extra_json"]:
                    print(f"    {stem}.json")

        # Simpan CSV ringkasan
        import csv
        csv_path = Path(BASE_DIR) / "LOGS" / "audit_json_vs_png.csv"
        csv_path.parent.mkdir(exist_ok=True)
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["katern", "n_png", "n_json", "selisih",
                        "missing_json", "extra_json"])
            for m in masalah_rows:
                w.writerow([
                    m["katern"],
                    m["n_png"],
                    m["n_json"],
                    m["n_json"] - m["n_png"],
                    " ".join(m["missing_json"]),
                    " ".join(m["extra_json"]),
                ])
        print(f"\nCSV disimpan: {csv_path}")
    else:
        print("\nSemua katern: jumlah JSON = jumlah PNG. Tidak ada masalah.")

if __name__ == "__main__":
    audit()
