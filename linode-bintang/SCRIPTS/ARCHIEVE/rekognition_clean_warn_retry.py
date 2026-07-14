r"""
rekognition_clean_warn_retry.py — RETRY PIPELINE KHUSUS HALAMAN WARN/FAIL
Solusi untuk AWS DetectText limit ~100 deteksi per panggilan API.

MASALAH YANG DISELESAIKAN:
  Katern 9 & 10 (dan katern padat lain) punya 17-18 baris × 7 kolom ≈ 240+
  elemen teks per halaman. AWS DetectText synchronous berhenti di ~100 deteksi
  pertama → baris bawah halaman tidak pernah terhapus.

SOLUSI:
  Split gambar jadi 2 region vertikal (atas + bawah, dengan overlap 10%),
  panggil Rekognition 2× per halaman, gabungkan + dedup hasilnya.
  Hasil akhir = rectangular fill seperti pipeline asli.

ATURAN KEAMANAN:
  - Halaman PASS tidak disentuh sama sekali — baca dari qc_report.csv
  - Hanya proses halaman dengan qc_status WARN atau FAIL (termasuk error)
  - Output CLEAN menimpa file lama (halaman WARN layak di-overwrite)
  - CSV lama di-backup dulu sebelum di-update

CARA PAKAI:
  python rekognition_clean_warn_retry.py "KATERN 9"           # 1 katern
  python rekognition_clean_warn_retry.py "KATERN 9" "KATERN 10"  # beberapa
  python rekognition_clean_warn_retry.py                      # semua katern
  python rekognition_clean_warn_retry.py "KATERN 9" --test    # 1 gambar saja
  python rekognition_clean_warn_retry.py "KATERN 9" --dry-run # list saja tanpa proses

SYARAT:
  pip install boto3 opencv-python numpy
  aws configure  (isi AWS key, secret, region ap-southeast-1)
  qc_report.csv harus sudah ada di folder QC tiap katern
"""

from __future__ import annotations

import os
import sys
import csv
import json
import time
import random
import shutil
import datetime
import re
from pathlib import Path
from typing import List, Tuple, Dict, Optional, Set

import cv2
import numpy as np
import boto3
from botocore.exceptions import ClientError

# ============================================================================
# CONFIG — SESUAIKAN SAMA PERSIS DENGAN rekognition_clean.py
# ============================================================================

BASE_DIR       = r"D:\PROJECT-15"
AWS_REGION     = "ap-southeast-1"
AWS_PROFILE    = "default"

INPUT_SUBDIR   = r"OUTPUT\DESKEW"
MASK_SUBDIR    = r"OUTPUT\REKOGNITION_MASK"
CLEAN_SUBDIR   = r"OUTPUT\REKOGNITION_CLEAN"
QC_SUBDIR      = r"OUTPUT\REKOGNITION_QC"

# Warna mask (BGR)
COLOR_BG     = (128, 128, 128)
COLOR_HANZI  = (255,   0, 255)
COLOR_PINYIN = (  0, 255, 255)

# Rekognition
REKOG_MIN_CONFIDENCE = 55.0
REKOG_MAX_RETRIES    = 3
REKOG_RETRY_DELAY    = 2

BOX_PAD_X = 8
BOX_PAD_Y = 6

# CC voting
CC_OVERLAP_THRESHOLD = 0.15
CC_MIN_AREA          = 10

# Background fill
BG_MARGIN_PX    = 40
BG_NOISE_SIGMA  = 3
EDGE_FEATHER_PX = 2

# QC
QC_MAX_REMAINING = 5

PNG_COMPRESSION = 6

# ============================================================================
# SPLIT-REGION CONFIG
# ============================================================================

# Gambar dibagi 2 region vertikal: atas (0..SPLIT_TOP_FRAC) dan bawah
# (SPLIT_BOT_START_FRAC..1.0), dengan overlap supaya baris di batas tidak
# terpotong. Overlap = SPLIT_TOP_FRAC - SPLIT_BOT_START_FRAC.
SPLIT_TOP_FRAC      = 0.58   # region atas: piksel 0 sampai 58% tinggi gambar
SPLIT_BOT_START_FRAC = 0.50  # region bawah: piksel 50% sampai akhir gambar
# Overlap efektif: 8% tinggi gambar → cukup untuk menangkap baris yang jatuh di batas.

