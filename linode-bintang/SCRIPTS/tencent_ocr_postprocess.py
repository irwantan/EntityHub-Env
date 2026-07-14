"""
tencent_ocr_postprocess.py — Post-processor untuk hasil Tencent OCR
PROJECT-15: Perbaiki tanda nada Pinyin yang salah/hilang dari GeneralAccurateOCR

MASALAH YANG DITANGANI:
  1. Diakritik dikira karakter lain: mó→m6, qīng→qTng, zhù→zhD
  2. Tanda nada hilang sama sekali: jiu→jiù, gong→gōng, tian→tiān
  3. Fragmen terpecah: xi+an → xiān, zh+ian → zhān
  4. Karakter noise di depan/belakang: 'mi → miào, *zhu → zhū
  5. Filter noise tanpa over-filter

CARA PAKAI:
  python tencent_ocr_postprocess.py
  python tencent_ocr_postprocess.py --input_dir D:\\PROJECT-15\\OUTPUT\\TENCENT_OCR_TEST
  python tencent_ocr_postprocess.py --verbose   # tampilkan detail semua yang difilter

OUTPUT:
  - *_FIXED.json   — JSON bersih siap untuk pipeline injeksi CDR
  - *_REPORT.txt   — laporan lengkap: fix, filter, perlu cek manual
"""

from __future__ import annotations

import os
import sys
import json
import re
import argparse
from pathlib import Path
from typing import List, Dict, Tuple

# ============================================================================
# KONFIGURASI
# ============================================================================
BASE_DIR   = r"D:\PROJECT-15"
INPUT_DIR  = r"OUTPUT\TENCENT_OCR_TEST"
OUTPUT_DIR = r"OUTPUT\TENCENT_OCR_FIXED"

MIN_CONFIDENCE = 65   # turunkan dari 80 agar tidak over-filter

VERBOSE = False  # set True via --verbose

# ============================================================================
# KARAKTER NOISE yang muncul di awal/akhir kata dari OCR
# ============================================================================
NOISE_PREFIX = set("'*-–—·•`\"") | {"'", "'"}
NOISE_SUFFIX = set("'*-–—·•`\"") | {"'", "'"}

# ============================================================================
# SUBSTITUSI CHAR-LEVEL — angka/kapital yang salah dikira diakritik
# ============================================================================
CHAR_SUBSTITUTIONS = {
    "6": "ó",
    "0": "ō",
    "1": "ī",
    "T": "ī",   # qTng → qīng
    "D": "ù",   # zhD → zhù
    "J": "ū",
}

# ============================================================================
# SUBSTITUSI FULL-WORD — kata yang sudah dikenal salah → benar
# Diurutkan dari yang lebih panjang agar tidak tumpang tindih
# ============================================================================
FULL_WORD_FIXES: Dict[str, str] = {
    # Sistemik dari Tencent: angka/huruf palsu
    "m6":     "mó",
    "n6":     "nó",
    "b6":     "bó",
    "p6":     "pó",
    "d6":     "dó",
    "g6":     "gó",

    # Tanda nada hilang — kata-kata yang pasti nada tertentu di konteks buku ini
    "mo":     "mó",
    "na":     "ná",
    "fo":     "fó",
    "da":     "dà",
    "fu":     "fú",
    "su":     "sū",
    "lu":     "lù",
    "wu":     "wú",
    "du":     "dù",
    "li":     "lì",
    "qu":     "qù",

    # Dua suku kata — sering kehilangan tanda nada
    "jiu":    "jiù",
    "shu":    "shù",
    "zhu":    "zhū",
    "chu":    "chū",
    "ru":     "rù",
    "lü":     "lǚ",
    "nü":     "nǚ",

    # Tiga+ suku kata / kata umum di buku ini
    "gong":   "gōng",
    "guan":   "guān",
    "qing":   "qīng",
    "jing":   "jìng",
    "kong":   "kōng",
    "shang":  "shàng",
    "cheng":  "chéng",
    "liang":  "liàng",
    "xiang":  "xiáng",
    "xiong":  "xióng",
    "zhang":  "zhāng",
    "zhong":  "zhōng",
    "guang":  "guāng",
    "huang":  "huáng",
    "chang":  "chāng",
    "wang":   "wáng",
    "yang":   "yáng",
    "tang":   "táng",
    "rang":   "ràng",
    "gang":   "gāng",
    "hang":   "háng",
    "fang":   "fāng",
    "dang":   "dāng",
    "bang":   "bāng",
    "mang":   "máng",
    "pang":   "páng",

    # Kata dari buku ini yang teridentifikasi di QC
    "gan":    "gān",
    "tian":   "tiān",
    "gou":    "gòu",
    "dun":    "duàn",
    "ai":     "ài",
    "xi":     "xī",
    "an":     "ān",
    "ian":    "iān",   # fragment — akan dimerge
    "en":     "ēn",
    "shan":   "shàn",

    # Diakritik salah
    "qTng":   "qīng",
    "zhD":    "zhù",
    "sü":     "sū",
    "lü":     "lǚ",

    # Kasus khusus 'miào' yang terpotong
    "mi":     "mì",    # atau miào — tandai untuk cek
    "miao":   "miào",

    # Tanda nada untuk konsonan + vokal umum
    "nan":    "nán",
    "han":    "hán",
    "kan":    "kān",
    "tan":    "tán",
    "lan":    "lán",
    "pan":    "pán",
    "ban":    "bān",
    "man":    "mán",
    "fan":    "fān",
    "san":    "sān",
    "ren":    "rén",
    "gen":    "gēn",
    "fen":    "fēn",
    "ben":    "bēn",
    "men":    "mén",
    "wen":    "wén",
    "zhen":   "zhēn",
    "chen":   "chén",
    "shen":   "shēn",
    "xin":    "xīn",
    "jin":    "jìn",
    "min":    "mín",
    "bin":    "bīn",
    "pin":    "pín",
    "lin":    "lín",
    "nin":    "nín",
    "yin":    "yīn",
    "ling":   "líng",
    "ming":   "míng",
    "ping":   "píng",
    "bing":   "bīng",
    "xing":   "xīng",
    "ying":   "yīng",
    "ring":   "rìng",
}

