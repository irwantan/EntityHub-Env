"""
generate_rerun_commands.py
Baca qc_json_tahap2.csv → cetak perintah re-run per katern untuk halaman bermasalah.

Kriteria perlu re-run:
  1. n_pinyin == 0  DAN  ada box Rekognition > 0  (Qwen gagal)
  2. n_null > 0  (koordinat null)
  3. issues mengandung "BUG QWEN"  (mǒ berulang)

TIDAK perlu re-run:
  - "NADA SALAH ná mó"  → FALSE POSITIVE (buku memang pakai ná mó)
  - "INFO: Halaman tanpa pinyin"  → memang kosong, biarkan
"""
import csv, re, sys
from pathlib import Path
from collections import defaultdict

CSV_PATH    = Path(r"D:\PROJECT-15\LOGS\qc_json_tahap2.csv")
SCRIPT_NAME = "pinyin_ext_rerun_replit.py"   # script paralel baru
N_WORKERS   = 4                               # jumlah thread paralel

def needs_rerun(row: dict) -> tuple[bool, str]:
    """Return (True, alasan) jika halaman perlu di-rerun."""
    n_pinyin = int(row.get("n_pinyin", 0))
    n_null   = int(row.get("n_null", 0))
    issues   = row.get("issues", "")

    if n_pinyin == 0 and "PERIKSA" in issues:
        return True, "0-pinyin (Qwen gagal)"

    if n_null > 0:
        return True, f"{n_null} koordinat null"

    if "BUG QWEN" in issues:
        return True, "BUG QWEN (mǒ berulang)"

    return False, ""

def main():
    if not CSV_PATH.exists():
        print(f"CSV tidak ditemukan: {CSV_PATH}")
        return

    rerun_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    total_rerun = 0

    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            needed, alasan = needs_rerun(row)
            if needed:
                katern = row["katern"]
                stem   = Path(row["file"]).stem
                rerun_map[katern].append((stem, alasan))
                total_rerun += 1

    if not rerun_map:
        print("Tidak ada halaman yang perlu di-rerun. Semua OK!")
        return

    print("=" * 70)
    print(f"HALAMAN PERLU RE-RUN: {total_rerun} halaman di {len(rerun_map)} katern")
    print(f"Script  : {SCRIPT_NAME}")
    print(f"Workers : {N_WORKERS} thread paralel per katern")
    print("=" * 70)

    print("\n--- DETAIL ---")
    all_commands = []
    for katern in sorted(rerun_map.keys()):
        pages     = rerun_map[katern]
        stems     = [p[0] for p in pages]
        stems_csv = ",".join(stems)
        cmd = (
            f'python {SCRIPT_NAME} "{katern}" '
            f'--pages {stems_csv} --workers {N_WORKERS}'
        )
        all_commands.append(cmd)

        print(f"\n{katern} ({len(pages)} halaman):")
        for stem, alasan in pages:
            print(f"  {stem}.json  → {alasan}")
        print(f"  PERINTAH: {cmd}")

    print("\n" + "=" * 70)
    print("SALIN-TEMPEL SEMUA PERINTAH (jalankan satu per satu):")
    print("=" * 70)
    for cmd in all_commands:
        print(cmd)

    bat_path = CSV_PATH.parent / "rerun_zero_pages.bat"
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write("@echo off\n")
        f.write(f"echo RE-RUN halaman bermasalah Tahap 2 — {SCRIPT_NAME} ({N_WORKERS} workers)\n")
        f.write("echo .\n")
        for cmd in all_commands:
            f.write(f"{cmd}\n")
            f.write("echo .\n")
        f.write("echo SELESAI.\n")
        f.write("pause\n")

    print(f"\nFile BAT tersimpan: {bat_path}")
    print("Jalankan langsung: double-click rerun_zero_pages.bat")
    print(f"\nEstimasi waktu: {total_rerun} halaman x ~2.5 menit / {N_WORKERS} worker")
    print(f"  ≈ {total_rerun * 2.5 / N_WORKERS:.0f} menit total (berjalan serial per katern)")

if __name__ == "__main__":
    main()
