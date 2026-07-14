r"""
qwen_mask.py — Masking Hanzi/Pinyin menggunakan Qwen VL OCR (4 worker paralel).

INPUT  : D:\PROJECT-15\OUTPUT\DESKEW\KATERN X\*.png
OUTPUT : D:\PROJECT-15\OUTPUT\QWEN_MASK\KATERN X\*_MASK.png

Warna mask:
  BIRU   (255,   0,   0) — Hanzi + tanda baca (DILINDUNGI)
  MERAH  (  0,   0, 255) — Pinyin
  PUTIH  (255, 255, 255) — Background

ENV VARS:
  DASHSCOPE_API_KEY   — API key Alibaba DashScope
  DASHSCOPE_API_HOST  — host endpoint custom, mis:
                        ws-4ljejcvn8v9wvmny.ap-southeast-1.maas.aliyuncs.com

Cara pakai:
  python qwen_mask.py                        # semua folder KATERN (4 worker)
  python qwen_mask.py --resume               # skip yang sudah ada
  python qwen_mask.py --from-katern 4        # mulai Katern 4
  python qwen_mask.py "KATERN 6" "KATERN 7"  # folder spesifik
  python qwen_mask.py --workers 8            # ganti jumlah worker

Persyaratan:
  pip install opencv-python numpy openai
"""

from __future__ import annotations

import os
import re
import sys
import json
import base64
import datetime
import argparse
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Dict, Tuple, Optional

import cv2
import numpy as np

try:
    from openai import OpenAI
except ImportError:
    print("[ERROR] Paket 'openai' belum terinstall. Jalankan: pip install openai")
    sys.exit(1)

# ── Jalur input / output ───────────────────────────────────────────────────────

ROOT_DIR   = r"D:\PROJECT-15\OUTPUT"
DESKEW_DIR = os.path.join(ROOT_DIR, "DESKEW")
OUT_DIR    = os.path.join(ROOT_DIR, "QWEN_MASK")
LOG_DIR    = os.path.join(ROOT_DIR, "LOGS")
LOG_FILE   = os.path.join(LOG_DIR, "qwen_mask.log")

IMG_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}

# ── Warna mask (BGR) ───────────────────────────────────────────────────────────

COLOR_BG     = (255, 255, 255)   # putih  — background
COLOR_HANZI  = (255,   0,   0)   # biru   — Hanzi / tanda baca
COLOR_PINYIN = (  0,   0, 255)   # merah  — Pinyin

PNG_COMPRESSION = 6

# ── Parameter deteksi ink ──────────────────────────────────────────────────────

INK_ADAPTIVE_BLOCK   = 31
INK_ADAPTIVE_C       = 15
INK_MIN_AREA         = 4
HANZI_PAD_PX         = 10
PINYIN_PAD_PX        = 45
PROTECT_DILATE_PX    = 2
CC_THRESHOLD         = 0.10
YELLOW_MIN_RATIO     = 0.001
DEFAULT_MIN_HANZI_PX = 40

CIRCLE_MIN_PX   = 10
CIRCLE_MAX_PX   = 80
CIRCLE_FILL_MIN = 0.08
CIRCLE_FILL_MAX = 0.58

DEFAULT_WORKERS = 4

# ── API ────────────────────────────────────────────────────────────────────────

# Model utama → fallback secara berurutan jika gagal/error
QWEN_MODELS     = [
    "qwen-vl-max",       # paling canggih
    "qwen3-vl-plus",     # fallback 1
    "qwen-vl-plus",      # fallback 2
    "qwen-vl-ocr",       # fallback 3 (OCR khusus)
]
API_MAX_RETRIES = 3
API_RETRY_DELAY = 5
API_TIMEOUT     = 60

