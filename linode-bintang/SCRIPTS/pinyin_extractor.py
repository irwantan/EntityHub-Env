r"""
pinyin_extractor.py — BACA TEKS PINYIN DARI GAMBAR CLEAN
Menggunakan AWS Rekognition (split-region) untuk koordinat
dan Qwen-VL untuk teks (opsional, lebih akurat).

ALUR:
  REKOGNITION_CLEAN\KATERN X\*.png
    → [1] Rekognition split-region  → teks + koordinat box
    → [2] Sort by posisi (atas ke bawah, kiri ke kanan)
    → [3] Simpan JSON per halaman
    → [4] Opsional: Qwen-VL baca teks → cross-reference + isi gap

OUTPUT:
  D:\PROJECT-15\OUTPUT\PINYIN_JSON\KATERN X\<nomor>.json

FORMAT JSON:
  {
    "file": "187.png",
    "katern": "KATERN 9",
    "img_w": 2860,
    "img_h": 4080,
    "model": "rekognition" | "qwen-vl" | "hybrid",
    "n_pinyin": 95,
    "pinyin": [
      {"text": "ná", "x1": 100, "y1": 50, "x2": 160, "y2": 90,
       "cx": 130, "cy": 70, "confidence": 87.5, "source": "rekognition"},
      ...
    ]
  }

CARA PAKAI:
  python pinyin_extractor.py "KATERN 9"           # 1 katern, Rekognition only
  python pinyin_extractor.py "KATERN 9" --qwen    # + Qwen-VL untuk verifikasi teks
  python pinyin_extractor.py "KATERN 9" --test    # 1 gambar saja
  python pinyin_extractor.py "KATERN 9" --resume  # skip yang sudah ada JSON-nya
  python pinyin_extractor.py                      # semua katern

ENV VAR:
  DASHSCOPE_API_KEY  — API key Alibaba DashScope untuk Qwen-VL

SYARAT:
  pip install boto3 opencv-python numpy openai
  aws configure  (rekognition)
"""

from __future__ import annotations

import os
import sys
import json
import re
import csv
import time
import random
import datetime
from pathlib import Path
from typing import List, Dict, Tuple, Optional

import cv2
import numpy as np
import boto3
from botocore.exceptions import ClientError

# ============================================================================
# CONFIG
# ============================================================================

BASE_DIR      = r"D:\PROJECT-15"
AWS_REGION    = "ap-southeast-1"
AWS_PROFILE   = "default"

DESKEW_SUBDIR = r"OUTPUT\DESKEW"          # ← sumber deteksi (pinyin masih ada)
CLEAN_SUBDIR  = r"OUTPUT\REKOGNITION_CLEAN"  # hanya untuk referensi ukuran
JSON_SUBDIR   = r"OUTPUT\PINYIN_JSON"
LOG_SUBDIR    = r"LOGS"

# Rekognition
REKOG_MIN_CONFIDENCE = 55.0
REKOG_MAX_RETRIES    = 3
REKOG_RETRY_DELAY    = 2
BOX_PAD_X = 8
BOX_PAD_Y = 6

# Split-region (sama dengan retry script)
SPLIT_TOP_FRAC       = 0.58
SPLIT_BOT_START_FRAC = 0.50
DEDUP_IOU_THRESHOLD  = 0.5

# Qwen-VL
QWEN_MODEL_PRIMARY  = "qwen3-vl-30b-a3b-instruct"
QWEN_MODEL_FALLBACK = "qwen3-vl-flash"
QWEN_MAX_TOKENS     = 2048

# ── ISI API KEY DAN BASE URL DI SINI ──────────────────────────────────────
DASHSCOPE_API_KEY  = "NANTI_USER_ISI"   # ← ganti dengan API key Anda
DASHSCOPE_BASE_URL = "https://ws-ti8up1s96zt8mvq6.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
# ──────────────────────────────────────────────────────────────────────────

