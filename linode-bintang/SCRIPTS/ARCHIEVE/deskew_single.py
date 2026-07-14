r"""
deskew_single.py — DESKEW SATU FILE SAJA
Jalankan ulang deskew untuk 1 file tanpa menyentuh file lain.

Logika identik dengan deskew.py v3 — tidak butuh config.py.

CARA PAKAI:
  python deskew_single.py "D:\PROJECT-15\INPUT\KATERN 10\220.png"

  # Opsional: tentukan output path
  python deskew_single.py "D:\PROJECT-15\INPUT\KATERN 10\220.png" "D:\PROJECT-15\OUTPUT\DESKEW\KATERN 10\220.png"

  # Opsional: ubah max angle (default ±5°)
  python deskew_single.py "D:\PROJECT-15\INPUT\KATERN 10\220.png" --max-angle 10.0

Kalau output path tidak disebutkan, file disimpan ke:
  D:\PROJECT-15\OUTPUT\DESKEW\KATERN 10\220.png  (otomatis ikut struktur INPUT)
"""

from __future__ import annotations

import sys
import os
import datetime
from pathlib import Path

import cv2
import numpy as np

# ============================================================================
# CONFIG DEFAULT (sama persis dengan deskew.py + rekognition_clean.py)
# ============================================================================

BASE_DIR      = r"D:\PROJECT-15"
INPUT_SUBDIR  = r"INPUT"
OUTPUT_SUBDIR = r"OUTPUT\DESKEW"
PNG_COMPRESSION = 6

DEFAULT_MAX_ANGLE  = 5.0
DEFAULT_ANGLE_STEP = 0.2


# ============================================================================
# FUNGSI DESKEW (copy identik dari deskew.py v3)
# ============================================================================

def get_best_angle(image: np.ndarray,
                   max_angle: float = DEFAULT_MAX_ANGLE,
                   angle_step: float = DEFAULT_ANGLE_STEP) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)

    h, w   = thresh.shape
    center = (w // 2, h // 2)

    angles    = np.arange(-max_angle, max_angle + angle_step / 2, angle_step)
    variances = []

    for angle in angles:
        if abs(angle) < 1e-9:
            rotated = thresh
        else:
            M       = cv2.getRotationMatrix2D(center, float(angle), 1.0)
            rotated = cv2.warpAffine(
                thresh, M, (w, h),
                flags=cv2.INTER_NEAREST,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=0,
            )
        proj = np.sum(rotated, axis=0)
        variances.append(float(np.var(proj)))

    best_idx = int(np.argmax(variances))
    return float(angles[best_idx])


def deskew_image(image: np.ndarray,
                 max_angle: float = DEFAULT_MAX_ANGLE,
                 angle_step: float = DEFAULT_ANGLE_STEP):
    h_orig, w_orig = image.shape[:2]
    angle = get_best_angle(image, max_angle, angle_step)

    if abs(angle) < 1e-9:
        return image.copy(), angle

    center = (w_orig // 2, h_orig // 2)
    M      = cv2.getRotationMatrix2D(center, angle, 1.0)

    result = cv2.warpAffine(
        image, M, (w_orig, h_orig),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )

    if result.shape[:2] != (h_orig, w_orig):
        print(f"  [!] PERINGATAN ukuran berubah — paksa resize")
        result = cv2.resize(result, (w_orig, h_orig), interpolation=cv2.INTER_AREA)

    return result, angle


# ============================================================================
# MAIN
# ============================================================================

def resolve_output_path(input_path: Path) -> Path:
    """
    Tebak output path otomatis dari struktur INPUT:
      D:\PROJECT-15\INPUT\KATERN 10\220.png
      → D:\PROJECT-15\OUTPUT\DESKEW\KATERN 10\220.png
    """
    try:
        # Cari posisi folder KATERN dalam path
        parts = input_path.parts
        for i, part in enumerate(parts):
            if part.upper().startswith("KATERN"):
                katern_name = part
                filename    = input_path.name
                return Path(BASE_DIR) / OUTPUT_SUBDIR / katern_name / filename
    except Exception:
        pass

    # Fallback: simpan di folder yang sama dengan input, dengan suffix _DESKEW
    return input_path.parent / (input_path.stem + "_DESKEW.png")


def main():
    args = sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    # Parse argumen
    max_angle  = DEFAULT_MAX_ANGLE
    angle_step = DEFAULT_ANGLE_STEP
    positional = []

    i = 0
    while i < len(args):
        if args[i] == "--max-angle" and i + 1 < len(args):
            try:
                max_angle = float(args[i+1])
            except ValueError:
                print(f"[!] --max-angle tidak valid: '{args[i+1]}'")
            i += 2
        elif args[i] == "--angle-step" and i + 1 < len(args):
            try:
                angle_step = float(args[i+1])
            except ValueError:
                print(f"[!] --angle-step tidak valid: '{args[i+1]}'")
            i += 2
        elif not args[i].startswith("--"):
            positional.append(args[i])
            i += 1
        else:
            i += 1

    if not positional:
        print("ERROR: Tentukan path file input.\nContoh: python deskew_single.py \"D:\\PROJECT-15\\INPUT\\KATERN 10\\220.png\"")
        sys.exit(1)

    input_path = Path(positional[0])

    if len(positional) >= 2:
        output_path = Path(positional[1])
    else:
        output_path = resolve_output_path(input_path)

    # Validasi
    if not input_path.exists():
        print(f"ERROR: File tidak ditemukan: {input_path}")
        sys.exit(1)

    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("=" * 60)
    print("DESKEW SINGLE FILE")
    print(f"Waktu      : {ts}")
    print(f"Input      : {input_path}")
    print(f"Output     : {output_path}")
    print(f"Max angle  : ±{max_angle}°")
    print(f"Angle step : {angle_step}°")
    print("=" * 60)

    # Load
    img = cv2.imread(str(input_path))
    if img is None:
        print(f"ERROR: Gagal baca gambar — file mungkin corrupt.")
        sys.exit(1)

    h_in, w_in = img.shape[:2]
    print(f"  Ukuran input  : {w_in}×{h_in}px")

    # Deskew
    print(f"  Mencari sudut terbaik (±{max_angle}°, step {angle_step}°)...")
    deskewed, angle = deskew_image(img, max_angle, angle_step)

    h_out, w_out = deskewed.shape[:2]
    size_match = "✓ sama" if (h_out == h_in and w_out == w_in) else f"⚠ berubah → {w_out}×{h_out}"
    print(f"  Sudut koreksi : {angle:+.2f}°")
    print(f"  Ukuran output : {w_out}×{h_out}px ({size_match})")

    # Simpan
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(
        str(output_path), deskewed,
        [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION]
    )

    if ok:
        size_kb = output_path.stat().st_size // 1024
        print(f"\n  ✓ Tersimpan: {output_path}")
        print(f"    Ukuran file: {size_kb} KB")
        print(f"\nLanjutkan retry rekognisi:")
        print(f'  python rekognition_clean_warn_retry.py "KATERN 10"')
    else:
        print(f"\n  ERROR: Gagal menyimpan ke {output_path}")
        sys.exit(1)


if __name__ == "__main__":
    main()
