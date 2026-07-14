"""
project15_pipeline.py — Pipeline Terpadu PROJECT-15
Semua stage dalam 1 script: OCR → Postprocess → Masking → Failsafe → VBA CDR

ALUR LENGKAP:
  INPUT : D:\PROJECT-15\OUTPUT\DESKEW\KATERN XXX\*.png
  STAGE 1 : Deteksi ilustrasi → skip halaman tanpa teks
  STAGE 2 : Tencent OCR (GeneralAccurateOCR) → JSON deteksi
  STAGE 3 : Postprocess tanda nada + Qwen koreksi Buddhist baku
  STAGE 4 : Masking pinyin di PNG (fill putih, hanzi tidak tersentuh)
  STAGE 5 : Failsafe diff → verifikasi hanzi tidak hilang
  STAGE 6 : Generate VBA inject PNG bersih ke CDR
  STAGE 7 : Generate VBA inject teks pinyin ke CDR

OUTPUT : D:\PROJECT-15\OUTPUT\TENCENT\
  01_OCR_JSON\KATERN XXX\<stem>.json
  02_PINYIN_FIXED\KATERN XXX\<stem>.json
  03_PNG_CLEAN\KATERN XXX\<stem>.png
  04_FAILSAFE_REPORT\KATERN XXX\<stem>.txt
  05_VBA_INJECT_PNG\KATERN XXX\inject_katernXXX.bas
  06_VBA_INJECT_PINYIN\KATERN XXX\inject_pinyin_katernXXX.bas

CARA PAKAI:
  # Proses semua katern:
  python project15_pipeline.py

  # Proses 1 katern saja:
  python project15_pipeline.py --katern "KATERN 6"

  # Hanya OCR saja (stage 1-2):
  python project15_pipeline.py --stage 1 2

  # Hanya masking (stage 4), pakai JSON yang sudah ada:
  python project15_pipeline.py --stage 4

  # Test 1 file saja:
  python project15_pipeline.py --katern "KATERN 6" --test

  # Lanjut dari yang sudah ada (skip file yang sudah diproses):
  python project15_pipeline.py --resume

  # Verbose mode:
  python project15_pipeline.py --verbose

SYARAT:
  pip install opencv-python numpy openai
  TENCENT_SECRET_ID dan TENCENT_SECRET_KEY di environment variable
  DASHSCOPE_API_KEY di environment variable (untuk Qwen koreksi)
  DASHSCOPE_API_HOST di environment variable (opsional, untuk workspace MaaS)

CHANGELOG:
  v2 - Fix: hapus parameter EnableWordPolygon yang tidak dikenal GeneralAccurateOCR
  v2 - Fix: failsafe false positive — kurangi dilation kernel (5x5x2 → 3x3x1),
            naikkan FAILSAFE_HANZI_MIN_AREA 800 → 2000 px²
  v2 - Fix: Qwen 401 — baca DASHSCOPE_API_HOST untuk workspace MaaS endpoint
"""

from __future__ import annotations

import os
import sys
import json
import re
import time
import random
import datetime
import argparse
import hashlib
import threading
import base64
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Set

import unicodedata
import cv2
import numpy as np

# ============================================================================
# KONFIGURASI UTAMA
# ============================================================================
BASE_DIR   = r"D:\PROJECT-15"
INPUT_ROOT = r"OUTPUT\DESKEW"
OUT_ROOT   = r"OUTPUT\TENCENT"
LOG_SUBDIR = r"LOGS"

# Sub-folder output
DIR_OCR_JSON      = "01_OCR_JSON"
DIR_PINYIN_FIXED  = "02_PINYIN_FIXED"
DIR_PNG_CLEAN     = "03_PNG_CLEAN"
DIR_FAILSAFE      = "04_FAILSAFE_REPORT"
DIR_VBA_PNG       = "05_VBA_INJECT_PNG"
DIR_VBA_PINYIN    = "06_VBA_INJECT_PINYIN"

# ── Tencent OCR ──────────────────────────────────────────────────────────────
TENCENT_REGION  = "ap-guangzhou"
TENCENT_OCR_URL = "https://ocr.tencentcloudapi.com"
OCR_MIN_CONFIDENCE = 65

# ── Qwen koreksi (DashScope / MaaS) ─────────────────────────────────────────
# Prioritas endpoint (dari tertinggi):
#   1. --qwen_url argument saat runtime
#   2. DASHSCOPE_API_HOST env var  → https://<host>/compatible-mode/v1
#   3. Default DashScope publik
_maas_host = os.environ.get("DASHSCOPE_API_HOST", "").strip()
if _maas_host:
    DASHSCOPE_BASE_URL = f"https://{_maas_host}/compatible-mode/v1"
else:
    DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

QWEN_MODEL_OCR      = "qwen-vl-ocr"
QWEN_MODEL_CORRECT  = "qwen3-vl-plus"
QWEN_MAX_TOKENS     = 1024

# ── Deteksi ilustrasi ────────────────────────────────────────────────────────
ILLUS_MIN_TEXT_RATIO    = 0.003
ILLUS_MAX_HANZI_SCORE   = 3
ILLUS_CONTOUR_MIN_AREA  = 800
ILLUS_CONTOUR_MAX_AREA  = 25000

# ── Masking ──────────────────────────────────────────────────────────────────
MASK_PAD = 3

# ── Failsafe ─────────────────────────────────────────────────────────────────
# FIX v2: Dinaikkan dari 800 → 2000 px².
# Dengan dilation kecil (3x3 x1), pinyin yang terdilasi tidak akan mencapai 2000px².
# Hanzi nyata jauh di atas threshold ini sehingga tidak terhitung sebagai "hilang".
FAILSAFE_HANZI_MIN_AREA = 2000
FAILSAFE_LOSS_THRESHOLD = 0.05

# ── CorelDraw VBA ───────────────────────────────────────────────────────────
PAGE_W_MM   = 297.638
PAGE_H_MM   = 210.269
Y_OFFSET_MM = 230.119
FONT_NAME   = "Noto Sans Condensed"
FONT_SIZE   = 12

VERBOSE = False

# ============================================================================
# NOISE & PINYIN CORRECTION TABLES
# ============================================================================
_NOISE_SET = (
    set("'*-\u2013\u2014\u00b7\u2022`\"")
    | {"\u2019", "\u2018", "\u201C", "\u201D",
       "\uFF0A", "\u2217", "\u204E", "\u2731", "\u2732",
       "\u002A", "\u00B7", "\u2013", "\u2014"}
)

TONE_CHARS = set("āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ")

CHAR_SUBS = {"6": "ó", "0": "ō", "1": "ī", "T": "ī", "D": "ù", "J": "ū"}

