"""
pinyin_ext_rerun_replit.py — Ekstraktor Pinyin (input tunggal dari DESKEW)
Dibuat oleh: Replit

INPUT  : D:\PROJECT-15\OUTPUT\DESKEW\KATERN X\*.png (gambar asli: Hanzi + Pinyin)
OUTPUT : D:\PROJECT-15\OUTPUT\PINYIN_JSON_REPLIT\KATERN X\*.json

Perbaikan dari versi sebelumnya:
- Retry bertarget pada region bawah-kiri ketika n_boxes < n_texts (bug koordinat null)
- OpenCV fallback bertarget pada region gap, bukan seluruh gambar
- daftar_koreksi dibersihkan: dedup + flagging entri before==after
- Output dir → PINYIN_JSON_REPLIT
- [BARU] Parallel processing dengan ThreadPoolExecutor (default 4 worker)
"""

from __future__ import annotations

import os, sys, json, re, csv, time, random, datetime, base64, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Dict, Optional, Tuple

import cv2
import numpy as np
import boto3
from botocore.exceptions import ClientError

# ============================================================================
# KONFIGURASI
# ============================================================================
BASE_DIR      = r"D:\PROJECT-15"
AWS_REGION    = "ap-southeast-1"
AWS_PROFILE   = "default"

INPUT_SUBDIR       = "OUTPUT\\DESKEW"
JSON_OUTPUT_SUBDIR = "OUTPUT\\PINYIN_JSON_REPLIT"
LOG_SUBDIR         = "LOGS"

# Rekognition
REKOG_MIN_CONFIDENCE = 55.0
REKOG_MAX_RETRIES    = 3
REKOG_RETRY_DELAY    = 2
BOX_PAD_X = 8
BOX_PAD_Y = 6

FALLBACK_THRESHOLD   = 150
SPLIT_TOP_FRAC       = 0.58
SPLIT_BOT_START_FRAC = 0.50
DEDUP_IOU_THRESHOLD  = 0.5

# Retry bertarget
TARGETED_RETRY_FRACS = [0.70, 0.80, 0.60]
TARGETED_MIN_GAIN    = 1

# Qwen-VL
# CATATAN: qwen3-vl-235b-a22b-thinking hampir habis kuota (sisa ~89k).
# Urutan diganti: primary → 30b (kuota penuh), fallback1 → ocr, fallback2 → plus
QWEN_MODEL_PRIMARY   = "qwen3-vl-30b-a3b-thinking"       # sisa 1,000,000 — thinking model
QWEN_MODEL_FALLBACK1 = "qwen-vl-ocr"                     # sisa 965,752 — khusus OCR
QWEN_MODEL_FALLBACK2 = "qwen3-vl-plus"                   # sisa 821,494 — backup
QWEN_MAX_TOKENS      = 2048

DASHSCOPE_API_KEY  = os.environ.get("DASHSCOPE_API_KEY", "NANTI_USER_ISI")
DASHSCOPE_BASE_URL = "https://ws-4ljejcvn8v9wvmny.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"

PINYIN_CONTOUR_MIN_AREA   = 30
PINYIN_CONTOUR_MAX_AREA   = 2500
OPENCV_FALLBACK_THRESHOLD = 10

