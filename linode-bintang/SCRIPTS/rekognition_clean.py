r"""
rekognition_clean.py — PIPELINE MASKING BERBASIS AWS REKOGNITION
Anti air | Anti mak lampir | Anti petir | Anti scale error

ALUR:
  DESKEW/*.png
    → [1] AWS Rekognition DetectText   → koordinat pinyin (otomatis % image)
    → [2] OpenCV ink detection         → semua tinta di gambar
    → [3] CC Voting                    → tinta di box Rekog = PINYIN, lainnya = HANZI
    → [4] Simpan MASK (*_MASK.png)
    → [5] Erase pinyin, fill background bersih
    → [6] Simpan CLEAN (*.png)
    → [7] QC: scan ulang CLEAN + diff overlay
    → [8] Simpan QC (*.png) + report CSV

OUTPUT FOLDER:
  D:\PROJECT-15\OUTPUT\GC_AGENT\KATERN X\*_MASK.png
  D:\PROJECT-15\OUTPUT\GC_AGENT\KATERN X\*.png
  D:\PROJECT-15\OUTPUT\GC_AGENT\KATERN X\*_QC.png
  D:\PROJECT-15\OUTPUT\GC_AGENT\KATERN X\qc_report.csv

CARA PAKAI:
  python rekognition_clean.py "KATERN 6"          # 1 katern
  python rekognition_clean.py "KATERN 6" --test   # test 1 gambar saja, verbose
  python rekognition_clean.py "KATERN 6" --resume # skip yg sudah ada
  python rekognition_clean.py                     # semua katern

SYARAT:
  pip install boto3 opencv-python numpy
  aws configure  (isi AWS key, secret, region ap-southeast-1)
"""

from __future__ import annotations

import os
import sys
import csv
import json
import time
import random
import datetime
import re
from pathlib import Path
from typing import List, Tuple, Dict, Optional

import cv2
import numpy as np
import boto3
from botocore.exceptions import ClientError, EndpointResolutionError

# ============================================================================
# CONFIG — SESUAIKAN PATH DAN SETTING DI SINI
# ============================================================================

BASE_DIR       = r"D:\PROJECT-15"
AWS_REGION     = "ap-southeast-1"          # Singapura
AWS_PROFILE    = "default"                 # nama profile di aws configure

INPUT_SUBDIR   = r"OUTPUT\REKOGNITION_CLEAN"  # input: hasil pembersihan sebelumnya
OUTPUT_ROOT_SUBDIR = r"OUTPUT\GC_AGENT"

# Warna mask (BGR untuk OpenCV)
COLOR_BG     = (128, 128, 128)
COLOR_HANZI  = (255,   0, 255)   # Magenta = dilindungi
COLOR_PINYIN = (  0, 255, 255)   # Kuning  = dihapus

# Rekognition
REKOG_MIN_CONFIDENCE = 55.0      # % minimum confidence (turunkan jika banyak miss)
REKOG_MAX_RETRIES    = 3         # retry jika AWS error
REKOG_RETRY_DELAY    = 2         # detik antar retry

# Padding box Rekognition (pixel) — supaya semua stroke pinyin tertutup
BOX_PAD_X = 8
BOX_PAD_Y = 6

# CC voting
CC_OVERLAP_THRESHOLD = 0.15      # komponen tinta yang overlap >15% dengan box = pinyin
CC_MIN_AREA          = 10        # abaikan komponen terlalu kecil (noise)
MAX_PINYIN_COMPONENT_AREA = 400  # batasi komponen pinyin agar hanzi besar tidak ikut terhapus

# Background fill
BG_MARGIN_PX    = 40             # ambil sample warna dari 40px margin tepi halaman
BG_NOISE_SIGMA  = 3              # sedikit noise supaya fill tidak kelihatan flat
EDGE_FEATHER_PX = 2              # blur tipis di tepi region yang dihapus

# QC
QC_RERUN_REKOGNITION = True      # True = scan ulang CLEAN pakai Rekognition (2x API call/halaman)
QC_MAX_REMAINING     = 5         # jika sisa deteksi di CLEAN <= ini → PASS