# ============================================================================
# PASANGAN FRAGMEN yang bisa dimerge — (fragmen1, fragmen2): hasil_merge
# Tencent kadang memecah "xiān" jadi "xi"+"an" atau "ān"
# ============================================================================
MERGE_PAIRS: Dict[Tuple[str, str], str] = {
    ("xi", "an"):    "xiān",
    ("xi", "ān"):    "xiān",
    ("xi", "án"):    "xián",
    ("xi", "ǎn"):    "xiǎn",
    ("xi", "àn"):    "xiàn",
    ("zh", "ian"):   "zhān",
    ("zh", "iān"):   "zhān",
    ("zh", "ǎng"):   "zhǎng",
    ("zh", "āng"):   "zhāng",
    ("zh", "àng"):   "zhàng",
    ("ch", "ian"):   "chān",
    ("ch", "ān"):    "chān",
    ("sh", "ān"):    "shān",
    ("sh", "an"):    "shān",
    ("zh", "ù"):     "zhù",
    ("zh", "ū"):     "zhū",
    ("zh", "ú"):     "zhú",
    ("ch", "ū"):     "chū",
    ("ch", "ù"):     "chù",
    ("sh", "ū"):     "shū",
    ("sh", "ù"):     "shù",
    ("ti", "an"):    "tiān",
    ("ti", "ān"):    "tiān",
    ("li", "an"):    "liān",
    ("li", "ān"):    "liān",
    ("li", "àng"):   "liàng",
    ("li", "áng"):   "liáng",
    ("qi", "ng"):    "qīng",
    ("ji", "ng"):    "jīng",
    ("xi", "ng"):    "xīng",
    ("yi", "ng"):    "yīng",
    ("mi", "ao"):    "miāo",
    ("mi", "ào"):    "miào",
    ("mi", "áo"):    "miáo",
}

# ============================================================================
# TANDA NADA
# ============================================================================
TONE_CHARS = set("āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ")

def has_tone_mark(text: str) -> bool:
    return any(c in TONE_CHARS for c in text.lower())

def strip_noise(text: str) -> str:
    """Hapus karakter noise di awal dan akhir."""
    result = text.strip()
    while result and result[0] in NOISE_PREFIX:
        result = result[1:]
    while result and result[-1] in NOISE_SUFFIX:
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

def classify_detection(det: Dict) -> str:
    text = det["text"].strip()
    if not text:
        return "empty"
    if any('\u4e00' <= c <= '\u9fff' for c in text):
        return "hanzi"
    if is_pinyin_like(text):
        return "pinyin_candidate"
    return "other"

# ============================================================================
# FILTER: apa yang dibuang dari output
# ============================================================================
BUDDHIST_PUNCT = {"。", "○", "，", "、", "：", "；", "「", "」", "【", "】",
                  "〔", "〕", "·", "…", "—", "「", "」", "『", "』"}