QWEN_PROMPT = """Analisis gambar halaman buku teks Mandarin-Pinyin ini.
Identifikasi SEMUA elemen teks dan kembalikan dalam format JSON berikut:

{
  "elements": [
    {"type": "hanzi",  "x1": <int>, "y1": <int>, "x2": <int>, "y2": <int>},
    {"type": "pinyin", "x1": <int>, "y1": <int>, "x2": <int>, "y2": <int>}
  ]
}

Aturan:
- type "hanzi"  → karakter Mandarin, tanda baca Mandarin, simbol lingkaran
- type "pinyin" → romanisasi Pinyin, angka nada, tanda baca Latin
- x1,y1 = sudut kiri atas bounding box (pixel koordinat gambar asli)
- x2,y2 = sudut kanan bawah bounding box (pixel koordinat gambar asli)
- Kembalikan HANYA JSON murni, tanpa teks tambahan"""


# ── Logger (thread-safe) ───────────────────────────────────────────────────────

_log_lock = threading.Lock()

def log(msg: str) -> None:
    ts   = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    with _log_lock:
        try:
            print(line)
        except UnicodeEncodeError:
            print(line.encode("ascii", "replace").decode("ascii"))
        Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")


# ── Utilitas ───────────────────────────────────────────────────────────────────

def list_images(folder: str) -> List[str]:
    if not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder)
                  if os.path.splitext(f)[1].lower() in IMG_EXT)


def find_katern_folders(base: str) -> List[str]:
    if not os.path.isdir(base):
        return []
    pat = re.compile(r"^KATERN\s+\d+$", re.IGNORECASE)
    return sorted(
        f for f in os.listdir(base)
        if os.path.isdir(os.path.join(base, f)) and pat.match(f)
    )


def katern_num(name: str) -> int:
    m = re.search(r"\d+", name)
    return int(m.group()) if m else 0


# ── API ────────────────────────────────────────────────────────────────────────

def build_client() -> OpenAI:
    """Buat satu klien OpenAI (thread-safe, bisa dipakai banyak thread)."""
    api_key  = os.environ.get("DASHSCOPE_API_KEY", "")
    api_host = os.environ.get("DASHSCOPE_API_HOST", "").strip()

    if not api_key:
        log("[ERROR] DASHSCOPE_API_KEY tidak ditemukan di environment variable")
        sys.exit(1)

    base_url = (
        f"https://{api_host}/compatible-mode/v1"
        if api_host
        else "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    )
    log(f"[API] endpoint : {base_url}")
    log(f"[API] models   : {' → '.join(QWEN_MODELS)}")
    return OpenAI(api_key=api_key, base_url=base_url, timeout=API_TIMEOUT)


def call_qwen_ocr(client: OpenAI, img_path: str) -> List[Dict]:
    ext  = os.path.splitext(img_path)[1].lower().lstrip(".")
    mime = "image/png" if ext in ("png", "") else f"image/{ext}"
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    fname = os.path.basename(img_path)

    for model in QWEN_MODELS:
        for attempt in range(1, API_MAX_RETRIES + 1):
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image_url",
                             "image_url": {"url": f"data:{mime};base64,{b64}"}},
                            {"type": "text", "text": QWEN_PROMPT},
                        ],
                    }],
                    max_tokens=4096,
                )
                elements = _parse_elements(resp.choices[0].message.content or "")
                if model != QWEN_MODELS[0]:
                    log(f"    [i] Berhasil dengan fallback model: {model}")
                return elements
            except Exception as exc:
                log(f"    [!] [{model}] percobaan {attempt}/{API_MAX_RETRIES} [{fname}]: {exc}")
                if attempt < API_MAX_RETRIES:
                    time.sleep(API_RETRY_DELAY)
        log(f"    [!] Model {model} gagal semua → coba model berikutnya")

    log(f"    [!] Semua model gagal → size fallback [{fname}]")
    return []


def _parse_elements(raw: str) -> List[Dict]:
    m    = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    text = m.group(1) if m else raw
    m2   = re.search(r"\{[\s\S]*\}", text)
    if not m2:
        return []
    try:
        data = json.loads(m2.group())
    except json.JSONDecodeError:
        return []
    valid = []
    for e in data.get("elements", []):
        if (isinstance(e.get("type"), str)
                and e["type"] in ("hanzi", "pinyin")
                and all(isinstance(e.get(k), (int, float))
                        for k in ("x1", "y1", "x2", "y2"))):
            valid.append({
                "type": e["type"],
                "x1": int(e["x1"]), "y1": int(e["y1"]),
                "x2": int(e["x2"]), "y2": int(e["y2"]),
            })
    return valid


