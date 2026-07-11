#!/usr/bin/env python3
"""
pipeline_ahli_v32.py
====================
Pipeline PDF -> Hanzi + Pinyin Baku Buddhis (sesuai prompt AHLI LITERASI
PINYIN BAKU VERSI 3.2).

Tiga-tahap processing:
  Tahap 1 = Ekstraksi visual mentah (deteksi semua yang tertulis di naskah)
  Tahap 2 = Verifikasi & koreksi ke Pinyin baku
  Tahap 3 = Aturan khusus pinyin Buddhis

Input       : /root/PROJECT-15/IRWAN/PDF-ORI/KATERN {N}.pdf   (N = 1..28)
Output      : /root/PROJECT-15/OUTPUT/TEXT/KATERN {N}_v32.txt

Contoh:
    python pipeline_ahli_v32.py --katern 6                # 1 katern, semua halaman
    python pipeline_ahli_v32.py --katern 6 --pages 1-2     # 1 katern, halaman 1-2 saja
    python pipeline_ahli_v32.py                            # semua 28 katern

Dependencies: pip install openai PyMuPDF Pillow python-dotenv
"""

import os
import re
import io
import sys
import json
import time
import base64
import argparse
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

import fitz                       # PyMuPDF
from PIL import Image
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
MAX_IMAGE_SIDE = 1280            # downscale maks sisi terpanjang — mengurangi
                                 # looping/model kewalahan dibanding ~1700-2500px

