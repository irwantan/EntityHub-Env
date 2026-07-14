"""
pinyin_extractor.py — Ekstraktor Pinyin (input tunggal dari DESKEW)

INPUT  : D:\PROJECT-15\OUTPUT\DESKEW\KATERN X\*.png (gambar asli: Hanzi + Pinyin)
OUTPUT : D:\PROJECT-15\OUTPUT\PINYIN_JSON_DS\KATERN X\*.json

Rekognition akan diberi gambar olahan (hanya kontur kecil = pinyin) secara in‑memory.
Qwen‑VL membaca gambar asli untuk teks dan koreksi.
"""

from __future__ import annotations

import os, sys, json, re, csv, time, random, datetime, base64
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

# HANYA SATU FOLDER SUMBER
INPUT_SUBDIR       = "OUTPUT\\DESKEW"                # gambar asli (Hanzi + Pinyin)
JSON_OUTPUT_SUBDIR = "OUTPUT\\PINYIN_JSON_DS"       # output JSON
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

# Qwen-VL
QWEN_MODEL_PRIMARY   = "qwen3-vl-235b-a22b-instruct"
QWEN_MODEL_FALLBACK1 = "qwen3-vl-30b-a3b-instruct"
QWEN_MODEL_FALLBACK2 = "qwen3-vl-flash"
QWEN_MAX_TOKENS      = 2048

DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY", "NANTI_USER_ISI")
DASHSCOPE_BASE_URL = "https://ws-4ljejcvn8v9wvmny.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"

# Preprocessing untuk Rekognition (filter kontur kecil = pinyin)
PINYIN_CONTOUR_MIN_AREA = 30     # abaikan noise sangat kecil
PINYIN_CONTOUR_MAX_AREA = 2500   # abaikan Hanzi besar (ukuran > 2500 px²)
OPENCV_FALLBACK_THRESHOLD = 10   # jika kotak Rekognition ≤ ini, aktifkan OpenCV

# ============================================================================
# SYSTEM PROMPT QWEN (sama seperti sebelumnya)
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
# LOGGING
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
# PREPROCESSING: UBAH GAMBAR DESKEW → GAMBAR "CLEAN" HANYA PINYIN
# ============================================================================
def create_clean_pinyin_image(deskew_img: np.ndarray) -> np.ndarray:
    """
    Dari gambar deskew (Hanzi + Pinyin), hasilkan gambar baru latar putih
    dengan hanya kontur kecil (diasumsikan pinyin).
    """
    gray = cv2.cvtColor(deskew_img, cv2.COLOR_BGR2GRAY)
    # Threshold Otsu invers → teks jadi putih, latar hitam
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Morph close untuk menyatukan diakritik
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2,2))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    # Cari kontur
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # Buat gambar putih
    clean = np.ones_like(gray) * 255
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if PINYIN_CONTOUR_MIN_AREA <= area <= PINYIN_CONTOUR_MAX_AREA:
            # Gambar kontur hitam di atas putih
            cv2.drawContours(clean, [cnt], -1, 0, thickness=cv2.FILLED)
    # Inversi agar latar putih, teks hitam (standar Rekognition)
    # Saat ini clean: latar putih (255), kontur hitam (0) – sudah benar
    return clean

# ============================================================================
# AWS REKOGNITION – HANYA KOORDINAT
# ============================================================================
def get_rekog_client():
    session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
    return session.client("rekognition")

def detect_text_raw(client, image_bytes: bytes) -> List[Dict]:
    for attempt in range(1, REKOG_MAX_RETRIES + 1):
        try:
            resp = client.detect_text(Image={"Bytes": image_bytes})
            return resp.get("TextDetections", [])
        except ClientError as e:
            code = e.response["Error"]["Code"]
            log(f"  Rekognition error {code} (attempt {attempt})", "WARN")
            if attempt < REKOG_MAX_RETRIES:
                time.sleep(REKOG_RETRY_DELAY * attempt + random.uniform(0,1))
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
        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = max(0, x2)
        y2 = max(0, y2)
        if x2 > x1 and y2 > y1:
            boxes.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2})
    return boxes

def iou(boxA, boxB):
    xA = max(boxA[0], boxB[0]); yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2]); yB = min(boxA[3], boxB[3])
    interArea = max(0, xB - xA) * max(0, yB - yA)
    areaA = (boxA[2]-boxA[0])*(boxA[3]-boxA[1])
    areaB = (boxB[2]-boxB[0])*(boxB[3]-boxB[1])
    union = areaA + areaB - interArea
    return interArea / union if union > 0 else 0.0