# ============================================================================
# SYSTEM PROMPT QWEN
# ============================================================================
QWEN_SYSTEM_PROMPT = """IDENTITAS & PERAN
Anda adalah ahli literasi Hanzi-Pinyin dengan spesialisasi ortografi Pinyin baku untuk teks Buddhis. Akurasi, transparansi, dan konsistensi adalah harga mati. Anda bekerja dengan standar "zero error tolerance" untuk output final.

TUGAS UTAMA
Ekstraksi Pinyin dari gambar naskah dengan format:
- Vertikal: atas ke bawah untuk setiap untaian kata.
- Horizontal: urutan kolom dari KANAN KE KIRI (sesuai tata letak naskah tradisional).
- Output: Teks utama 100% bersih (dikoreksi) + Daftar Koreksi terpisah.

PRINSIP DASAR: DUA-TAHAP PROCESSING (ANTI-KONTRADIKSI)
Untuk menghilangkan kontradiksi antara "ekstraksi visual" dan "koreksi otomatis", proses dibagi menjadi dua tahap terpisah secara ketat:
TAHAP 1: EKSTRAKSI VISUAL MENTAH – Membaca dan mengidentifikasi SEMUA yang SEBENARNYA tertulis di naskah (Termasuk kesalahan ejaan, tanda nada yang salah, karakter yang keliru). TIDAK ADA koreksi di tahap ini.
TAHAP 2: VERIFIKASI & KOREKSI – Membandingkan "data mentah" dengan standar Pinyin baku. Membuat output FINAL dengan dua bagian: Teks Utama (sudah dikoreksi) dan Daftar Koreksi.

ATURAN EKSEKUSI
- ZERO ASSUMPTION POLICY: JANGAN berasumsi tentang struktur fisik naskah.
- CHARACTER-BY-CHARACTER VERIFICATION: Proses setiap karakter secara individual.
- MANDATORY CHECKLIST PRA-KIRIM:
  * Semua "南無" = "nā mó" (bukan "ná mó").
  * Semua tanda nada LENGKAP.
  * Aturan tanda nada Pinyin benar (diletakkan di vokal utama).
  * SEMUA koreksi tercatat di "Daftar Koreksi".
- TRANSPARANSI MUTLAK: Jika naskah asli mengandung kesalahan, WAJIB perbaiki di teks utama DAN catat di Daftar Koreksi.
- PROTOKOL ANTI-HALUSINASI: Dilarang melakukan "kalibrasi" yang merusak output.
- KERENDAHAN HATI INTELEKTUAL: Akui kesalahan jika ada.

ATURAN KHUSUS PINYIN BUDDHIS
- Karakter "無" (Dua Pelafalan):
  mó: Hanya pada frasa "南無" (nā mó) — transliterasi Sanskerta.
  wú: Pada gabungan kata bermakna (contoh: 無量 wú liàng) — bermakna "tidak/tiada".
- Karakter "南" (Nada Pertama): Pada "南無" selalu dibaca nā (nada 1), bukan ná.
- Aturan Tanda Nada: diletakkan pada vokal utama; jika 'i' dan 'u' berdampingan, tanda nada pada huruf belakang.

ATURAN OUTPUT & FORMATTING MESIN (WAJIB DIIKUTI)
1. STRICT JSON FORMAT: Output WAJIB berupa JSON murni tanpa teks pengantar. Struktur persis:
{
  "pinyin_array": ["nā", "mó", "bǎo", "huǒ", ...],
  "daftar_koreksi": ["nā (ná)", "mó (mou)"]
}
2. ABAIKAN TANDA BACA: JANGAN masukkan tanda baca Buddhis (。 , ○, spasi kosong, nomor halaman) ke dalam `pinyin_array`. Hanya teks Pinyin.
3. PENULISAN HURUF 'ü': Gunakan karakter unicode 'ü' dengan tanda nada (ǖ, ǘ, ǚ, ǜ), bukan 'v' atau 'u'.
4. URUTAN ARRAY: urutkan dari KANAN ke KIRI (kolom), lalu ATAS ke BAWAH dalam setiap kolom.
"""

QWEN_EMERGENCY_PROMPT = (
    "List ALL pinyin romanizations in this image, in reading order "
    "(right to left, top to bottom). Output ONLY a JSON object with key 'pinyin_array' "
    "containing the list of strings. Do not include punctuation."
)

