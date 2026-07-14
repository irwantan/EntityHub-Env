"""
tencent_ocr_test.py — Uji coba Tencent Cloud GeneralAccurateOCR
untuk PROJECT-15 (Pinyin Extraction)

SETUP:
  pip install tencentcloud-sdk-python opencv-python numpy

ENV VARIABLE (sudah di-set di system):
  TENCENTCLOUD_SECRET_ID
  TENCENTCLOUD_SECRET_KEY

CARA PAKAI:
  python tencent_ocr_test.py
  python tencent_ocr_test.py --katern "KATERN 6" --pages 123 124
  python tencent_ocr_test.py --images D:\foto\test.png D:\foto\test2.png

OUTPUT:
  - File overlay PNG dengan bounding box semua deteksi
  - File JSON hasil lengkap
  - Ringkasan statistik di terminal
"""

from __future__ import annotations

import os
import sys
import json
import base64
import argparse
import datetime
from pathlib import Path
from typing import List, Dict, Tuple

try:
    import cv2
    import numpy as np
except ImportError:
    print("ERROR: Install dulu: pip install opencv-python numpy")
    sys.exit(1)

try:
    from tencentcloud.common import credential
    from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
    from tencentcloud.ocr.v20181119 import ocr_client, models
except ImportError:
    print("ERROR: Install dulu: pip install tencentcloud-sdk-python")
    sys.exit(1)

# ============================================================================
# KONFIGURASI
# ============================================================================
BASE_DIR     = r"D:\PROJECT-15"
DESKEW_DIR   = r"OUTPUT\DESKEW"
OUTPUT_DIR   = r"OUTPUT\TENCENT_OCR_TEST"

TENCENT_REGION = "ap-singapore"  # region internasional terdekat

# Warna overlay (BGR)
COLOR_HANZI  = (0, 0, 255)    # merah — karakter besar (Hanzi)
COLOR_PINYIN = (255, 0, 255)  # magenta — teks kecil (Pinyin)
COLOR_OTHER  = (0, 255, 0)    # hijau — lainnya
FONT         = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE   = 0.45
FONT_THICK   = 1

# Threshold ukuran untuk klasifikasi Hanzi vs Pinyin
# Hanzi: area > threshold, Pinyin: area <= threshold
HANZI_AREA_THRESHOLD = 8000  # px² — sesuaikan setelah melihat hasil

# ============================================================================
# TENCENT OCR CLIENT
# ============================================================================
def get_client() -> ocr_client.OcrClient:
    secret_id  = os.environ.get("TENCENTCLOUD_SECRET_ID")
    secret_key = os.environ.get("TENCENTCLOUD_SECRET_KEY")
    if not secret_id or not secret_key:
        print("ERROR: TENCENTCLOUD_SECRET_ID / TENCENTCLOUD_SECRET_KEY tidak ditemukan di env.")
        sys.exit(1)
    cred = credential.Credential(secret_id, secret_key)
    return ocr_client.OcrClient(cred, TENCENT_REGION)


def call_general_accurate_ocr(client: ocr_client.OcrClient,
                               image_path: Path) -> List[Dict]:
    """
    Panggil GeneralAccurateOCR, kembalikan list deteksi.
    Setiap item: {text, x1, y1, x2, y2, polygon, confidence}
    """
    with open(image_path, "rb") as f:
        img_bytes = f.read()
    b64 = base64.b64encode(img_bytes).decode("utf-8")

    req = models.GeneralAccurateOCRRequest()
    req.ImageBase64 = b64
    req.IsWords = True  # minta detail per-kata jika tersedia

    try:
        resp = client.GeneralAccurateOCR(req)
    except TencentCloudSDKException as e:
        print(f"  [ERROR] Tencent OCR exception: {e}")
        return []

    results = []
    for item in resp.TextDetections:
        text = item.DetectedText
        # Polygon — list titik (x,y)
        pts = [(v.X, v.Y) for v in item.DetectedTextPolygon] if hasattr(item, "DetectedTextPolygon") and item.DetectedTextPolygon else []
        # BoundingBox dari polygon
        if pts:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
        else:
            # Fallback: gunakan ItemPolygon
            poly = item.ItemPolygon
            x1 = poly.X
            y1 = poly.Y
            x2 = poly.X + poly.Width
            y2 = poly.Y + poly.Height
            pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]

        area = (x2 - x1) * (y2 - y1)
        confidence = item.Confidence if hasattr(item, "Confidence") else 0

        results.append({
            "text":       text,
            "x1":         x1,
            "y1":         y1,
            "x2":         x2,
            "y2":         y2,
            "area":       area,
            "polygon":    pts,
            "confidence": confidence,
        })

    return results


# ============================================================================
# KLASIFIKASI: Hanzi vs Pinyin vs Other
# ============================================================================
PINYIN_CHARS = set("abcdefghijklmnopqrstuvwxyzāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüABCDEFGHIJKLMNOPQRSTUVWXYZ")

def classify(item: Dict) -> str:
    text = item["text"].strip()
    if not text:
        return "other"
    # Cek apakah semua karakter adalah Latin/Pinyin
    is_latin = all(c in PINYIN_CHARS or c in "1234 -" for c in text)
    if is_latin:
        return "pinyin"
    # Karakter CJK
    has_cjk = any('\u4e00' <= c <= '\u9fff' for c in text)
    if has_cjk:
        return "hanzi"
    return "other"


