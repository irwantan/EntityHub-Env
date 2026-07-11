#!/usr/bin/env python3
"""
pipeline_ahli_v32.py (OPTIMIZED + RESUME)
=========================================
Pipeline PDF -> Hanzi + Pinyin Baku Buddhis (sesuai prompt AHLI LITERASI
PINYIN BAKU VERSI 3.2).

Fitur Utama:
1. Resume Support (--resume): Melanjutkan dari halaman terakhir yang gagal/skip.
2. Zero-PIL Rendering: Langsung hitung matrix PyMuPDF (hemat RAM & CPU).
3. Smart Quota Skip: Langsung ganti model jika kena error 403 (tidak retry sia-sia).
4. Model Non-Reasoning: Menggunakan varian -instruct/max untuk eksekusi cepat.
5. Aturan Pinyin Konsisten: nā mó (nada 1) sesuai master prompt V3.2.
"""
import os
import re
import sys
import json
import time
import base64
import argparse
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

import fitz  # PyMuPDF
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# KONFIGURASI
# ---------------------------------------------------------------------------
DEFAULT_PDF_DIR = Path("/root/PROJECT-15/IRWAN/PDF-ORI")
DEFAULT_OUTPUT_DIR = Path("/root/PROJECT-15/OUTPUT/TEXT")
_DEFAULT_ENDPOINT = (
    "https://ws-p94onpqeghib8fw2.ap-southeast-1.maas.aliyuncs.com"
    "/compatible-mode/v1"
)

DASHSCOPE_BASE_URL = (
    os.environ.get("DASHSCOPE_ENDPOINT")
    or os.environ.get("OPENAI_ENDPOINT")
    or os.environ.get("DASHSCOPE_BASE_URL")
    or _DEFAULT_ENDPOINT
)
DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY")

RENDER_DPI = 300
MAX_IMAGE_SIDE = 1280  # Downscale maks sisi terpanjang

# Fallback Order: Prioritas model non-reasoning (cepat) + kuota aktif
MODEL_FALLBACK_ORDER = [
    "qwen-vl-max",                  # Gen Awal Flagship (Stabil, kuota terpisah)
    "qwen-vl-plus",                 # Gen Awal Menengah (Cepat)
    "qwen3-vl-235b-a22b-instruct",  # Gen 3 Instruct (Jika kuota tersedia)
    "qwen3-vl-32b-instruct",        # Gen 3 Skala Menengah
]

MAX_RETRIES_PER_MODEL = 2
RETRY_DELAY_SECONDS = 5
REQUEST_TIMEOUT_SECONDS = 180

client = OpenAI(
    api_key=DASHSCOPE_API_KEY,
    base_url=DASHSCOPE_BASE_URL,
    timeout=REQUEST_TIMEOUT_SECONDS,
)

# ---------------------------------------------------------------------------
# ATURAN PINYIN BUDDHIS (KOREKSI: nā mó nada 1 sesuai master prompt V3.2)
# ---------------------------------------------------------------------------
BUDDHIST_RULES = """
ATURAN PINYIN BUDDHIS (WAJIB):
- "南無" = "nā mó"  [Sanskerta "namo"]
• "南" pada frasa ini dibaca "nā" (nada 1), bukan "ná" atau "nán"
• "無" pada frasa ini dibaca "mó" (bukan "wú")
- "無" di luar frasa "南無" = "wú" (tanpa nada)
Contoh: 無量 wú liàng, 無畏 wú wèi, 無垢 wú gòu
- Tanda nada diletakkan pada vokal utama (a, o, e, i, u, ü)
Jika 'i' dan 'u' berdampingan, tanda nada pada huruf belakang.
"""