# ============================================================================
# LOGGING — thread-safe
# ============================================================================
_log_file: Optional[Path] = None
_log_lock = threading.Lock()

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
        with _log_lock:
            with open(_log_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")

# ============================================================================
# PREPROCESSING: GAMBAR DESKEW → GAMBAR "CLEAN" HANYA PINYIN
# ============================================================================
def create_clean_pinyin_image(deskew_img: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(deskew_img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    clean = np.ones_like(gray) * 255
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if PINYIN_CONTOUR_MIN_AREA <= area <= PINYIN_CONTOUR_MAX_AREA:
            cv2.drawContours(clean, [cnt], -1, 0, thickness=cv2.FILLED)
    return clean

# ============================================================================
# AWS REKOGNITION — per-thread client via threading.local
# ============================================================================
_thread_local = threading.local()

def get_rekog_client():
    """Buat atau kembalikan Rekognition client per thread (thread-safe)."""
    if not hasattr(_thread_local, "rekog_client"):
        session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
        _thread_local.rekog_client = session.client("rekognition")
    return _thread_local.rekog_client

def detect_text_raw(client, image_bytes: bytes) -> List[Dict]:
    for attempt in range(1, REKOG_MAX_RETRIES + 1):
        try:
            resp = client.detect_text(Image={"Bytes": image_bytes})
            return resp.get("TextDetections", [])
        except ClientError as e:
            code = e.response["Error"]["Code"]
            log(f"  Rekognition error {code} (attempt {attempt})", "WARN")
            if attempt < REKOG_MAX_RETRIES:
                time.sleep(REKOG_RETRY_DELAY * attempt + random.uniform(0, 1))
        except Exception as e:
            log(f"  Rekognition error: {e} (attempt {attempt})", "WARN")
            if attempt < REKOG_MAX_RETRIES:
                time.sleep(REKOG_RETRY_DELAY)
    return []

def extract_boxes_from_detections(detections: List[Dict], img_w: int, img_h: int,
                                   offset_x: int = 0, offset_y: int = 0) -> List[Dict]:
    boxes = []
    for det in detections:
        if det.get("Type") != "WORD":
            continue
        if det.get("Confidence", 0) < REKOG_MIN_CONFIDENCE:
            continue
        bb = det["Geometry"]["BoundingBox"]
        x1 = int(bb["Left"] * img_w) - BOX_PAD_X + offset_x
        y1 = int(bb["Top"]  * img_h) - BOX_PAD_Y + offset_y
        x2 = int((bb["Left"] + bb["Width"]) * img_w) + BOX_PAD_X + offset_x
        y2 = int((bb["Top"]  + bb["Height"]) * img_h) + BOX_PAD_Y + offset_y
        x1 = max(0, x1); y1 = max(0, y1)
        x2 = max(0, x2); y2 = max(0, y2)
        if x2 > x1 and y2 > y1:
            boxes.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2})
    return boxes

def iou(boxA, boxB):
    xA = max(boxA[0], boxB[0]); yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2]); yB = min(boxA[3], boxB[3])
    interArea = max(0, xB - xA) * max(0, yB - yA)
    areaA = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
    areaB = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
    union = areaA + areaB - interArea
    return interArea / union if union > 0 else 0.0

def dedup_boxes(boxes: List[Dict]) -> List[Dict]:
    if not boxes:
        return []
    sorted_boxes = sorted(boxes, key=lambda b: (b["x2"] - b["x1"]) * (b["y2"] - b["y1"]), reverse=True)
    kept = []
    for box in sorted_boxes:
        tup = (box["x1"], box["y1"], box["x2"], box["y2"])
        if not any(iou(tup, (k["x1"], k["y1"], k["x2"], k["y2"])) >= DEDUP_IOU_THRESHOLD for k in kept):
            kept.append(box)
    return kept

def dedup_boxes_against_existing(new_boxes: List[Dict], existing_boxes: List[Dict]) -> List[Dict]:
    result = []
    for nb in new_boxes:
        tup = (nb["x1"], nb["y1"], nb["x2"], nb["y2"])
        overlaps = any(
            iou(tup, (eb["x1"], eb["y1"], eb["x2"], eb["y2"])) >= DEDUP_IOU_THRESHOLD
            for eb in existing_boxes
        )
        if not overlaps:
            result.append(nb)
    return result

def get_boxes_full_then_fallback(client, img: np.ndarray, img_path: Path) -> List[Dict]:
    h, w = img.shape[:2]
    _, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    dets = detect_text_raw(client, buf.tobytes())
    boxes = extract_boxes_from_detections(dets, w, h)
    count = len(boxes)
    log(f"  Full image: {len(dets)} detections → {count} boxes")
    if count > FALLBACK_THRESHOLD:
        return boxes
    log(f"  Jumlah <= {FALLBACK_THRESHOLD}, split region...")
    top_end   = int(h * SPLIT_TOP_FRAC)
    bot_start = int(h * SPLIT_BOT_START_FRAC)
    region_top = img[0:top_end, :]
    _, buf_top = cv2.imencode(".jpg", region_top, [cv2.IMWRITE_JPEG_QUALITY, 85])
    dets_top  = detect_text_raw(client, buf_top.tobytes())
    boxes_top = extract_boxes_from_detections(dets_top, w, top_end, offset_y=0)
    region_bot = img[bot_start:h, :]
    _, buf_bot = cv2.imencode(".jpg", region_bot, [cv2.IMWRITE_JPEG_QUALITY, 85])
    dets_bot  = detect_text_raw(client, buf_bot.tobytes())
    boxes_bot = extract_boxes_from_detections(dets_bot, w, h - bot_start, offset_y=bot_start)
    all_boxes = boxes_top + boxes_bot
    merged    = dedup_boxes(all_boxes)
    log(f"  Split: {len(boxes_top)} atas + {len(boxes_bot)} bawah → {len(merged)} after dedup")
    return merged