PNG_COMPRESSION = 6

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
    log_dir = Path(BASE_DIR) / LOG_SUBDIR
    log_dir.mkdir(parents=True, exist_ok=True)
    _log_file = log_dir / f"pinyin_extractor_{katern.replace(' ', '_')}.log"


def log(msg: str, level: str = "INFO"):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}][{level}] {msg}"
    print(line)
    if _log_file:
        with open(_log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

# ============================================================================
# AWS REKOGNITION — SPLIT REGION (dengan teks)
# ============================================================================

def get_rekog_client():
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
            log(f"  Rekognition error: {e} (attempt {attempt})", "WARN")
            if attempt < REKOG_MAX_RETRIES:
                time.sleep(REKOG_RETRY_DELAY)
    return []


def _iou(a: Tuple, b: Tuple) -> float:
    ix1 = max(a[0], b[0]); iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2]); iy2 = min(a[3], b[3])
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = (a[2]-a[0]) * (a[3]-a[1])
    area_b = (b[2]-b[0]) * (b[3]-b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _detect_region_with_text(client, region_img: np.ndarray,
                              offset_y: int, full_h: int, full_w: int,
                              label: str) -> List[Dict]:
    """
    Kirim region ke Rekognition, kembalikan list dict dengan teks + koordinat
    dalam sistem koordinat gambar penuh.
    """
    rh, rw = region_img.shape[:2]
    ok, buf = cv2.imencode(".jpg", region_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return []

    detections = detect_text_with_retry(client, buf.tobytes())
    results = []

    for det in detections:
        if det.get("Type") != "WORD":
            continue
        conf = det.get("Confidence", 0)
        if conf < REKOG_MIN_CONFIDENCE:
            continue
        text = det.get("DetectedText", "").strip()
        if not is_valid_pinyin_text(text):
            continue

        bb = det["Geometry"]["BoundingBox"]
        rx1 = int(bb["Left"]   * rw) - BOX_PAD_X
        ry1 = int(bb["Top"]    * rh) - BOX_PAD_Y
        rx2 = int((bb["Left"] + bb["Width"])  * rw) + BOX_PAD_X
        ry2 = int((bb["Top"]  + bb["Height"]) * rh) + BOX_PAD_Y

        x1 = max(0, rx1)
        y1 = max(0, ry1 + offset_y)
        x2 = min(full_w - 1, rx2)
        y2 = min(full_h - 1, ry2 + offset_y)

        if x2 > x1 and y2 > y1:
            results.append({
                "text":       text,
                "x1":         x1,
                "y1":         y1,
                "x2":         x2,
                "y2":         y2,
                "cx":         (x1 + x2) // 2,
                "cy":         (y1 + y2) // 2,
                "confidence": round(conf, 1),
                "source":     "rekognition",
            })

    log(f"    [{label}] {len(detections)} raw → {len(results)} pinyin")
    return results


def dedup_entries(entries: List[Dict]) -> List[Dict]:
    """Hapus duplikat dari zona overlap menggunakan IoU."""
    if not entries:
        return []
    sorted_e = sorted(entries,
                      key=lambda e: (e["x2"]-e["x1"]) * (e["y2"]-e["y1"]),
                      reverse=True)
    kept = []
    for e in sorted_e:
        box_e = (e["x1"], e["y1"], e["x2"], e["y2"])
        dup = False
        for k in kept:
            if _iou(box_e, (k["x1"], k["y1"], k["x2"], k["y2"])) >= DEDUP_IOU_THRESHOLD:
                dup = True
                break
        if not dup:
            kept.append(e)
    return kept


def sort_by_position(entries: List[Dict], img_w: int) -> List[Dict]:
    """
    Sort pinyin by posisi: kiri ke kanan (kolom), atas ke bawah (baris).
    Untuk teks vertikal Chinese: bagi ke kolom berdasarkan cx,
    lalu dalam kolom sort by cy.
    """
    if not entries:
        return []

    # Estimasi lebar kolom: ambil jarak antar cx, cluster sederhana
    # Pakai grid: bagi gambar jadi strip vertikal lebar ~200px
    col_width = max(150, img_w // 10)

    def col_idx(e):
        return e["cx"] // col_width

    return sorted(entries, key=lambda e: (col_idx(e), e["cy"]))


def get_pinyin_split_region(client, img: np.ndarray,
                             img_w: int, img_h: int,
                             test_mode: bool = False) -> List[Dict]:
    """Panggil Rekognition 2× (split region), gabung, dedup, sort."""
    top_end   = int(img_h * SPLIT_TOP_FRAC)
    bot_start = int(img_h * SPLIT_BOT_START_FRAC)

    region_top = img[0:top_end, :]
    region_bot = img[bot_start:img_h, :]

    log(f"  Split: ATAS 0–{top_end}px | BAWAH {bot_start}–{img_h}px")

    top_entries = _detect_region_with_text(
        client, region_top, offset_y=0,
        full_h=img_h, full_w=img_w, label="TOP"
    )
    bot_entries = _detect_region_with_text(
        client, region_bot, offset_y=bot_start,
        full_h=img_h, full_w=img_w, label="BOT"
    )

    all_entries = top_entries + bot_entries
    deduped     = dedup_entries(all_entries)
    sorted_e    = sort_by_position(deduped, img_w)

    log(f"  Gabungan: {len(top_entries)} atas + {len(bot_entries)} bawah "
        f"→ {len(deduped)} setelah dedup → {len(sorted_e)} sorted")

    return sorted_e

# ============================================================================
# QWEN-VL — BACA TEKS PINYIN (opsional, lebih akurat)
# ============================================================================

def get_qwen_client():
    """Buat OpenAI-compatible client untuk DashScope / MaaS workspace."""
    try:
        from openai import OpenAI
    except ImportError:
        log("openai package tidak ada. Install: pip install openai", "ERROR")
        return None

    # Prioritas: konstanta di script → environment variable
    api_key = DASHSCOPE_API_KEY
    if not api_key or api_key == "NANTI_USER_ISI":
        api_key = os.environ.get("DASHSCOPE_API_KEY", "")

    if not api_key or api_key == "NANTI_USER_ISI":
        log("DASHSCOPE_API_KEY belum diisi!", "ERROR")
        log("Edit baris DASHSCOPE_API_KEY di bagian CONFIG atas script.", "ERROR")
        return None

    log(f"  Qwen base URL: {DASHSCOPE_BASE_URL}")
    return OpenAI(
        api_key=api_key,
        base_url=DASHSCOPE_BASE_URL,
    )


def qwen_read_pinyin(qwen_client, img_path: Path,
                     model: str = QWEN_MODEL_PRIMARY) -> List[Dict]:
    """
    Kirim gambar ke Qwen-VL, minta baca semua teks pinyin.
    Return list dict {text, row_hint} — tanpa koordinat (koordinat dari Rekognition).
    """
    import base64

    try:
        with open(img_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        prompt = (
            "This is a page from a Chinese Buddhist prayer book. "
            "Each Chinese character (Hanzi) has a small pinyin romanization next to it. "
            "Please list ALL pinyin words you can see in this image, in reading order "
            "(top to bottom, left to right column by column). "
            "Output ONLY a JSON array of strings, nothing else. "
            'Example: ["nán", "wú", "mó", "pú", "sà"]'
        )

        resp = qwen_client.chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url",
                     "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                    {"type": "text", "text": prompt},
                ],
            }],
            max_tokens=QWEN_MAX_TOKENS,
        )

        raw = resp.choices[0].message.content.strip()

        # Parse JSON array dari response
        # Cari [ ... ] dalam response
        m = re.search(r'\[.*?\]', raw, re.DOTALL)
        if m:
            pinyin_list = json.loads(m.group(0))
            if isinstance(pinyin_list, list):
                # Filter: hanya yang valid pinyin
                valid = [p for p in pinyin_list
                         if isinstance(p, str) and is_valid_pinyin_text(p)]
                log(f"  Qwen-VL ({model}): {len(pinyin_list)} raw → {len(valid)} valid")
                return [{"text": p, "source": "qwen-vl"} for p in valid]

        log(f"  Qwen-VL: gagal parse JSON dari response", "WARN")
        if len(raw) < 500:
            log(f"  Response: {raw}", "WARN")
        return []

    except Exception as e:
        log(f"  Qwen-VL error ({model}): {e}", "WARN")
        return []


