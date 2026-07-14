# PROJECT-15 — Pipeline Restorasi Pinyin Buku Doa Buddha

> **Satu script terpadu** untuk memproses halaman pindai buku doa Buddha:
> OCR → Koreksi Pinyin → Hapus Pinyin dari PNG → Failsafe → Generate VBA CorelDraw

---

## DAFTAR ISI

- [Gambaran Umum](#gambaran-umum)
- [Persyaratan Sistem](#persyaratan-sistem)
- [Instalasi](#instalasi)
- [Konfigurasi Credentials](#konfigurasi-credentials)
- [Struktur Folder](#struktur-folder)
- [Cara Pakai](#cara-pakai)
- [Penjelasan Stage](#penjelasan-stage)
- [Output yang Dihasilkan](#output-yang-dihasilkan)
- [Penggunaan VBA di CorelDraw](#penggunaan-vba-di-coreldraw)
- [Troubleshooting](#troubleshooting)
- [Referensi Model & Kuota](#referensi-model--kuota)

---

## GAMBARAN UMUM

```
INPUT
  D:\PROJECT-15\OUTPUT\DESKEW\KATERN XXX\*.png
        │
        ▼
  ┌─────────────────────────────────────┐
  │  Stage 1: Deteksi Ilustrasi        │  ← Skip halaman tanpa teks
  │  Stage 2: Tencent OCR              │  ← Deteksi teks + koordinat
  │  Stage 3: Postprocess + Qwen       │  ← Koreksi tanda nada Pinyin
  │  Stage 4: Masking PNG              │  ← Hapus Pinyin dari gambar
  │  Stage 5: Failsafe Check           │  ← Verifikasi Hanzi tidak hilang
  │  Stage 6: VBA inject PNG bersih    │  ← Macro CorelDraw PNG
  │  Stage 7: VBA inject teks Pinyin   │  ← Macro CorelDraw teks
  └─────────────────────────────────────┘
        │
        ▼
OUTPUT
  D:\PROJECT-15\OUTPUT\TENCENT\
  ├── 01_OCR_JSON\          ← Raw deteksi Tencent
  ├── 02_PINYIN_FIXED\      ← Pinyin sudah dikoreksi
  ├── 03_PNG_CLEAN\         ← PNG tanpa Pinyin
  ├── 04_FAILSAFE_REPORT\   ← Laporan integritas Hanzi
  ├── 05_VBA_INJECT_PNG\    ← Macro CDR import PNG
  └── 06_VBA_INJECT_PINYIN\ ← Macro CDR inject teks
```

---

## PERSYARATAN SISTEM

| Komponen | Versi Minimum | Keterangan |
|----------|--------------|-----------|
| Python | 3.8+ | Rekomendasi 3.10+ |
| opencv-python | 4.5+ | Untuk masking dan failsafe |
| numpy | 1.21+ | Dependensi OpenCV |
| openai | 1.0+ | Client DashScope (Qwen) |
| OS | Windows 10/11 | Path `D:\PROJECT-15` |
| RAM | 4 GB+ | Untuk proses PNG resolusi tinggi |
| Koneksi | Internet | Untuk Tencent OCR & Qwen API |

---

## INSTALASI

### Langkah 1 — Install Python (jika belum)

Download dari: https://www.python.org/downloads/

Pastikan centang **"Add Python to PATH"** saat instalasi.

Verifikasi:
```cmd
python --version
```

---

### Langkah 2 — Install Library yang Diperlukan

Buka Command Prompt (CMD) sebagai Administrator, jalankan:

```cmd
pip install opencv-python numpy openai
```

Verifikasi instalasi:
```cmd
python -c "import cv2, numpy, openai; print('OK')"
```

Jika muncul `OK` → instalasi berhasil.

---

### Langkah 3 — Letakkan Script

Salin `project15_pipeline.py` ke folder mana saja, misalnya:

```
D:\PROJECT-15\SCRIPTS\project15_pipeline.py
```

---

## KONFIGURASI CREDENTIALS

Script membaca credentials dari **environment variable sistem Windows**.
Tidak perlu edit script sama sekali.

### Cara Set Environment Variable (Windows)

Buka **Control Panel → System → Advanced System Settings → Environment Variables**

Atau lewat CMD (permanent, perlu restart CMD setelahnya):

```cmd
setx TENCENT_SECRET_ID   "ID_ANDA_DARI_TENCENT_CLOUD"
setx TENCENT_SECRET_KEY  "KEY_ANDA_DARI_TENCENT_CLOUD"
setx DASHSCOPE_API_KEY   "SK-XXXX_DARI_DASHSCOPE_ALIYUN"
```

> **Catatan:** `DASHSCOPE_API_KEY` kemungkinan sudah terset sebelumnya.
> Cek dengan: `echo %DASHSCOPE_API_KEY%`

### Cara Dapatkan Credentials

| Credential | Sumber |
|-----------|--------|
| `TENCENT_SECRET_ID` | https://console.cloud.tencent.com/cam/capi |
| `TENCENT_SECRET_KEY` | (sama dengan di atas) |
| `DASHSCOPE_API_KEY` | https://dashscope.console.aliyun.com/apiKey |

### Verifikasi Credentials

```cmd
python -c "import os; print('Tencent:', bool(os.environ.get('TENCENT_SECRET_ID'))); print('Qwen:', bool(os.environ.get('DASHSCOPE_API_KEY')))"
```

Output yang diharapkan:
```
Tencent: True
Qwen: True
```

---

## STRUKTUR FOLDER

### Folder Input (harus sudah ada)

```
D:\PROJECT-15\OUTPUT\DESKEW\
├── KATERN 6\
│   ├── 101.png
│   ├── 102.png
│   └── ...
├── KATERN 7\
│   ├── 201.png
│   └── ...
└── KATERN 8\
    └── ...
```

> PNG harus sudah di-deskew (tegak lurus). Nama file boleh bebas,
> tapi angka di nama file dipakai untuk urutan.

### Folder Output (dibuat otomatis)

```
D:\PROJECT-15\OUTPUT\TENCENT\
├── 01_OCR_JSON\
│   └── KATERN 6\
│       ├── 101.json
│       └── 102.json
├── 02_PINYIN_FIXED\
│   └── KATERN 6\
│       ├── 101.json
│       └── 102.json
├── 03_PNG_CLEAN\
│   └── KATERN 6\
│       ├── 101.png       ← PNG tanpa Pinyin (siap masuk CDR)
│       └── 102.png
├── 04_FAILSAFE_REPORT\
│   └── KATERN 6\
│       ├── 101.txt
│       └── 102.txt
├── 05_VBA_INJECT_PNG\
│   └── KATERN 6\
│       └── inject_png_katern6.bas
├── 06_VBA_INJECT_PINYIN\
│   └── KATERN 6\
│       └── inject_pinyin_katern6.bas
└── LOGS\
    └── pipeline_KATERN_6_20260629_143022.log
```

---

## CARA PAKAI

### Perintah Dasar

```cmd
cd D:\PROJECT-15\SCRIPTS
python project15_pipeline.py [opsi]
```

---

### Contoh Penggunaan Umum

#### Proses semua Katern (semua stage)
```cmd
python project15_pipeline.py
```

#### Proses 1 Katern saja
```cmd
python project15_pipeline.py --katern "KATERN 6"
```

#### Test dengan 1 file dulu sebelum proses penuh
```cmd
python project15_pipeline.py --katern "KATERN 6" --test
```

#### Lanjut dari yang sudah ada (skip file selesai)
```cmd
python project15_pipeline.py --katern "KATERN 6" --resume
```

#### Tampilkan detail semua proses fix dan filter
```cmd
python project15_pipeline.py --katern "KATERN 6" --verbose
```

---

### Jalankan Stage Tertentu Saja

```cmd
# Hanya OCR (stage 2)
python project15_pipeline.py --stage 2

# Hanya masking dan failsafe (sudah punya JSON)
python project15_pipeline.py --stage 4 5

# Hanya generate VBA (sudah punya JSON fixed)
python project15_pipeline.py --stage 6 7

# OCR + Postprocess saja (tanpa masking/VBA)
python project15_pipeline.py --stage 1 2 3
```

---

### Kombinasi Opsi Lengkap

```cmd
# Proses KATERN 7, lanjut dari checkpoint, verbose, hanya stage 1-5
python project15_pipeline.py --katern "KATERN 7" --resume --verbose --stage 1 2 3 4 5
```

---

### Daftar Semua Opsi

| Opsi | Default | Keterangan |
|------|---------|-----------|
| `--katern "KATERN X"` | semua | Pilih 1 katern saja |
| `--stage 1 2 3 4 5 6 7` | semua | Stage yang dijalankan |
| `--resume` | off | Skip file yang sudah ada output-nya |
| `--test` | off | Hanya proses 1 file pertama per katern |
| `--verbose` | off | Tampilkan detail filter dan perbaikan |
| `--input_root PATH` | `D:\PROJECT-15\OUTPUT\DESKEW` | Ubah folder input |
| `--out_root PATH` | `D:\PROJECT-15\OUTPUT\TENCENT` | Ubah folder output |

---

## PENJELASAN STAGE

### Stage 1 — Deteksi Ilustrasi

Menentukan apakah halaman adalah teks atau gambar ilustrasi.

**Cara kerja:**
1. Gambar dikonversi ke grayscale → threshold Otsu
2. Hitung rasio piksel hitam terhadap total piksel
   - Jika < 0.3% → halaman kosong → **SKIP**
3. Hitung kontur berukuran Hanzi (800–25.000 px²)
   - Jika < 3 kontur → ilustrasi → **SKIP**

**Mengapa perlu:** Halaman ilustrasi tidak perlu OCR, menghemat API call Tencent.

---

### Stage 2 — Tencent OCR

Deteksi semua teks di halaman beserta koordinat box.

**Cara kerja:**
1. PNG di-encode ke Base64
2. Signature TC3-HMAC-SHA256 di-generate secara lokal
3. POST ke Tencent `GeneralAccurateOCR`
4. Response berisi setiap kotak teks: isi teks + koordinat polygon + confidence
5. Disimpan sebagai JSON mentah

**Output per deteksi:**
```json
{
  "text": "zhū",
  "x1": 245, "y1": 180, "x2": 298, "y2": 215,
  "confidence": 91.3
}
```

---

### Stage 3 — Postprocess + Qwen Koreksi Nada

Memilah dan memperbaiki Pinyin dari hasil OCR mentah.

**Alur lengkap:**

```
Setiap box OCR
    │
    ├── Ada karakter Hanzi? → BUANG
    ├── Tanda baca (。，○)? → BUANG
    ├── Confidence < 65? → BUANG
    ├── Angka/kosong? → BUANG
    │
    └── Pinyin Latin → PROSES
              │
              ├── FULL_WORD_FIXES (300+ entri kamus)
              ├── Strip noise (* ' – —)
              ├── Char substitusi (6→ó, T→ī, D→ù)
              ├── Merge fragmen (zh+ù → zhù)
              │
              └── Masih tanpa tanda nada?
                        │
                        └── Qwen koreksi (batch API)
                              Model: qwen3-vl-plus
                              Prompt: ahli Pinyin Buddhist
```

**Aturan Qwen wajib:**
- `南無` = `ná mó` (transliterasi Sansekerta, bukan `nā`)
- `無` bermakna = `wú`
- Output hanya JSON array, panjang sama dengan input

---

### Stage 4 — Masking Pinyin (Fill Putih)

Menghapus teks Pinyin dari PNG dengan cara melukis putih di area box Pinyin.

**Cara kerja:**
1. Baca PNG asli dengan OpenCV
2. Hitung scale factor jika resolusi berbeda saat OCR
3. Setiap box Pinyin: tambah padding 3px → fill putih `(255,255,255)`
4. Simpan PNG baru

**Mengapa Hanzi AMAN:**
- Hanya box yang terklasifikasi Pinyin yang dihapus
- Box Hanzi sudah dibuang sejak Stage 3
- Ukuran box Pinyin jauh lebih kecil dari box Hanzi

---

### Stage 5 — Failsafe Diff

Verifikasi matematis bahwa tidak ada Hanzi yang ikut terhapus.

**Cara kerja:**
1. Baca PNG original dan PNG clean
2. Threshold → dilate → `findContours`
3. Filter kontur ≥ 800px² (ukuran minimum Hanzi)
4. Hitung total area kontur di kedua gambar
5. Hitung persentase kehilangan area

**Batas aman:** kehilangan ≤ 5% → **OK**

**Contoh output laporan:**
```
FAILSAFE REPORT: 101.png
  Status        : OK
  Original      : 834 kontur hanzi, area total = 4182340 px²
  After masking : 834 kontur hanzi, area total = 4178910 px²
  Kehilangan    : 0 kontur, 3430 px² (0.1%)
  Threshold     : 5%
```

---

### Stage 6 — VBA Inject PNG Bersih ke CDR

Generate macro VBA untuk import PNG bersih ke CorelDraw.

**Isi macro:**
```vba
Sub InjectCleanPNG()
    ' Import PNG 101.png ke halaman CDR
    Set shp = doc.ActivePage.Import("D:\...\03_PNG_CLEAN\KATERN 6\101.png")
    shp.SetPosition 0, 0
    shp.SetSize doc.ActivePage.SizeWidth, doc.ActivePage.SizeHeight
End Sub
```

---

### Stage 7 — VBA Inject Teks Pinyin ke CDR

Generate macro VBA untuk inject teks Pinyin baku ke CorelDraw.

**Konversi koordinat:**
```
x_mm = (tengah_x_pixel / lebar_gambar) × 297.638 mm
y_mm = 230.119 - (tengah_y_pixel / tinggi_gambar) × 210.269 mm
```

**Isi macro:**
```vba
Sub InjectPinyin()
    ' Inject semua Pinyin dari semua halaman
    Call InjectPage_101()
    Call InjectPage_102()
    ' ...
End Sub

Sub InjectPage_101()
    If AddPinyinText("zhū", 45.2341, 182.5123) Then nOK = nOK + 1
    If AddPinyinText("pú", 67.8821, 182.5123) Then nOK = nOK + 1
    ' ...
End Sub
```

---

## OUTPUT YANG DIHASILKAN

### JSON OCR Mentah (`01_OCR_JSON`)

```json
{
  "file": "101.png",
  "katern": "KATERN 6",
  "img_w": 3508,
  "img_h": 2480,
  "model": "tencent-general-accurate-ocr",
  "detections": [
    {"text": "南無", "x1": 100, "y1": 50, "x2": 300, "y2": 200, "confidence": 98.5},
    {"text": "*zhu", "x1": 110, "y1": 205, "x2": 180, "y2": 230, "confidence": 87.2}
  ]
}
```

### JSON Pinyin Fixed (`02_PINYIN_FIXED`)

```json
{
  "file": "101.png",
  "katern": "KATERN 6",
  "img_w": 3508,
  "img_h": 2480,
  "n_pinyin": 47,
  "n_fixed": 12,
  "n_merged": 3,
  "n_perlu_cek": 0,
  "pinyin": [
    {
      "index": 0,
      "text": "zhū",
      "text_raw": "*zhu",
      "x1": 110, "y1": 205, "x2": 180, "y2": 230,
      "confidence": 87.2,
      "fixed": true,
      "needs_check": false
    }
  ]
}
```

### Laporan Failsafe (`04_FAILSAFE_REPORT`)

```
FAILSAFE REPORT: 101.png
  Status        : OK
  Original      : 834 kontur hanzi, area total = 4182340px²
  After masking : 834 kontur hanzi, area total = 4178910px²
  Kehilangan    : 0 kontur, 3430px² (0.1%)
  Threshold     : 5%
  Pinyin masked : 47 box
```

---

## PENGGUNAAN VBA DI CORELDRAW

### Import dan Jalankan Macro

```
1. Buka file CDR katern yang sesuai di CorelDraw

2. Menu: Tools → Macros → Edit Macros
   (atau tekan Alt+F8)

3. Di VBA editor: File → Import File
   → Pilih file .bas dari 05_VBA_INJECT_PNG\

4. Tekan F5 atau klik Run → Sub InjectCleanPNG()
   → Tunggu sampai muncul dialog "Import PNG selesai!"

5. Ulangi untuk VBA inject Pinyin:
   File → Import → inject_pinyin_katern6.bas
   → Run → Sub InjectPinyin()
   → Tunggu dialog "Selesai!"
```

### Urutan yang Benar

```
1. DULU : jalankan InjectCleanPNG()   (PNG bersih sebagai background)
2. BARU : jalankan InjectPinyin()     (teks Pinyin di atas PNG)
```

> **JANGAN terbalik!** Jika Pinyin diinjek dulu, lalu PNG diimport,
> teks Pinyin akan tertutup oleh gambar.

---

## TROUBLESHOOTING

### Error: `TENCENT_SECRET_ID tidak diset`

```cmd
setx TENCENT_SECRET_ID "isi_id_anda"
setx TENCENT_SECRET_KEY "isi_key_anda"
```
Tutup CMD lama, buka CMD baru, coba lagi.

---

### Error: `ModuleNotFoundError: No module named 'cv2'`

```cmd
pip install opencv-python
```

---

### Error: `tidak bisa baca gambar` di Stage 4

Pastikan path PNG tidak ada karakter non-ASCII (spasi OK, tapi hindari emoji atau karakter CJK di nama folder/file).

---

### Failsafe ERROR pada halaman tertentu

1. Buka `04_FAILSAFE_REPORT\KATERN X\NomorHalaman.txt`
2. Cek persentase kehilangan
3. Bandingkan visual: `DESKEW\NomorHalaman.png` vs `03_PNG_CLEAN\NomorHalaman.png`
4. Jika memang ada Hanzi terhapus: tambahkan koordinat Hanzi itu ke daftar pengecualian

---

### Banyak kata `needs_check` tersisa

Tambahkan entri baru ke `FULL_WORD_FIXES` di dalam script:

```python
FULL_WORD_FIXES: Dict[str, str] = {
    # ... entri yang sudah ada ...
    "kata_salah": "katā_benar",   # ← tambahkan di sini
}
```

---

### Stage 2 lambat / timeout

- Tencent OCR ada rate limit. Script sudah ada retry otomatis (3x dengan delay).
- Jika masih timeout, coba jalankan per katern satu per satu dengan `--katern`.
- Gunakan `--resume` agar tidak mengulang file yang sudah berhasil.

---

## REFERENSI MODEL & KUOTA

| Model | Fungsi | Sisa Kuota | Dipakai di |
|-------|--------|-----------|-----------|
| `tencent-general-accurate-ocr` | OCR utama (koordinat + teks) | — | Stage 2 |
| `qwen3-vl-plus` | Koreksi nada Pinyin Buddhist | 821.494 | Stage 3 |
| `qwen-vl-ocr` | (cadangan OCR visual) | 989.776 | — |
| `qwen-vl-max` | (cadangan koreksi) | 851.785 | — |

> Model Qwen hanya dipanggil untuk kata yang **tidak berhasil** diperbaiki
> oleh rule-based (FULL_WORD_FIXES + char substitusi + merge).
> Rata-rata < 2 kata per halaman setelah v4.

---

## RINGKASAN ALUR SATU KATERN

```
┌──────────────────────────────────────────────────────────────────┐
│  1. Jalankan pipeline                                            │
│     python project15_pipeline.py --katern "KATERN 6"            │
│                                                                  │
│  2. Tunggu selesai (estimasi: ~5-10 menit/katern tergantung     │
│     jumlah halaman dan kecepatan internet ke Tencent)           │
│                                                                  │
│  3. Cek laporan di CMD:                                          │
│     - Halaman SKIP (ilustrasi): normal                          │
│     - FAILSAFE ERROR: buka 04_FAILSAFE_REPORT\ dan cek manual  │
│     - Perlu cek (needs_check): buka 02_PINYIN_FIXED\           │
│                                                                  │
│  4. Buka CorelDraw → CDR katern 6                               │
│                                                                  │
│  5. Import + jalankan:                                           │
│     inject_png_katern6.bas   → Sub InjectCleanPNG()             │
│     inject_pinyin_katern6.bas → Sub InjectPinyin()              │
│                                                                  │
│  6. Review visual → simpan CDR → export PDF/print               │
└──────────────────────────────────────────────────────────────────┘
```

---

*README PROJECT-15 — Pipeline Restorasi Pinyin Buku Doa Buddha*
*Terakhir diperbarui: 29 Juni 2026*