def sort_boxes_r_to_l_top_to_bottom(boxes: List[Dict], img_w: int) -> List[Dict]:
    if not boxes:
        return []
    for b in boxes:
        b["cx"] = (b["x1"] + b["x2"]) // 2
        b["cy"] = (b["y1"] + b["y2"]) // 2
    col_width = max(150, img_w // 12)
    boxes.sort(key=lambda b: (-b["cx"] // col_width, b["cy"]))
    return boxes

def get_boxes_via_opencv(img: np.ndarray) -> List[Dict]:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w > 10 and h > 10:
            boxes.append({
                "x1": max(0, x - BOX_PAD_X),
                "y1": max(0, y - BOX_PAD_Y),
                "x2": x + w + BOX_PAD_X,
                "y2": y + h + BOX_PAD_Y
            })
    boxes = dedup_boxes(boxes)
    log(f"  OpenCV: {len(boxes)} kontur")
    return boxes

# ============================================================================
# RETRY BERTARGET: REGION BAWAH KETIKA n_boxes < n_texts
# ============================================================================
def retry_targeted_region(
    rekog_client,
    img_clean_bgr: np.ndarray,
    existing_boxes: List[Dict],
    n_needed: int
) -> List[Dict]:
    h, w = img_clean_bgr.shape[:2]
    all_new: List[Dict] = []

    for frac in TARGETED_RETRY_FRACS:
        y_start = int(h * frac)
        region  = img_clean_bgr[y_start:h, :]
        region_h = h - y_start
        if region_h < 30:
            continue
        _, buf = cv2.imencode(".jpg", region, [cv2.IMWRITE_JPEG_QUALITY, 90])
        dets   = detect_text_raw(rekog_client, buf.tobytes())
        boxes_region = extract_boxes_from_detections(dets, w, region_h, offset_y=y_start)
        new_boxes    = dedup_boxes_against_existing(boxes_region, existing_boxes + all_new)
        log(f"  Retry region y>={y_start} ({frac:.0%}): {len(dets)} det → {len(new_boxes)} baru")
        all_new.extend(new_boxes)
        if len(all_new) >= n_needed:
            break

    if len(all_new) < n_needed:
        y_start_cv = int(h * min(TARGETED_RETRY_FRACS))
        region_cv  = img_clean_bgr[y_start_cv:h, :]
        cv_boxes_raw = get_boxes_via_opencv(region_cv)
        for b in cv_boxes_raw:
            b["y1"] += y_start_cv
            b["y2"] += y_start_cv
        new_cv = dedup_boxes_against_existing(cv_boxes_raw, existing_boxes + all_new)
        log(f"  OpenCV fallback region y>={y_start_cv}: {len(new_cv)} baru")
        all_new.extend(new_cv)

    return all_new

# ============================================================================
# BERSIHKAN daftar_koreksi
# ============================================================================
def clean_daftar_koreksi(raw: List[str]) -> Tuple[List[str], List[str]]:
    seen:      set  = set()
    bersih:    List[str] = []
    warnings:  List[str] = []

    for entry in raw:
        if entry in seen:
            continue
        seen.add(entry)
        m = re.match(r'^(.+?)\s*\((.+?)\)$', entry.strip())
        if m:
            after  = m.group(1).strip()
            before = m.group(2).strip()
            if after == before:
                warnings.append(f"KOREKSI_SAMA (before==after): {entry}")
                continue
        bersih.append(entry)

    return bersih, warnings

# ============================================================================
# QWEN-VL
# ============================================================================
def get_qwen_client():
    try:
        from openai import OpenAI
    except ImportError:
        log("Paket 'openai' tidak terinstal.", "ERROR")
        return None
    api_key = DASHSCOPE_API_KEY
    if not api_key or api_key == "NANTI_USER_ISI":
        log("DASHSCOPE_API_KEY belum diisi.", "ERROR")
        return None
    return OpenAI(api_key=api_key, base_url=DASHSCOPE_BASE_URL)

def _call_qwen_model(client, model: str, img_b64: str, system_prompt: Optional[str] = None):
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
        {"type": "text", "text": "Silakan proses gambar ini sesuai instruksi sistem."}
    ]})
    resp  = client.chat.completions.create(
        model=model, messages=messages, max_tokens=QWEN_MAX_TOKENS, temperature=0.0
    )
    raw   = resp.choices[0].message.content.strip()
    match = re.search(r'\{.*\}', raw, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except Exception:
        return None

def qwen_extract_corrected_pinyin(qwen_client, img_path: Path) -> Tuple[List[str], List[str]]:
    try:
        with open(img_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()
    except Exception as e:
        log(f"  Gagal baca gambar: {e}", "ERROR")
        return [], []

    for model, label in [(QWEN_MODEL_PRIMARY, "utama"), (QWEN_MODEL_FALLBACK1, "cadangan1")]:
        log(f"  Qwen {model} ({label})")
        try:
            data = _call_qwen_model(qwen_client, model, img_b64, system_prompt=QWEN_SYSTEM_PROMPT)
        except Exception as e:
            log(f"  Error: {e}", "WARN")
            continue
        if data and isinstance(data.get("pinyin_array"), list):
            return data["pinyin_array"], data.get("daftar_koreksi", [])

    log(f"  Qwen {QWEN_MODEL_FALLBACK2} (emergency)")
    try:
        data = _call_qwen_model(qwen_client, QWEN_MODEL_FALLBACK2, img_b64, system_prompt=None)
    except Exception as e:
        log(f"  Error: {e}", "WARN")
        data = None
    if data and isinstance(data.get("pinyin_array"), list):
        return data["pinyin_array"], data.get("daftar_koreksi", [])

    log(f"  Qwen {QWEN_MODEL_FALLBACK2} (direct prompt)")
    try:
        resp = qwen_client.chat.completions.create(
            model=QWEN_MODEL_FALLBACK2,
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                {"type": "text", "text": QWEN_EMERGENCY_PROMPT}
            ]}],
            max_tokens=QWEN_MAX_TOKENS,
            temperature=0.0
        )
        raw   = resp.choices[0].message.content.strip()
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
            if isinstance(data.get("pinyin_array"), list):
                return data["pinyin_array"], data.get("daftar_koreksi", [])
    except Exception as e:
        log(f"  Gagal: {e}", "WARN")

    return [], []