def merge_rekog_qwen(rekog_entries: List[Dict],
                     qwen_texts: List[Dict]) -> List[Dict]:
    """
    Gabungkan koordinat Rekognition dengan teks Qwen-VL.
    Strategi: sort keduanya by posisi, match 1:1.
    Jika jumlah sama → replace semua teks Rekognition dengan teks Qwen.
    Jika berbeda → pakai Rekognition teks tapi tandai gap.
    """
    if not qwen_texts:
        return rekog_entries

    r_texts = [e["text"] for e in rekog_entries]
    q_texts = [e["text"] for e in qwen_texts]

    log(f"  Merge: {len(rekog_entries)} Rekognition + {len(qwen_texts)} Qwen-VL")

    if len(rekog_entries) == len(qwen_texts):
        # Jumlah sama → match 1:1 langsung
        merged = []
        for r, q in zip(rekog_entries, qwen_texts):
            entry = dict(r)
            entry["text"]   = q["text"]
            entry["source"] = "hybrid"
            if r["text"].lower() != q["text"].lower():
                entry["rekog_text"] = r["text"]  # simpan untuk debugging
            merged.append(entry)
        log(f"  Merge 1:1 berhasil: {len(merged)} entri")
        return merged

    # Jumlah berbeda → Rekognition jadi anchor, Qwen sebagai hint
    # Coba match berdasarkan kesamaan teks (normalisasi lowercase)
    matched = 0
    for entry in rekog_entries:
        r_norm = entry["text"].lower()
        for q in qwen_texts:
            if q["text"].lower() == r_norm:
                entry["source"] = "hybrid"
                matched += 1
                break

    log(f"  Merge by text match: {matched}/{len(rekog_entries)} cocok "
        f"(jumlah berbeda: R={len(rekog_entries)} Q={len(qwen_texts)})")

    return rekog_entries