# ── Masking ────────────────────────────────────────────────────────────────────

def _is_buddhist_circle(h: int, w: int, area: int) -> bool:
    if not (CIRCLE_MIN_PX <= h <= CIRCLE_MAX_PX):
        return False
    if not (CIRCLE_MIN_PX <= w <= CIRCLE_MAX_PX):
        return False
    aspect = w / h if h > 0 else 0
    if not (0.60 <= aspect <= 1.60):
        return False
    fill = area / (h * w) if (h * w) > 0 else 1.0
    return CIRCLE_FILL_MIN <= fill <= CIRCLE_FILL_MAX


def extract_ink(img: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ink  = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        INK_ADAPTIVE_BLOCK, INK_ADAPTIVE_C,
    )
    if INK_MIN_AREA > 0:
        n, lbl, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
        keep = np.zeros_like(ink)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] >= INK_MIN_AREA:
                keep[lbl == i] = 255
        ink = keep
    return ink


def _cc_voting(ink: np.ndarray,
               hanzi_region: np.ndarray,
               pinyin_region: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    h, w = ink.shape
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    pinyin_mask = np.zeros((h, w), dtype=np.uint8)
    hanzi_mask  = np.zeros((h, w), dtype=np.uint8)
    n_circles   = 0

    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < 1:
            continue
        cc_x = int(stats[i, cv2.CC_STAT_LEFT])
        cc_y = int(stats[i, cv2.CC_STAT_TOP])
        cc_w = int(stats[i, cv2.CC_STAT_WIDTH])
        cc_h = int(stats[i, cv2.CC_STAT_HEIGHT])

        if _is_buddhist_circle(cc_h, cc_w, area):
            hanzi_mask[lbl == i] = 255
            n_circles += 1
            continue

        comp_mask = lbl[cc_y:cc_y+cc_h, cc_x:cc_x+cc_w] == i
        px_hanzi  = int(np.count_nonzero(
            comp_mask & (hanzi_region[cc_y:cc_y+cc_h, cc_x:cc_x+cc_w] > 0)))
        px_pinyin = int(np.count_nonzero(
            comp_mask & (pinyin_region[cc_y:cc_y+cc_h, cc_x:cc_x+cc_w] > 0)))
        r_hanzi   = px_hanzi  / area
        r_pinyin  = px_pinyin / area

        if r_pinyin > CC_THRESHOLD and r_pinyin >= r_hanzi:
            pinyin_mask[lbl == i] = 255
        elif r_hanzi > CC_THRESHOLD:
            hanzi_mask[lbl == i] = 255
        else:
            (hanzi_mask if cc_h >= DEFAULT_MIN_HANZI_PX else pinyin_mask)[lbl == i] = 255

    return pinyin_mask, hanzi_mask


def _size_based(ink: np.ndarray,
                min_hanzi_px: int = DEFAULT_MIN_HANZI_PX) -> Tuple[np.ndarray, np.ndarray]:
    h, w   = ink.shape
    joined = cv2.dilate(ink, np.ones((3, 3), np.uint8), iterations=1)
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    pinyin_mask = np.zeros((h, w), dtype=np.uint8)
    hanzi_mask  = np.zeros((h, w), dtype=np.uint8)

    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < INK_MIN_AREA:
            continue
        cc_h = int(stats[i, cv2.CC_STAT_HEIGHT])
        cc_w = int(stats[i, cv2.CC_STAT_WIDTH])
        if _is_buddhist_circle(cc_h, cc_w, area) or cc_h >= min_hanzi_px:
            hanzi_mask[lbl == i] = 255
        else:
            pinyin_mask[lbl == i] = 255

    return (cv2.bitwise_and(pinyin_mask, ink),
            cv2.bitwise_and(hanzi_mask,  ink))


def build_mask(img: np.ndarray, elements: List[Dict],
               min_hanzi_px: int = DEFAULT_MIN_HANZI_PX) -> Tuple[np.ndarray, str]:
    h, w  = img.shape[:2]
    mask  = np.full((h, w, 3), COLOR_BG, dtype=np.uint8)
    ink   = extract_ink(img)
    total = int(np.count_nonzero(ink))

    hanzi_elems  = [e for e in elements if e["type"] == "hanzi"]
    pinyin_elems = [e for e in elements if e["type"] == "pinyin"]
    use_cc       = bool(hanzi_elems or pinyin_elems)

    if use_cc:
        hanzi_region  = np.zeros((h, w), dtype=np.uint8)
        pinyin_region = np.zeros((h, w), dtype=np.uint8)

        for e in hanzi_elems:
            cv2.rectangle(hanzi_region,
                          (max(0, e["x1"] - HANZI_PAD_PX),
                           max(0, e["y1"] - HANZI_PAD_PX)),
                          (min(w-1, e["x2"] + HANZI_PAD_PX),
                           min(h-1, e["y2"] + HANZI_PAD_PX)), 255, -1)

        for e in pinyin_elems:
            cv2.rectangle(pinyin_region,
                          (max(0, e["x1"] - PINYIN_PAD_PX),
                           max(0, e["y1"] - PINYIN_PAD_PX)),
                          (min(w-1, e["x2"] + PINYIN_PAD_PX),
                           min(h-1, e["y2"] + PINYIN_PAD_PX)), 255, -1)

        pinyin_mask, hanzi_mask = _cc_voting(ink, hanzi_region, pinyin_region)

        py_ratio = int(np.count_nonzero(pinyin_mask)) / total if total else 0
        if py_ratio < YELLOW_MIN_RATIO:
            use_cc = False

    if not use_cc:
        pinyin_mask, hanzi_mask = _size_based(ink, min_hanzi_px)
        mode = "size_fallback"
    else:
        mode = "cc_voting"

    if PROTECT_DILATE_PX > 0:
        k = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (2 * PROTECT_DILATE_PX + 1, 2 * PROTECT_DILATE_PX + 1),
        )
        hanzi_mask = cv2.dilate(hanzi_mask, k)
        hanzi_mask = cv2.bitwise_and(hanzi_mask, cv2.bitwise_not(pinyin_mask))

    mask[pinyin_mask > 0] = COLOR_PINYIN
    mask[hanzi_mask  > 0] = COLOR_HANZI
    return mask, mode