def dedup_boxes(boxes: List[Dict]) -> List[Dict]:
    if not boxes:
        return []
    sorted_boxes = sorted(boxes, key=lambda b: (b["x2"]-b["x1"])*(b["y2"]-b["y1"]), reverse=True)
    kept = []
    for box in sorted_boxes:
        tup = (box["x1"], box["y1"], box["x2"], box["y2"])
        if not any(iou(tup, (k["x1"],k["y1"],k["x2"],k["y2"])) >= DEDUP_IOU_THRESHOLD for k in kept):
            kept.append(box)
    return kept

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
    top_end = int(h * SPLIT_TOP_FRAC)
    bot_start = int(h * SPLIT_BOT_START_FRAC)
    region_top = img[0:top_end, :]
    _, buf_top = cv2.imencode(".jpg", region_top, [cv2.IMWRITE_JPEG_QUALITY, 85])
    dets_top = detect_text_raw(client, buf_top.tobytes())
    boxes_top = extract_boxes_from_detections(dets_top, w, top_end, offset_y=0)
    region_bot = img[bot_start:h, :]
    _, buf_bot = cv2.imencode(".jpg", region_bot, [cv2.IMWRITE_JPEG_QUALITY, 85])
    dets_bot = detect_text_raw(client, buf_bot.tobytes())
    boxes_bot = extract_boxes_from_detections(dets_bot, w, h - bot_start, offset_y=bot_start)
    all_boxes = boxes_top + boxes_bot
    merged = dedup_boxes(all_boxes)
    log(f"  Split: {len(boxes_top)} atas + {len(boxes_bot)} bawah → {len(merged)} after dedup")
    return merged

