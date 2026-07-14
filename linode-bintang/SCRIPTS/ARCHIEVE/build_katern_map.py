r"""
build_katern_map.py — AUTO-GENERATE katern_map.json DARI PDF

Membaca file PDF di D:\PROJECT-15\ORIGINAL\PDF untuk membangun
mapping halaman buku → CDR page (kiri/kanan) secara akurat.

PRINSIP:
  Setiap PDF = 1 Katern.
  Ada 2 format PDF yang mungkin:
    - SPREAD (2-up): 1 halaman PDF = 2 halaman buku (kiri + kanan)
    - SINGLE (1-up): 1 halaman PDF = 1 halaman buku

  Script mendeteksi format otomatis dari jumlah halaman PDF.
  Nomor halaman buku diekstrak via PyMuPDF text extraction.
  Jika teks tidak ditemukan, fallback ke pencocokan dengan
  file PNG yang tersedia di folder DESKEW.

CARA PAKAI:
  python build_katern_map.py               # build semua K6–K28
  python build_katern_map.py --dry         # preview tanpa tulis file
  python build_katern_map.py --katern 9    # 1 katern saja
  python build_katern_map.py --no-pdf      # fallback: pakai folder DESKEW saja

OUTPUT:
  D:\PROJECT-15\SCRIPTS\katern_map.json

SYARAT:
  pip install PyMuPDF
"""

from __future__ import annotations

import os
import sys
import re
import json
import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ============================================================================
# CONFIG
# ============================================================================

BASE_DIR        = r"D:\PROJECT-15"
PDF_DIR         = r"D:\PROJECT-15\ORIGINAL\PDF"
DESKEW_SUBDIR   = r"OUTPUT\DESKEW"
OUTPUT_MAP_PATH = r"D:\PROJECT-15\SCRIPTS\katern_map.json"

KATERN_START = 6
KATERN_END   = 28

# Nama file PDF yang dicoba (case-insensitive, berbagai format)
PDF_NAME_PATTERNS = [
    "KATERN {n}.pdf",
    "KATERN{n}.pdf",
    "katern {n}.pdf",
    "katern{n}.pdf",
    "K{n}.pdf",
    "k{n}.pdf",
    "Katern {n}.pdf",
    "Katern{n}.pdf",
    "{n}.pdf",
]

# Threshold: jika PDF punya halaman ≤ 15 → SPREAD (2-up)
# jika > 15 → SINGLE (1-up)
SPREAD_PAGE_THRESHOLD = 15

# Nomor halaman buku yang valid: 3 digit, range 100–699
PAGE_NUM_PATTERN = re.compile(r'\b([1-6]\d{2})\b')

# ============================================================================
# FIND PDF FILE
# ============================================================================

def find_pdf(katern_num: int) -> Optional[Path]:
    """Cari file PDF untuk katern_num dengan berbagai nama."""
    pdf_dir = Path(PDF_DIR)
    if not pdf_dir.exists():
        return None

    # Semua PDF di folder (lowercase untuk matching)
    all_pdfs = {p.name.lower(): p for p in pdf_dir.glob("*.pdf")}

    for pattern in PDF_NAME_PATTERNS:
        name = pattern.format(n=katern_num)
        if name.lower() in all_pdfs:
            return all_pdfs[name.lower()]

    # Fuzzy: cari PDF yang mengandung angka katern_num
    for name_lower, path in all_pdfs.items():
        # Contoh: "katern_06.pdf", "buku_k6_final.pdf", "06.pdf"
        if re.search(rf'\b0?{katern_num}\b', name_lower):
            return path

    return None


def list_all_pdfs() -> Dict[int, Path]:
    """Daftar semua PDF yang bisa diidentifikasi katern-nya."""
    pdf_dir = Path(PDF_DIR)
    if not pdf_dir.exists():
        print(f"[WARN] Folder PDF tidak ada: {PDF_DIR}")
        return {}

    result = {}
    for katern_num in range(KATERN_START, KATERN_END + 1):
        p = find_pdf(katern_num)
        if p:
            result[katern_num] = p

    return result


