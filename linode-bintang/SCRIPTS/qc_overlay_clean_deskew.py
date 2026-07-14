"""
QC Overlay: Clean vs Deskew
Menumpuk 2 gambar (bukan side-by-side) untuk melihat pergeseran akibat proses deskew.

Cara kerja:
- Gambar CLEAN diwarnai merah (channel R)
- Gambar DESKEW diwarnai hijau (channel G)
- Ditumpuk (overlay) di posisi yang sama:
    - Area yang PERSIS sama posisinya -> muncul KUNING (merah+hijau nimpa sempurna)
    - Area yang GESER -> muncul garis MERAH dan HIJAU terpisah (menunjukkan arah & besar pergeseran)
    - Semakin jauh geser, semakin lebar jarak antara garis merah-hijau

Requirement: pip install pillow numpy --break-system-packages

Cara pakai:
    python3 qc_overlay_clean_deskew.py clean.png deskew.png output_overlay.png

Untuk batch semua halaman dalam folder:
    python3 qc_overlay_clean_deskew.py --batch folder_clean/ folder_deskew/ folder_output/
"""

import sys
import os
from PIL import Image
import numpy as np


def make_overlay(clean_path, deskew_path, output_path, alpha=0.5):
    img_clean = Image.open(clean_path).convert('L')
    img_deskew = Image.open(deskew_path).convert('L')

    # Samakan ukuran kalau beda (pakai ukuran clean sebagai acuan)
    if img_clean.size != img_deskew.size:
        img_deskew = img_deskew.resize(img_clean.size)

    arr_clean = np.array(img_clean)
    arr_deskew = np.array(img_deskew)

    # Invert supaya teks (hitam) jadi nilai tinggi -> lebih gampang divisualisasikan
    inv_clean = 255 - arr_clean
    inv_deskew = 255 - arr_deskew

    h, w = arr_clean.shape
    overlay = np.zeros((h, w, 3), dtype=np.uint8)

    # Merah = clean, Hijau = deskew, tumpang tindih = kuning
    overlay[:, :, 0] = inv_clean          # R channel
    overlay[:, :, 1] = inv_deskew         # G channel
    overlay[:, :, 2] = 0                  # B channel kosong

    # Background putih biar enak dilihat (bukan hitam)
    bg = np.array(overlay).astype(np.float32)
    white_bg = 255 - bg
    result = Image.fromarray(255 - bg.astype(np.uint8))

    # Hitung skor pergeseran kasar: berapa banyak pixel yang "nggak nimpa sempurna"
    diff = np.abs(inv_clean.astype(int) - inv_deskew.astype(int))
    mismatch_pixels = np.sum(diff > 40)  # threshold toleransi anti-aliasing
    total_ink_pixels = np.sum((inv_clean > 40) | (inv_deskew > 40))
    shift_score = (mismatch_pixels / total_ink_pixels * 100) if total_ink_pixels > 0 else 0

    result.save(output_path)
    return shift_score


def find_images_recursive(base_dir):
    """Cari semua file gambar di dalam base_dir, termasuk di dalam subfolder (misal per KATERN).
    Return dict: {relative_path: full_path}"""
    result = {}
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                full_path = os.path.join(root, f)
                rel_path = os.path.relpath(full_path, base_dir)
                result[rel_path] = full_path
    return result


def batch_process(clean_dir, deskew_dir, output_dir, threshold_flag=15.0):
    os.makedirs(output_dir, exist_ok=True)
    results = []

    clean_map = find_images_recursive(clean_dir)
    deskew_map = find_images_recursive(deskew_dir)

    print(f"Ditemukan {len(clean_map)} file di folder clean, {len(deskew_map)} file di folder deskew.")

    rel_paths = sorted(clean_map.keys())

    for rel_path in rel_paths:
        clean_path = clean_map[rel_path]

        if rel_path not in deskew_map:
            print(f"[SKIP] {rel_path}: tidak ada pasangan di folder deskew")
            continue

        deskew_path = deskew_map[rel_path]

        safe_name = rel_path.replace(os.sep, '__').replace('/', '__')
        out_path = os.path.join(output_dir, f"overlay_{safe_name}")
        os.makedirs(os.path.dirname(out_path) if os.path.dirname(out_path) else output_dir, exist_ok=True)

        try:
            score = make_overlay(clean_path, deskew_path, out_path)
            flag = "GESER SIGNIFIKAN" if score > threshold_flag else "OK"
            results.append((rel_path, score, flag))
            print(f"[{flag}] {rel_path}: shift_score={score:.1f}%")
        except Exception as e:
            print(f"[ERROR] {rel_path}: {e}")

    # Ringkasan
    flagged = [r for r in results if r[2] == "GESER SIGNIFIKAN"]
    print(f"\n=== RINGKASAN ===")
    print(f"Total diproses: {len(results)}")
    print(f"Geser signifikan: {len(flagged)}")
    if flagged:
        print("File yang perlu dicek manual:")
        for fname, score, _ in sorted(flagged, key=lambda x: -x[1]):
            print(f"  {fname}: {score:.1f}%")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    if sys.argv[1] == '--batch':
        clean_dir, deskew_dir, output_dir = sys.argv[2], sys.argv[3], sys.argv[4]
        batch_process(clean_dir, deskew_dir, output_dir)
    else:
        clean_path, deskew_path, output_path = sys.argv[1], sys.argv[2], sys.argv[3]
        score = make_overlay(clean_path, deskew_path, output_path)
        print(f"Overlay disimpan: {output_path}")
        print(f"Shift score: {score:.1f}% (semakin tinggi = semakin geser)")