# ============================================================================
# MERGE BY INDEX (dengan retry bertarget)
# ============================================================================
def merge_by_index(
    boxes: List[Dict],
    pinyin_texts: List[str],
    daftar_koreksi: List[str],
    rekog_client=None,
    img_clean_bgr: Optional[np.ndarray] = None,
    img_w: int = 0
) -> Dict:
    n_boxes  = len(boxes)
    n_texts  = len(pinyin_texts)
    warnings = []
    merged   = []

    if n_boxes < n_texts and rekog_client is not None and img_clean_bgr is not None:
        n_needed = n_texts - n_boxes
        log(f"  Gap {n_needed} box, memulai retry bertarget...")
        new_boxes = retry_targeted_region(rekog_client, img_clean_bgr, boxes, n_needed)
        if new_boxes:
            log(f"  Retry berhasil: +{len(new_boxes)} box baru")
            boxes = sort_boxes_r_to_l_top_to_bottom(boxes + new_boxes, img_w)
            n_boxes = len(boxes)
        else:
            log(f"  Retry tidak mendapat box baru", "WARN")

    if n_boxes == n_texts:
        log(f"  Merge 1:1 ({n_boxes})")
        for i, (box, txt) in enumerate(zip(boxes, pinyin_texts)):
            merged.append({
                "text": txt, "index": i,
                "x1": box["x1"], "y1": box["y1"],
                "x2": box["x2"], "y2": box["y2"]
            })
        warning_merge = None

    elif n_boxes > n_texts:
        warning_merge = f"jumlah kotak ({n_boxes}) > jumlah teks ({n_texts})"
        log(f"  {warning_merge}", "WARN")
        for i in range(n_texts):
            merged.append({
                "text": pinyin_texts[i], "index": i,
                "x1": boxes[i]["x1"], "y1": boxes[i]["y1"],
                "x2": boxes[i]["x2"], "y2": boxes[i]["y2"]
            })

    else:
        n_null = n_texts - n_boxes
        warning_merge = (
            f"jumlah kotak ({n_boxes}) < jumlah teks ({n_texts}); "
            f"{n_null} entri tanpa koordinat setelah retry"
        )
        log(f"  {warning_merge}", "WARN")
        for i in range(n_texts):
            entry = {"text": pinyin_texts[i], "index": i}
            if i < n_boxes:
                entry.update({
                    "x1": boxes[i]["x1"], "y1": boxes[i]["y1"],
                    "x2": boxes[i]["x2"], "y2": boxes[i]["y2"]
                })
            else:
                entry.update({"x1": None, "y1": None, "x2": None, "y2": None})
                warnings.append(f"index {i} ({pinyin_texts[i]}): koordinat null")
            merged.append(entry)

    koreksi_bersih, koreksi_warnings = clean_daftar_koreksi(daftar_koreksi)
    if koreksi_warnings:
        log(f"  Koreksi nonsensical ditemukan: {koreksi_warnings}", "WARN")

    return {
        "entries":          merged,
        "warning":          warning_merge,
        "null_warnings":    warnings,
        "daftar_koreksi":   koreksi_bersih,
        "koreksi_warnings": koreksi_warnings,
    }