# Jarak minimum (pixel) antara dua box agar dianggap duplikat (hasil overlap region).
DEDUP_IOU_THRESHOLD = 0.5   # IoU >= ini → simpan salah satu saja

# ============================================================================
# FILTER PINYIN
# ============================================================================

_PINYIN_CHARS = re.compile(
    r'^[a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜÿñ·\-\s]+$',
    re.UNICODE
)
_CJK_RANGE = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')


def is_valid_pinyin_text(text: str) -> bool:
    text = text.strip()
    if not text:
        return False
    if len(text) > 10:
        return False
    if _CJK_RANGE.search(text):
        return False
    if not re.search(r'[a-zA-Z]', text):
        return False
    return True

# ============================================================================
# LOGGER
# ============================================================================

_log_file: Optional[Path] = None


def setup_log(katern: str):
    global _log_file
    log_dir = Path(BASE_DIR) / QC_SUBDIR / katern
    log_dir.mkdir(parents=True, exist_ok=True)
    _log_file = log_dir / "pipeline_retry.log"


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

# ============================================================================
# SPLIT-REGION DETEKSI — INTI PERBAIKAN
# ============================================================================

def _detect_on_region(client, region_img: np.ndarray,
                      offset_y: int, full_h: int, full_w: int,
                      label: str, test_mode: bool) -> List[Tuple[int,int,int,int]]:
    """
    Kirim satu region (crop) ke Rekognition, kembalikan box dalam koordinat
    gambar PENUH (sudah ditambah offset_y).

    Koordinat yang dikembalikan Rekognition adalah persentase region, bukan
    gambar penuh — kita konversi ke piksel region dulu, lalu tambah offset_y.
    """
    rh, rw = region_img.shape[:2]

    ok, buf = cv2.imencode(".jpg", region_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        log(f"    [{label}] Gagal encode region ke JPEG", "ERROR")
        return []

    detections = detect_text_with_retry(client, buf.tobytes())

    boxes = []
    n_filtered_text = 0

    for det in detections:
        if det.get("Type") != "WORD":
            continue
        conf = det.get("Confidence", 0)
        if conf < REKOG_MIN_CONFIDENCE:
            continue
        text = det.get("DetectedText", "")
        if not is_valid_pinyin_text(text):
            n_filtered_text += 1
            continue

        bb = det["Geometry"]["BoundingBox"]

        # Koordinat dalam piksel region
        rx1 = int(bb["Left"]   * rw) - BOX_PAD_X
        ry1 = int(bb["Top"]    * rh) - BOX_PAD_Y
        rx2 = int((bb["Left"] + bb["Width"])  * rw) + BOX_PAD_X
        ry2 = int((bb["Top"]  + bb["Height"]) * rh) + BOX_PAD_Y

        # Konversi ke koordinat gambar penuh
        x1 = max(0, rx1)
        y1 = max(0, ry1 + offset_y)
        x2 = min(full_w - 1, rx2)
        y2 = min(full_h - 1, ry2 + offset_y)

        if x2 > x1 and y2 > y1:
            boxes.append((x1, y1, x2, y2))
            if test_mode:
                log(f"    [{label}] '{text}' conf={conf:.1f}% → ({x1},{y1},{x2},{y2})")

    log(f"    [{label}] {len(detections)} raw → {len(boxes)} pinyin boxes "
        f"(filtered_text={n_filtered_text})")
    return boxes


def _iou(a: Tuple[int,int,int,int], b: Tuple[int,int,int,int]) -> float:
    """Hitung Intersection over Union dua box."""
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def dedup_boxes(boxes: List[Tuple[int,int,int,int]]) -> List[Tuple[int,int,int,int]]:
    """
    Hapus box duplikat yang timbul dari region overlap.
    Dua box dianggap duplikat kalau IoU >= DEDUP_IOU_THRESHOLD —
    simpan yang lebih besar (area lebih luas).
    """
    if not boxes:
        return []

    # Urutkan dari area terbesar ke terkecil
    sorted_boxes = sorted(boxes,
                          key=lambda b: (b[2]-b[0])*(b[3]-b[1]),
                          reverse=True)
    kept: List[Tuple[int,int,int,int]] = []
    for box in sorted_boxes:
        duplicate = False
        for k in kept:
            if _iou(box, k) >= DEDUP_IOU_THRESHOLD:
                duplicate = True
                break
        if not duplicate:
            kept.append(box)
    return kept


def get_pinyin_boxes_split(client, img: np.ndarray,
                           img_w: int, img_h: int,
                           test_mode: bool = False) -> List[Tuple[int,int,int,int]]:
    """
    Panggil Rekognition 2× (region atas + region bawah), gabungkan, dedup.
    Ini mengatasi limit ~100 deteksi per panggilan pada halaman padat.
    """
    # --- Region ATAS: baris 0 s.d. SPLIT_TOP_FRAC ---
    top_end   = int(img_h * SPLIT_TOP_FRAC)
    bot_start = int(img_h * SPLIT_BOT_START_FRAC)

    region_top = img[0:top_end, :]
    region_bot = img[bot_start:img_h, :]

    log(f"  Split-region: ATAS 0–{top_end}px | BAWAH {bot_start}–{img_h}px "
        f"(overlap {top_end - bot_start}px)")

    boxes_top = _detect_on_region(
        client, region_top, offset_y=0,
        full_h=img_h, full_w=img_w,
        label="TOP", test_mode=test_mode
    )
    boxes_bot = _detect_on_region(
        client, region_bot, offset_y=bot_start,
        full_h=img_h, full_w=img_w,
        label="BOT", test_mode=test_mode
    )

    all_boxes = boxes_top + boxes_bot
    deduped   = dedup_boxes(all_boxes)

    log(f"  Gabungan: {len(boxes_top)} atas + {len(boxes_bot)} bawah "
        f"→ {len(deduped)} setelah dedup")

    return deduped

# ============================================================================
# INK DETECTION
# ============================================================================

def extract_ink(img: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=31, C=15
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, kernel)
    return ink

# ============================================================================
# BUILD MASK
# ============================================================================

def build_mask(img: np.ndarray,
               pinyin_boxes: List[Tuple[int,int,int,int]],
               test_mode: bool = False) -> Tuple[np.ndarray, int, int]:
    h, w = img.shape[:2]
    mask = np.full((h, w, 3), COLOR_BG, dtype=np.uint8)

    if not pinyin_boxes:
        log("  PERINGATAN: Tidak ada box pinyin dari Rekognition!", "WARN")
        ink = extract_ink(img)
        mask[ink > 0] = COLOR_HANZI
        return mask, 0, int(np.count_nonzero(ink > 0))

    ink = extract_ink(img)

    pinyin_region = np.zeros((h, w), dtype=np.uint8)
    for (x1, y1, x2, y2) in pinyin_boxes:
        cv2.rectangle(pinyin_region, (x1, y1), (x2, y2), 255, -1)

    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)

    n_pinyin = 0
    n_hanzi  = 0

    for lbl in range(1, n_labels):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < CC_MIN_AREA:
            continue
        comp_mask = (labels == lbl)
        overlap_px = int(np.count_nonzero(comp_mask & (pinyin_region > 0)))
        overlap_ratio = overlap_px / area

        if overlap_ratio >= CC_OVERLAP_THRESHOLD:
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
    h, w = img.shape[:2]
    margin = BG_MARGIN_PX
    regions = [
        img[:margin, :],
        img[h-margin:, :],
        img[:, :margin],
        img[:, w-margin:],
    ]
    samples = np.concatenate([r.reshape(-1, 3) for r in regions], axis=0)
    bg = np.median(samples, axis=0).astype(np.uint8)
    return (int(bg[0]), int(bg[1]), int(bg[2]))