FULL_WORD_FIXES: Dict[str, str] = {
    "*zhu": "zhū", "\uff0azhu": "zhū", "*zhù": "zhù", "*zhū": "zhū",
    "m6": "mó", "n6": "nó", "b6": "bó", "p6": "pó", "d6": "dó", "g6": "gó",
    "l6u": "lóu",
    "mo": "mó", "na": "ná", "fo": "fó", "da": "dà", "fu": "fú",
    "su": "sū", "lu": "lù", "wu": "wú", "du": "dù", "li": "lì", "qu": "qù",
    "e": "è", "lou": "lóu", "xu": "xū",
    "jiu": "jiù", "shu": "shù", "zhu": "zhū", "chu": "chū",
    "ru": "rù", "lü": "lǚ", "nü": "nǚ",
    "gong": "gōng", "guan": "guān", "qing": "qīng", "jing": "jìng",
    "kong": "kōng", "shang": "shàng", "cheng": "chéng", "liang": "liàng",
    "xiang": "xiáng", "xiong": "xióng", "zhang": "zhāng", "zhong": "zhōng",
    "guang": "guāng", "huang": "huáng", "chang": "chāng", "wang": "wáng",
    "yang": "yáng", "tang": "táng", "rang": "ràng", "gang": "gāng",
    "hang": "háng", "fang": "fāng", "dang": "dāng", "bang": "bāng",
    "mang": "máng", "pang": "páng",
    "gan": "gān", "tian": "tiān", "gou": "gòu", "dun": "duàn",
    "ai": "ài", "xi": "xī", "an": "ān", "ian": "iān", "en": "ēn",
    "shan": "shàn",
    "qtng": "qīng", "zhd": "zhù", "sü": "sū",
    "mi": "mì", "miao": "miào",
    "nan": "nán", "han": "hán", "kan": "kān", "tan": "tán", "lan": "lán",
    "pan": "pán", "ban": "bān", "man": "mán", "fan": "fān", "san": "sān",
    "ren": "rén", "gen": "gēn", "fen": "fēn", "ben": "bēn", "men": "mén",
    "wen": "wén", "zhen": "zhēn", "chen": "chén", "shen": "shēn",
    "xin": "xīn", "jin": "jīn", "min": "mín", "bin": "bīn", "pin": "pín",
    "lin": "lín", "nin": "nín", "yin": "yīn",
    "ling": "líng", "ming": "míng", "ping": "píng", "bing": "bīng",
    "xing": "xīng", "ying": "yīng", "ring": "rìng",
    # Kata Buddhist umum yang sering muncul di needs_check
    "jian": "jiàn", "bu": "bù", "qie": "qiē", "ang": "āng",
    "bei": "bèi", "xue": "xuě", "ye": "yè", "he": "hé",
    "she": "shè", "zhe": "zhè", "le": "le", "de": "de",
    "ne": "ne", "me": "me", "ge": "gè", "ke": "kè",
    "te": "tè", "ze": "zé", "se": "sè", "re": "rè",
    "pie": "piē", "tie": "tiē", "nie": "niē", "lie": "liē",
    "bie": "biē", "die": "diē", "jie": "jiē", "xie": "xiē",
    "que": "què", "yue": "yuē",
    "dui": "duì", "tui": "tuī", "gui": "guī", "kui": "kuī",
    "hui": "huì", "rui": "ruì", "shui": "shuǐ", "zhui": "zhuī",
    "chui": "chuī", "sui": "suì", "cui": "cuì", "zui": "zuì",
    "luo": "luò", "duo": "duō", "tuo": "tuō", "guo": "guō",
    "kuo": "kuò", "huo": "huò", "ruo": "ruò", "shuo": "shuō",
    "zhuo": "zhuō", "chuo": "chuō", "suo": "suō", "cuo": "cuō",
    "zuo": "zuò", "nuo": "nuò", "muo": "muō",
    "pao": "pāo", "bao": "bāo", "mao": "máo", "nao": "nào",
    "lao": "lào", "gao": "gāo", "kao": "kāo", "hao": "hǎo",
    "rao": "ráo", "shao": "shāo", "zhao": "zhāo", "chao": "cháo",
    "sao": "sāo", "cao": "cāo", "zao": "zāo", "jiao": "jiāo",
    "qiao": "qiāo", "xiao": "xiāo", "yao": "yāo",
    "pou": "pōu", "mou": "móu", "dou": "dōu", "tou": "tóu",
    "kou": "kòu", "hou": "hóu", "zou": "zōu", "cou": "còu",
    "sou": "sōu", "rou": "róu", "zhou": "zhōu", "chou": "chóu",
    "shou": "shǒu", "niu": "niú", "liu": "liú", "miu": "miū",
    "diu": "diū", "qiu": "qiū", "xiu": "xiū",
}

MERGE_PAIRS: Dict[Tuple[str, str], str] = {
    ("xi", "an"): "xiān", ("xi", "ān"): "xiān", ("xi", "án"): "xián",
    ("xi", "ǎn"): "xiǎn", ("xi", "àn"): "xiàn",
    ("zh", "ian"): "zhān", ("zh", "iān"): "zhān", ("zh", "ǎng"): "zhǎng",
    ("zh", "āng"): "zhāng", ("zh", "àng"): "zhàng",
    ("ch", "ian"): "chān", ("ch", "ān"): "chān",
    ("sh", "ān"): "shān", ("sh", "an"): "shān",
    ("zh", "ù"): "zhù", ("zh", "ū"): "zhū", ("zh", "ú"): "zhú",
    ("ch", "ū"): "chū", ("ch", "ù"): "chù",
    ("sh", "ū"): "shū", ("sh", "ù"): "shù",
    ("ti", "an"): "tiān", ("ti", "ān"): "tiān",
    ("li", "an"): "liān", ("li", "ān"): "liān",
    ("li", "àng"): "liàng", ("li", "áng"): "liáng",
    ("qi", "ng"): "qīng", ("ji", "ng"): "jīng",
    ("xi", "ng"): "xīng", ("yi", "ng"): "yīng",
    ("mi", "ao"): "miāo", ("mi", "ào"): "miào", ("mi", "áo"): "miáo",
}

BUDDHIST_PUNCT = {
    "。", "○", "，", "、", "：", "；", "「", "」", "【", "】",
    "〔", "〕", "·", "…", "—", "『", "』"
}

# ============================================================================
# LOGGING
# ============================================================================
_log_lock = threading.Lock()
_log_path: Optional[Path] = None


def setup_log(katern: str):
    global _log_path
    log_dir = Path(BASE_DIR) / LOG_SUBDIR
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    _log_path = log_dir / f"pipeline_{katern.replace(' ', '_')}_{ts}.log"