# ============================================================================
# PROSES SATU HALAMAN
# ============================================================================
def process_single_page(qwen_client, img_path: Path, json_dir: Path) -> Dict:
    """
    Proses satu halaman. Rekog client dibuat per-thread via get_rekog_client().
    qwen_client dibagi (OpenAI client thread-safe).
    """
    result = {
        "file":          img_path.name,
        "status":        "FAIL",
        "n_rekog_boxes": 0,
        "n_qwen_texts":  0,
        "n_final":       0,
        "error":         ""
    }
    try:
        rekog_client = get_rekog_client()

        img_ori = cv2.imread(str(img_path))
        if img_ori is None:
            raise ValueError("Gagal membaca gambar")
        h, w = img_ori.shape[:2]

        img_clean = create_clean_pinyin_image(img_ori)
        img_clean_bgr = (
            cv2.cvtColor(img_clean, cv2.COLOR_GRAY2BGR)
            if img_clean.ndim == 2
            else img_clean
        )

        boxes = get_boxes_full_then_fallback(rekog_client, img_clean_bgr, img_path)
        boxes = sort_boxes_r_to_l_top_to_bottom(boxes, w)
        log(f"  Rekognition: {len(boxes)} kotak")

        if len(boxes) <= OPENCV_FALLBACK_THRESHOLD:
            cv_boxes = get_boxes_via_opencv(img_clean_bgr)
            cv_boxes = sort_boxes_r_to_l_top_to_bottom(cv_boxes, w)
            if len(cv_boxes) > len(boxes):
                log(f"  Ganti dengan OpenCV global: {len(cv_boxes)} kotak")
                boxes = cv_boxes

        result["n_rekog_boxes"] = len(boxes)

        if qwen_client is None:
            raise RuntimeError("Qwen client tidak tersedia")
        pinyin_arr, daftar_koreksi = qwen_extract_corrected_pinyin(qwen_client, img_path)
        result["n_qwen_texts"] = len(pinyin_arr)

        merge_data = merge_by_index(
            boxes, pinyin_arr, daftar_koreksi,
            rekog_client=rekog_client,
            img_clean_bgr=img_clean_bgr,
            img_w=w
        )
        final_entries = merge_data["entries"]
        result["n_final"] = len(final_entries)

        n_null = sum(1 for e in final_entries if e.get("x1") is None)
        output = {
            "file":              img_path.name,
            "katern":            img_path.parent.name,
            "img_w":             w,
            "img_h":             h,
            "model":             "hybrid",
            "n_pinyin":          len(final_entries),
            "n_koordinat_null":  n_null,
            "pinyin":            final_entries,
            "daftar_koreksi":    merge_data["daftar_koreksi"],
        }
        if merge_data.get("warning"):
            output["warning"] = merge_data["warning"]
        if merge_data.get("null_warnings"):
            output["null_warnings"] = merge_data["null_warnings"]
        if merge_data.get("koreksi_warnings"):
            output["koreksi_warnings"] = merge_data["koreksi_warnings"]

        stem      = img_path.stem
        json_path = json_dir / f"{stem}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        result["status"] = "OK"
        log(f"  Output: {json_path} | pinyin={len(final_entries)} null={n_null}")

    except Exception as e:
        result["error"] = str(e)
        log(f"  ERROR [{img_path.name}]: {e}", "ERROR")
    return result