# ---------------------------------------------------------------------------
# SYSTEM PROMPT
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = f"""\
Anda adalah ahli literasi Hanzi-Pinyin dengan spesialisasi ortografi Pinyin
baku untuk teks Buddhis. Akurasi, transparansi, dan konsistensi adalah harga
mati. Standar "zero error tolerance" untuk output final.

=== TUGAS UTAMA ===
Dari SATU gambar halaman naskah Buddhis, baca semua urutan Hanzi per kolom,
lalu hasilkan Pinyin yang benar untuk setiap karakter.
Aturan pembacaan:
- Vertikal: atas ke bawah dalam satu kolom
- Horizontal: urutan kolom dari KIRI ke KANAN (kolom paling kiri = Kolom 1)

=== PRINSIP DASAR: TIGA-TAHAP PROCESSING ===
TAHAP 1 — EKSTRAKSI VISUAL MENTAH
Baca dan identifikasi SEMUA yang SEBENARNYA tertulis di naskah secara visual.
Termasuk kesalahan ejaan, tanda nada salah, karakter buram/ambigu.
Tidak ada koreksi di tahap ini — hanya deteksi dan rekam.
Proses ini berjalan sebagai referensi internal, TIDAK perlu dicetak di output.

TAHAP 2 — VERIFIKASI & KOREKSI
Bandingkan data mentah Tahap 1 dengan standar Pinyin baku.
Hasilkan output FINAL berupa:
1. Teks Utama: versi SUDAH DIKOREKSI ke Pinyin baku
2. Daftar Koreksi: dokumentasi setiap perubahan

TAHAP 3 — ATURAN KHUSUS PINYIN BUDDHIS
{BUDDHIST_RULES}

=== ATURAN EKSEKUSI ===
1. ZERO ASSUMPTION POLICY
- JANGAN berasumsi struktur fisik naskah.
- Ekstraksi HANYA apa yang terlihat secara visual.
2. CHARACTER-BY-CHARACTER VERIFICATION
- Proses setiap karakter secara individual. Cross-check Hanzi -> Pinyin -> Nada.
3. TRANSPARANSI MUTLAK
- Jika naskah asli mengandung kesalahan: perbaiki di teks utama, CATAT di Daftar Koreksi.
4. PROTOKOL ANTI-HALLUSINASI
- Jika ragu tentang karakter tertentu, masukkan ke "uncertain", jangan menebak.

=== FORMAT OUTPUT ===
Output HARUS JSON MURNI, TANPA markdown code fence, TANPA penjelasan lain:
{{
"page_number_visible": <nomor halaman jika terlihat, null kalau tidak>,
"columns": [
    {{
    "col": 1,
    "chars": [
        {{"hanzi": "南", "pinyin": "nā"}},
        {{"hanzi": "無", "pinyin": "mó"}}
    ]
    }}
],
"corrections": [
    {{"col": 1, "row": 3, "asli_terlihat": "x", "dikoreksi_jadi": "y", "alasan": "..."}}
],
"uncertain": [
    {{"col": 2, "row": 5, "catatan": "karakter buram"}}
]
}}
"""

# ---------------------------------------------------------------------------
# UTIL — RENDER PDF (Zero-PIL, Direct Matrix Calculation)
# ---------------------------------------------------------------------------
def render_pdf_page_to_base64(pdf_path: Path, page_index: int) -> str:
    """Render halaman PDF langsung ke base64 PNG dengan kalkulasi matrix PyMuPDF."""
    doc = fitz.open(pdf_path)
    try:
        page = doc.load_page(page_index)
        rect = page.rect
        
        # Hitung zoom untuk target DPI vs batas piksel maksimal
        zoom_dpi = RENDER_DPI / 72.0
        zoom_max = MAX_IMAGE_SIDE / max(rect.width, rect.height)
        final_zoom = min(zoom_dpi, zoom_max)
        
        mat = fitz.Matrix(final_zoom, final_zoom)
        # alpha=False menghemat memori dan waktu render
        pix = page.get_pixmap(matrix=mat, alpha=False) 
        return base64.b64encode(pix.tobytes("png")).decode("utf-8")
    finally:
        doc.close()

