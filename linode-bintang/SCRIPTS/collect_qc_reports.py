r"""
collect_qc_reports.py — KUMPULKAN SEMUA qc_report.csv KE SATU FOLDER
Salin qc_report.csv dari tiap katern ke D:\PROJECT-15\LOGS\
dengan nama qc_report<nomor_katern>.csv

OUTPUT:
  D:\PROJECT-15\LOGS\qc_report6.csv   ← dari KATERN 6
  D:\PROJECT-15\LOGS\qc_report7.csv   ← dari KATERN 7
  ... dst

CARA PAKAI:
  python collect_qc_reports.py          # salin semua katern
  python collect_qc_reports.py --list   # list saja tanpa salin
"""

from __future__ import annotations

import re
import sys
import shutil
import datetime
from pathlib import Path

# ============================================================================
# CONFIG
# ============================================================================

BASE_DIR  = r"D:\PROJECT-15"
QC_SUBDIR = r"OUTPUT\REKOGNITION_QC"
LOGS_DIR  = r"LOGS"

# ============================================================================

def get_katern_number(katern_name: str) -> str:
    """
    Ekstrak nomor dari nama katern.
    Contoh: 'KATERN 6' → '6', 'KATERN 10' → '10', 'KATERN 6A' → '6A'
    """
    m = re.search(r'(\d+\w*)\s*$', katern_name.strip(), re.IGNORECASE)
    return m.group(1) if m else katern_name.replace(" ", "_")


def collect_reports(list_only: bool = False):
    qc_root  = Path(BASE_DIR) / QC_SUBDIR
    logs_dir = Path(BASE_DIR) / LOGS_DIR

    if not qc_root.exists():
        print(f"ERROR: Folder QC tidak ditemukan: {qc_root}")
        print("Pastikan BASE_DIR dan QC_SUBDIR sudah benar di script.")
        return

    # Temukan semua katern (subfolder yang namanya mulai KATERN)
    katern_dirs = sorted(
        d for d in qc_root.iterdir()
        if d.is_dir() and d.name.upper().startswith("KATERN")
    )

    if not katern_dirs:
        print(f"Tidak ada folder KATERN ditemukan di: {qc_root}")
        return

    print("=" * 60)
    print("COLLECT QC REPORTS")
    print(f"Sumber : {qc_root}")
    print(f"Tujuan : {logs_dir}")
    print(f"Mode   : {'LIST SAJA' if list_only else 'SALIN'}")
    print("=" * 60)

    found     = []
    not_found = []

    for katern_dir in katern_dirs:
        csv_src = katern_dir / "qc_report.csv"
        num     = get_katern_number(katern_dir.name)
        dst_name = f"qc_report{num}.csv"

        if csv_src.exists():
            found.append((csv_src, dst_name, katern_dir.name))
        else:
            not_found.append(katern_dir.name)

    # Tampilkan status tiap katern
    print(f"\nDitemukan: {len(found)} qc_report.csv")
    for src, dst, katern in found:
        size_kb = src.stat().st_size // 1024
        print(f"  ✓ {katern:15s} → {dst}  ({size_kb} KB)")

    if not_found:
        print(f"\nTidak ada qc_report.csv ({len(not_found)} katern):")
        for k in not_found:
            print(f"  ✗ {k}")

    if list_only:
        print("\n[LIST ONLY] Tidak ada file yang disalin.")
        return

    if not found:
        print("\nTidak ada file yang bisa disalin.")
        return

    # Buat folder LOGS kalau belum ada
    logs_dir.mkdir(parents=True, exist_ok=True)

    copied  = 0
    skipped = 0
    errors  = []

    print(f"\nMenyalin ke {logs_dir} ...")
    for src, dst_name, katern in found:
        dst = logs_dir / dst_name
        try:
            shutil.copy2(src, dst)
            copied += 1
            print(f"  OK: {katern:15s} → {dst_name}")
        except Exception as e:
            errors.append((katern, str(e)))
            print(f"  ERROR: {katern} — {e}")

    # Tulis log ringkasan
    ts       = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_path = logs_dir / "collect_log.txt"
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"\n[{ts}] collect_qc_reports.py\n")
        f.write(f"  Disalin : {copied} file\n")
        f.write(f"  Skip    : {skipped}\n")
        f.write(f"  Error   : {len(errors)}\n")
        for katern, err in errors:
            f.write(f"    {katern}: {err}\n")

    print(f"\nSelesai: {copied} disalin | {len(errors)} error")
    print(f"Log ringkasan: {log_path}")

    # Tampilkan isi folder LOGS
    print(f"\nIsi {logs_dir}:")
    for f in sorted(logs_dir.glob("qc_report*.csv")):
        size_kb = f.stat().st_size // 1024
        print(f"  {f.name}  ({size_kb} KB)")


def main():
    list_only = "--list" in sys.argv
    collect_reports(list_only=list_only)


if __name__ == "__main__":
    main()