# ============================================================================
# BACA DESKEW FOLDER — DAFTAR PNG YANG TERSEDIA
# ============================================================================

def get_available_pngs(katern_num: int) -> List[int]:
    """
    Baca folder DESKEW/KATERN X → daftar nomor halaman yang tersedia.
    Return list int, sudah di-sort.
    """
    katern_name = f"KATERN {katern_num}"
    deskew_dir = Path(BASE_DIR) / DESKEW_SUBDIR / katern_name

    if not deskew_dir.exists():
        return []

    nums = []
    for p in deskew_dir.glob("*.png"):
        try:
            nums.append(int(p.stem))
        except ValueError:
            pass  # skip non-numerik (cover, dll)
    return sorted(nums)


# ============================================================================
# EKSTRAK NOMOR HALAMAN DARI PDF — PYMUPDF
# ============================================================================

def extract_page_numbers_from_pdf(pdf_path: Path, katern_num: int,
                                   available_pages: List[int]
                                   ) -> List[Tuple[Optional[int], Optional[int]]]:
    """
    Buka PDF, per halaman PDF ekstrak nomor halaman buku kiri dan kanan.

    Return: list of (kiri_num, kanan_num) per CDR page.
    kanan_num = None jika halaman kanan tidak ada (katern ganjil di akhir).
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("  [ERROR] PyMuPDF tidak terinstall. Jalankan: pip install PyMuPDF")
        return []

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as e:
        print(f"  [ERROR] Gagal buka PDF {pdf_path.name}: {e}")
        return []

    total_pages = len(doc)
    print(f"  PDF: {pdf_path.name} | {total_pages} halaman")

    # Deteksi format: SPREAD atau SINGLE
    is_spread = (total_pages <= SPREAD_PAGE_THRESHOLD)
    print(f"  Format: {'SPREAD (2-up per halaman)' if is_spread else 'SINGLE (1-up)'}")

    # Kumpulkan semua nomor kandidat per CDR page
    # available_pages dipakai untuk validasi: nomor harus ada di set ini
    avail_set = set(available_pages)

    results = []

    if is_spread:
        # Setiap halaman PDF = 1 CDR spread (kiri + kanan)
        for page_idx in range(total_pages):
            page = doc[page_idx]
            width = page.rect.width
            height = page.rect.height

            # Ekstrak teks dengan posisi (dict mode)
            blocks = page.get_text("dict")["blocks"]

            left_nums  = []
            right_nums = []

            for block in blocks:
                if block["type"] != 0:  # 0 = text block
                    continue
                for line in block["lines"]:
                    for span in line["spans"]:
                        text = span["text"].strip()
                        bbox = span["bbox"]  # (x0, y0, x1, y1)
                        cx = (bbox[0] + bbox[2]) / 2
                        cy = (bbox[1] + bbox[3]) / 2

                        # Cari semua angka 3-digit dalam teks ini
                        for m in PAGE_NUM_PATTERN.finditer(text):
                            num = int(m.group(1))
                            # Hanya terima nomor yang ada di daftar PNG tersedia
                            if num not in avail_set:
                                continue
                            if cx < width / 2:
                                left_nums.append((num, cy, cx))
                            else:
                                right_nums.append((num, cy, cx))

            # Pilih nomor halaman terbaik dari kiri dan kanan
            # Prioritas: pojok bawah atau atas, bukan tengah
            kiri  = _pick_best_page_num(left_nums,  height, prefer_side="left")
            kanan = _pick_best_page_num(right_nums, height, prefer_side="right")
            results.append((kiri, kanan))

    else:
        # SINGLE: setiap 2 halaman PDF = 1 CDR page (halaman genap=kiri, ganjil=kanan)
        # atau bisa juga setiap halaman PDF = 1 sisi buku
        for i in range(0, total_pages, 2):
            kiri  = _extract_single_page_num(doc[i],   avail_set) if i     < total_pages else None
            kanan = _extract_single_page_num(doc[i+1], avail_set) if i + 1 < total_pages else None
            results.append((kiri, kanan))

    doc.close()
    return results


def _pick_best_page_num(candidates: List[Tuple[int, float, float]],
                         page_height: float,
                         prefer_side: str) -> Optional[int]:
    """
    Dari list (num, cy, cx), pilih nomor halaman yang paling mungkin.
    Prioritas: yang ada di area pojok (atas 15% atau bawah 15% halaman).
    Jika tidak ada di pojok, ambil yang paling atas atau paling bawah.
    """
    if not candidates:
        return None

    # Filter ke area pojok (header/footer zona halaman)
    top_zone    = page_height * 0.15
    bottom_zone = page_height * 0.85

    corner_nums = [c for c in candidates
                   if c[1] < top_zone or c[1] > bottom_zone]

    if corner_nums:
        # Ambil yang paling pojok (paling atas atau paling bawah)
        corner_nums.sort(key=lambda c: min(c[1], page_height - c[1]))
        return corner_nums[0][0]

    # Fallback: ambil nomor yang nilainya paling masuk akal
    # (nomor terkecil untuk kiri, terbesar untuk kanan dalam spread)
    nums_only = [c[0] for c in candidates]
    if prefer_side == "left":
        return min(nums_only)
    else:
        return max(nums_only)


def _extract_single_page_num(page, avail_set: set) -> Optional[int]:
    """Ekstrak nomor halaman dari 1 halaman PDF (format single/1-up)."""
    height = page.rect.height
    blocks = page.get_text("dict")["blocks"]

    candidates = []
    for block in blocks:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                bbox = span["bbox"]
                cy   = (bbox[1] + bbox[3]) / 2
                for m in PAGE_NUM_PATTERN.finditer(text):
                    num = int(m.group(1))
                    if num in avail_set:
                        candidates.append((num, cy))

    if not candidates:
        return None

    # Prioritas pojok
    top_zone    = height * 0.15
    bottom_zone = height * 0.85
    corner = [c for c in candidates if c[1] < top_zone or c[1] > bottom_zone]
    if corner:
        corner.sort(key=lambda c: min(c[1], height - c[1]))
        return corner[0][0]
    return candidates[0][0]


# ============================================================================
# FALLBACK: BUILD MAPPING DARI DESKEW FOLDER SAJA
# ============================================================================

def build_mapping_from_deskew(katern_num: int) -> List[Tuple[Optional[int], Optional[int]]]:
    """
    Fallback jika PDF tidak ada atau gagal parse.
    Pakai daftar PNG dari DESKEW: pasangkan berurutan (sequential).
    Ini mungkin tidak akurat jika ada skip nomor yang tidak sequential!
    """
    available = get_available_pngs(katern_num)
    if not available:
        return []

    results = []
    i = 0
    while i < len(available):
        kiri  = available[i]
        kanan = available[i + 1] if i + 1 < len(available) else None
        results.append((kiri, kanan))
        i += 2

    return results


# ============================================================================
# VALIDASI & REPAIR MAPPING
# ============================================================================

def validate_and_repair(katern_num: int,
                         raw_mapping: List[Tuple[Optional[int], Optional[int]]],
                         available_pages: List[int]) -> List[Tuple[Optional[int], Optional[int]]]:
    """
    Validasi mapping hasil PDF extraction:
    1. Cek ada nomor yang duplikat
    2. Cek ada nomor yang hilang (ada di DESKEW tapi tidak di mapping)
    3. Cek ada nomor yang tidak ada di DESKEW (phantom pages)
    Kembalikan mapping yang sudah dibersihkan.
    """
    avail_set  = set(available_pages)
    used_nums  = set()
    cleaned    = []
    warnings   = []

    for kiri, kanan in raw_mapping:
        new_kiri  = kiri
        new_kanan = kanan

        if kiri is not None:
            if kiri not in avail_set:
                warnings.append(f"  [WARN] Halaman {kiri} tidak ada di DESKEW → set ke None")
                new_kiri = None
            elif kiri in used_nums:
                warnings.append(f"  [WARN] Halaman {kiri} duplikat → set ke None")
                new_kiri = None
            else:
                used_nums.add(kiri)

        if kanan is not None:
            if kanan not in avail_set:
                warnings.append(f"  [WARN] Halaman {kanan} tidak ada di DESKEW → set ke None")
                new_kanan = None
            elif kanan in used_nums:
                warnings.append(f"  [WARN] Halaman {kanan} duplikat → set ke None")
                new_kanan = None
            else:
                used_nums.add(kanan)

        if new_kiri is not None or new_kanan is not None:
            cleaned.append((new_kiri, new_kanan))

    # Halaman di DESKEW yang tidak masuk mapping
    missing = sorted(avail_set - used_nums)
    if missing:
        warnings.append(f"  [WARN] {len(missing)} halaman di DESKEW tidak masuk mapping: {missing}")
        # Tambahkan ke akhir mapping sebagai CDR pages baru
        i = 0
        while i < len(missing):
            kiri  = missing[i]
            kanan = missing[i + 1] if i + 1 < len(missing) else None
            cleaned.append((kiri, kanan))
            warnings.append(f"  [AUTO-ADD] CDR page {len(cleaned)}: {kiri} | {kanan}")
            i += 2

    for w in warnings:
        print(w)

    return cleaned


# ============================================================================
# BUILD KATERN_MAP.JSON
# ============================================================================

def build_katern_entry(katern_num: int,
                        mapping: List[Tuple[Optional[int], Optional[int]]],
                        source: str) -> Dict:
    """Build entry dict untuk 1 katern sesuai format katern_map.json."""
    # Tentukan range halaman
    all_nums = [n for kiri, kanan in mapping
                for n in [kiri, kanan] if n is not None]
    hal_range = f"{min(all_nums)}–{max(all_nums)}" if all_nums else "?"

    cdr_pages = []
    for idx, (kiri, kanan) in enumerate(mapping, 1):
        cdr_pages.append({
            "page":  idx,
            "kiri":  f"{kiri}.png"  if kiri  is not None else None,
            "kanan": f"{kanan}.png" if kanan is not None else None,
        })

    return {
        "_halaman_range": hal_range,
        "_catatan": f"Dibuat otomatis dari {source} — {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "cdr_pages": cdr_pages,
    }


def build_full_map(katern_list: List[int], dry_run: bool = False,
                    no_pdf: bool = False) -> Dict:
    """Build katern_map untuk semua katern dalam daftar."""

    # Temukan semua PDF
    pdf_map = {} if no_pdf else list_all_pdfs()

    full_map = {
        "_catatan": [
            "Mapping halaman buku → CDR page + sisi (kiri/kanan)",
            f"Auto-generated oleh build_katern_map.py pada {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "PERIKSA: halaman yang ditandai [FALLBACK] perlu verifikasi manual dari PDF",
            "null = tidak ada halaman di sisi itu (halaman tunggal di akhir katern)",
            "Katern 1–5 sudah selesai manual — tidak dimasukkan di sini",
        ]
    }

    stats = {"pdf_ok": 0, "fallback": 0, "empty": 0}

    for katern_num in katern_list:
        katern_name = f"KATERN {katern_num}"
        print(f"\n{'='*60}")
        print(f"[{katern_name}]")

        available = get_available_pngs(katern_num)
        if not available:
            print(f"  [SKIP] Tidak ada PNG di DESKEW/{katern_name}")
            stats["empty"] += 1
            continue

        print(f"  PNG tersedia: {len(available)} file ({available[0]}–{available[-1]})")

        # Coba PDF terlebih dahulu
        mapping = []
        source  = "FALLBACK (DESKEW sequential)"

        if not no_pdf and katern_num in pdf_map:
            pdf_path = pdf_map[katern_num]
            print(f"  PDF ditemukan: {pdf_path.name}")
            raw_mapping = extract_page_numbers_from_pdf(pdf_path, katern_num, available)

            if raw_mapping:
                # Validasi & repair
                mapping = validate_and_repair(katern_num, raw_mapping, available)
                if mapping:
                    source = f"PDF ({pdf_path.name})"
                    stats["pdf_ok"] += 1
                    print(f"  ✅ {len(mapping)} CDR page dari PDF")
                else:
                    print(f"  [WARN] Mapping PDF kosong setelah validasi → fallback")
            else:
                print(f"  [WARN] Gagal ekstrak nomor dari PDF → fallback")
        else:
            if not no_pdf:
                print(f"  [WARN] PDF tidak ditemukan untuk KATERN {katern_num} → fallback")

        if not mapping:
            # Fallback: sequential dari DESKEW
            raw_fallback = build_mapping_from_deskew(katern_num)
            mapping = validate_and_repair(katern_num, raw_fallback, available)
            stats["fallback"] += 1
            print(f"  ⚠️  {len(mapping)} CDR page dari DESKEW sequential (perlu verifikasi!)")

        # Build entry
        entry = build_katern_entry(katern_num, mapping, source)
        full_map[katern_name] = entry

        # Preview
        print(f"  Contoh CDR page:")
        for page_entry in entry["cdr_pages"][:3]:
            print(f"    page {page_entry['page']}: kiri={page_entry['kiri']}  kanan={page_entry['kanan']}")
        if len(entry["cdr_pages"]) > 3:
            print(f"    ... ({len(entry['cdr_pages'])} total)")

    return full_map, stats


# ============================================================================
# LOAD EXISTING & MERGE
# ============================================================================

def load_existing_map() -> Dict:
    """Load katern_map.json yang sudah ada (jika ada)."""
    p = Path(OUTPUT_MAP_PATH)
    if p.exists():
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


# ============================================================================
# REPORT: BANDINGKAN DENGAN MAP LAMA
# ============================================================================

def diff_maps(old_map: Dict, new_map: Dict, katern_list: List[int]):
    """Print perbedaan antara map lama dan baru."""
    print(f"\n{'='*60}")
    print("PERBANDINGAN DENGAN katern_map.json LAMA:")
    any_diff = False
    for katern_num in katern_list:
        katern_name = f"KATERN {katern_num}"
        old_entry = old_map.get(katern_name)
        new_entry = new_map.get(katern_name)
        if not new_entry:
            continue
        if not old_entry:
            print(f"  {katern_name}: BARU (tidak ada di map lama)")
            any_diff = True
            continue

        old_pages = old_entry.get("cdr_pages", [])
        new_pages = new_entry.get("cdr_pages", [])

        if len(old_pages) != len(new_pages):
            print(f"  {katern_name}: Jumlah CDR page berubah "
                  f"{len(old_pages)} → {len(new_pages)}")
            any_diff = True
            continue

        diffs = []
        for o, n in zip(old_pages, new_pages):
            if o.get("kiri") != n.get("kiri") or o.get("kanan") != n.get("kanan"):
                diffs.append(f"    page {o['page']}: "
                             f"lama={o.get('kiri')}|{o.get('kanan')} "
                             f"→ baru={n.get('kiri')}|{n.get('kanan')}")
        if diffs:
            print(f"  {katern_name}: {len(diffs)} halaman berubah posisi:")
            for d in diffs[:5]:
                print(d)
            if len(diffs) > 5:
                print(f"    ... ({len(diffs)} total perubahan)")
            any_diff = True

    if not any_diff:
        print("  (Tidak ada perbedaan signifikan)")


# ============================================================================
# MAIN
# ============================================================================

def main():
    args     = sys.argv[1:]
    dry_run  = "--dry"    in args
    no_pdf   = "--no-pdf" in args

    # Target katern
    katern_arg = None
    for i, a in enumerate(args):
        if a == "--katern" and i + 1 < len(args):
            try:
                katern_arg = int(args[i + 1])
            except ValueError:
                pass

    if katern_arg:
        katern_list = [katern_arg]
    else:
        katern_list = list(range(KATERN_START, KATERN_END + 1))

    print("=" * 60)
    print("BUILD KATERN MAP")
    print(f"PDF DIR  : {PDF_DIR}")
    print(f"BASE DIR : {BASE_DIR}")
    print(f"Output   : {OUTPUT_MAP_PATH}")
    print(f"Katern   : {katern_list[0]}–{katern_list[-1]} ({len(katern_list)} katern)")
    print(f"Mode     : {'DRY RUN' if dry_run else 'FULL'}"
          f"{' | NO-PDF (fallback only)' if no_pdf else ''}")
    print("=" * 60)

    # Cek PyMuPDF
    if not no_pdf:
        try:
            import fitz
            print(f"PyMuPDF  : OK (v{fitz.version[0]})")
        except ImportError:
            print("PyMuPDF  : TIDAK TERINSTALL")
            print("  → Jalankan: pip install PyMuPDF")
            print("  → Atau gunakan --no-pdf untuk mode fallback DESKEW")
            print()
            yn = input("Lanjut dengan mode --no-pdf? [y/N] ").strip().lower()
            if yn != "y":
                sys.exit(1)
            no_pdf = True

    # Cek folder PDF
    if not no_pdf:
        if not Path(PDF_DIR).exists():
            print(f"\n[ERROR] Folder PDF tidak ditemukan: {PDF_DIR}")
            print("Pastikan path PDF_DIR sudah benar di CONFIG bagian atas script.")
            sys.exit(1)
        pdf_files = list(Path(PDF_DIR).glob("*.pdf"))
        print(f"PDF ditemukan: {len(pdf_files)} file")
        for p in pdf_files:
            print(f"  {p.name}")

    # Load existing map
    existing_map = load_existing_map()
    if existing_map:
        existing_katerns = [k for k in existing_map if k.startswith("KATERN")]
        print(f"\nMap lama: {len(existing_katerns)} katern sudah ada")

    # Build
    new_map, stats = build_full_map(katern_list, dry_run=dry_run, no_pdf=no_pdf)

    # Merge: gabungkan map baru ke dalam existing (replace entry yang di-build ulang)
    final_map = dict(existing_map)
    for key, val in new_map.items():
        final_map[key] = val

    # Pastikan urutan katern
    ordered_map = {}
    if "_catatan" in final_map:
        ordered_map["_catatan"] = final_map["_catatan"]
    for n in range(1, 29):
        k = f"KATERN {n}"
        if k in final_map:
            ordered_map[k] = final_map[k]
    if "_template_katern" in final_map:
        ordered_map["_template_katern"] = final_map["_template_katern"]

    # Diff
    if existing_map:
        diff_maps(existing_map, new_map, katern_list)

    # Summary
    print(f"\n{'='*60}")
    print("RINGKASAN:")
    print(f"  Berhasil dari PDF   : {stats['pdf_ok']} katern")
    print(f"  Fallback (DESKEW)   : {stats['fallback']} katern  ← PERLU VERIFIKASI MANUAL")
    print(f"  Dilewati (kosong)   : {stats['empty']} katern")
    total_pages = sum(
        len(v.get("cdr_pages", []))
        for k, v in new_map.items()
        if k.startswith("KATERN")
    )
    print(f"  Total CDR page      : {total_pages}")

    if dry_run:
        print(f"\n[DRY RUN] Tidak ada file yang ditulis.")
        print(f"Jalankan tanpa --dry untuk menyimpan ke: {OUTPUT_MAP_PATH}")
    else:
        out_path = Path(OUTPUT_MAP_PATH)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        # Backup file lama
        if out_path.exists():
            backup = out_path.with_suffix(
                f".backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            )
            out_path.rename(backup)
            print(f"\nBackup map lama: {backup.name}")

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(ordered_map, f, ensure_ascii=False, indent=2)

        print(f"\n✅ katern_map.json disimpan ke: {out_path}")
        print(f"   ({out_path.stat().st_size:,} bytes)")

    if stats["fallback"] > 0:
        print(f"\n⚠️  PERHATIAN: {stats['fallback']} katern menggunakan mapping SEQUENTIAL dari DESKEW.")
        print("   Ini mungkin salah jika ada halaman skip-nomor yang tidak sequential!")
        print("   → Verifikasi manual dari PDF untuk katern-katern ini.")
        print("   → Atau pastikan PDF tersedia di:", PDF_DIR)


if __name__ == "__main__":
    main()