def erase_pinyin(img: np.ndarray, mask: np.ndarray,
                 pinyin_boxes: List[Tuple[int, int, int, int]]) -> Tuple[np.ndarray, int]:
    if not pinyin_boxes:
        return img.copy(), 0

    clean = img.copy()
    h, w  = img.shape[:2]

    bg_color = sample_background_color(img)
    fill = np.full((h, w, 3), bg_color, dtype=np.float32)
    noise = np.random.normal(0, BG_NOISE_SIGMA, (h, w, 3))
    fill = np.clip(fill + noise, 0, 255).astype(np.uint8)

    n_erased = 0
    for (x1, y1, x2, y2) in pinyin_boxes:
        x1c = max(0, x1)
        y1c = max(0, y1)
        x2c = min(w, x2)
        y2c = min(h, y2)
        if x2c <= x1c or y2c <= y1c:
            continue
        clean[y1c:y2c, x1c:x2c] = fill[y1c:y2c, x1c:x2c]
        n_erased += (x2c - x1c) * (y2c - y1c)

    if EDGE_FEATHER_PX > 0:
        erase_mask = np.zeros((h, w), dtype=np.uint8)
        for (x1, y1, x2, y2) in pinyin_boxes:
            x1c, y1c = max(0, x1), max(0, y1)
            x2c, y2c = min(w, x2), min(h, y2)
            if x2c > x1c and y2c > y1c:
                erase_mask[y1c:y2c, x1c:x2c] = 255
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
    h, w = original.shape[:2]
    pinyin_px = np.all(mask == np.array(COLOR_PINYIN), axis=2)
    diff = cv2.absdiff(original, clean)
    diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
    overlay = clean.copy()
    changed = (diff_gray > 20) & pinyin_px
    overlay[changed] = (0, 0, 200)
    divider = np.full((h, 10, 3), 200, dtype=np.uint8)
    combined = np.hstack([original, divider, overlay])
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(combined, "ORIGINAL", (10, 30), font, 0.8, (0, 0, 0), 2)
    cv2.putText(combined, "CLEAN (merah=dihapus)", (w + 20, 30), font, 0.8, (0, 0, 150), 2)
    return combined