# Fallback order: vision-reasoning Qwen dari yang paling canggih ke ringan
# Catatan: qvq-max tidak didukung oleh API key workspace ini (error 400)
MODEL_FALLBACK_ORDER = [
    "qwen3-vl-235b-a22b-thinking",
    "qwen3-vl-32b-thinking",
    "qwen3-vl-30b-a3b-thinking",
    "qwen3-vl-8b-thinking",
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
# ATURAN PINYIN BUDDHIS (sesuai VERSI 3.2)
# ---------------------------------------------------------------------------

NANMO_PINYIN = "na mo"          # default — sesuai contoh di prompt

BUDDHIST_RULES = """
ATURAN PINYIN BUDDHIS (WAJIB):
- "南無" = "na mo"  [Sanskerta "namo"]
  • "南" pada frasa ini dibaca "na" (nada 1), bukan "nan"
  • "無" pada frasa ini dibaca "mo" (bukan "wu")
- "無" di luar frasa "南無" = "wu" (tanpa nada)
  Contoh: 無量 wu liang, 無畏 wu wei, 無垢 wu gou
- Tanda nada diletakkan pada vokal utama (a, o, e, i, u, u-umlaut)
  Jika 'i' dan 'u' berdampingan, tanda nada pada huruf belakang.
"""

# ---------------------------------------------------------------------------
# SYSTEM PROMPT (mengacu AHLI LITERASI PINYIN BAKU VERSI 3.2)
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
     Format: "pinyin-benar (di naskah tertulis x)" atau
             "hanzi-benar (di naskah tertulis y)"

TAHAP 3 — ATURAN KHUSUS PINYIN BUDDHIS
{BUDDHIST_RULES}

=== ATURAN EKSEKUSI ===

1. ZERO ASSUMPTION POLICY
   - JANGAN berasumsi struktur fisik naskah (nomor halaman, urutan, katern).
   - Ekstraksi HANYA apa yang terlihat secara visual.
   - Jika anomali (misal halaman 82 bersebelahan 91), CATAT sebagai observasi,
     JANGAN dikoreksi diam-diam.

2. CHARACTER-BY-CHARACTER VERIFICATION
   - Proses setiap karakter secara individual.
   - Cross-check: Hanzi -> Pinyin -> Tanda nada -> Kelengkapan huruf.
   - JANGAN skip atau auto-complete berdasarkan pola.

3. TRANSPARANSI MUTLAK
   - Jika naskah asli mengandung kesalahan: perbaiki di teks utama,
     CATAT di Daftar Koreksi.
   - JANGAN memperbaiki diam-diam tanpa dokumentasi.

4. PROTOKOL ANTI-HALLUSINASI
   - JANGAN melakukan "kalibrasi" yang justru merusak output.
   - Jika ragu tentang karakter tertentu, masukkan ke "uncertain" beserta
     catatan, jangan menebak sembarangan.
   - JANGAN membuat klaim akurat tanpa verifikasi.

=== FORMAT OUTPUT ===
Output HARUS JSON MURNI, TANPA markdown code fence, TANPA penjelasan lain:

{{
  "page_number_visible": <nomor halaman jika terlihat tercetak, null kalau tidak>,
  "columns": [
    {{
      "col": 1,
      "chars": [
        {{"hanzi": "南", "pinyin": "na"}},
        {{"hanzi": "無", "pinyin": "mo"}}
      ]
    }}
  ],
  "corrections": [
    {{"col": 1, "row": 3, "asli_terlihat": "x", "dikoreksi_jadi": "y",
      "alasan": "pola nama Buddha berulang"}}
  ],
  "uncertain": [
    {{"col": 2, "row": 5, "catatan": "karakter buram, kemungkinan A atau B"}}
  ]
}}

Catatan format:
- "col" = nomor kolom (mulai 1 dari kiri)
- "row" = nomor urut karakter dalam kolom (mulai 1 dari atas)
- "corrections" berisi setiap karakter yang dikoreksi
- "uncertain" berisi karakter yang tidak bisa dipastikan meski sudah dicek ulang
- Jika halaman kosong/tidak ada teks kolom, gunakan "columns": []
"""


# ---------------------------------------------------------------------------
# UTIL — render PDF & gambar
# ---------------------------------------------------------------------------

def render_pdf_page_to_image(pdf_path: Path, page_index: int) -> Image.Image:
    """Render satu halaman PDF (0-indexed) jadi PIL Image, downscale ke 1280px."""
    doc = fitz.open(pdf_path)
    try:
        page = doc.load_page(page_index)
        zoom = RENDER_DPI / 72.0
        matrix = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=matrix)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
    finally:
        doc.close()

    # Downscale — mencegah model vision looping/kewalahan
    w, h = img.size
    longest = max(w, h)
    if longest > MAX_IMAGE_SIDE:
        scale = MAX_IMAGE_SIDE / float(longest)
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    return img


def image_to_base64_png(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def get_pdf_page_count(pdf_path: Path) -> int:
    doc = fitz.open(pdf_path)
    n = doc.page_count
    doc.close()
    return n


# ---------------------------------------------------------------------------
# UTIL — parsing respons model
# ---------------------------------------------------------------------------

def strip_think_tags(text: str) -> str:
    """Buang blok <think>...</think> dari model reasoning."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def salvage_json_object(text: str) -> dict | None:
    """Coba ekstrak blok {...} terluar dari response yang terpotong."""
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
    if not isinstance(data, dict):
        return None
    if "columns" not in data or not isinstance(data["columns"], list):
        return None
    return data


# ---------------------------------------------------------------------------
# PEMANGGILAN MODEL DENGAN FALLBACK
# ---------------------------------------------------------------------------

def call_vision_model(model_name: str, image_b64: str) -> str:
    """Satu kali panggilan ke satu model. Bisa raise exception."""
    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                    },
                    {
                        "type": "text",
                        "text": "Baca gambar halaman naskah ini dan kembalikan JSON sesuai format yang ditentukan.",
                    },
                ],
            },
        ],
        temperature=0.0,
    )
    return response.choices[0].message.content


def read_page_with_fallback(image_b64: str, log_prefix: str):
    """
    Coba tiap model di MODEL_FALLBACK_ORDER, retry per model.
    Return (parsed_dict | None, model_success_name | None).
    """
    for model_name in MODEL_FALLBACK_ORDER:
        for attempt in range(1, MAX_RETRIES_PER_MODEL + 1):
            try:
                print(f"{log_prefix} -> mencoba {model_name} (percobaan {attempt}/{MAX_RETRIES_PER_MODEL})")
                raw = call_vision_model(model_name, image_b64)
                parsed = parse_model_response(raw)
                if parsed is not None:
                    print(f"{log_prefix} -> BERHASIL ({model_name})")
                    return parsed, model_name
                print(f"{log_prefix} -> respons tidak valid JSON, coba lagi/ganti model")
            except Exception as exc:
                print(f"{log_prefix} -> ERROR ({model_name}): {exc}")
            if attempt < MAX_RETRIES_PER_MODEL:
                time.sleep(RETRY_DELAY_SECONDS)
    return None, None


# ---------------------------------------------------------------------------
# FORMAT OUTPUT .txt (sesuai VERSI 3.2)
# ---------------------------------------------------------------------------