# ============================================================================
# PROCESS ONE IMAGE
# ============================================================================

def process_image(rekog_client,
                  qwen_client,
                  png_path: Path,
                  json_dir: Path,
                  use_qwen: bool = False,
                  test_mode: bool = False) -> Dict:
    """Proses 1 halaman, return ringkasan."""
    stem = png_path.stem
    result = {
        "file":    png_path.name,
        "status":  "FAIL",
        "n_rekog": 0,
        "n_qwen":  0,
        "n_final": 0,
        "model":   "",
        "error":   "",
    }

    try:
        img = cv2.imread(str(png_path))
        if img is None:
            result["error"] = "Gagal baca gambar"
            return result

        img_h, img_w = img.shape[:2]

        # [1] Rekognition split-region
        rekog_entries = get_pinyin_split_region(
            rekog_client, img, img_w, img_h, test_mode
        )
        result["n_rekog"] = len(rekog_entries)

        final_entries = rekog_entries
        model_used    = "rekognition"

        # [2] Qwen-VL (opsional)
        if use_qwen and qwen_client:
            qwen_texts = qwen_read_pinyin(qwen_client, png_path)
            result["n_qwen"] = len(qwen_texts)
            if qwen_texts:
                final_entries = merge_rekog_qwen(rekog_entries, qwen_texts)
                model_used    = "hybrid"

        result["n_final"] = len(final_entries)
        result["model"]   = model_used

        # [3] Simpan JSON
        output = {
            "file":     png_path.name,
            "katern":   png_path.parent.name,
            "img_w":    img_w,
            "img_h":    img_h,
            "model":    model_used,
            "n_pinyin": len(final_entries),
            "pinyin":   final_entries,
        }

        json_path = json_dir / f"{stem}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)

        result["status"] = "OK"

        if test_mode:
            log(f"  Contoh 5 entri pertama:")
            for e in final_entries[:5]:
                log(f"    '{e['text']}' @ ({e['x1']},{e['y1']})–({e['x2']},{e['y2']}) "
                    f"conf={e.get('confidence','?')} src={e['source']}")

    except Exception as e:
        result["error"] = str(e)
        import traceback
        log(f"  ERROR: {e}\n{traceback.format_exc()}", "ERROR")

    return result