# ============================================================================
# OVERLAY VISUALISASI
# ============================================================================
def draw_overlay(img: np.ndarray, detections: List[Dict]) -> np.ndarray:
    overlay = img.copy()
    for det in detections:
        cls = classify(det)
        if cls == "hanzi":
            color = COLOR_HANZI
        elif cls == "pinyin":
            color = COLOR_PINYIN
        else:
            color = COLOR_OTHER

        # Gambar bounding box
        cv2.rectangle(overlay,
                      (det["x1"], det["y1"]),
                      (det["x2"], det["y2"]),
                      color, 2)
        # Label teks kecil di atas box
        label = det["text"][:20]
        cv2.putText(overlay, label,
                    (det["x1"], max(det["y1"] - 4, 12)),
                    FONT, FONT_SCALE, color, FONT_THICK, cv2.LINE_AA)

    # Legend
    h = overlay.shape[0]
    cv2.putText(overlay, "MERAH=Hanzi  MAGENTA=Pinyin  HIJAU=Other",
                (10, h - 15), FONT, 0.6, (0, 0, 0), 2)
    cv2.putText(overlay, "MERAH=Hanzi  MAGENTA=Pinyin  HIJAU=Other",
                (10, h - 15), FONT, 0.6, (255, 255, 255), 1)
    return overlay


# ============================================================================
# PROSES SATU GAMBAR
# ============================================================================
def process_image(client: ocr_client.OcrClient,
                  img_path: Path,
                  out_dir: Path) -> Dict:
    print(f"\n{'='*60}")
    print(f"  File  : {img_path.name}")

    img = cv2.imread(str(img_path))
    if img is None:
        print(f"  [ERROR] Tidak bisa baca file: {img_path}")
        return {}

    h, w = img.shape[:2]
    print(f"  Ukuran: {w} x {h} px")

    print(f"  Memanggil GeneralAccurateOCR ...")
    detections = call_general_accurate_ocr(client, img_path)
    total = len(detections)
    print(f"  Total deteksi: {total}")

    n_hanzi  = sum(1 for d in detections if classify(d) == "hanzi")
    n_pinyin = sum(1 for d in detections if classify(d) == "pinyin")
    n_other  = sum(1 for d in detections if classify(d) == "other")
    print(f"  Hanzi : {n_hanzi}")
    print(f"  Pinyin: {n_pinyin}")
    print(f"  Other : {n_other}")

    # Simpan overlay
    overlay = draw_overlay(img, detections)
    stem = img_path.stem
    overlay_path = out_dir / f"{stem}_TENCENT_OVERLAY.png"
    cv2.imwrite(str(overlay_path), overlay)
    print(f"  Overlay: {overlay_path}")

    # Simpan JSON
    json_path = out_dir / f"{stem}_TENCENT_RESULT.json"
    result = {
        "file":       img_path.name,
        "img_w":      w,
        "img_h":      h,
        "n_total":    total,
        "n_hanzi":    n_hanzi,
        "n_pinyin":   n_pinyin,
        "n_other":    n_other,
        "detections": detections,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"  JSON  : {json_path}")

    # Print semua pinyin yang terdeteksi
    print(f"\n  --- PINYIN TERDETEKSI ---")
    pinyin_list = [d["text"] for d in detections if classify(d) == "pinyin"]
    print("  " + "  ".join(pinyin_list) if pinyin_list else "  (tidak ada)")

    return result


# ============================================================================
# MAIN
# ============================================================================
def parse_args():
    p = argparse.ArgumentParser(description="Tencent OCR Test — PROJECT-15")
    p.add_argument("--katern", type=str, default="KATERN 6",
                   help="Nama katern (default: KATERN 6)")
    p.add_argument("--pages", nargs="+", type=str, default=["123", "124"],
                   help="Nomor halaman (default: 123 124)")
    p.add_argument("--images", nargs="+", type=str, default=None,
                   help="Path gambar langsung (override --katern/--pages)")
    p.add_argument("--region", type=str, default=TENCENT_REGION,
                   help=f"Tencent region (default: {TENCENT_REGION})")
    return p.parse_args()


def main():
    args = parse_args()
    global TENCENT_REGION
    TENCENT_REGION = args.region

    # Kumpulkan daftar gambar
    if args.images:
        image_paths = [Path(p) for p in args.images]
    else:
        deskew_base = Path(BASE_DIR) / DESKEW_DIR / args.katern
        image_paths = []
        for page in args.pages:
            # Coba dengan zero-padding dan tanpa
            for name in [f"{page}.png", f"{int(page):03d}.png"]:
                candidate = deskew_base / name
                if candidate.exists():
                    image_paths.append(candidate)
                    break
            else:
                print(f"[WARN] File tidak ditemukan untuk halaman {page} di {deskew_base}")

    if not image_paths:
        print("Tidak ada gambar yang ditemukan. Cek path atau gunakan --images.")
        sys.exit(1)

    # Output dir
    out_dir = Path(BASE_DIR) / OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output dir: {out_dir}")

    # Client
    client = get_client()
    print(f"Tencent OCR client siap. Region: {TENCENT_REGION}")

    # Proses semua gambar
    all_results = []
    for img_path in image_paths:
        r = process_image(client, img_path, out_dir)
        if r:
            all_results.append(r)

    # Ringkasan
    print(f"\n{'='*60}")
    print("RINGKASAN")
    print(f"{'='*60}")
    for r in all_results:
        print(f"  {r['file']:20s}  total={r['n_total']:3d}  "
              f"hanzi={r['n_hanzi']:3d}  pinyin={r['n_pinyin']:3d}  other={r['n_other']:3d}")
    print(f"\nSelesai. Overlay tersimpan di: {out_dir}")
    print("Buka file *_TENCENT_OVERLAY.png untuk cek visual bounding box.")


if __name__ == "__main__":
    main()