def format_single_page(page_label: str, columns_data: list) -> str:
    """Format satu halaman sesuai prompt VERSI 3.2."""
    lines = [f"Halaman {page_label}"]
    lines.append("")

    for col in columns_data:
        col_no = col.get("col", "?")
        chars = col.get("chars", [])
        lines.append(f"KOLOM {col_no}")
        lines.append("HANZI")
        for c in chars:
            lines.append(c.get("hanzi", ""))
        lines.append("")
        lines.append("PINYIN")
        for c in chars:
            lines.append(c.get("pinyin", ""))
        lines.append("")

    return "\n".join(lines)


def format_footer(all_corrections: list, all_uncertain: list, all_failed_pages: list) -> str:
    """Footer: DAFTAR KOREKSI, PERLU VERIFIKASI MANUAL, HALAMAN GAGAL."""
    parts = []

    if all_corrections:
        parts.append("DAFTAR KOREKSI")
        for item in all_corrections:
            parts.append(
                f"  Halaman {item['halaman']}, Kolom {item['col']}, Baris {item['row']}: "
                f"{item['dikoreksi_jadi']} (di naskah tertulis {item['asli_terlihat']})"
                f" — {item['alasan']}"
            )
        parts.append("")

    if all_uncertain:
        parts.append("PERLU VERIFIKASI MANUAL")
        for item in all_uncertain:
            parts.append(
                f"  Halaman {item['halaman']}, Kolom {item['col']}, Baris {item['row']}: {item['catatan']}"
            )
        parts.append("")

    if all_failed_pages:
        parts.append("HALAMAN GAGAL")
        for item in all_failed_pages:
            parts.append(f"  Halaman {item['halaman']}: semua model fallback gagal setelah retry")
        parts.append("")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# PROSES SATU KATERN
# ---------------------------------------------------------------------------

def parse_pages_arg(pages_arg: str | None, total_pages: int) -> list[int]:
    """--pages '1-2' -> [0, 1] (0-indexed). None = semua halaman."""
    if not pages_arg:
        return list(range(total_pages))
    start_str, _, end_str = pages_arg.partition("-")
    start = max(1, int(start_str))
    end = min(total_pages, int(end_str) if end_str else start)
    return list(range(start - 1, end))


def process_single_page(pdf_path: Path, page_index: int, page_no: int, log_prefix: str) -> dict:
    """
    Proses satu halaman PDF -> dict hasil.
    Return: {
        "page_no": int,
        "success": bool,
        "page_text": str | None,
        "corrections": list,
        "uncertain": list,
        "model_used": str | None,
    }
    """
    # 1. Render PDF -> gambar (resize otomatis ke 1280px)
    img = render_pdf_page_to_image(pdf_path, page_index)
    b64 = image_to_base64_png(img)

    # 2. Kirim ke Qwen dengan fallback chain
    parsed, model_used = read_page_with_fallback(b64, log_prefix)

    if parsed is None:
        print(f"{log_prefix} -> GAGAL TOTAL (semua model)")
        return {
            "page_no": page_no,
            "success": False,
            "page_text": None,
            "corrections": [],
            "uncertain": [],
            "model_used": None,
        }

    # 3. Format output halaman
    page_text = format_single_page(str(page_no), parsed.get("columns", []))

    # 4. Kumpulkan koreksi & uncertain
    corrections = []
    for corr in parsed.get("corrections", []) or []:
        corrections.append({
            "halaman": page_no,
            "col": corr.get("col", "?"),
            "row": corr.get("row", "?"),
            "asli_terlihat": corr.get("asli_terlihat", "?"),
            "dikoreksi_jadi": corr.get("dikoreksi_jadi", "?"),
            "alasan": corr.get("alasan", ""),
        })

    uncertain = []
    for unc in parsed.get("uncertain", []) or []:
        uncertain.append({
            "halaman": page_no,
            "col": unc.get("col", "?"),
            "row": unc.get("row", "?"),
            "catatan": unc.get("catatan", ""),
        })

    return {
        "page_no": page_no,
        "success": True,
        "page_text": page_text,
        "corrections": corrections,
        "uncertain": uncertain,
        "model_used": model_used,
    }