def qc_redetect(client, clean: np.ndarray,
                img_w: int, img_h: int) -> int:
    """
    QC: jalankan split-region Rekognition pada gambar CLEAN,
    hitung sisa pinyin yang masih terdeteksi.
    Menggunakan split-region supaya konsisten dengan proses deteksi.
    """
    remaining_boxes = get_pinyin_boxes_split(client, clean, img_w, img_h, test_mode=False)
    return len(remaining_boxes)

# ============================================================================
# BACA WARN/FAIL DARI CSV
# ============================================================================

def read_warn_fail_files(csv_path: Path) -> Set[str]:
    """
    Baca qc_report.csv, kembalikan set nama file (tanpa path)
    yang statusnya WARN atau FAIL (bukan PASS).

    Kriteria WARN/FAIL:
      - kolom qc_status mengandung "WARN"
      - kolom qc_status mengandung "FAIL"
      - kolom status == "FAIL" (proses gagal, tidak ada qc_status)
      - kolom qc_status kosong dan kolom status != "OK" (error tak terduga)
    """
    if not csv_path.exists():
        log(f"  qc_report.csv tidak ditemukan: {csv_path}", "WARN")
        return set()

    targets: Set[str] = set()
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            fname      = row.get("file", "").strip()
            status     = row.get("status", "").strip()
            qc_status  = row.get("qc_status", "").strip()

            is_warn = "WARN" in qc_status.upper()
            is_fail = "FAIL" in qc_status.upper() or status == "FAIL"

            if is_warn or is_fail:
                targets.add(fname)

    return targets


def backup_csv(csv_path: Path):
    """Backup qc_report.csv → qc_report_backup_YYYYMMDD_HHMMSS.csv"""
    if not csv_path.exists():
        return
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = csv_path.parent / f"qc_report_backup_{ts}.csv"
    shutil.copy2(csv_path, backup)
    log(f"  CSV lama di-backup ke: {backup.name}")


def update_csv(csv_path: Path, updated_rows: Dict[str, Dict]):
    """
    Baca CSV lama, ganti baris yang ada di updated_rows, tulis ulang.
    Baris yang tidak diproses ulang tetap apa adanya.
    """
    if not csv_path.exists():
        return

    all_rows = []
    fieldnames = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        for row in reader:
            fname = row.get("file", "").strip()
            if fname in updated_rows:
                # Gabungkan: kolom yang ada di updated_rows di-update,
                # sisanya dari baris lama
                merged = dict(row)
                merged.update(updated_rows[fname])
                all_rows.append(merged)
            else:
                all_rows.append(dict(row))

    # Tambah baris baru yang tidak ada di CSV lama (edge case)
    existing_files = {r["file"] for r in all_rows}
    for fname, new_row in updated_rows.items():
        if fname not in existing_files:
            all_rows.append(new_row)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