def log(msg: str, level: str = "INFO"):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}][{level}] {msg}"
    print(line)
    if _log_path:
        with _log_lock:
            with open(_log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


def log_section(title: str):
    bar = "=" * 60
    log(f"\n{bar}\n  {title}\n{bar}")

# ============================================================================
# STAGE 1 — DETEKSI ILUSTRASI
# ============================================================================

def is_illustration(img_path: Path) -> Tuple[bool, str]:
    """
    Deteksi apakah halaman adalah ilustrasi (gambar) bukan teks.
    Return (is_illus, reason)
    """
    img = cv2.imread(str(img_path))
    if img is None:
        return False, "tidak bisa dibaca"

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    black_ratio = np.count_nonzero(thresh) / (h * w)
    if black_ratio < ILLUS_MIN_TEXT_RATIO:
        return True, f"piksel hitam {black_ratio:.4f} < {ILLUS_MIN_TEXT_RATIO} (halaman kosong)"

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hanzi_contours = [c for c in contours
                      if ILLUS_CONTOUR_MIN_AREA <= cv2.contourArea(c) <= ILLUS_CONTOUR_MAX_AREA]

    if len(hanzi_contours) < ILLUS_MAX_HANZI_SCORE:
        return True, f"hanya {len(hanzi_contours)} kontur ukuran hanzi (< {ILLUS_MAX_HANZI_SCORE}) → ilustrasi"

    return False, f"OK: {len(hanzi_contours)} kontur hanzi, black_ratio={black_ratio:.3f}"

# ============================================================================
# STAGE 2 — TENCENT OCR
# ============================================================================

def _tencent_sign(secret_id: str, secret_key: str, payload: str,
                   host: str, service: str, action: str,
                   region: str, timestamp: int) -> Dict[str, str]:
    """Generate Tencent Cloud TC3-HMAC-SHA256 signature headers."""
    import hmac
    import hashlib

    date = datetime.datetime.utcfromtimestamp(timestamp).strftime("%Y-%m-%d")
    canonical_headers = f"content-type:application/json\nhost:{host}\n"
    signed_headers = "content-type;host"
    payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    canonical_request = "\n".join([
        "POST", "/", "", canonical_headers, signed_headers, payload_hash
    ])
    credential_scope = f"{date}/{service}/tc3_request"
    string_to_sign = "\n".join([
        "TC3-HMAC-SHA256",
        str(timestamp),
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
    ])

    def hmac_sha256(key, msg):
        return hmac.new(key if isinstance(key, bytes) else key.encode("utf-8"),
                        msg.encode("utf-8"), hashlib.sha256).digest()

    secret_date    = hmac_sha256(f"TC3{secret_key}", date)
    secret_service = hmac_sha256(secret_date, service)
    secret_signing = hmac_sha256(secret_service, "tc3_request")
    signature = hmac.new(secret_signing,
                         string_to_sign.encode("utf-8"),
                         hashlib.sha256).hexdigest()

    authorization = (
        f"TC3-HMAC-SHA256 Credential={secret_id}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )

    return {
        "Authorization": authorization,
        "Content-Type": "application/json",
        "Host": host,
        "X-TC-Action": action,
        "X-TC-Version": "2018-11-19",
        "X-TC-Timestamp": str(timestamp),
        "X-TC-Region": region,
    }


def tencent_ocr(img_path: Path, secret_id: str, secret_key: str,
                max_retries: int = 3) -> List[Dict]:
    """
    Panggil Tencent GeneralAccurateOCR.
    FIX v2: Hapus parameter EnableWordPolygon yang tidak dikenal API ini.
    Return list deteksi: [{text, x1, y1, x2, y2, confidence}]
    """
    import urllib.request
    import urllib.error

    with open(img_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("utf-8")

    host    = "ocr.tencentcloudapi.com"
    service = "ocr"
    action  = "GeneralAccurateOCR"
    # FIX v2: EnableWordPolygon bukan parameter GeneralAccurateOCR → dihapus
    payload = json.dumps({"ImageBase64": img_b64})

    for attempt in range(1, max_retries + 1):
        try:
            timestamp = int(time.time())
            headers = _tencent_sign(secret_id, secret_key, payload,
                                    host, service, action,
                                    TENCENT_REGION, timestamp)
            req = urllib.request.Request(
                TENCENT_OCR_URL,
                data=payload.encode("utf-8"),
                headers=headers,
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))

            if "Response" not in body:
                log(f"  OCR: unexpected response: {body}", "WARN")
                return []

            error = body["Response"].get("Error")
            if error:
                log(f"  OCR error: {error['Code']} {error['Message']}", "WARN")
                if attempt < max_retries:
                    time.sleep(2 * attempt)
                    continue
                return []

            items = body["Response"].get("TextDetections", [])
            results = []
            for item in items:
                text = item.get("DetectedText", "").strip()
                conf = item.get("Confidence", 0)
                poly = item.get("Polygon", [])
                if not poly or len(poly) < 4:
                    poly = item.get("ItemPolygon", {})
                    if poly:
                        x1 = poly.get("X", 0)
                        y1 = poly.get("Y", 0)
                        x2 = x1 + poly.get("Width", 0)
                        y2 = y1 + poly.get("Height", 0)
                    else:
                        continue
                else:
                    xs = [p["X"] for p in poly]
                    ys = [p["Y"] for p in poly]
                    x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)

                results.append({
                    "text":       text,
                    "x1":         x1,
                    "y1":         y1,
                    "x2":         x2,
                    "y2":         y2,
                    "confidence": conf,
                })
            return results

        except urllib.error.URLError as e:
            log(f"  OCR network error (attempt {attempt}): {e}", "WARN")
            if attempt < max_retries:
                time.sleep(3 * attempt + random.uniform(0, 1))
        except Exception as e:
            log(f"  OCR error (attempt {attempt}): {e}", "WARN")
            if attempt < max_retries:
                time.sleep(2)

    return []


def run_ocr_for_file(img_path: Path, out_json: Path,
                     secret_id: str, secret_key: str,
                     img_w: int, img_h: int) -> Optional[Dict]:
    """Jalankan Tencent OCR, simpan JSON mentah."""
    log(f"  OCR: {img_path.name}")
    detections = tencent_ocr(img_path, secret_id, secret_key)
    log(f"    → {len(detections)} deteksi")

    katern_name = img_path.parent.name
    data = {
        "file":       img_path.name,
        "katern":     katern_name,
        "img_w":      img_w,
        "img_h":      img_h,
        "model":      "tencent-general-accurate-ocr",
        "detections": detections,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data

# ============================================================================
# STAGE 3 — POSTPROCESS + QWEN KOREKSI NADA
# ============================================================================

QWEN_SYSTEM_PROMPT_CORRECT = """Anda adalah ahli ortografi Pinyin Buddhis.
Tugas: Koreksi tanda nada pada daftar Pinyin dari naskah doa Buddha.

ATURAN WAJIB:
- "南無" selalu "ná mó" (transliterasi Sanskerta, BUKAN nā)
- "無" pada frasa bermakna (無量, 無上) = "wú"
- Pinyin harus punya tanda nada lengkap
- Tanda nada diletakkan pada vokal utama
- 'ü' gunakan unicode (ǖǘǚǜ), bukan 'v'

INPUT: JSON array string pinyin mentah
OUTPUT: JSON array string yang sudah dikoreksi, panjang SAMA dengan input

Contoh:
Input:  ["na", "mo", "pu", "sa"]
Output: ["ná", "mó", "pú", "sà"]

PENTING: Output HANYA JSON array, tidak ada teks lain."""


def qwen_correct_batch(pinyin_list: List[str], api_key: str,
                       base_url: str = DASHSCOPE_BASE_URL) -> List[str]:
    """
    Kirim batch pinyin ke Qwen untuk koreksi tanda nada Buddhist.
    Return list dengan panjang sama.
    """
    if not pinyin_list:
        return []
    if not api_key or api_key == "NANTI_USER_ISI":
        return pinyin_list

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url)

        user_msg = json.dumps(pinyin_list, ensure_ascii=False)

        resp = client.chat.completions.create(
            model=QWEN_MODEL_CORRECT,
            messages=[
                {"role": "system", "content": QWEN_SYSTEM_PROMPT_CORRECT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=QWEN_MAX_TOKENS,
            temperature=0.1,
        )
        raw = resp.choices[0].message.content.strip()

        m = re.search(r'\[.*?\]', raw, re.DOTALL)
        if m:
            corrected = json.loads(m.group(0))
            if isinstance(corrected, list) and len(corrected) == len(pinyin_list):
                return corrected

        log(f"  Qwen response tidak sesuai format, pakai original", "WARN")
    except Exception as e:
        log(f"  Qwen error: {e}", "WARN")

    return pinyin_list


def has_tone(text: str) -> bool:
    return any(c in TONE_CHARS for c in text.lower())


def strip_noise(text: str) -> str:
    result = text.strip()
    while result and result[0] in _NOISE_SET:
        result = result[1:]
    while result and result[-1] in _NOISE_SET:
        result = result[:-1]
    return result.strip()


def is_pinyin_like(text: str) -> bool:
    if not text:
        return False
    if any('\u4e00' <= c <= '\u9fff' for c in text):
        return False
    if text.isdigit():
        return False
    return any(c.isalpha() for c in text)


def classify_det(det: Dict) -> str:
    text = det["text"].strip()
    if not text:
        return "empty"
    if any('\u4e00' <= c <= '\u9fff' for c in text):
        return "hanzi"
    if is_pinyin_like(text):
        return "pinyin"
    return "other"


def should_filter_det(det: Dict) -> Tuple[bool, str]:
    text = det["text"].strip()
    conf = det.get("confidence", 100)
    if text in BUDDHIST_PUNCT:
        return True, f"tanda baca"
    if len(text) == 1 and ord(text[0]) > 0x3000:
        return True, f"CJK punctuation"
    if text.isdigit():
        return True, f"angka"
    if conf < OCR_MIN_CONFIDENCE:
        return True, f"confidence {conf}"
    cleaned = strip_noise(text)
    if not cleaned:
        return True, f"kosong setelah strip"
    # Filter: 1 karakter ASCII yang bukan vokal bertanda nada (noise OCR)
    if len(cleaned) == 1 and ord(cleaned[0]) < 0x3000 and cleaned not in TONE_CHARS:
        return True, f"1 karakter noise: '{cleaned}'"
    return False, ""


def fix_tone_marks(text: str) -> Tuple[str, List[str]]:
    changes: List[str] = []

    lower_raw = text.lower()
    if lower_raw in FULL_WORD_FIXES:
        fixed = FULL_WORD_FIXES[lower_raw]
        if fixed != text:
            changes.append(f"full-word(raw): '{text}'→'{fixed}'")
        return fixed, changes

    cleaned = strip_noise(text)
    if cleaned != text:
        changes.append(f"strip: '{text}'→'{cleaned}'")
        text = cleaned
    if not text:
        return text, changes

    lower = text.lower()
    if lower in FULL_WORD_FIXES:
        fixed = FULL_WORD_FIXES[lower]
        if fixed != text:
            changes.append(f"full-word: '{text}'→'{fixed}'")
        return fixed, changes

    if has_tone(text):
        return text, changes

    result = list(text)
    changed = False
    for i, ch in enumerate(result):
        if ch in CHAR_SUBS:
            result[i] = CHAR_SUBS[ch]
            changes.append(f"char[{i}]: '{ch}'→'{CHAR_SUBS[ch]}'")
            changed = True
    if changed:
        return "".join(result), changes

    return text, changes


def _strip_tones(s: str) -> str:
    """Lepas tanda nada Unicode untuk keperluan lookup merge key."""
    nfd = unicodedata.normalize('NFD', s)
    return ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')


def merge_adjacent(items: List[Dict]) -> List[Dict]:
    """
    Merge pasangan fragmen pinyin berdasarkan MERGE_PAIRS.
    Lookup dilakukan dengan dua cara:
      1. key exact (misal "zh" + "ù")
      2. key dengan tone-stripped t1 (misal "lì" → "li") untuk menangani
         kasus di mana elemen pertama sudah ter-fix sebelum merge
         (misal "lì" + "àng" → cocok ke ("li", "àng") → "liàng")
    """
    if len(items) < 2:
        return items
    result = []
    i = 0
    while i < len(items):
        if i + 1 < len(items):
            t1 = items[i]["text"].lower().strip()
            t2 = items[i + 1]["text"].lower().strip()
            key       = (t1, t2)
            key_base1 = (_strip_tones(t1), t2)    # t1 tanpa tone, t2 asli
            key_base2 = (t1, _strip_tones(t2))    # t1 asli, t2 tanpa tone

            merged_text = (MERGE_PAIRS.get(key)
                           or MERGE_PAIRS.get(key_base1)
                           or MERGE_PAIRS.get(key_base2))
            if merged_text:
                merged = {
                    "text":       merged_text,
                    "text_raw":   items[i].get("text_raw", t1) + "+" + items[i+1].get("text_raw", t2),
                    "x1":         min(items[i]["x1"], items[i+1]["x1"]),
                    "y1":         min(items[i]["y1"], items[i+1]["y1"]),
                    "x2":         max(items[i]["x2"], items[i+1]["x2"]),
                    "y2":         max(items[i]["y2"], items[i+1]["y2"]),
                    "confidence": min(items[i].get("confidence", 100),
                                      items[i+1].get("confidence", 100)),
                    "fixed": True, "merged": True,
                    "_changes": [f"merge: '{t1}'+'{t2}'→'{merged_text}'"],
                }
                result.append(merged)
                i += 2
                continue
        result.append(items[i])
        i += 1
    return result


def postprocess_ocr_json(ocr_data: Dict, qwen_api_key: str,
                          use_qwen: bool = True) -> Dict:
    """
    Postprocess hasil OCR:
    1. Filter hanzi, tanda baca, noise
    2. Fix tanda nada (rule-based)
    3. Merge fragmen
    4. Qwen koreksi untuk yang masih needs_check
    """
    detections = ocr_data.get("detections", [])
    img_w = ocr_data["img_w"]
    img_h = ocr_data["img_h"]

    candidates = []
    fix_log = []
    filter_log = []

    for det in detections:
        cls = classify_det(det)
        if cls == "hanzi":
            filter_log.append(f"HANZI: '{det['text'][:15]}'")
            continue
        if cls in ("empty", "other"):
            drop, reason = should_filter_det(det)
            if drop:
                filter_log.append(f"FILTER({reason}): '{det['text']}'")
            continue

        drop, reason = should_filter_det(det)
        if drop:
            filter_log.append(f"FILTER({reason}): '{det['text']}'")
            continue

        text = det["text"].strip()
        fixed, changes = fix_tone_marks(text)
        for c in changes:
            fix_log.append(c)

        candidates.append({
            "text":       fixed,
            "text_raw":   text,
            "x1":         det["x1"],
            "y1":         det["y1"],
            "x2":         det["x2"],
            "y2":         det["y2"],
            "confidence": det.get("confidence", 0),
            "fixed":      len(changes) > 0,
            "_changes":   changes,
        })

    candidates = merge_adjacent(candidates)

    needs_check_items = []
    for item in candidates:
        text = item["text"]
        if (not has_tone(text)
                and len(text) > 1
                and text.lower() not in {"sh", "zh", "ch", "ng"}):
            item["needs_check"] = True
            needs_check_items.append(item)
        else:
            item["needs_check"] = False

    if use_qwen and needs_check_items and qwen_api_key:
        raw_texts = [it["text"] for it in needs_check_items]
        log(f"    Qwen koreksi {len(raw_texts)} kata needs_check: {raw_texts}")
        corrected = qwen_correct_batch(raw_texts, qwen_api_key)
        for item, corr in zip(needs_check_items, corrected):
            if corr != item["text"]:
                fix_log.append(f"qwen: '{item['text']}'→'{corr}'")
                item["text"] = corr
                item["fixed"] = True
            item["needs_check"] = not has_tone(corr)

    pinyin_final = []
    for idx, item in enumerate(candidates):
        _ = item.pop("_changes", [])
        item["index"] = idx
        pinyin_final.append(item)

    if VERBOSE:
        for fl in filter_log:
            log(f"    [F] {fl}")
        for fl in fix_log:
            log(f"    [fix] {fl}")

    n_fixed   = sum(1 for p in pinyin_final if p["fixed"])
    n_merged  = sum(1 for p in pinyin_final if p.get("merged"))
    n_check   = sum(1 for p in pinyin_final if p["needs_check"])

    return {
        "file":             ocr_data["file"],
        "katern":           ocr_data.get("katern", ""),
        "img_w":            img_w,
        "img_h":            img_h,
        "model":            "tencent+postprocess+qwen",
        "n_pinyin":         len(pinyin_final),
        "n_fixed":          n_fixed,
        "n_merged":         n_merged,
        "n_perlu_cek":      n_check,
        "n_koordinat_null": 0,
        "pinyin":           pinyin_final,
    }

# ============================================================================
# STAGE 4 — MASKING PINYIN (fill putih)
# ============================================================================

def mask_pinyin_from_image(img_path: Path, pinyin_data: Dict,
                            out_path: Path) -> Tuple[bool, str]:
    """
    Hapus teks pinyin dari gambar dengan fill putih pada setiap box.
    Hanzi TIDAK tersentuh (box pinyin << box hanzi ukurannya).
    Return (ok, message)
    """
    img = cv2.imread(str(img_path))
    if img is None:
        return False, f"tidak bisa baca gambar: {img_path}"

    h, w = img.shape[:2]
    img_h = pinyin_data.get("img_h", h)
    img_w = pinyin_data.get("img_w", w)

    scale_x = w / img_w if img_w else 1.0
    scale_y = h / img_h if img_h else 1.0

    masked = img.copy()
    n_masked = 0

    for entry in pinyin_data.get("pinyin", []):
        x1 = entry.get("x1")
        y1 = entry.get("y1")
        x2 = entry.get("x2")
        y2 = entry.get("y2")

        if x1 is None or y1 is None or x2 is None or y2 is None:
            continue

        px1 = max(0, int(x1 * scale_x) - MASK_PAD)
        py1 = max(0, int(y1 * scale_y) - MASK_PAD)
        px2 = min(w - 1, int(x2 * scale_x) + MASK_PAD)
        py2 = min(h - 1, int(y2 * scale_y) + MASK_PAD)

        if px2 > px1 and py2 > py1:
            masked[py1:py2, px1:px2] = 255
            n_masked += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), masked, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    return True, f"masked {n_masked} box pinyin"

# ============================================================================
# STAGE 5 — FAILSAFE DIFF (verifikasi hanzi tidak hilang)
# ============================================================================

def count_hanzi_contours(img: np.ndarray) -> Tuple[int, float]:
    """
    Hitung kontur ukuran hanzi dalam gambar.
    FIX v2: Dilation dikurangi dari (5x5)x2 → (3x3)x1 agar karakter pinyin
    yang kecil tidak ikut merge dan dihitung sebagai "hanzi". Threshold area
    dinaikkan ke FAILSAFE_HANZI_MIN_AREA (2000px²) untuk keamanan tambahan.
    Return (jumlah_kontur, total_area)
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Dilation kecil: hanya menutup lubang dalam stroke karakter, tidak merge antar karakter
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    dilated = cv2.dilate(thresh, kernel, iterations=1)
    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hanzi = [(c, cv2.contourArea(c)) for c in contours
             if cv2.contourArea(c) >= FAILSAFE_HANZI_MIN_AREA]
    total_area = sum(a for _, a in hanzi)
    return len(hanzi), total_area


def failsafe_check(orig_path: Path, clean_path: Path,
                   pinyin_data: Dict, out_report: Path) -> Tuple[bool, str]:
    """
    Bandingkan jumlah dan area kontur hanzi antara gambar original dan clean.
    Jika kehilangan > FAILSAFE_LOSS_THRESHOLD → ERROR.
    Return (ok, status_message)
    """
    orig_img  = cv2.imread(str(orig_path))
    clean_img = cv2.imread(str(clean_path))
    if orig_img is None or clean_img is None:
        return False, "gambar tidak bisa dibaca"

    n_orig,  area_orig  = count_hanzi_contours(orig_img)
    n_clean, area_clean = count_hanzi_contours(clean_img)

    loss_count = max(0, n_orig - n_clean)
    loss_area  = max(0.0, area_orig - area_clean)
    loss_ratio = (loss_area / area_orig) if area_orig > 0 else 0.0

    ok = loss_ratio <= FAILSAFE_LOSS_THRESHOLD

    status = "OK" if ok else "ERROR"
    lines = [
        f"FAILSAFE REPORT: {orig_path.name}",
        f"  Status        : {status}",
        f"  Original      : {n_orig} kontur hanzi, area total = {area_orig:.0f}px²",
        f"  After masking : {n_clean} kontur hanzi, area total = {area_clean:.0f}px²",
        f"  Kehilangan    : {loss_count} kontur, {loss_area:.0f}px² ({loss_ratio*100:.1f}%)",
        f"  Threshold     : {FAILSAFE_LOSS_THRESHOLD*100:.0f}%",
        f"  Pinyin masked : {pinyin_data.get('n_pinyin', 0)} box",
        "=" * 55,
    ]

    if not ok:
        lines.append(f"  !! PERINGATAN: Kemungkinan hanzi terhapus!")
        lines.append(f"  !! Periksa manual: {clean_path}")

    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text("\n".join(lines), encoding="utf-8")

    msg = (f"{'OK' if ok else 'ERROR'}: loss={loss_ratio*100:.1f}% "
           f"({n_orig}→{n_clean} kontur)")
    return ok, msg

# ============================================================================
# STAGE 6 — VBA: INJECT PNG BERSIH KE CDR
# ============================================================================

def generate_vba_inject_png(katern_name: str,
                             png_clean_dir: Path,
                             out_bas: Path):
    """
    Generate VBA macro untuk import PNG bersih ke setiap page CDR.
    """
    png_files = sorted(png_clean_dir.glob("*.png"),
                       key=lambda p: int(re.sub(r"[^0-9]", "", p.stem) or "0"))
    if not png_files:
        log(f"  VBA PNG: tidak ada PNG di {png_clean_dir}", "WARN")
        return

    katern_num = re.sub(r"[^0-9]", "", katern_name)
    lines = [
        f"' Auto-generated oleh project15_pipeline.py",
        f"' Katern : {katern_name}",
        f"' Stage 6: Import PNG bersih (tanpa pinyin) ke CorelDraw",
        f"' CARA PAKAI: Buka CDR katern {katern_num}, jalankan Sub InjectCleanPNG()",
        "",
        "Sub InjectCleanPNG()",
        "    Dim doc As Document",
        "    Set doc = ActiveDocument",
        "    If doc Is Nothing Then",
        "        MsgBox \"Tidak ada dokumen aktif!\", vbCritical : Exit Sub",
        "    End If",
        "",
        "    Dim nOK As Long, nErr As Long",
        "    nOK = 0 : nErr = 0",
        "",
    ]

    for png in png_files:
        safe_path = str(png).replace("\\", "\\\\")
        stem_num  = re.sub(r"[^0-9]", "", png.stem) or "0"
        lines.extend([
            f"    ' Halaman {png.name}",
            f"    On Error Resume Next",
            f"    Dim shp_{stem_num} As Shape",
            f"    Set shp_{stem_num} = doc.ActivePage.Import(\"{safe_path}\")",
            f"    If shp_{stem_num} Is Nothing Then",
            f"        nErr = nErr + 1",
            f"    Else",
            f"        shp_{stem_num}.SetPosition 0, 0",
            f"        shp_{stem_num}.SetSize doc.ActivePage.SizeWidth, doc.ActivePage.SizeHeight",
            f"        nOK = nOK + 1",
            f"    End If",
            f"    On Error GoTo 0",
            "",
        ])

    lines.extend([
        f"    MsgBox \"Import PNG selesai!\" & vbCrLf & _",
        f"           \"Berhasil: \" & nOK & vbCrLf & _",
        f"           \"Gagal   : \" & nErr, vbInformation, \"InjectCleanPNG\"",
        "End Sub",
    ])

    out_bas.parent.mkdir(parents=True, exist_ok=True)
    out_bas.write_text("\n".join(lines), encoding="utf-8")
    log(f"  VBA PNG: {out_bas.name} ({len(png_files)} halaman)")

# ============================================================================
# STAGE 7 — VBA: INJECT TEKS PINYIN KE CDR
# ============================================================================

def px_to_cdr(cx_px: float, cy_px: float, img_w: int, img_h: int) -> Tuple[float, float]:
    x_mm = (cx_px / img_w) * PAGE_W_MM
    y_mm = Y_OFFSET_MM - (cy_px / img_h) * PAGE_H_MM
    return round(x_mm, 4), round(y_mm, 4)


def escape_vba(s: str) -> str:
    return s.replace('"', '""')


def generate_vba_inject_pinyin(katern_name: str,
                                pinyin_fixed_dir: Path,
                                out_bas: Path):
    """
    Generate VBA macro untuk inject teks pinyin ke CDR (1 Sub per halaman).
    """
    json_files = sorted(pinyin_fixed_dir.glob("*.json"),
                        key=lambda p: int(re.sub(r"[^0-9]", "", p.stem) or "0"))
    if not json_files:
        log(f"  VBA Pinyin: tidak ada JSON di {pinyin_fixed_dir}", "WARN")
        return

    katern_num = re.sub(r"[^0-9]", "", katern_name)
    header = [
        f"' Auto-generated oleh project15_pipeline.py",
        f"' Katern : {katern_name}",
        f"' Stage 7: Inject teks Pinyin baku ke CorelDraw",
        f"' Font   : {FONT_NAME} {FONT_SIZE}pt",
        "",
        "Dim nOK  As Long",
        "Dim nErr As Long",
        "",
        "' ================================================================",
        "' ENTRY POINT — jalankan Sub ini di CorelDraw",
        "' ================================================================",
        "Sub InjectPinyin()",
        "    Dim doc As Document",
        "    Set doc = ActiveDocument",
        "    If doc Is Nothing Then",
        "        MsgBox \"Tidak ada dokumen aktif!\", vbCritical : Exit Sub",
        "    End If",
        "",
        "    Dim origUnit As Integer",
        "    origUnit = ActiveDocument.Unit",
        "    ActiveDocument.Unit = 4  ' cdrMillimeter",
        "",
        "    nOK = 0 : nErr = 0",
        "",
    ]

    page_subs   = []
    page_blocks = []
    total_skip  = 0

    for jf in json_files:
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
        except Exception as e:
            log(f"  VBA: skip {jf.name}: {e}", "WARN")
            continue

        img_w = data.get("img_w", 0)
        img_h = data.get("img_h", 0)
        if img_w == 0 or img_h == 0:
            continue

        safe_stem = re.sub(r"[^a-zA-Z0-9]", "_", jf.stem)
        sub_name  = f"InjectPage_{safe_stem}"
        page_subs.append(sub_name)
        header.append(f"    Call {sub_name}()")

        blk = [
            "",
            "' ----------------------------------------------------------------",
            f"' {jf.name} | {img_w}x{img_h}px | {data.get('n_pinyin',0)} pinyin",
            "' ----------------------------------------------------------------",
            f"Sub {sub_name}()",
        ]

        for entry in data.get("pinyin", []):
            text = entry.get("text", "")
            x1, y1, x2, y2 = (entry.get(k) for k in ("x1", "y1", "x2", "y2"))
            if any(v is None for v in [x1, y1, x2, y2]):
                total_skip += 1
                blk.append(f"    ' [NULL] idx={entry.get('index','?')} \"{text}\"")
                continue
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0
            xmm, ymm = px_to_cdr(cx, cy, img_w, img_h)
            blk.append(
                f'    If AddPinyinText("{escape_vba(text)}", {xmm}, {ymm}) '
                f'Then nOK = nOK + 1 Else nErr = nErr + 1'
            )

        blk.append("End Sub")
        page_blocks.append("\n".join(blk))

    header.extend([
        "",
        "    ActiveDocument.Unit = origUnit",
        "",
        "    MsgBox \"Selesai!\" & vbCrLf & _",
        "           \"Berhasil : \" & nOK & vbCrLf & _",
        "           \"Gagal    : \" & nErr, vbInformation, \"InjectPinyin\"",
        "End Sub",
    ])

    helper = [
        "",
        "",
        "' ================================================================",
        "' HELPER",
        "' ================================================================",
        "Function AddPinyinText(sText As String, xMm As Double, yMm As Double) As Boolean",
        "    Dim shp As Shape",
        "    On Error GoTo ErrHandler",
        f'    Set shp = ActiveLayer.CreateArtisticText(xMm, yMm, sText, 0, 0, "{FONT_NAME}", {FONT_SIZE})',
        "    If shp Is Nothing Then AddPinyinText = False : Exit Function",
        "    shp.SetPosition xMm - shp.SizeWidth / 2, yMm",
        "    AddPinyinText = True",
        "    Exit Function",
        "ErrHandler:",
        "    AddPinyinText = False",
        "End Function",
    ]

    all_lines = header + page_blocks + helper
    out_bas.parent.mkdir(parents=True, exist_ok=True)
    out_bas.write_text("\n".join(all_lines), encoding="utf-8")
    log(f"  VBA Pinyin: {out_bas.name} ({len(page_subs)} halaman, skip_null={total_skip})")

# ============================================================================
# PIPELINE UTAMA — PROSES SATU HALAMAN
# ============================================================================

def process_page(img_path: Path,
                 katern_name: str,
                 out_root: Path,
                 secret_id: str,
                 secret_key: str,
                 qwen_api_key: str,
                 stages: Set[int],
                 resume: bool) -> Dict:
    """
    Proses satu file PNG melalui semua stage.
    Return ringkasan hasil per halaman.
    """
    stem = img_path.stem

    ocr_json_path    = out_root / DIR_OCR_JSON    / katern_name / f"{stem}.json"
    fixed_json_path  = out_root / DIR_PINYIN_FIXED / katern_name / f"{stem}.json"
    clean_png_path   = out_root / DIR_PNG_CLEAN   / katern_name / f"{stem}.png"
    report_path      = out_root / DIR_FAILSAFE    / katern_name / f"{stem}.txt"

    result = {
        "file":        img_path.name,
        "skipped":     False,
        "skip_reason": "",
        "n_pinyin":    0,
        "n_check":     0,
        "failsafe":    "—",
        "stages_done": [],
    }

    # ── STAGE 1: Deteksi ilustrasi ──────────────────────────────────────────
    if 1 in stages:
        is_illus, reason = is_illustration(img_path)
        if is_illus:
            result["skipped"] = True
            result["skip_reason"] = reason
            log(f"  [SKIP] {img_path.name}: {reason}")
            return result
        result["stages_done"].append(1)
        log(f"  [S1] {img_path.name}: {reason}")

    img_cv = cv2.imread(str(img_path))
    if img_cv is None:
        result["skipped"] = True
        result["skip_reason"] = "tidak bisa baca gambar"
        return result
    img_h_real, img_w_real = img_cv.shape[:2]

    # ── STAGE 2: Tencent OCR ────────────────────────────────────────────────
    ocr_data = None
    if 2 in stages:
        if resume and ocr_json_path.exists():
            log(f"  [S2] resume: pakai {ocr_json_path.name}")
            with open(ocr_json_path, encoding="utf-8") as f:
                ocr_data = json.load(f)
        else:
            if not secret_id or not secret_key:
                log(f"  [S2] SKIP: TENCENT_SECRET_ID/KEY tidak diset", "WARN")
            else:
                ocr_data = run_ocr_for_file(
                    img_path, ocr_json_path,
                    secret_id, secret_key,
                    img_w_real, img_h_real
                )
        if ocr_data:
            result["stages_done"].append(2)
    elif ocr_json_path.exists():
        with open(ocr_json_path, encoding="utf-8") as f:
            ocr_data = json.load(f)

    if not ocr_data:
        log(f"  [S2] tidak ada data OCR untuk {img_path.name}", "WARN")
        result["skip_reason"] = "tidak ada OCR data"
        return result

    # ── STAGE 3: Postprocess + Qwen ─────────────────────────────────────────
    pinyin_data = None
    if 3 in stages:
        if resume and fixed_json_path.exists():
            log(f"  [S3] resume: pakai {fixed_json_path.name}")
            with open(fixed_json_path, encoding="utf-8") as f:
                pinyin_data = json.load(f)
        else:
            pinyin_data = postprocess_ocr_json(
                ocr_data, qwen_api_key,
                use_qwen=bool(qwen_api_key)
            )
            fixed_json_path.parent.mkdir(parents=True, exist_ok=True)
            with open(fixed_json_path, "w", encoding="utf-8") as f:
                json.dump(pinyin_data, f, ensure_ascii=False, indent=2)

        if pinyin_data:
            result["stages_done"].append(3)
            result["n_pinyin"] = pinyin_data.get("n_pinyin", 0)
            result["n_check"]  = pinyin_data.get("n_perlu_cek", 0)
            log(f"  [S3] pinyin={result['n_pinyin']} fix={pinyin_data.get('n_fixed',0)} "
                f"check={result['n_check']}")
    elif fixed_json_path.exists():
        with open(fixed_json_path, encoding="utf-8") as f:
            pinyin_data = json.load(f)
        result["n_pinyin"] = pinyin_data.get("n_pinyin", 0)

    if not pinyin_data:
        log(f"  tidak ada pinyin_data untuk {img_path.name}", "WARN")
        return result

    # ── STAGE 4: Masking ─────────────────────────────────────────────────────
    if 4 in stages:
        if resume and clean_png_path.exists():
            log(f"  [S4] resume: pakai {clean_png_path.name}")
            result["stages_done"].append(4)
        else:
            ok, msg = mask_pinyin_from_image(img_path, pinyin_data, clean_png_path)
            if ok:
                result["stages_done"].append(4)
                log(f"  [S4] {msg}")
            else:
                log(f"  [S4] GAGAL: {msg}", "ERROR")

    # ── STAGE 5: Failsafe ────────────────────────────────────────────────────
    if 5 in stages and clean_png_path.exists():
        ok, msg = failsafe_check(img_path, clean_png_path, pinyin_data, report_path)
        result["stages_done"].append(5)
        result["failsafe"] = msg
        if not ok:
            log(f"  [S5] !! FAILSAFE ERROR: {msg}", "ERROR")
        else:
            log(f"  [S5] {msg}")

    return result

# ============================================================================
# PIPELINE UTAMA — PROSES SATU KATERN
# ============================================================================

def process_katern(katern_dir: Path,
                   out_root: Path,
                   secret_id: str,
                   secret_key: str,
                   qwen_api_key: str,
                   stages: Set[int],
                   resume: bool,
                   test_mode: bool) -> Dict:
    """Proses semua PNG dalam satu katern."""
    katern_name = katern_dir.name
    log_section(f"KATERN: {katern_name}")
    setup_log(katern_name)

    png_files = sorted(
        katern_dir.glob("*.png"),
        key=lambda p: int(re.sub(r"[^0-9]", "", p.stem) or "0")
    )
    if not png_files:
        log(f"  Tidak ada PNG di {katern_dir}", "WARN")
        return {"katern": katern_name, "pages": []}

    if test_mode:
        png_files = png_files[:1]
        log(f"  [TEST MODE] hanya proses 1 file: {png_files[0].name}")

    log(f"  {len(png_files)} halaman ditemukan")

    page_results = []
    for img_path in png_files:
        res = process_page(
            img_path, katern_name, out_root,
            secret_id, secret_key, qwen_api_key,
            stages, resume
        )
        page_results.append(res)

    # ── Stage 6: VBA inject PNG ──────────────────────────────────────────────
    if 6 in stages:
        clean_dir = out_root / DIR_PNG_CLEAN / katern_name
        bas_num   = re.sub(r"[^0-9]", "", katern_name)
        out_bas   = out_root / DIR_VBA_PNG / katern_name / f"inject_png_katern{bas_num}.bas"
        generate_vba_inject_png(katern_name, clean_dir, out_bas)

    # ── Stage 7: VBA inject pinyin ───────────────────────────────────────────
    if 7 in stages:
        fixed_dir = out_root / DIR_PINYIN_FIXED / katern_name
        bas_num   = re.sub(r"[^0-9]", "", katern_name)
        out_bas   = out_root / DIR_VBA_PINYIN / katern_name / f"inject_pinyin_katern{bas_num}.bas"
        generate_vba_inject_pinyin(katern_name, fixed_dir, out_bas)

    n_ok      = sum(1 for r in page_results if not r["skipped"] and not r.get("skip_reason"))
    n_skip    = sum(1 for r in page_results if r["skipped"])
    n_check   = sum(r.get("n_check", 0) for r in page_results)
    n_pinyin  = sum(r.get("n_pinyin", 0) for r in page_results)
    n_fail    = sum(1 for r in page_results if "ERROR" in r.get("failsafe", ""))

    log(f"\n  RINGKASAN {katern_name}:")
    log(f"    Halaman: {len(page_results)} | Proses: {n_ok} | Skip: {n_skip}")
    log(f"    Pinyin total: {n_pinyin} | Perlu cek: {n_check}")
    if n_fail:
        log(f"    !! FAILSAFE ERROR: {n_fail} halaman — periksa manual!", "ERROR")

    return {
        "katern":             katern_name,
        "n_pages":            len(page_results),
        "n_ok":               n_ok,
        "n_skip":             n_skip,
        "n_pinyin":           n_pinyin,
        "n_check":            n_check,
        "n_failsafe_error":   n_fail,
        "pages":              page_results,
    }

# ============================================================================
# MAIN
# ============================================================================

def main():
    global VERBOSE

    parser = argparse.ArgumentParser(
        description="PROJECT-15 Pipeline Terpadu: OCR → Postprocess → Masking → VBA CDR"
    )
    parser.add_argument("--katern", default=None,
                        help="Nama katern, e.g. 'KATERN 6'. Default: semua.")
    parser.add_argument("--stage", nargs="+", type=int,
                        default=[1, 2, 3, 4, 5, 6, 7],
                        help="Stage yang dijalankan (1-7). Default: semua.")
    parser.add_argument("--resume", action="store_true",
                        help="Skip file yang sudah ada output-nya.")
    parser.add_argument("--test", action="store_true",
                        help="Test mode: hanya 1 file pertama per katern.")
    parser.add_argument("--verbose", action="store_true",
                        help="Tampilkan detail filter dan fix.")
    parser.add_argument("--input_root", default=str(Path(BASE_DIR) / INPUT_ROOT),
                        help="Root folder DESKEW.")
    parser.add_argument("--out_root", default=str(Path(BASE_DIR) / OUT_ROOT),
                        help="Root folder output.")
    parser.add_argument("--qwen_url", default=None,
                        help=(
                            "Override base URL Qwen/DashScope. "
                            "Contoh MaaS: https://ws-xxx.ap-southeast-1.maas.aliyuncs.com/api/openai/v1 "
                            "Contoh publik: https://dashscope.aliyuncs.com/compatible-mode/v1"
                        ))
    parser.add_argument("--qwen_key", default=None,
                        help="Override DASHSCOPE_API_KEY langsung dari CLI (tanpa perlu env var).")
    args = parser.parse_args()

    VERBOSE = args.verbose
    stages  = set(args.stage)

    # Kredensial — CLI argument menang atas env var
    global DASHSCOPE_BASE_URL
    secret_id    = os.environ.get("TENCENT_SECRET_ID", "")
    secret_key   = os.environ.get("TENCENT_SECRET_KEY", "")
    qwen_api_key = args.qwen_key or os.environ.get("DASHSCOPE_API_KEY", "")

    if args.qwen_url:
        DASHSCOPE_BASE_URL = args.qwen_url.rstrip("/")

    if 2 in stages and (not secret_id or not secret_key):
        print("PERINGATAN: TENCENT_SECRET_ID / TENCENT_SECRET_KEY tidak diset.")
        print("  Stage 2 (OCR) akan dilewati kecuali JSON sudah ada.")

    if 3 in stages and not qwen_api_key:
        print("PERINGATAN: DASHSCOPE_API_KEY tidak diset.")
        print("  Stage 3 akan jalan tanpa Qwen (hanya rule-based).")

    print(f"INFO: Qwen endpoint → {DASHSCOPE_BASE_URL}")

    in_root  = Path(args.input_root)
    out_root = Path(args.out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    if not in_root.exists():
        print(f"ERROR: folder input tidak ada: {in_root}")
        sys.exit(1)

    if args.katern:
        katern_dirs = [in_root / args.katern]
        if not katern_dirs[0].exists():
            print(f"ERROR: {katern_dirs[0]} tidak ditemukan")
            sys.exit(1)
    else:
        katern_dirs = sorted(
            [d for d in in_root.iterdir() if d.is_dir() and d.name.upper().startswith("KATERN")],
            key=lambda d: int(re.sub(r"[^0-9]", "", d.name) or "0")
        )

    if not katern_dirs:
        print(f"Tidak ada folder KATERN di: {in_root}")
        sys.exit(1)

    print(f"\n{'='*65}")
    print(f"PROJECT-15 PIPELINE TERPADU")
    print(f"Input : {in_root}")
    print(f"Output: {out_root}")
    print(f"Stage : {sorted(stages)}")
    print(f"Katern: {len(katern_dirs)} folder")
    print(f"{'='*65}\n")

    all_results = []
    for kdir in katern_dirs:
        res = process_katern(
            kdir, out_root,
            secret_id, secret_key, qwen_api_key,
            stages, args.resume, args.test
        )
        all_results.append(res)

    # ── RINGKASAN AKHIR ──────────────────────────────────────────────────────
    print(f"\n{'='*65}")
    print("RINGKASAN AKHIR")
    print(f"{'='*65}")
    print(f"  {'KATERN':<18} {'HALAMAN':>8} {'PINYIN':>8} {'CEK':>5} {'FAILSAFE ERR':>12}")
    print(f"  {'-'*18} {'-'*8} {'-'*8} {'-'*5} {'-'*12}")

    grand_pages    = 0
    grand_pinyin   = 0
    grand_check    = 0
    grand_failsafe = 0

    for r in all_results:
        print(f"  {r['katern']:<18} {r.get('n_pages',0):>8} "
              f"{r.get('n_pinyin',0):>8} {r.get('n_check',0):>5} "
              f"{r.get('n_failsafe_error',0):>12}")
        grand_pages    += r.get("n_pages", 0)
        grand_pinyin   += r.get("n_pinyin", 0)
        grand_check    += r.get("n_check", 0)
        grand_failsafe += r.get("n_failsafe_error", 0)

    print(f"  {'='*18} {'='*8} {'='*8} {'='*5} {'='*12}")
    print(f"  {'TOTAL':<18} {grand_pages:>8} {grand_pinyin:>8} {grand_check:>5} {grand_failsafe:>12}")
    print(f"\n  Output: {out_root}")

    if grand_failsafe > 0:
        print(f"\n  !! {grand_failsafe} halaman FAILSAFE ERROR — periksa laporan di:")
        print(f"     {out_root / DIR_FAILSAFE}")

    if grand_check > 0:
        print(f"\n  {grand_check} kata pinyin masih perlu cek manual.")
        print(f"  Buka JSON di {out_root / DIR_PINYIN_FIXED}")
        print(f"  Tambahkan ke FULL_WORD_FIXES jika sudah tahu nilai benar.")

    print(f"\n  Cara pakai VBA di CorelDraw:")
    print(f"  Stage 6 (PNG bersih): Tools → Macros → Import → inject_png_katernXXX.bas → Sub InjectCleanPNG()")
    print(f"  Stage 7 (Pinyin)    : Tools → Macros → Import → inject_pinyin_katernXXX.bas → Sub InjectPinyin()")
    print(f"{'='*65}\n")


if __name__ == "__main__":
    main()