def process_katern(katern_num: int, pdf_dir: Path, output_dir: Path, pages_arg: str | None = None, workers: int = 1):
    pdf_path = pdf_dir / f"KATERN {katern_num}.pdf"
    if not pdf_path.exists():
        print(f"[SKIP] {pdf_path} tidak ditemukan.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    total_pages = get_pdf_page_count(pdf_path)
    page_indices = parse_pages_arg(pages_arg, total_pages)

    print(f"\n{'='*60}")
    print(f"KATERN {katern_num} — {total_pages} halaman, memproses {len(page_indices)} halaman")
    print(f"Workers: {workers} (paralel)" if workers > 1 else f"Workers: 1 (sequential)")
    print(f"{'='*60}")

    results = {}  # page_index -> result dict

    if workers <= 1:
        # Sequential mode (original)
        for idx, page_index in enumerate(page_indices, 1):
            page_no = page_index + 1
            prefix = f"[{idx}/{len(page_indices)}] KATERN {katern_num} | hal {page_no}"
            result = process_single_page(pdf_path, page_index, page_no, prefix)
            results[page_index] = result

            if result["success"] and result["model_used"] != MODEL_FALLBACK_ORDER[0]:
                print(f"  -> catatan: fallback ke '{result['model_used']}'")
    else:
        # Parallel mode with ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {}
            for idx, page_index in enumerate(page_indices, 1):
                page_no = page_index + 1
                prefix = f"[{idx}/{len(page_indices)}] KATERN {katern_num} | hal {page_no}"
                future = executor.submit(process_single_page, pdf_path, page_index, page_no, prefix)
                futures[future] = page_index

            for future in as_completed(futures):
                page_index = futures[future]
                try:
                    result = future.result()
                    results[page_index] = result

                    if result["success"] and result["model_used"] != MODEL_FALLBACK_ORDER[0]:
                        print(f"  -> halaman {result['page_no']}: fallback ke '{result['model_used']}'")
                except Exception as e:
                    print(f"  -> halaman {page_index+1} EXCEPTION: {e}")
                    results[page_index] = {
                        "page_no": page_index + 1,
                        "success": False,
                        "page_text": None,
                        "corrections": [],
                        "uncertain": [],
                        "model_used": None,
                    }

    # Kumpulkan hasil sesuai urutan halaman
    page_blocks = []
    all_corrections = []
    all_uncertain = []
    all_failed = []

    for page_index in page_indices:
        result = results[page_index]
        if result["success"]:
            page_blocks.append(result["page_text"])
            all_corrections.extend(result["corrections"])
            all_uncertain.extend(result["uncertain"])
        else:
            all_failed.append({"halaman": result["page_no"]})

    # Gabungkan semua halaman + footer
    output_text = "\n\n".join(page_blocks)
    footer = format_footer(all_corrections, all_uncertain, all_failed)
    if footer:
        output_text += "\n\n" + footer

    out_path = output_dir / f"KATERN {katern_num}_v32.txt"
    out_path.write_text(output_text, encoding="utf-8")
    print(f"\n=> Selesai -> {out_path}")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Pipeline PDF -> Hanzi+Pinyin Baku Buddhis (V3.2)"
    )
    parser.add_argument("--katern", type=int, default=None,
                        help="Nomor katern (1-28). Kosong = semua")
    parser.add_argument("--pages", type=str, default=None,
                        help="Rentang halaman, mis. '1-2'")
    parser.add_argument("--workers", type=int, default=1,
                        help="Jumlah worker paralel (default: 1)")
    parser.add_argument("--pdf-dir", type=str, default=str(DEFAULT_PDF_DIR))
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    if not DASHSCOPE_API_KEY:
        print("ERROR: DASHSCOPE_API_KEY belum diset (cek .env)")
        sys.exit(1)

    pdf_dir = Path(args.pdf_dir)
    output_dir = Path(args.output_dir)

    start_time = datetime.now()
    print(f"Mulai: {start_time.isoformat()}")
    print(f"Endpoint: {DASHSCOPE_BASE_URL}")
    print(f"Model fallback: {' -> '.join(MODEL_FALLBACK_ORDER)}")
    print(f"Workers: {args.workers}")

    if args.katern is not None:
        process_katern(args.katern, pdf_dir, output_dir, args.pages, args.workers)
    else:
        for katern_num in range(1, 29):
            process_katern(katern_num, pdf_dir, output_dir, None, args.workers)

    end_time = datetime.now()
    print(f"\nSelesai: {end_time.isoformat()} (durasi: {end_time - start_time})")


if __name__ == "__main__":
    main()