# ── Proses satu gambar (dijalankan di thread) ──────────────────────────────────

def process_one(
    idx: int,
    total: int,
    fname: str,
    deskew_in: str,
    mask_out: str,
    client: Optional[OpenAI],
    resume: bool,
    min_hanzi_px: int,
) -> str:
    """
    Proses satu gambar. Return string status: "ok" | "skip" | "err".
    Semua operasi ini aman dijalankan paralel (tidak ada state bersama selain log).
    """
    stem      = os.path.splitext(fname)[0]
    img_path  = os.path.join(deskew_in, fname)
    mask_path = os.path.join(mask_out,  stem + "_MASK.png")
    tag       = f"[{idx}/{total}]"

    if resume and os.path.exists(mask_path):
        log(f"  {tag} SKIP: {fname}")
        return "skip"

    img = cv2.imread(img_path)
    if img is None:
        log(f"  {tag} [!] Gagal baca: {fname}")
        return "err"

    h_in, w_in = img.shape[:2]

    elements: List[Dict] = []
    if client is not None:
        log(f"  {tag} API → {fname}")
        elements = call_qwen_ocr(client, img_path)
        n_h = sum(1 for e in elements if e["type"] == "hanzi")
        n_p = sum(1 for e in elements if e["type"] == "pinyin")
        log(f"  {tag} → {len(elements)} elemen ({n_h} hanzi, {n_p} pinyin)")
    else:
        log(f"  {tag} size fallback: {fname}")

    mask, mode = build_mask(img, elements, min_hanzi_px)

    if mask.shape[:2] != (h_in, w_in):
        mask = cv2.resize(mask, (w_in, h_in), interpolation=cv2.INTER_NEAREST)

    cv2.imwrite(mask_path, mask, [cv2.IMWRITE_PNG_COMPRESSION, PNG_COMPRESSION])

    px_h = int(np.count_nonzero(np.all(mask == np.array(COLOR_HANZI),  axis=2)))
    px_p = int(np.count_nonzero(np.all(mask == np.array(COLOR_PINYIN), axis=2)))
    log(f"  {tag} {fname}: {mode} | biru={px_h}px merah={px_p}px")
    return "ok"


