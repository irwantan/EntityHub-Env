# Pipeline OCR + Pinyin Buddhis (VERSI 3.2)

Pipeline untuk mengkonversi naskah Hanzi Buddhis dari PDF menjadi teks dengan Pinyin baku sesuai konvensi Buddhis.

## Arsitektur

```
PDF KATERN (input)
        │
        ▼
┌─────────────────────────────────┐
│   render_pdf_page_to_image()    │
│   - PDF → PNG @300 DPI          │
│   - Resize ke maks 1280px       │
└────────┬────────────────────────┘
         │ base64 image
         ▼
┌─────────────────────────────────┐
│   Qwen VL + Reasoning           │
│   - Baca Hanzi per kolom        │
│   - Validasi Pinyin Buddhis     │
│   - Generate JSON output        │
└────────┬────────────────────────┘
         │ JSON: {columns, corrections, uncertain}
         ▼
┌─────────────────────────────────┐
│   format_single_page()          │
│   - Format ke .txt              │
│   - Tambah footer koreksi       │
└────────┬────────────────────────┘
         │
         ▼
OUTPUT: KATERN {N}_v32.txt
```

## Persiapan

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

Atau gunakan virtual environment:
```bash
/root/PROJECT-15/venv_v2/bin/pip install -r requirements.txt
```

### 2. Setup API key

File `.env` sudah ada dengan API key. Jika perlu regenerate:
1. Login ke Alibaba Cloud Model Studio: https://maas.aliyun.com
2. Generate API key baru
3. Edit `.env` dan update `DASHSCOPE_API_KEY`

## Cara Pakai

### Trial 1 katern (disarankan dulu)

```bash
/root/PROJECT-15/venv_v2/bin/python pipeline_ahli_v32.py --katern 6
```

### Trial beberapa halaman saja (hemat token)

```bash
/root/PROJECT-15/venv_v2/bin/python pipeline_ahli_v32.py --katern 6 --pages 1-2
```

### Proses massal semua 28 katern

```bash
/root/PROJECT-15/venv_v2/bin/python pipeline_ahli_v32.py
```

### Dengan parallel workers (4x lebih cepat)

```bash
# 1 katern dengan 4 worker
/root/PROJECT-15/venv_v2/bin/python pipeline_ahli_v32.py --katern 6 --workers 4

# Semua 28 katern dengan 4 worker
/root/PROJECT-15/venv_v2/bin/python pipeline_ahli_v32.py --workers 4
```

## Format Output

File output: `/root/PROJECT-15/OUTPUT/TEXT/KATERN {N}_v32.txt`

```
Halaman 1

KOLOM 1
HANZI
南
無
普
賢
菩
薩

PINYIN
ná
mo
pú
xián
pú
sà

KOLOM 2
...

DAFTAR KOREKSI
  Halaman 1, Kolom 1, Baris 1: ná (di naskah tertulis nán) — dalam frasa '南無' dibaca 'na' (ná), sesuai aturan Buddhis

PERLU VERIFIKASI MANUAL
  Halaman 2, Kolom 3, Baris 5: karakter buram, kemungkinan X atau Y
```

## Estimasi Waktu

| Mode | Waktu per Katern | Catatan |
|------|------------------|---------|
| 1 worker | ~10-30 menit | Sequential, aman untuk API |
| 4 workers | ~3-8 menit | Paralel, 4 halaman sekaligus |

Total 28 katern: **~1-3 jam** (dengan 4 workers).

## Aturan Pinyin Buddhis

Sesuai prompt "AHLI LITERASI PINYIN BAKU (VERSI 3.2)":

- **南無** → **ná mó** (bukan "nán wú")
- **無** dalam 南無 → **mó**
- **無** di luar 南無 → **wú** (misal: 無量 wú liàng)
- Tanda nada lengkap dan akurat
- Karakter ambigu dicatat di "PERLU VERIFIKASI MANUAL"

## Model Fallback

Script menggunakan fallback chain jika model utama gagal:

1. `qwen3-vl-235b-a22b-thinking` (utama)
2. `qwen3-vl-32b-thinking`
3. `qwen3-vl-30b-a3b-thinking`
4. `qwen3-vl-8b-thinking`

Catatan: `qvq-max` tidak didukung oleh API key workspace ini.

## Troubleshooting

### Error 401 (Invalid API key)
- Cek `.env` apakah `DASHSCOPE_API_KEY` sudah benar
- Regenerate key di Alibaba Cloud Model Studio

### Error 400 (current user api does not support http call)
- Normal untuk model tertentu (qvq-max)
- Script otomatis fallback ke model berikutnya

### Halaman gagal (semua model error)
- Cek di bagian "HALAMAN GAGAL" di output
- Jalankan ulang halaman tersebut dengan `--pages`

### Output tidak sesuai harapan
- Cek "DAFTAR KOREKSI" dan "PERLU VERIFIKASI MANUAL"
- Verifikasi manual karakter yang ditandai

## Struktur Direktori

```
/root/PROJECT-15/IRWAN/SCRIPTS/
├── AHLI LITERASI PINYIN BAKU (VERSI 3.2).txt  ← Prompt file
├── .env                                         ← API credentials (hidden)
├── pipeline_ahli_v32.py                         ← Script utama
├── requirements.txt                             ← Dependencies
└── README.md                                    ← File ini

/root/PROJECT-15/IRWAN/PDF-ORI/
└── KATERN 1.pdf ... KATERN 28.pdf              ← Input PDF

/root/PROJECT-15/OUTPUT/TEXT/
└── KATERN {N}_v32.txt                          ← Output hasil
```

## Verifikasi Hasil

Setelah pipeline selesai, minta Claude untuk verifikasi:

> "Pipeline sudah selesai untuk KATERN 6. Tolong verifikasi outputnya di `/root/PROJECT-15/OUTPUT/TEXT/KATERN 6_v32.txt`. Cek apakah format sudah benar, pinyin akurat, dan tidak ada halaman yang gagal."

Atau untuk verifikasi massal:

> "Semua 28 katern sudah selesai. Tolong cek output di `/root/PROJECT-15/OUTPUT/TEXT/` — laporkan berapa yang berhasil, berapa yang gagal, dan ada anomali apa saja."