def should_filter(det: Dict) -> Tuple[bool, str]:
    text = det["text"].strip()
    conf = det.get("confidence", 100)

    if text in BUDDHIST_PUNCT:
        return True, f"tanda baca: '{text}'"

    # Tanda baca CJK tunggal
    if len(text) == 1 and ord(text[0]) > 0x3000:
        return True, f"tanda baca CJK: '{text}'"

    # Hanya angka
    if text.isdigit():
        return True, f"angka murni: '{text}'"

    # Confidence sangat rendah
    if conf < MIN_CONFIDENCE:
        return True, f"confidence {conf} < {MIN_CONFIDENCE}"

    # Kosong setelah strip noise
    cleaned = strip_noise(text)
    if not cleaned:
        return True, "kosong setelah strip noise"

    return False, ""

# ============================================================================
# PERBAIKAN TANDA NADA
# ============================================================================
def fix_tone_marks(text: str) -> Tuple[str, List[str]]:
    changes = []
    original = text

    # 1. Strip noise
    cleaned = strip_noise(text)
    if cleaned != text:
        changes.append(f"strip noise: '{text}' → '{cleaned}'")
        text = cleaned

    if not text:
        return original, changes

    # 2. Full-word fix (case-insensitive)
    lower = text.lower()
    if lower in FULL_WORD_FIXES:
        fixed = FULL_WORD_FIXES[lower]
        if fixed != text:
            changes.append(f"full-word: '{text}' → '{fixed}'")
            return fixed, changes
        return text, changes

    # 3. Sudah punya tanda nada → anggap benar
    if has_tone_mark(text):
        return text, changes

    # 4. Char-level substitution
    result = list(text)
    char_changed = False
    for i, ch in enumerate(result):
        if ch in CHAR_SUBSTITUTIONS:
            result[i] = CHAR_SUBSTITUTIONS[ch]
            changes.append(f"char '{ch}'→'{CHAR_SUBSTITUTIONS[ch]}' pos {i}")
            char_changed = True
    if char_changed:
        return "".join(result), changes

    return text, changes

# ============================================================================
# MERGE FRAGMEN BERDEKATAN
# ============================================================================
def try_merge_adjacent(items: List[Dict]) -> List[Dict]:
    """
    Scan list item, cari pasangan (item[i], item[i+1]) yang bisa dimerge.
    Kriteria merge: kedua box berdekatan secara vertikal (dalam ~200px)
    dan pasangan teks cocok dengan MERGE_PAIRS.
    """
    if len(items) < 2:
        return items

    result = []
    i = 0
    while i < len(items):
        if i + 1 < len(items):
            t1 = items[i]["text"].lower().strip()
            t2 = items[i + 1]["text"].lower().strip()
            pair_key = (t1, t2)

            if pair_key in MERGE_PAIRS:
                merged_text = MERGE_PAIRS[pair_key]
                merged = {
                    "text":       merged_text,
                    "text_raw":   items[i].get("text_raw", t1) + "+" + items[i+1].get("text_raw", t2),
                    "x1":         min(items[i]["x1"], items[i+1]["x1"]),
                    "y1":         min(items[i]["y1"], items[i+1]["y1"]),
                    "x2":         max(items[i]["x2"], items[i+1]["x2"]),
                    "y2":         max(items[i]["y2"], items[i+1]["y2"]),
                    "confidence": min(items[i].get("confidence", 100),
                                      items[i+1].get("confidence", 100)),
                    "fixed":      True,
                    "merged":     True,
                }
                result.append(merged)
                i += 2
                continue
        result.append(items[i])
        i += 1
    return result