def sort_boxes_r_to_l_top_to_bottom(boxes, img_w):
    if not boxes: return []
    for b in boxes:
        b["cx"] = (b["x1"]+b["x2"])//2
        b["cy"] = (b["y1"]+b["y2"])//2
    col_width = max(150, img_w // 12)
    boxes.sort(key=lambda b: (-b["cx"] // col_width, b["cy"]))
    return boxes

def get_boxes_via_opencv(img: np.ndarray) -> List[Dict]:
    """Fallback OpenCV untuk gambar bersih (hanya pinyin)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim==3 else img
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3,3))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        x,y,w,h = cv2.boundingRect(cnt)
        if w>10 and h>10:
            boxes.append({
                "x1": max(0, x - BOX_PAD_X),
                "y1": max(0, y - BOX_PAD_Y),
                "x2": x + w + BOX_PAD_X,
                "y2": y + h + BOX_PAD_Y
            })
    boxes = dedup_boxes(boxes)
    log(f"  OpenCV fallback: {len(boxes)} kontur")
    return boxes

# ============================================================================
# QWEN‑VL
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

def _call_qwen_model(client, model, img_b64, system_prompt=None):
    messages = []
    if system_prompt:
        messages.append({"role":"system","content":system_prompt})
    messages.append({"role":"user","content":[
        {"type":"image_url","image_url":{"url":f"data:image/png;base64,{img_b64}"}},
        {"type":"text","text":"Silakan proses gambar ini sesuai instruksi sistem."}
    ]})
    resp = client.chat.completions.create(model=model, messages=messages, max_tokens=QWEN_MAX_TOKENS, temperature=0.0)
    raw = resp.choices[0].message.content.strip()
    json_match = re.search(r'\{.*\}', raw, re.DOTALL)
    if not json_match:
        return None
    try:
        return json.loads(json_match.group(0))
    except:
        return None

def qwen_extract_corrected_pinyin(qwen_client, img_path: Path) -> Tuple[List[str], List[str]]:
    try:
        with open(img_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()
    except Exception as e:
        log(f"  Gagal baca gambar: {e}", "ERROR")
        return [], []

    # Tahap 1 & 2 dengan system prompt
    for model, label in [(QWEN_MODEL_PRIMARY,"utama"), (QWEN_MODEL_FALLBACK1,"cadangan1")]:
        log(f"  Qwen {model} ({label})")
        try:
            data = _call_qwen_model(qwen_client, model, img_b64, system_prompt=QWEN_SYSTEM_PROMPT)
        except Exception as e:
            log(f"  Error: {e}", "WARN")
            continue
        if data and isinstance(data.get("pinyin_array"), list):
            return data["pinyin_array"], data.get("daftar_koreksi",[])

    # Emergency flash tanpa system prompt
    log(f"  Qwen {QWEN_MODEL_FALLBACK2} (emergency)")
    try:
        data = _call_qwen_model(qwen_client, QWEN_MODEL_FALLBACK2, img_b64, system_prompt=None)
    except Exception as e:
        log(f"  Error: {e}", "WARN")
        data = None
    if data and isinstance(data.get("pinyin_array"), list):
        return data["pinyin_array"], data.get("daftar_koreksi",[])

    # Direct prompt terakhir
    log(f"  Qwen {QWEN_MODEL_FALLBACK2} (direct prompt)")
    try:
        resp = qwen_client.chat.completions.create(
            model=QWEN_MODEL_FALLBACK2,
            messages=[{"role":"user","content":[
                {"type":"image_url","image_url":{"url":f"data:image/png;base64,{img_b64}"}},
                {"type":"text","text":QWEN_EMERGENCY_PROMPT}
            ]}],
            max_tokens=QWEN_MAX_TOKENS,
            temperature=0.0
        )
        raw = resp.choices[0].message.content.strip()
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(0))
            if isinstance(data.get("pinyin_array"), list):
                return data["pinyin_array"], data.get("daftar_koreksi",[])
    except Exception as e:
        log(f"  Gagal: {e}", "WARN")
    return [], []

# ============================================================================
# MERGE BY INDEX
# ============================================================================
def merge_by_index(boxes, pinyin_texts, daftar_koreksi):
    n_boxes = len(boxes)
    n_texts = len(pinyin_texts)
    warning = None
    merged = []
    if n_boxes == n_texts:
        log(f"  Merge 1:1 ({n_boxes})")
        for i, (box, txt) in enumerate(zip(boxes, pinyin_texts)):
            merged.append({"text":txt, "x1":box["x1"],"y1":box["y1"],"x2":box["x2"],"y2":box["y2"],"index":i})
        warning = f"jumlah kotak == jumlah teks ({n_boxes})"
    elif n_boxes > n_texts:
        warning = f"jumlah kotak ({n_boxes}) > jumlah teks ({n_texts})"
        log(f"  {warning}", "WARN")
        for i in range(n_texts):
            merged.append({"text":pinyin_texts[i], "x1":boxes[i]["x1"],"y1":boxes[i]["y1"],"x2":boxes[i]["x2"],"y2":boxes[i]["y2"],"index":i})
    else:
        warning = f"jumlah kotak ({n_boxes}) < jumlah teks ({n_texts})"
        log(f"  {warning}", "WARN")
        for i in range(n_texts):
            entry = {"text":pinyin_texts[i], "index":i}
            if i < n_boxes:
                entry.update({"x1":boxes[i]["x1"],"y1":boxes[i]["y1"],"x2":boxes[i]["x2"],"y2":boxes[i]["y2"]})
            else:
                entry.update({"x1":None,"y1":None,"x2":None,"y2":None})
            merged.append(entry)
    return {"entries":merged, "warning":warning, "daftar_koreksi":daftar_koreksi}

# ============================================================================
# PROSES SATU HALAMAN
# ============================================================================
def process_single_page(rekog_client, qwen_client, img_path: Path, json_dir: Path) -> Dict:
    result = {"file":img_path.name, "status":"FAIL", "n_rekog_boxes":0, "n_qwen_texts":0, "n_final":0, "error":""}
    try:
        # Baca gambar asli (deskew)
        img_ori = cv2.imread(str(img_path))
        if img_ori is None:
            raise ValueError("Gagal membaca gambar")
        h, w = img_ori.shape[:2]

        # Buat gambar clean (hanya pinyin) untuk Rekognition
        img_clean = create_clean_pinyin_image(img_ori)
        # Konversi ke BGR untuk kompatibilitas
        if img_clean.ndim == 2:
            img_clean_bgr = cv2.cvtColor(img_clean, cv2.COLOR_GRAY2BGR)
        else:
            img_clean_bgr = img_clean

        # 1. Rekognition pada gambar clean
        boxes = get_boxes_full_then_fallback(rekog_client, img_clean_bgr, img_path)
        boxes = sort_boxes_r_to_l_top_to_bottom(boxes, w)
        log(f"  Rekognition: {len(boxes)} kotak")
        if len(boxes) <= OPENCV_FALLBACK_THRESHOLD:
            cv_boxes = get_boxes_via_opencv(img_clean_bgr)
            cv_boxes = sort_boxes_r_to_l_top_to_bottom(cv_boxes, w)
            if len(cv_boxes) > len(boxes):
                log(f"  Ganti dengan OpenCV: {len(cv_boxes)} kotak")
                boxes = cv_boxes
        result["n_rekog_boxes"] = len(boxes)

        # 2. Qwen pada gambar asli
        if qwen_client is None:
            raise RuntimeError("Qwen client tidak tersedia")
        pinyin_arr, daftar_koreksi = qwen_extract_corrected_pinyin(qwen_client, img_path)
        result["n_qwen_texts"] = len(pinyin_arr)

        # 3. Merge
        merge_data = merge_by_index(boxes, pinyin_arr, daftar_koreksi)
        final_entries = merge_data["entries"]
        result["n_final"] = len(final_entries)

        # 4. Output JSON
        output = {
            "file": img_path.name,
            "katern": img_path.parent.name,
            "img_w": w,
            "img_h": h,
            "model": "hybrid",
            "n_pinyin": len(final_entries),
            "pinyin": final_entries,
            "daftar_koreksi": merge_data["daftar_koreksi"],
            "warning": merge_data["warning"]
        }
        stem = img_path.stem
        json_path = json_dir / f"{stem}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        result["status"] = "OK"
        log(f"  Output: {json_path}")

    except Exception as e:
        result["error"] = str(e)
        log(f"  ERROR: {e}", "ERROR")
    return result

# ============================================================================
# PROSES KATERN
# ============================================================================
def process_katern(katern: str, resume: bool = False, test_mode: bool = False):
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

    if test_mode:
        # coba ambil dari QC report jika ada
        qc_path = Path(BASE_DIR) / "OUTPUT" / "REKOGNITION_QC" / katern / "qc_report.csv"
        if qc_path.exists():
            with open(qc_path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                content_names = [row["file"] for row in reader if int(row.get("n_pinyin_cc",0)) > 50]
            candidates = [p for p in png_files if p.name in content_names]
            png_files = candidates[:1] if candidates else png_files[:1]
        else:
            png_files = png_files[:1]
        log(f"TEST MODE – {png_files[0].name}")

    log(f"Katern '{katern}': {len(png_files)} halaman")

    try:
        rekog_client = get_rekog_client()
        log("AWS Rekognition OK")
    except Exception as e:
        log(f"Gagal Rekognition: {e}", "ERROR")
        return
    qwen_client = get_qwen_client()
    if not qwen_client:
        log("Qwen tidak tersedia.", "ERROR")
        return

    ok = fail = skip = 0
    for idx, png_path in enumerate(png_files, 1):
        stem = png_path.stem
        json_path = json_dir / f"{stem}.json"
        if resume and json_path.exists():
            log(f"[{idx}/{len(png_files)}] SKIP: {png_path.name}")
            skip += 1
            continue
        log(f"\n[{idx}/{len(png_files)}] {png_path.name}")
        res = process_single_page(rekog_client, qwen_client, png_path, json_dir)
        if res["status"]=="OK":
            ok+=1
        else:
            fail+=1
    log(f"\n[{katern}] Selesai: {ok} OK, {skip} skip, {fail} gagal")
    log(f"JSON: {json_dir}")

# ============================================================================
# MAIN
# ============================================================================
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    resume = "--resume" in sys.argv
    test_mode = "--test" in sys.argv
    if args:
        katern_list = args
    else:
        root = Path(BASE_DIR) / INPUT_SUBDIR
        if not root.exists():
            print(f"Folder {root} tidak ada.")
            sys.exit(1)
        katern_list = sorted([d.name for d in root.iterdir() if d.is_dir()])
    if not katern_list:
        print("Tidak ada katern.")
        sys.exit(1)
    print("="*70)
    print("PINYIN EXTRACTOR (input tunggal DESKEW)")
    print(f"BASE   : {BASE_DIR}")
    print(f"Input  : {INPUT_SUBDIR}")
    print(f"Output : {JSON_OUTPUT_SUBDIR}")
    print(f"Mode   : {'TEST' if test_mode else 'FULL'}{' + RESUME' if resume else ''}")
    print(f"Katern : {katern_list}")
    print("="*70)
    for katern in katern_list:
        process_katern(katern, resume=resume, test_mode=test_mode)
    print("\nSemua selesai.")

if __name__ == "__main__":
    main()