# ============================================================================
# PROCESS KATERN
# ============================================================================

def process_katern(katern: str,
                   use_qwen: bool = False,
                   resume: bool = False,
                   test_mode: bool = False):
    setup_log(katern)

    # PENTING: sumber deteksi = DESKEW (pinyin masih ada di gambar)
    # CLEAN sudah tidak ada pinyin → Rekognition tidak bisa baca
    deskew_dir = Path(BASE_DIR) / DESKEW_SUBDIR / katern
    clean_dir  = Path(BASE_DIR) / CLEAN_SUBDIR  / katern
    json_dir   = Path(BASE_DIR) / JSON_SUBDIR   / katern

    if not deskew_dir.exists():
        log(f"[{katern}] SKIP: folder DESKEW tidak ada: {deskew_dir}", "WARN")
        log(f"  Pastikan path DESKEW_SUBDIR benar di CONFIG", "WARN")
        return

    json_dir.mkdir(parents=True, exist_ok=True)

    # Daftar file dari DESKEW (sumber), filter hanya yang ada di CLEAN juga
    all_deskew = sorted(deskew_dir.glob("*.png"))
    if not all_deskew:
        log(f"[{katern}] Tidak ada PNG di {deskew_dir}", "WARN")
        return

    # Hanya proses file yang memang ada di CLEAN (sudah selesai tahap erase)
    if clean_dir.exists():
        clean_names = {p.name for p in clean_dir.glob("*.png")}
        png_files = [p for p in all_deskew if p.name in clean_names]
        if not png_files:
            log(f"[{katern}] Tidak ada file DESKEW yang cocok dengan CLEAN", "WARN")
            png_files = all_deskew  # fallback: proses semua DESKEW
    else:
        png_files = all_deskew
        log(f"[{katern}] Folder CLEAN tidak ada — proses semua DESKEW", "WARN")

    if test_mode:
        # Pilih halaman konten (ada pinyin) dari QC report
        qc_path = (Path(BASE_DIR) / "OUTPUT" / "REKOGNITION_QC"
                   / katern / "qc_report.csv")
        content_pages: list[str] = []
        if qc_path.exists():
            with open(qc_path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        if int(row.get("n_pinyin_cc") or 0) > 50:
                            content_pages.append(row["file"])
                    except (ValueError, KeyError):
                        pass
        if content_pages:
            candidates = [p for p in png_files if p.name in content_pages]
            if candidates:
                png_files = [candidates[0]]
            else:
                png_files = png_files[:1]
        else:
            png_files_full = sorted(
                (p for p in png_files if p.stat().st_size > 800_000),
                key=lambda p: p.stat().st_size, reverse=True
            )
            png_files = [png_files_full[0]] if png_files_full else png_files[:1]
        log(f"[{katern}] TEST MODE — 1 gambar: {png_files[0].name}")
    else:
        log(f"[{katern}] {len(png_files)} gambar akan diproses")

    log(f"  SUMBER: {deskew_dir}  ← Rekognition + Qwen baca dari sini")
    log(f"  JSON  : {json_dir}")
    log(f"  Mode  : {'Rekognition + Qwen-VL' if use_qwen else 'Rekognition only'}")

    # Init clients
    try:
        rekog_client = get_rekog_client()
        log(f"  AWS Rekognition client OK")
    except Exception as e:
        log(f"  GAGAL init Rekognition: {e}", "ERROR")
        return

    qwen_client = None
    if use_qwen:
        qwen_client = get_qwen_client()
        if qwen_client:
            log(f"  Qwen-VL client OK (model: {QWEN_MODEL_PRIMARY})")
        else:
            log(f"  Qwen-VL tidak tersedia — lanjut Rekognition only", "WARN")

    ok = fail = skip = 0

    for i, png_path in enumerate(png_files, 1):
        stem      = png_path.stem
        json_path = json_dir / f"{stem}.json"

        if resume and json_path.exists():
            log(f"  [{i}/{len(png_files)}] SKIP (sudah ada): {png_path.name}")
            skip += 1
            continue

        log(f"\n  [{i}/{len(png_files)}] {png_path.name}...")
        result = process_image(
            rekog_client, qwen_client,
            png_path, json_dir,
            use_qwen=use_qwen,
            test_mode=test_mode,
        )

        if result["status"] == "OK":
            ok += 1
            log(f"    OK: {result['n_rekog']} rekog | "
                f"{result['n_qwen']} qwen | "
                f"{result['n_final']} final | model={result['model']}")
        else:
            fail += 1
            log(f"    FAIL: {result['error']}", "ERROR")

    log(f"\n[{katern}] SELESAI: {ok} OK | {skip} skip | {fail} gagal")
    log(f"  JSON output: {json_dir}")

# ============================================================================
# MAIN
# ============================================================================

def main():
    args      = [a for a in sys.argv[1:] if not a.startswith("--")]
    use_qwen  = "--qwen"   in sys.argv
    resume    = "--resume" in sys.argv
    test_mode = "--test"   in sys.argv

    if args:
        katern_list = args
    else:
        input_root = Path(BASE_DIR) / CLEAN_SUBDIR
        if not input_root.exists():
            print(f"ERROR: {input_root} tidak ada.")
            sys.exit(1)
        katern_list = sorted(
            d.name for d in input_root.iterdir()
            if d.is_dir() and d.name.upper().startswith("KATERN")
        )

    if not katern_list:
        print("Tidak ada Katern ditemukan.")
        sys.exit(1)

    print("=" * 65)
    print("PINYIN EXTRACTOR")
    print(f"BASE_DIR : {BASE_DIR}")
    print(f"AWS      : {AWS_REGION} / profile={AWS_PROFILE}")
    print(f"Qwen-VL  : {'YA — ' + QWEN_MODEL_PRIMARY if use_qwen else 'TIDAK (gunakan --qwen untuk aktifkan)'}")
    print(f"Mode     : {'TEST (1 gambar)' if test_mode else 'FULL'}"
          f"{' + RESUME' if resume else ''}")
    print(f"Katern   : {katern_list}")
    print(f"Output   : {Path(BASE_DIR) / JSON_SUBDIR}")
    print("=" * 65)

    if use_qwen and not os.environ.get("DASHSCOPE_API_KEY"):
        print("\nPERINGATAN: --qwen aktif tapi DASHSCOPE_API_KEY tidak ditemukan!")
        print("Set dengan: $env:DASHSCOPE_API_KEY='sk-...'  (PowerShell)")
        print("Lanjut dengan Rekognition only.\n")

    for katern in katern_list:
        process_katern(
            katern,
            use_qwen=use_qwen,
            resume=resume,
            test_mode=test_mode,
        )

    print("\nSEMUA SELESAI.")


if __name__ == "__main__":
    main()