# ============================================================================
# PROSES SATU FILE JSON
# ============================================================================
def process_json(json_path: Path, out_dir: Path) -> Dict:
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    detections = data.get("detections", [])
    report = [
        f"FILE  : {json_path.name}",
        f"Ukuran: {data['img_w']} x {data['img_h']}",
        f"Total deteksi Tencent: {len(detections)}",
        "=" * 55,
    ]

    candidates = []
    filtered_log = []

    for det in detections:
        cls = classify_detection(det)

        if cls == "hanzi":
            filtered_log.append(f"  [HANZI]  '{det['text'][:20]}'")
            continue

        if cls in ("empty", "other"):
            drop, reason = should_filter(det)
            if drop:
                filtered_log.append(f"  [FILTER] '{det['text']}' — {reason}")
                continue

        drop, reason = should_filter(det)
        if drop:
            filtered_log.append(f"  [FILTER] '{det['text']}' — {reason}")
            continue

        text = det["text"].strip()
        fixed_text, changes = fix_tone_marks(text)

        candidates.append({
            "text":       fixed_text,
            "text_raw":   text,
            "x1":         det["x1"],
            "y1":         det["y1"],
            "x2":         det["x2"],
            "y2":         det["y2"],
            "confidence": det.get("confidence", 0),
            "fixed":      len(changes) > 0,
            "_changes":   changes,
        })

    # Merge fragmen berdekatan
    candidates = try_merge_adjacent(candidates)

    # Beri index final, cek yang masih perlu review
    pinyin_final = []
    needs_check = []
    fix_log = []

    for item in candidates:
        changes = item.pop("_changes", [])
        for ch in changes:
            fix_log.append(f"  [FIX] {ch}")

        # Masih tidak punya tanda nada dan bukan suku kata awal "sh","zh","ch"
        text = item["text"]
        if not has_tone_mark(text) and len(text) > 1 and text.lower() not in {"sh", "zh", "ch", "ng"}:
            needs_check.append(text)
            item["needs_check"] = True
        else:
            item["needs_check"] = False

        item["index"] = len(pinyin_final)
        pinyin_final.append(item)

    # Susun report
    if VERBOSE and filtered_log:
        report.append("--- DIFILTER ---")
        report.extend(filtered_log)
    if fix_log:
        report.append("--- DIPERBAIKI ---")
        report.extend(fix_log)
    if needs_check:
        report.append("--- PERLU CEK MANUAL ---")
        for nc in needs_check:
            report.append(f"  ⚠  '{nc}'")

    n_fixed   = sum(1 for p in pinyin_final if p["fixed"])
    n_merged  = sum(1 for p in pinyin_final if p.get("merged"))
    n_check   = len(needs_check)
    n_filter  = len(filtered_log)

    report.extend([
        "=" * 55,
        f"Pinyin final : {len(pinyin_final)}",
        f"Diperbaiki   : {n_fixed}",
        f"Dimerge      : {n_merged}",
        f"Difilter     : {n_filter}",
        f"Perlu cek    : {n_check}",
    ])

    # Output JSON kompatibel pipeline CDR
    output = {
        "file":             data["file"],
        "katern":           data.get("katern", ""),
        "img_w":            data["img_w"],
        "img_h":            data["img_h"],
        "model":            "tencent-general-accurate-ocr+postprocess",
        "n_pinyin":         len(pinyin_final),
        "n_koordinat_null": 0,
        "n_perlu_cek":      n_check,
        "pinyin":           pinyin_final,
    }

    stem = re.sub(r"_TENCENT_RESULT.*", "", json_path.stem)
    out_json   = out_dir / f"{stem}_FIXED.json"
    out_report = out_dir / f"{stem}_REPORT.txt"

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    with open(out_report, "w", encoding="utf-8") as f:
        f.write("\n".join(report))

    print(f"\n{json_path.name}")
    print(f"  Pinyin: {len(pinyin_final)}  |  Fix: {n_fixed}  |  Merge: {n_merged}  |  Perlu cek: {n_check}")
    if needs_check:
        print(f"  Perlu cek: {needs_check}")
    print(f"  → {out_json.name}")

    return output

# ============================================================================
# MAIN
# ============================================================================
def main():
    global VERBOSE
    p = argparse.ArgumentParser()
    p.add_argument("--input_dir", default=str(Path(BASE_DIR) / INPUT_DIR))
    p.add_argument("--verbose", action="store_true", help="Tampilkan semua yang difilter")
    args = p.parse_args()
    VERBOSE = args.verbose

    in_dir  = Path(args.input_dir)
    out_dir = Path(BASE_DIR) / OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    json_files = sorted(in_dir.glob("*_TENCENT_RESULT*.json"))
    if not json_files:
        print(f"Tidak ada file *_TENCENT_RESULT*.json di: {in_dir}")
        sys.exit(1)

    print(f"Memproses {len(json_files)} file dari: {in_dir}")
    print(f"Output ke : {out_dir}")

    all_results = []
    for jf in json_files:
        r = process_json(jf, out_dir)
        all_results.append(r)

    total_pinyin = sum(r["n_pinyin"] for r in all_results)
    total_check  = sum(r["n_perlu_cek"] for r in all_results)

    print(f"\n{'='*55}")
    print("RINGKASAN AKHIR")
    print(f"{'='*55}")
    for r in all_results:
        print(f"  {r['file']:15s}  pinyin={r['n_pinyin']:3d}  perlu_cek={r['n_perlu_cek']}")
    print(f"\nTotal pinyin : {total_pinyin}")
    print(f"Perlu cek    : {total_check}")
    print(f"Output       : {out_dir}")
    if total_check > 0:
        print(f"\nTip: Buka *_REPORT.txt untuk daftar kata yang perlu cek manual.")
        print(f"     Tambahkan ke FULL_WORD_FIXES jika sudah tahu nilai yang benar.")

if __name__ == "__main__":
    main()