def get_pdf_page_count(pdf_path: Path) -> int:
    doc = fitz.open(pdf_path)
    n = doc.page_count
    doc.close()
    return n

# ---------------------------------------------------------------------------
# UTIL — PARSING & FALLBACK (Smart Quota Skip)
# ---------------------------------------------------------------------------
def strip_think_tags(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

def strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()

def salvage_json_object(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

def parse_model_response(raw_text: str) -> dict | None:
    text = strip_think_tags(raw_text)
    text = strip_code_fences(text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = salvage_json_object(text)
    
    if not isinstance(data, dict) or "columns" not in data:
        return None
    return data

def call_vision_model(model_name: str, image_b64: str) -> str:
    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
                    {"type": "text", "text": "Baca gambar halaman naskah ini dan kembalikan JSON sesuai format."},
                ],
            },
        ],
        temperature=0.0,
    )
    return response.choices[0].message.content

def read_page_with_fallback(image_b64: str, log_prefix: str):
    for model_name in MODEL_FALLBACK_ORDER:
        for attempt in range(1, MAX_RETRIES_PER_MODEL + 1):
            try:
                print(f"{log_prefix} -> mencoba {model_name} (percobaan {attempt})")
                raw = call_vision_model(model_name, image_b64)
                parsed = parse_model_response(raw)
                if parsed is not None:
                    print(f"{log_prefix} -> BERHASIL ({model_name})")
                    return parsed, model_name
                print(f"{log_prefix} -> respons tidak valid JSON, coba lagi/ganti model")
            except Exception as exc:
                err_str = str(exc)
                print(f"{log_prefix} -> ERROR ({model_name}): {exc}")
                
                # SMART QUOTA SKIP: Jangan retry jika kuota habis
                if "insufficient_quota" in err_str or "403" in err_str:
                    print(f"{log_prefix} -> Quota habis/akses ditolak, skip model {model_name}")
                    break
                    
                if attempt < MAX_RETRIES_PER_MODEL:
                    time.sleep(RETRY_DELAY_SECONDS)
    return None, None

# ---------------------------------------------------------------------------
# FORMAT OUTPUT & RESUME LOGIC
# ---------------------------------------------------------------------------
def format_single_page(page_label: str, columns_data: list) -> str:
    lines = [f"Halaman {page_label}", ""]
    for col in columns_data:
        col_no = col.get("col", "?")
        chars = col.get("chars", [])
        lines.extend([f"KOLOM {col_no}", "HANZI"])
        lines.extend([c.get("hanzi", "") for c in chars])
        lines.extend(["", "PINYIN"])
        lines.extend([c.get("pinyin", "") for c in chars])
        lines.append("")
    return "\n".join(lines)

def format_footer(all_corrections, all_uncertain, all_failed_pages) -> str:
    parts = []
    if all_corrections:
        parts.append("DAFTAR KOREKSI")
        for item in all_corrections:
            parts.append(f"  Halaman {item['halaman']}, Kolom {item['col']}, Baris {item['row']}: "
                         f"{item['dikoreksi_jadi']} (di naskah tertulis {item['asli_terlihat']}) — {item['alasan']}")
        parts.append("")
    if all_uncertain:
        parts.append("PERLU VERIFIKASI MANUAL")
        for item in all_uncertain:
            parts.append(f"  Halaman {item['halaman']}, Kolom {item['col']}, Baris {item['row']}: {item['catatan']}")
        parts.append("")
    if all_failed_pages:
        parts.append("HALAMAN GAGAL")
        for item in all_failed_pages:
            parts.append(f"  Halaman {item['halaman']}: semua model fallback gagal setelah retry")
        parts.append("")
    return "\n".join(parts)