# ============================================================================
# PROCESS ONE IMAGE (RETRY MODE)
# ============================================================================

def process_image_retry(client,
                        png_path: Path,
                        mask_dir: Path,
                        clean_dir: Path,
                        qc_dir: Path,
                        test_mode: bool = False) -> Dict:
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
        # Load ORIGINAL dari folder DESKEW (bukan CLEAN — retry dari sumber asli)
        img = cv2.imread(str(png_path))
        if img is None:
            result["error"] = "Gagal baca gambar original"
            return result

        img_h, img_w = img.shape[:2]
        result["img_size"] = f"{img_w}x{img_h}"
        log(f"  Gambar: {img_w}×{img_h}px")

        # [1] Rekognition split-region: 2 panggilan API per halaman
        pinyin_boxes = get_pinyin_boxes_split(client, img, img_w, img_h, test_mode)
        result["n_boxes_rekog"] = len(pinyin_boxes)

        if not pinyin_boxes:
            log(f"  PERINGATAN: 0 box pinyin terdeteksi — mungkin masalah AWS?", "WARN")

        # [2+3] Build mask CC voting
        mask, n_pinyin, n_hanzi = build_mask(img, pinyin_boxes, test_mode)
        result["n_pinyin_cc"] = n_pinyin
        result["n_hanzi_cc"]  = n_hanzi

        # [4] Simpan MASK (overwrite)
        mask_path = mask_dir / f"{stem}_MASK.png"
        cv2.imwrite(str(mask_path), mask, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

        # [5+6] Erase pinyin, simpan CLEAN (overwrite)
        clean, px_erased = erase_pinyin(img, mask, pinyin_boxes)
        result["px_erased"] = px_erased
        clean_path = clean_dir / f"{stem}.png"
        cv2.imwrite(str(clean_path), clean, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

        # [7] QC overlay (overwrite)
        qc_img  = build_qc_overlay(img, clean, mask)
        qc_path = qc_dir / f"{stem}_QC.png"
        cv2.imwrite(str(qc_path), qc_img, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

        # [8] QC redetect — pakai split-region supaya konsisten
        qc_remaining = qc_redetect(client, clean, img_w, img_h)
        result["qc_remaining"] = qc_remaining
        if qc_remaining <= QC_MAX_REMAINING:
            result["qc_status"] = "PASS"
        else:
            result["qc_status"] = f"WARN ({qc_remaining} sisa)"

        result["status"] = "OK"
        log(f"  Selesai: {len(pinyin_boxes)} box | "
            f"{n_hanzi}H+{n_pinyin}P CC | "
            f"{px_erased:,} px dihapus | QC: {result['qc_status']}")

    except Exception as e:
        result["error"] = str(e)
        import traceback
        log(f"  ERROR: {e}\n{traceback.format_exc()}", "ERROR")

    return result

# ============================================================================
# PROCESS KATERN (RETRY MODE)
# ============================================================================

def process_katern_retry(katern: str,
                         test_mode: bool = False,
                         dry_run: bool = False):
    setup_log(katern)

    input_dir = Path(BASE_DIR) / INPUT_SUBDIR / katern
    mask_dir  = Path(BASE_DIR) / MASK_SUBDIR  / katern
    clean_dir = Path(BASE_DIR) / CLEAN_SUBDIR / katern
    qc_dir    = Path(BASE_DIR) / QC_SUBDIR    / katern
    csv_path  = qc_dir / "qc_report.csv"

    if not input_dir.exists():
        log(f"[{katern}] SKIP: folder input tidak ada: {input_dir}", "WARN")
        return

    # Baca daftar WARN/FAIL dari CSV lama
    warn_fail_files = read_warn_fail_files(csv_path)

    if not warn_fail_files:
        log(f"[{katern}] Tidak ada file WARN/FAIL di qc_report.csv — tidak ada yang diproses.")
        return

    log(f"[{katern}] {len(warn_fail_files)} file WARN/FAIL ditemukan:")
    for f in sorted(warn_fail_files):
        log(f"  → {f}")

    if dry_run:
        log(f"[{katern}] DRY RUN — tidak ada yang diproses.")
        return

    # Filter: hanya ambil PNG yang memang ada di folder input
    png_files = sorted(
        p for p in input_dir.glob("*.png")
        if p.name in warn_fail_files
    )

    missing = warn_fail_files - {p.name for p in png_files}
    if missing:
        log(f"  PERINGATAN: {len(missing)} file di CSV tidak ada di {input_dir}:", "WARN")
        for m in sorted(missing):
            log(f"    MISSING: {m}", "WARN")

    if not png_files:
        log(f"[{katern}] Tidak ada PNG yang bisa diproses.", "WARN")
        return

    if test_mode:
        png_files = png_files[:1]
        log(f"[{katern}] TEST MODE — hanya 1 gambar: {png_files[0].name}")
    else:
        log(f"[{katern}] Akan proses {len(png_files)} gambar dengan split-region.")

    for d in [mask_dir, clean_dir, qc_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # Init AWS client
    try:
        client = get_client()
        log(f"  AWS Rekognition client OK (region: {AWS_REGION})")
    except Exception as e:
        log(f"  GAGAL init AWS client: {e}", "ERROR")
        return

    # Backup CSV lama sebelum di-update
    backup_csv(csv_path)

    updated_rows: Dict[str, Dict] = {}
    ok = fail = 0

    for i, png_path in enumerate(png_files, 1):
        log(f"\n  [{i}/{len(png_files)}] {png_path.name} (RETRY dengan split-region)...")
        result = process_image_retry(
            client, png_path, mask_dir, clean_dir, qc_dir, test_mode
        )
        updated_rows[png_path.name] = result

        if result["status"] == "OK":
            ok += 1
        else:
            fail += 1
            log(f"    FAIL: {result['error']}", "ERROR")

    # Update CSV (baris PASS tetap apa adanya)
    update_csv(csv_path, updated_rows)

    log(f"\n[{katern}] RETRY SELESAI: {ok} OK | {fail} gagal")
    log(f"  CSV di-update: {csv_path}")

    # Ringkasan akhir katern ini
    log(f"\n  === RINGKASAN AKHIR {katern} ===")
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    total  = len(rows)
    n_pass = sum(1 for r in rows if "PASS" in r.get("qc_status","").upper())
    n_warn = sum(1 for r in rows if "WARN" in r.get("qc_status","").upper())
    n_fail = sum(1 for r in rows if r.get("status","") == "FAIL" or
                                    "FAIL" in r.get("qc_status","").upper())
    log(f"  Total: {total} | PASS: {n_pass} | WARN: {n_warn} | FAIL: {n_fail}")

# ============================================================================
# MAIN
# ============================================================================

def main():
    args      = [a for a in sys.argv[1:] if not a.startswith("--")]
    test_mode = "--test"    in sys.argv
    dry_run   = "--dry-run" in sys.argv

    if args:
        katern_list = args
    else:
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

    print("=" * 65)
    print("REKOGNITION CLEAN — WARN/FAIL RETRY DENGAN SPLIT-REGION")
    print(f"BASE_DIR : {BASE_DIR}")
    print(f"AWS      : {AWS_REGION} / profile={AWS_PROFILE}")
    print(f"Split    : atas 0–{int(SPLIT_TOP_FRAC*100)}% | "
          f"bawah {int(SPLIT_BOT_START_FRAC*100)}%–100% "
          f"(overlap {int((SPLIT_TOP_FRAC-SPLIT_BOT_START_FRAC)*100)}%)")
    print(f"Mode     : {'TEST (1 gambar)' if test_mode else 'DRY RUN (list saja)' if dry_run else 'FULL'}")
    print(f"Katern   : {katern_list}")
    print(f"CATATAN  : Hanya halaman WARN/FAIL yang diproses ulang.")
    print(f"           Halaman PASS tidak disentuh sama sekali.")
    print("=" * 65)

    for katern in katern_list:
        process_katern_retry(katern, test_mode=test_mode, dry_run=dry_run)

    print("\nSEMUA SELESAI.")


if __name__ == "__main__":
    main()