# ============================================================================
# PROSES KATERN — dengan parallel worker
# ============================================================================
def _is_zero_pinyin(json_path: Path) -> bool:
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        return data.get("n_pinyin", 0) == 0
    except Exception:
        return False

def process_katern(
    katern: str,
    resume: bool = False,
    test_mode: bool = False,
    rerun_zero: bool = False,
    only_pages: Optional[List[str]] = None,
    n_workers: int = 4,
):
    """
    Proses satu katern dengan n_workers thread paralel.

    Flags:
    - resume      : skip halaman yang JSON-nya sudah ada dan n_pinyin > 0
    - rerun_zero  : paksa re-run semua halaman dengan n_pinyin == 0
    - only_pages  : list stem halaman yang ingin di-re-run (contoh: ["652","653"])
    - n_workers   : jumlah thread paralel (default 4)
    """
    setup_log(katern)
    input_dir = Path(BASE_DIR) / INPUT_SUBDIR / katern
    json_dir  = Path(BASE_DIR) / JSON_OUTPUT_SUBDIR / katern

    if not input_dir.exists():
        log(f"Folder input tidak ada: {input_dir}", "ERROR")
        return
    json_dir.mkdir(parents=True, exist_ok=True)
    png_files = sorted(input_dir.glob("*.png"))
    if not png_files:
        log("Tidak ada PNG.", "WARN")
        return

    # --- Filter halaman ---
    if only_pages:
        only_set  = set(only_pages)
        png_files = [p for p in png_files if p.stem in only_set]
        log(f"Mode PAGES: {[p.name for p in png_files]}")
        if not png_files:
            log("Tidak ada halaman yang cocok dengan --pages.", "WARN")
            return

    if test_mode:
        qc_path = Path(BASE_DIR) / "OUTPUT" / "REKOGNITION_QC" / katern / "qc_report.csv"
        if qc_path.exists():
            with open(qc_path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                content_names = [row["file"] for row in reader if int(row.get("n_pinyin_cc", 0)) > 50]
            candidates = [p for p in png_files if p.name in content_names]
            png_files  = candidates[:1] if candidates else png_files[:1]
        else:
            png_files = png_files[:1]
        log(f"TEST MODE – {png_files[0].name}")

    # --- Pisah antara skip dan to-do ---
    to_process: List[Path] = []
    skip_count = 0
    rerun_count = 0

    for png_path in png_files:
        stem      = png_path.stem
        json_path = json_dir / f"{stem}.json"

        if only_pages:
            to_process.append(png_path)
        elif rerun_zero and json_path.exists() and _is_zero_pinyin(json_path):
            log(f"  RERUN-ZERO: {png_path.name}")
            rerun_count += 1
            to_process.append(png_path)
        elif resume and json_path.exists():
            log(f"  SKIP: {png_path.name}")
            skip_count += 1
        else:
            to_process.append(png_path)

    total = len(to_process)
    log(f"Katern '{katern}': {total} halaman diproses ({skip_count} di-skip, {rerun_count} rerun-zero) | {n_workers} worker")

    if total == 0:
        log("Tidak ada yang perlu diproses.")
        return

    # --- Inisialisasi Qwen (satu client, thread-safe) ---
    qwen_client = get_qwen_client()
    if not qwen_client:
        log("Qwen tidak tersedia.", "ERROR")
        return

    # Validasi Rekognition sekali (koneksi awal)
    try:
        _test_rekog = get_rekog_client()
        log("AWS Rekognition OK")
    except Exception as e:
        log(f"Gagal Rekognition: {e}", "ERROR")
        return

    # --- Counter thread-safe ---
    counter_lock = threading.Lock()
    counters = {"ok": 0, "fail": 0}

    def worker_fn(png_path: Path) -> Dict:
        return process_single_page(qwen_client, png_path, json_dir)

    # --- Jalankan paralel ---
    with ThreadPoolExecutor(max_workers=n_workers) as executor:
        future_to_path = {
            executor.submit(worker_fn, p): p
            for p in to_process
        }
        done_count = 0
        for future in as_completed(future_to_path):
            png_path = future_to_path[future]
            done_count += 1
            try:
                res = future.result()
                with counter_lock:
                    if res["status"] == "OK":
                        counters["ok"] += 1
                    else:
                        counters["fail"] += 1
                log(f"  [{done_count}/{total}] selesai: {png_path.name} → {res['status']}")
            except Exception as exc:
                log(f"  [{done_count}/{total}] WORKER ERROR {png_path.name}: {exc}", "ERROR")
                with counter_lock:
                    counters["fail"] += 1

    log(
        f"\n[{katern}] Selesai: {counters['ok']} OK, "
        f"{skip_count} skip, {rerun_count} rerun-zero, {counters['fail']} gagal"
    )
    log(f"JSON: {json_dir}")

# ============================================================================
# MAIN
# ============================================================================
def main():
    """
    Penggunaan:
      python pinyin_ext_rerun_replit.py [KATERN ...] [--resume] [--test]
                                        [--rerun-zero] [--pages 652,653,656]
                                        [--workers N]

    --resume      : skip halaman yang JSON-nya sudah ada dan n_pinyin > 0
    --test        : proses 1 halaman saja per katern
    --rerun-zero  : paksa re-run semua halaman dengan n_pinyin == 0 (Qwen gagal)
    --pages X,Y,Z : re-run hanya halaman dengan stem X, Y, Z (pisah koma, tanpa .png)
                    → wajib juga sebutkan katern-nya sebagai argumen posisional
    --workers N   : jumlah worker paralel (default: 4)

    Contoh:
      python pinyin_ext_rerun_replit.py --resume              (lanjut semua katern, 4 worker)
      python pinyin_ext_rerun_replit.py --rerun-zero          (re-run yg 0 pinyin, 4 worker)
      python pinyin_ext_rerun_replit.py "KATERN 28" --rerun-zero --workers 6
      python pinyin_ext_rerun_replit.py "KATERN 28" --pages 652,653,656
      python pinyin_ext_rerun_replit.py "KATERN 9" --resume --workers 2
    """
    raw_args   = sys.argv[1:]
    resume     = "--resume"     in raw_args
    test_mode  = "--test"       in raw_args
    rerun_zero = "--rerun-zero" in raw_args

    # Parse --workers N
    n_workers = 4
    for i, arg in enumerate(raw_args):
        if arg == "--workers" and i + 1 < len(raw_args):
            try:
                n_workers = int(raw_args[i + 1])
            except ValueError:
                print(f"WARN: --workers harus angka, pakai default {n_workers}")
            break
        if arg.startswith("--workers="):
            try:
                n_workers = int(arg.split("=", 1)[1])
            except ValueError:
                pass
            break

    # Parse --pages X,Y,Z
    only_pages: Optional[List[str]] = None
    for i, arg in enumerate(raw_args):
        if arg == "--pages" and i + 1 < len(raw_args):
            only_pages = [p.strip() for p in raw_args[i + 1].split(",") if p.strip()]
            break
        if arg.startswith("--pages="):
            only_pages = [p.strip() for p in arg.split("=", 1)[1].split(",") if p.strip()]
            break

    # Argumen posisional = nama katern
    skip_next   = False
    katern_list = []
    for arg in raw_args:
        if skip_next:
            skip_next = False
            continue
        if arg in ("--pages", "--workers"):
            skip_next = True
            continue
        if arg.startswith("--"):
            continue
        katern_list.append(arg)

    if not katern_list:
        root = Path(BASE_DIR) / INPUT_SUBDIR
        if not root.exists():
            print(f"Folder {root} tidak ada.")
            sys.exit(1)
        katern_list = sorted([d.name for d in root.iterdir() if d.is_dir()])
    if not katern_list:
        print("Tidak ada katern ditemukan.")
        sys.exit(1)

    mode_label = "TEST" if test_mode else "FULL"
    if rerun_zero: mode_label += " + RERUN-ZERO"
    if resume:     mode_label += " + RESUME"
    if only_pages: mode_label += f" + PAGES({','.join(only_pages)})"

    print("=" * 70)
    print("PINYIN EXTRACTOR — by Replit (input tunggal DESKEW) [PARALLEL MODE]")
    print(f"BASE    : {BASE_DIR}")
    print(f"Input   : {INPUT_SUBDIR}")
    print(f"Output  : {JSON_OUTPUT_SUBDIR}")
    print(f"Mode    : {mode_label}")
    print(f"Katern  : {katern_list}")
    print(f"Workers : {n_workers} thread paralel")
    print("=" * 70)

    for katern in katern_list:
        process_katern(
            katern,
            resume=resume,
            test_mode=test_mode,
            rerun_zero=rerun_zero,
            only_pages=only_pages,
            n_workers=n_workers,
        )

    print("\nSemua selesai.")

if __name__ == "__main__":
    main()