# ── Proses satu folder (paralel) ───────────────────────────────────────────────

def process_folder(
    folder_name: str,
    client: Optional[OpenAI],
    resume: bool,
    min_hanzi_px: int,
    workers: int,
) -> Tuple[int, int, int]:
    deskew_in = os.path.join(DESKEW_DIR, folder_name)
    mask_out  = os.path.join(OUT_DIR,    folder_name)

    if not os.path.isdir(deskew_in):
        log(f"  [{folder_name}] Folder tidak ditemukan: {deskew_in}")
        return 0, 0, 1

    Path(mask_out).mkdir(parents=True, exist_ok=True)

    images = list_images(deskew_in)
    if not images:
        log(f"  [{folder_name}] Tidak ada gambar")
        return 0, 0, 0

    log(f"\n[{folder_name}] {len(images)} gambar | {workers} worker | in: {deskew_in}")

    ok = skip = err = 0

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                process_one,
                idx, len(images), fname,
                deskew_in, mask_out,
                client, resume, min_hanzi_px,
            ): fname
            for idx, fname in enumerate(images, 1)
        }
        for future in as_completed(futures):
            fname = futures[future]
            try:
                result = future.result()
            except Exception as exc:
                log(f"  [!] Exception [{fname}]: {exc}")
                result = "err"
            if result == "ok":
                ok   += 1
            elif result == "skip":
                skip += 1
            else:
                err  += 1

    log(f"  [{folder_name}] OK:{ok}  SKIP:{skip}  ERR:{err}")
    return ok, skip, err


# ── Argparse ───────────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(
        description="Qwen VL OCR → Mask Hanzi/Pinyin (paralel)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("folders", nargs="*",
                   help="Nama folder spesifik. Kosong = semua KATERN.")
    p.add_argument("--resume", action="store_true",
                   help="Skip gambar yang sudah ada file MASK-nya.")
    p.add_argument("--from-katern", type=int, default=0, metavar="N",
                   help="Mulai dari Katern N.")
    p.add_argument("--no-api", action="store_true",
                   help="Tanpa API, pakai klasifikasi ukuran karakter saja.")
    p.add_argument("--workers", type=int, default=DEFAULT_WORKERS,
                   help=f"Jumlah worker paralel. Default={DEFAULT_WORKERS}")
    p.add_argument("--min-hanzi-px", type=int, default=DEFAULT_MIN_HANZI_PX,
                   help=f"Tinggi min px → Hanzi (size fallback). Default={DEFAULT_MIN_HANZI_PX}")
    return p.parse_args()


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    if args.folders:
        folders = args.folders
    else:
        all_kf = find_katern_folders(DESKEW_DIR)
        folders = (
            [f for f in all_kf if katern_num(f) >= args.from_katern]
            if args.from_katern > 0
            else all_kf
        )

    if not folders:
        log(f"[ERROR] Tidak ada folder KATERN di: {DESKEW_DIR}")
        sys.exit(1)

    client = None if args.no_api else build_client()

    log("=" * 65)
    log("QWEN MASK — Masking Hanzi/Pinyin")
    log(f"Input   : {DESKEW_DIR}")
    log(f"Output  : {OUT_DIR}")
    log(f"Warna   : Hanzi=BIRU  Pinyin=MERAH  BG=PUTIH")
    log(f"Workers : {args.workers}  |  Resume: {args.resume}  |  No-API: {args.no_api}")
    log(f"Folders : {folders}")
    log("=" * 65)

    total_ok = total_skip = total_err = 0
    for kf in folders:
        ok, skip, err = process_folder(
            kf, client, args.resume, args.min_hanzi_px, args.workers
        )
        total_ok   += ok
        total_skip += skip
        total_err  += err

    log("\n" + "=" * 65)
    log(f"SELESAI  OK:{total_ok}  SKIP:{total_skip}  ERR:{total_err}")
    log("=" * 65)


if __name__ == "__main__":
    main()