def get_processed_pages(output_path: Path) -> set[int]:
    """Membaca file output yang ada dan mengembalikan set nomor halaman (1-indexed) yang sudah berhasil."""
    if not output_path.exists():
        return set()
    
    processed = set()
    try:
        content = output_path.read_text(encoding="utf-8")
        # Cari semua header "Halaman X"
        matches = re.findall(r"^Halaman\s+(\d+)\s*$", content, re.MULTILINE)
        for m in matches:
            processed.add(int(m))
        
        # Kurangi halaman yang tercatat di footer HALAMAN GAGAL
        failed_matches = re.findall(r"Halaman\s+(\d+):\s+semua model fallback gagal", content)
        for fm in failed_matches:
            processed.discard(int(fm))
    except Exception as e:
        print(f"[WARN] Gagal membaca file resume {output_path}: {e}")
        return set()
    
    return processed

def get_empty_result(page_no):
    return {"page_no": page_no, "success": False, "page_text": None, "corrections": [], "uncertain": [], "model_used": None}

def format_page_result(page_no, parsed, model_used):
    if parsed is None:
        return get_empty_result(page_no)
    
    page_text = format_single_page(str(page_no), parsed.get("columns", []))
    corrections = [{"halaman": page_no, "col": c.get("col","?"), "row": c.get("row","?"), 
                    "asli_terlihat": c.get("asli_terlihat","?"), "dikoreksi_jadi": c.get("dikoreksi_jadi","?"), 
                    "alasan": c.get("alasan","")} for c in (parsed.get("corrections", []) or [])]
    uncertain = [{"halaman": page_no, "col": u.get("col","?"), "row": u.get("row","?"), 
                  "catatan": u.get("catatan","")} for u in (parsed.get("uncertain", []) or [])]
    
    return {"page_no": page_no, "success": True, "page_text": page_text, 
            "corrections": corrections, "uncertain": uncertain, "model_used": model_used}

# ---------------------------------------------------------------------------
# PROSES KATERN (I/O SEPARATION + RESUME)
# ---------------------------------------------------------------------------
def parse_pages_arg(pages_arg: str | None, total_pages: int) -> list[int]:
    if not pages_arg:
        return list(range(total_pages))
    start_str, _, end_str = pages_arg.partition("-")
    start = max(1, int(start_str))
    end = min(total_pages, int(end_str) if end_str else start)
    return list(range(start - 1, end))

