"""
patch_null_json.py — Hapus entri pinyin dengan koordinat null dari JSON MASALAH
Membaca file JSON yang punya n_koordinat_null > 0, menghapus entry null-nya,
update n_pinyin & n_koordinat_null, lalu simpan kembali.

File yang akan di-patch (default):
  KATERN 11 / 247.json  → 57 null
  KATERN 18 / 419.json  →  2 null
  KATERN 26 / 610.json  → 20 null

Bisa juga dipakai untuk file lain via argumen CLI.
"""
import json
import sys
import argparse
from pathlib import Path

BASE_DIR = r"D:\PROJECT-15"
JSON_DIR = r"OUTPUT\PINYIN_JSON_REPLIT"

DEFAULT_TARGETS = [
    ("KATERN 11", "247.json"),
    ("KATERN 18", "419.json"),
    ("KATERN 26", "610.json"),
]


def patch_file(json_path: Path, dry_run: bool = False) -> dict:
    data = json.loads(json_path.read_text(encoding="utf-8"))

    pinyin_list = data.get("pinyin", [])
    before = len(pinyin_list)

    valid   = []
    removed = []
    for entry in pinyin_list:
        if any(entry.get(k) is None for k in ("x1", "y1", "x2", "y2")):
            removed.append(entry)
        else:
            valid.append(entry)

    after = len(valid)
    n_removed = before - after

    if n_removed == 0:
        return {"file": json_path.name, "before": before, "removed": 0, "after": after, "status": "SKIP (tidak ada null)"}

    if not dry_run:
        data["pinyin"]            = valid
        data["n_pinyin"]          = after
        data["n_koordinat_null"]  = 0
        json_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    return {
        "file"   : json_path.name,
        "before" : before,
        "removed": n_removed,
        "after"  : after,
        "status" : "DRY-RUN" if dry_run else "PATCHED",
        "entries_removed": [e.get("text", "?") for e in removed],
    }


def main():
    parser = argparse.ArgumentParser(description="Hapus entri pinyin null dari JSON")
    parser.add_argument("--dry-run", action="store_true",
                        help="Tampilkan saja tanpa menyimpan perubahan")
    parser.add_argument("--files", nargs="*", metavar="KATERN/FILE.json",
                        help="File spesifik, contoh: 'KATERN 11/247.json'. "
                             "Jika kosong, pakai daftar default (247, 419, 610).")
    args = parser.parse_args()

    json_root = Path(BASE_DIR) / JSON_DIR

    if args.files:
        targets = []
        for f in args.files:
            parts = Path(f).parts
            if len(parts) == 2:
                targets.append((parts[0], parts[1]))
            else:
                print(f"[SKIP] Format salah: {f!r} — harus 'KATERN X/NNN.json'")
    else:
        targets = DEFAULT_TARGETS

    print("=" * 62)
    mode = "DRY-RUN (tidak ada perubahan)" if args.dry_run else "PATCH AKTIF"
    print(f"  Mode   : {mode}")
    print(f"  Folder : {json_root}")
    print("=" * 62)

    for katern, fname in targets:
        json_path = json_root / katern / fname
        if not json_path.exists():
            print(f"  [NOT FOUND] {katern}/{fname}")
            continue

        result = patch_file(json_path, dry_run=args.dry_run)
        status = result["status"]
        print(f"\n  {katern}/{fname}")
        print(f"    Sebelum : {result['before']} pinyin")
        print(f"    Dihapus : {result['removed']} entri null")
        print(f"    Setelah : {result['after']} pinyin")
        print(f"    Status  : {status}")
        if result.get("entries_removed"):
            teks = ", ".join(f'"{t}"' for t in result["entries_removed"])
            print(f"    Teks yg dihapus: {teks}")

    print("\n" + "=" * 62)
    if args.dry_run:
        print("  Dry-run selesai. Jalankan tanpa --dry-run untuk simpan.")
    else:
        print("  Patch selesai. Jalankan qc_json_analyzer.py untuk verifikasi.")
    print("=" * 62)


if __name__ == "__main__":
    main()