PNG_COMPRESSION = 6

# ============================================================================
# FILTER PINYIN — regex untuk validasi teks yang terdeteksi Rekognition
# ============================================================================

# Karakter valid pinyin: huruf Latin + tone mark Unicode
_PINYIN_CHARS = re.compile(
    r'^[a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜÿñ·\-\s]+$',
    re.UNICODE
)
_CJK_RANGE = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')

def is_valid_pinyin_text(text: str) -> bool:
    """Apakah teks yang terdeteksi kemungkinan pinyin?"""
    text = text.strip()
    if not text:
        return False
    if len(text) > 10:                    # pinyin 1 suku kata maks ~6 karakter
        return False
    if _CJK_RANGE.search(text):           # ada Hanzi → bukan pinyin
        return False
    if not re.search(r'[a-zA-Z]', text):  # tidak ada huruf sama sekali
        return False
    return True

# ============================================================================
# LOGGER
# ============================================================================

_log_file: Optional[Path] = None


def setup_log(katern: str, output_root: Path):
    global _log_file
    log_dir = output_root / "LOGS"
    log_dir.mkdir(parents=True, exist_ok=True)
    _log_file = log_dir / "pipeline.log"

def log(msg: str, level: str = "INFO"):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}][{level}] {msg}"
    print(line)
    if _log_file:
        with open(_log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

# ============================================================================
# AWS REKOGNITION
# ============================================================================

def get_client():
    session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
    return session.client("rekognition")


def detect_text_with_retry(client, image_bytes: bytes) -> List[Dict]:
    """
    Panggil Rekognition DetectText dengan retry otomatis.
    Return list raw detections dari AWS.
    """
    for attempt in range(1, REKOG_MAX_RETRIES + 1):
        try:
            resp = client.detect_text(Image={"Bytes": image_bytes})
            return resp.get("TextDetections", [])
        except ClientError as e:
            code = e.response["Error"]["Code"]
            log(f"  Rekognition error {code} (attempt {attempt}/{REKOG_MAX_RETRIES})", "WARN")
            if attempt < REKOG_MAX_RETRIES:
                time.sleep(REKOG_RETRY_DELAY * attempt + random.uniform(0, 1))
        except Exception as e:
            log(f"  Rekognition unexpected error: {e} (attempt {attempt})", "WARN")
            if attempt < REKOG_MAX_RETRIES:
                time.sleep(REKOG_RETRY_DELAY)
    return []


def get_pinyin_boxes(client, img: np.ndarray,
                     img_w: int, img_h: int,
                     test_mode: bool = False) -> List[Tuple[int,int,int,int]]:
    """
    Kirim gambar ke Rekognition, filter hasil, return list box (x1,y1,x2,y2) pixel.
    Rekognition return koordinat dalam persen → kita konversi ke pixel di sini.
    TIDAK ADA masalah scale — otomatis cocok berapapun ukuran gambar.
    """
    # Encode ke JPEG untuk hemat bandwidth (Rekognition maks 5MB)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        log("  Gagal encode gambar ke JPEG", "ERROR")
        return []

    detections = detect_text_with_retry(client, buf.tobytes())

    boxes = []
    n_raw = 0
    n_filtered_confidence = 0
    n_filtered_type = 0
    n_filtered_text = 0

    for det in detections:
        n_raw += 1

        # Hanya WORD (bukan LINE) — lebih granular
        if det.get("Type") != "WORD":
            n_filtered_type += 1
            continue

        conf = det.get("Confidence", 0)
        if conf < REKOG_MIN_CONFIDENCE:
            n_filtered_confidence += 1
            continue

        text = det.get("DetectedText", "")
        if not is_valid_pinyin_text(text):
            n_filtered_text += 1
            if test_mode:
                log(f"    [FILTER_TEXT] '{text}' conf={conf:.1f}%")
            continue

        # Konversi BoundingBox (persen) → pixel
        bb = det["Geometry"]["BoundingBox"]
        x1 = int(bb["Left"]   * img_w) - BOX_PAD_X
        y1 = int(bb["Top"]    * img_h) - BOX_PAD_Y
        x2 = int((bb["Left"] + bb["Width"])  * img_w) + BOX_PAD_X
        y2 = int((bb["Top"]  + bb["Height"]) * img_h) + BOX_PAD_Y

        # Clamp
        x1 = max(0, x1); y1 = max(0, y1)
        x2 = min(img_w-1, x2); y2 = min(img_h-1, y2)

        if x2 > x1 and y2 > y1:
            boxes.append((x1, y1, x2, y2))
            if test_mode:
                log(f"    [PINYIN] '{text}' conf={conf:.1f}% → ({x1},{y1},{x2},{y2})")

    log(f"  Rekognition: {n_raw} raw → {len(boxes)} pinyin boxes "
        f"(filter: type={n_filtered_type}, conf={n_filtered_confidence}, "
        f"text={n_filtered_text})")

    return boxes

# ============================================================================
# INK DETECTION
# ============================================================================

def extract_ink(img: np.ndarray) -> np.ndarray:
    """Ekstrak semua tinta dari gambar → mask biner (255=tinta, 0=background)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=31, C=15
    )
    # Bersihkan noise kecil
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, kernel)
    return ink

# ============================================================================
# BUILD MASK — CC VOTING DENGAN BOX REKOGNITION
# ============================================================================

def build_mask(img: np.ndarray,
               pinyin_boxes: List[Tuple[int,int,int,int]],
               test_mode: bool = False) -> Tuple[np.ndarray, int, int]:
    """
    Bangun mask dengan CC voting:
      - Ekstrak semua tinta
      - Tiap komponen tinta → hitung overlap dengan box Rekognition
      - Overlap > threshold → KUNING (pinyin)
      - Lainnya → MAGENTA (hanzi)

    Return: (mask, n_pinyin_components, n_hanzi_components)
    """
    h, w = img.shape[:2]
    mask = np.full((h, w, 3), COLOR_BG, dtype=np.uint8)

    if not pinyin_boxes:
        log("  PERINGATAN: Tidak ada box pinyin dari Rekognition!", "WARN")
        # Seluruh tinta dianggap hanzi
        ink = extract_ink(img)
        mask[ink > 0] = COLOR_HANZI
        return mask, 0, int(np.count_nonzero(ink > 0))

    ink = extract_ink(img)

    # Buat region map dari box Rekognition
    pinyin_region = np.zeros((h, w), dtype=np.uint8)
    for (x1, y1, x2, y2) in pinyin_boxes:
        cv2.rectangle(pinyin_region, (x1, y1), (x2, y2), 255, -1)

    # Connected components pada tinta
    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)

    n_pinyin = 0
    n_hanzi = 0

    for lbl in range(1, n_labels):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < CC_MIN_AREA:
            continue

        comp_mask = (labels == lbl)
        overlap_px = int(np.count_nonzero(comp_mask & (pinyin_region > 0)))
        overlap_ratio = overlap_px / area

        # Peraturan aman: hanya komponen kecil yang sangat pasti pinyin yang dihapus.
        # Komponen besar/berpotensi hanzi dipertahankan.
        if overlap_ratio >= CC_OVERLAP_THRESHOLD and area <= MAX_PINYIN_COMPONENT_AREA:
            mask[comp_mask] = COLOR_PINYIN
            n_pinyin += 1
        else:
            mask[comp_mask] = COLOR_HANZI
            n_hanzi += 1

    if test_mode:
        log(f"  CC Voting: {n_hanzi} komponen HANZI + {n_pinyin} komponen PINYIN")

    return mask, n_pinyin, n_hanzi

# ============================================================================
# BACKGROUND SAMPLING & ERASE
# ============================================================================

def sample_background_color(img: np.ndarray) -> Tuple[int, int, int]:
    """
    Sample warna background dari margin halaman.
    Return warna BGR sebagai tuple.
    """
    h, w = img.shape[:2]
    margin = BG_MARGIN_PX

    # Ambil dari 4 margin: atas, bawah, kiri, kanan
    regions = [
        img[:margin, :],           # atas
        img[h-margin:, :],         # bawah
        img[:, :margin],           # kiri
        img[:, w-margin:],         # kanan
    ]

    samples = np.concatenate([r.reshape(-1, 3) for r in regions], axis=0)

    # Pakai median (robust terhadap tinta yang masuk ke margin)
    bg = np.median(samples, axis=0).astype(np.uint8)
    return (int(bg[0]), int(bg[1]), int(bg[2]))


def erase_pinyin(img: np.ndarray, mask: np.ndarray,
                 pinyin_boxes: List[Tuple[int, int, int, int]]) -> Tuple[np.ndarray, int]:
    """
    Hapus hanya piksel yang benar-benar diklasifikasikan sebagai pinyin di mask.
    Ini mencegah hanzi ikut tergores karena area yang dihapus dibatasi oleh mask.
    Return: (clean_img, px_erased)
    """
    h, w = img.shape[:2]
    pinyin_pixels = np.all(mask == np.array(COLOR_PINYIN), axis=2)
    if not np.any(pinyin_pixels):
        return img.copy(), 0

    clean = img.copy()

    # Sample warna background sekali saja
    bg_color = sample_background_color(img)

    # Buat fill layer penuh dengan noise tipis
    fill = np.full((h, w, 3), bg_color, dtype=np.float32)
    noise = np.random.normal(0, BG_NOISE_SIGMA, (h, w, 3))
    fill = np.clip(fill + noise, 0, 255).astype(np.uint8)

    clean[pinyin_pixels] = fill[pinyin_pixels]
    n_erased = int(np.count_nonzero(pinyin_pixels))

    # Feather tepi hanya di area yang memang dipilih masker pinyin
    if EDGE_FEATHER_PX > 0:
        erase_mask = (pinyin_pixels.astype(np.uint8) * 255)
        kernel_size = EDGE_FEATHER_PX * 2 + 1
        blurred = cv2.GaussianBlur(clean, (kernel_size, kernel_size), 0)
        dilated = cv2.dilate(erase_mask,
                             np.ones((EDGE_FEATHER_PX*2+1, EDGE_FEATHER_PX*2+1), np.uint8))
        edge_only = (dilated > 0) & (erase_mask == 0)
        clean[edge_only] = blurred[edge_only]

    return clean, n_erased

# ============================================================================
# QC
# ============================================================================

def build_qc_overlay(original: np.ndarray,
                     clean: np.ndarray,
                     mask: np.ndarray) -> np.ndarray:
    """
    Buat gambar QC: side-by-side original vs clean dengan diff highlight.
    """
    h, w = original.shape[:2]

    # Hitung diff di area pinyin
    pinyin_px = np.all(mask == np.array(COLOR_PINYIN), axis=2)
    diff = cv2.absdiff(original, clean)
    diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)

    # Highlight area yang berubah dengan warna merah
    overlay = clean.copy()
    changed = (diff_gray > 20) & pinyin_px
    overlay[changed] = (0, 0, 200)  # merah (BGR) di area terhapus

    # Side by side
    divider = np.full((h, 10, 3), 200, dtype=np.uint8)
    combined = np.hstack([original, divider, overlay])

    # Tambahkan label teks
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(combined, "ORIGINAL", (10, 30), font, 0.8, (0, 0, 0), 2)
    cv2.putText(combined, "CLEAN (merah=dihapus)", (w + 20, 30), font, 0.8, (0, 0, 150), 2)

    return combined


def qc_redetect(client, clean: np.ndarray,
                img_w: int, img_h: int) -> int:
    """
    Jalankan Rekognition pada gambar CLEAN untuk hitung sisa deteksi.
    Return: jumlah pinyin yang masih terdeteksi.
    """
    ok, buf = cv2.imencode(".jpg", clean, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return -1
    detections = detect_text_with_retry(client, buf.tobytes())
    remaining = sum(
        1 for d in detections
        if d.get("Type") == "WORD"
        and d.get("Confidence", 0) >= REKOG_MIN_CONFIDENCE
        and is_valid_pinyin_text(d.get("DetectedText", ""))
    )
    return remaining

# ============================================================================
# PROCESS ONE IMAGE
# ============================================================================

def process_image(client,
                  png_path: Path,
                  mask_dir: Path,
                  clean_dir: Path,
                  qc_dir: Path,
                  test_mode: bool = False) -> Dict:
    """
    Proses 1 halaman. Return dict hasil untuk CSV report.
    """
    stem = png_path.stem
    result = {
        "file": png_path.name,
        "status": "FAIL",
        "img_size": "",
        "n_boxes_rekog": 0,
        "n_hanzi_cc": 0,
        "n_pinyin_cc": 0,
        "px_erased": 0,
        "qc_remaining": -1,
        "qc_status": "",
        "error": "",
    }

    try:
        # Load gambar
        img = cv2.imread(str(png_path))
        if img is None:
            result["error"] = f"Gagal baca gambar"
            return result

        img_h, img_w = img.shape[:2]
        result["img_size"] = f"{img_w}x{img_h}"

        if test_mode:
            log(f"  Gambar: {img_w}×{img_h}px")

        # [1] Rekognition: deteksi pinyin
        pinyin_boxes = get_pinyin_boxes(client, img, img_w, img_h, test_mode)
        result["n_boxes_rekog"] = len(pinyin_boxes)

        # [2+3] Build mask dengan CC voting
        mask, n_pinyin, n_hanzi = build_mask(img, pinyin_boxes, test_mode)
        result["n_pinyin_cc"] = n_pinyin
        result["n_hanzi_cc"]  = n_hanzi

        # [4] Simpan MASK
        mask_path = mask_dir / f"{stem}_MASK.png"
        cv2.imwrite(str(mask_path), mask, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

        # [5+6] Erase pinyin, simpan CLEAN (rectangular fill langsung ke Rekognition boxes)
        clean, px_erased = erase_pinyin(img, mask, pinyin_boxes)
        result["px_erased"] = px_erased
        clean_path = clean_dir / f"{stem}.png"
        cv2.imwrite(str(clean_path), clean, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

        # [7] QC overlay (selalu dibuat)
        qc_img = build_qc_overlay(img, clean, mask)
        qc_path = qc_dir / f"{stem}_QC.png"
        cv2.imwrite(str(qc_path), qc_img, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

        # [8] QC re-detect (opsional, 1 API call tambahan)
        qc_remaining = -1
        if QC_RERUN_REKOGNITION:
            qc_remaining = qc_redetect(client, clean, img_w, img_h)
            result["qc_remaining"] = qc_remaining
            if qc_remaining <= QC_MAX_REMAINING:
                result["qc_status"] = "PASS"
            else:
                result["qc_status"] = f"WARN ({qc_remaining} sisa)"

        result["status"] = "OK"

    except Exception as e:
        result["error"] = str(e)
        import traceback
        log(f"  ERROR: {e}\n{traceback.format_exc()}", "ERROR")

    return result

# ============================================================================
# PROCESS KATERN
# ============================================================================

def process_katern(katern: str,
                   output_root: Path,
                   resume: bool = False,
                   test_mode: bool = False):
    setup_log(katern, output_root)

    input_dir = Path(BASE_DIR) / INPUT_SUBDIR / katern
    output_dir = output_root / katern
    mask_dir  = output_dir / "MASK"
    clean_dir = output_dir
    qc_dir    = output_dir

    if not input_dir.exists():
        log(f"[{katern}] SKIP: folder tidak ada: {input_dir}", "WARN")
        return

    for d in [mask_dir, clean_dir, qc_dir]:
        d.mkdir(parents=True, exist_ok=True)

    png_files = sorted(input_dir.glob("*.png"))
    if not png_files:
        log(f"[{katern}] Tidak ada PNG di {input_dir}", "WARN")
        return

    # Test mode: proses hanya 1 gambar
    if test_mode:
        png_files = png_files[:1]
        log(f"[{katern}] TEST MODE — hanya 1 gambar: {png_files[0].name}")
    else:
        log(f"[{katern}] {len(png_files)} gambar ditemukan")

    log(f"  INPUT : {input_dir}")
    log(f"  MASK  : {mask_dir}")
    log(f"  CLEAN : {clean_dir}")
    log(f"  QC    : {qc_dir}")

    # Init AWS client sekali per katern
    try:
        client = get_client()
        log(f"  AWS Rekognition client OK (region: {AWS_REGION})")
    except Exception as e:
        log(f"  GAGAL init AWS client: {e}", "ERROR")
        log(f"  Pastikan 'aws configure' sudah diisi dengan benar.", "ERROR")
        return

    # CSV report
    csv_path = qc_dir / "qc_report.csv"
    csv_fields = ["file", "status", "img_size", "n_boxes_rekog",
                  "n_hanzi_cc", "n_pinyin_cc", "px_erased",
                  "qc_remaining", "qc_status", "error"]

    csv_rows = []
    ok = fail = skip = 0

    for i, png_path in enumerate(png_files, 1):
        stem = png_path.stem
        clean_path = clean_dir / f"{stem}.png"
        qc_path = qc_dir / f"{stem}_QC.png"

        if (resume or clean_path.exists() or qc_path.exists()):
            if clean_path.exists() or qc_path.exists():
                log(f"  [{i}/{len(png_files)}] SKIP (output sudah ada): {png_path.name}")
                skip += 1
                continue

        log(f"  [{i}/{len(png_files)}] {png_path.name}...")
        result = process_image(client, png_path, mask_dir, clean_dir, qc_dir, test_mode)
        csv_rows.append(result)

        status = result["status"]
        if status == "OK":
            ok += 1
            extra = ""
            if result["qc_status"]:
                extra = f" | QC: {result['qc_status']}"
            log(f"    OK: {result['n_boxes_rekog']} box rekog | "
                f"{result['n_hanzi_cc']}H + {result['n_pinyin_cc']}P CC | "
                f"{result['px_erased']:,} px dihapus{extra}")
        else:
            fail += 1
            log(f"    FAIL: {result['error']}", "ERROR")

    # Tulis CSV
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows(csv_rows)

    log(f"\n[{katern}] SELESAI: {ok} OK | {skip} skip | {fail} gagal")
    log(f"  Report: {csv_path}")

# ============================================================================
# MAIN
# ============================================================================

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    resume    = "--resume" in sys.argv
    test_mode = "--test"   in sys.argv

    if args:
        katern_list = args
    else:
        # Auto-detect semua KATERN
        input_root = Path(BASE_DIR) / INPUT_SUBDIR
        if not input_root.exists():
            print(f"ERROR: {input_root} tidak ada. Edit BASE_DIR di script.")
            sys.exit(1)
        katern_list = sorted(
            d.name for d in input_root.iterdir()
            if d.is_dir() and d.name.upper().startswith("KATERN")
        )

    if not katern_list:
        print("Tidak ada Katern ditemukan.")
        sys.exit(1)

    output_root = Path(BASE_DIR) / OUTPUT_ROOT_SUBDIR
    output_root.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("REKOGNITION CLEAN PIPELINE")
    print(f"BASE_DIR : {BASE_DIR}")
    print(f"AWS      : {AWS_REGION} / profile={AWS_PROFILE}")
    print(f"Mode     : {'TEST (1 gambar)' if test_mode else 'FULL'}"
          f"{' + RESUME' if resume else ''}")
    print(f"Katern   : {katern_list}")
    print(f"Output   : {output_root}")
    print(f"QC rerun : {'YA (2 API call/gambar)' if QC_RERUN_REKOGNITION else 'TIDAK'}")
    print("=" * 60)

    for katern in katern_list:
        process_katern(katern, output_root=output_root, resume=resume, test_mode=test_mode)

    print("\nSEMUA SELESAI.")


if __name__ == "__main__":
    main()