def process_katern(katern_num: int, pdf_dir: Path, output_dir: Path, 
                   pages_arg: str | None = None, workers: int = 1, resume: bool = False):
    pdf_path = pdf_dir / f"KATERN {katern_num}.pdf"
    if not pdf_path.exists():
        print(f"[SKIP] {pdf_path} tidak ditemukan.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"KATERN {katern_num}_v32.txt"
    total_pages = get_pdf_page_count(pdf_path)
    page_indices = parse_pages_arg(pages_arg, total_pages)

    # === LOGIKA RESUME ===
    if resume:
        already_done = get_processed_pages(out_path)
        original_count = len(page_indices)
        page_indices = [pi for pi in page_indices if (pi + 1) not in already_done]
        skipped = original_count - len(page_indices)
        if skipped > 0:
            print(f"[RESUME] Melewati {skipped} halaman yang sudah selesai.")
        if not page_indices:
            print(f"[RESUME] KATERN {katern_num} sudah selesai 100%. Skip.")
            return
    # =====================

    print(f"\n{'='*60}")
    print(f"KATERN {katern_num} — {total_pages} halaman, memproses {len(page_indices)} halaman")
    print(f"Mode: {'RESUME' if resume else 'FULL'} | Workers: {workers}")
    print(f"{'='*60}")

    # TAHAP 1: RENDERING SEKUENSIAL (I/O Bound - Cepat & Thread-Safe)
    print(f"-> Rendering {len(page_indices)} halaman ke gambar (PyMuPDF direct)...")
    pages_data = []
    for page_index in page_indices:
        b64 = render_pdf_page_to_base64(pdf_path, page_index)
        pages_data.append((page_index, b64))
    print("-> Rendering selesai.")

    # TAHAP 2: API CALL PARALEL (Network Bound)
    results = {}
    if workers <= 1:
        for idx, (page_index, b64) in enumerate(pages_data):
            page_no = page_index + 1
            prefix = f"[{idx+1}/{len(pages_data)}] KATERN {katern_num} | hal {page_no}"
            parsed, model_used = read_page_with_fallback(b64, prefix)
            results[page_index] = format_page_result(page_no, parsed, model_used)
    else:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {}
            for idx, (page_index, b64) in enumerate(pages_data):
                page_no = page_index + 1
                prefix = f"[{idx+1}/{len(pages_data)}] KATERN {katern_num} | hal {page_no}"
                future = executor.submit(read_page_with_fallback, b64, prefix)
                futures[future] = (page_index, page_no)

            for future in as_completed(futures):
                page_index, page_no = futures[future]
                try:
                    parsed, model_used = future.result()
                    res = format_page_result(page_no, parsed, model_used)
                    results[page_index] = res
                    if res["success"] and res["model_used"] != MODEL_FALLBACK_ORDER[0]:
                        print(f"  -> hal {page_no}: fallback ke '{res['model_used']}'")
                except Exception as e:
                    print(f"  -> hal {page_no} EXCEPTION: {e}")
                    results[page_index] = get_empty_result(page_no)

    # TAHAP 3: ASSEMBLE OUTPUT (Resume-Safe)
    page_blocks, all_corrections, all_uncertain, all_failed = [], [], [], []
    for page_index in page_indices:
        res = results[page_index]
        if res["success"]:
            page_blocks.append(res["page_text"])
            all_corrections.extend(res["corrections"])
            all_uncertain.extend(res["uncertain"])
        else:
            all_failed.append({"halaman": res["page_no"]})

    new_content = "\n".join(page_blocks)
    footer = format_footer(all_corrections, all_uncertain, all_failed)
    if footer:
        new_content += "\n" + footer

    if resume and out_path.exists():
        # Append mode: tambahkan hasil baru di bawah konten lama
        with open(out_path, "a", encoding="utf-8") as f:
            f.write("\n" + new_content)
        print(f"\n=> [RESUME] Appended -> {out_path}")
    else:
        # Full run: tulis dari awal
        out_path.write_text(new_content, encoding="utf-8")
        print(f"\n=> Selesai -> {out_path}")

# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Pipeline PDF -> Hanzi+Pinyin Baku Buddhis (V3.2 Optimized)")
    parser.add_argument("--katern", type=int, default=None, help="Nomor katern (1-28). Kosong = semua")
    parser.add_argument("--pages", type=str, default=None, help="Rentang halaman, mis. '1-2'")
    parser.add_argument("--workers", type=int, default=1, help="Jumlah worker paralel (default: 1)")
    parser.add_argument("--resume", action="store_true", default=False, help="Lanjutkan dari halaman terakhir yang berhasil")
    parser.add_argument("--pdf-dir", type=str, default=str(DEFAULT_PDF_DIR))
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    if not DASHSCOPE_API_KEY:
        print("ERROR: DASHSCOPE_API_KEY belum diset (cek .env)")
        sys.exit(1)

    start_time = datetime.now()
    print(f"Mulai: {start_time.isoformat()}")
    print(f"Endpoint: {DASHSCOPE_BASE_URL}")
    print(f"Model fallback: {' -> '.join(MODEL_FALLBACK_ORDER)}")

    if args.katern is not None:
        process_katern(args.katern, Path(args.pdf_dir), Path(args.output_dir), args.pages, args.workers, args.resume)
    else:
        for katern_num in range(1, 29):
            process_katern(katern_num, Path(args.pdf_dir), Path(args.output_dir), None, args.workers, args.resume)

    end_time = datetime.now()
    print(f"\nSelesai: {end_time.isoformat()} (durasi: {end_time - start_time})")

if __name__ == "__main__":
    main()