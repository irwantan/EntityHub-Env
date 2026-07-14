# PROJECT-15 — Rekap Lengkap Pipeline Restorasi Pinyin

> Dokumen ini merangkum seluruh proses perombakan script, perencanaan, harapan,
> dan penjelasan teknis detail setiap tahapan pipeline terpadu.

---

## 1. LATAR BELAKANG

Buku doa Buddha berbahasa Mandarin (naskah cetak fisik) dipindai halaman per halaman
menjadi file PNG beresolusi tinggi. Setiap karakter **Hanzi** (字) disertai anotasi
**Pinyin** kecil di sampingnya sebagai panduan baca.

### Masalah yang harus diselesaikan

| # | Masalah | Contoh |
|---|---------|--------|
| 1 | OCR salah membaca tanda nada karena noise optik | `mó` → `m6`, `qīng` → `qTng` |
| 2 | Tanda nada hilang sepenuhnya | `jiu` bukan `jiù`, `gong` bukan `gōng` |
| 3 | Suku kata dipecah jadi dua box terpisah | `zh` + `ù` bukan `zhù` |
| 4 | Karakter noise di depan/belakang kata | `*zhu`, `'mi`, `—fo` |
| 5 | Varian Unicode asterisk tidak tersaring | `＊zhu`, `∗zhu`, `✱zhu` |
| 6 | PNG original masih ada tulisan Pinyin | Perlu dihapus sebelum masuk CDR |
| 7 | Setelah PNG bersih masuk CDR, Pinyin perlu diinjek ulang | Harus ada VBA macro otomatis |
| 8 | Halaman ilustrasi ikut diproses OCR | Membuang API call percuma |

---

## 2. KRONOLOGI PEROMBAKAN SCRIPT

### 2.1 Kondisi Awal (sebelum sesi ini)

Script terpisah-pisah, tidak ada koordinasi antar script:

```
pinyin_extractor.py        → ekstrak via AWS Rekognition + Qwen-VL (diganti Tencent)
tencent_ocr_postprocess.py → perbaiki JSON output Tencent OCR
json_to_coreldraw.py       → generate VBA inject Pinyin ke CDR
qc_json_analyzer.py        → analisis kualitas JSON
```

**Masalah operasional:**
- Setiap script harus dijalankan manual bergantian
- Tidak ada deteksi ilustrasi otomatis
- Tidak ada masking/erasure Pinyin dari PNG
- Tidak ada failsafe pengecekan apakah Hanzi ikut terhapus
- Output folder berserakan, tidak terstruktur

---

### 2.2 Perbaikan `tencent_ocr_postprocess.py` (v1 → v4)

#### Bug kritis ditemukan
Definisi `NOISE_PREFIX` menggunakan `.split()` yang salah:
```python
# SALAH (split memecah string, bukan buat set karakter)
NOISE_PREFIX = set("* ' - –".split())   # ← bug!

# BENAR
NOISE_PREFIX = set("*'-–")              # ← set karakter
```
Akibatnya karakter `*` tidak tersaring, sehingga `*zhu` lolos ke output.

#### Perbaikan yang dilakukan (v4)

| Versi | Perubahan |
|-------|-----------|
| v1→v2 | Fix definisi `NOISE_PREFIX` menjadi `set(...)` benar |
| v2→v3 | Tambah entri `"*zhu"→"zhū"`, `"e"→"è"`, `"lou"→"lóu"` ke `FULL_WORD_FIXES` |
| v3→v4 | Tambah varian Unicode asterisk `＊∗✱✲` ke NOISE_SET; fix urutan cek (full-word SEBELUM strip) |

#### Urutan prioritas perbaikan tanda nada (final)

```
1. Full-word match RAW (termasuk *zhu, ＊zhu, ∗zhu)
2. Strip karakter noise di depan/belakang
3. Full-word match SETELAH strip
4. Char-level substitusi (6→ó, 0→ō, T→ī, D→ù, J→ū)
5. Merge fragmen berdekatan (zh+ù → zhù, xi+an → xiān)
6. Qwen koreksi untuk yang masih belum bertanda nada
```

#### Hasil perbaikan

| Input Tencent | Sebelum v4 | Setelah v4 |
|---------------|-----------|-----------|
| `*zhu` | perlu cek manual | `zhū` ✓ |
| `lou` | perlu cek manual | `lóu` ✓ |
| `xu` | perlu cek manual | `xū` ✓ |
| `e` | perlu cek manual | `è` ✓ |
| `jin` | `jìn` ✗ (salah nada) | `jīn` ✓ (金, nada 1) |
| `m6` | perlu cek | `mó` ✓ |
| `qTng` | `qTng` ✗ | `qīng` ✓ |
| Perlu cek manual | ~14 kata/halaman | **0–1 kata/halaman** |

---

### 2.3 Keputusan Arsitektur Baru

Semua script dirombak total menjadi **1 script terpadu**: `project15_pipeline.py`

**Keputusan-keputusan kunci:**

| Keputusan | Pilihan | Alasan |
|-----------|---------|--------|
| Sumber OCR | **Tencent GeneralAccurateOCR 100%** | Koordinat akurat, confidence per box, konsisten |
| Role Qwen/LLM | **Hanya koreksi nada Buddhist** | Tencent sudah bisa deteksi teks, Qwen hanya untuk kasus sulit |
| Model Qwen | `qwen3-vl-plus` | Sisa kuota 821k, visual-language, bisa konteks naskah |
| Hapus Pinyin dari PNG | **Fill putih biasa** | Cepat, background buku memang putih, tidak perlu inpainting |
| Deteksi ilustrasi | **Analisis kontur OpenCV** | Tidak perlu API, cepat, akurat untuk pola halaman teks |
| Struktur output | **6 sub-folder terpisah** | Mudah resume, mudah debug per stage |

---

## 3. ARSITEKTUR PIPELINE TERPADU

```
D:\PROJECT-15\OUTPUT\DESKEW\KATERN XXX\*.png
              │
              │   (Input: PNG deskewed, resolusi tinggi)
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 1 — DETEKSI ILUSTRASI                           ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Skip halaman yang tidak perlu diproses OCR   │
│  Metode : Analisis kontur dengan OpenCV                │
│                                                         │
│  Langkah:                                               │
│  1. Baca PNG → grayscale → threshold Otsu              │
│  2. Hitung rasio piksel hitam                          │
│     < 0.003 (0.3%) → halaman kosong → SKIP            │
│  3. Dilasi morfologi → temukan kontur                  │
│  4. Filter kontur ukuran Hanzi (800–25000 px²)         │
│     < 3 kontur Hanzi → halaman ilustrasi → SKIP        │
│                                                         │
│  Output: lanjut ke Stage 2 ATAU SKIP dengan alasan     │
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 2 — TENCENT OCR                                 ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Deteksi semua teks dengan koordinat box      │
│  API    : GeneralAccurateOCR                           │
│  Auth   : TC3-HMAC-SHA256 (generate signature lokal)  │
│                                                         │
│  Langkah:                                               │
│  1. Encode PNG → Base64                                │
│  2. Generate signature Tencent Cloud                   │
│  3. POST ke https://ocr.tencentcloudapi.com            │
│  4. Parse response: teks + polygon koordinat tiap box  │
│  5. Simpan JSON mentah (semua box: Hanzi + Pinyin)     │
│                                                         │
│  Format JSON output:                                    │
│  {                                                      │
│    "file": "123.png",                                  │
│    "img_w": 3508, "img_h": 2480,                       │
│    "detections": [                                      │
│      {"text":"南無", "x1":100, "y1":50,                │
│       "x2":200, "y2":150, "confidence":98.5}           │
│    ]                                                    │
│  }                                                      │
│                                                         │
│  Simpan → 01_OCR_JSON\KATERN XXX\                      │
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 3 — POSTPROCESS + QWEN KOREKSI NADA            ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Hasilkan JSON Pinyin bersih + tanda nada baku│
│                                                         │
│  A. KLASIFIKASI setiap deteksi box:                    │
│     • Hanzi (ada karakter CJK U+4E00–U+9FFF) → BUANG  │
│     • Tanda baca Buddhist (。○，、：；) → BUANG       │
│     • Angka, teks pendek 1 karakter → BUANG           │
│     • Confidence < 65 → BUANG                         │
│     • Latin/Pinyin → LANJUT diproses                  │
│                                                         │
│  B. PERBAIKAN RULE-BASED (urutan ketat):               │
│     1) Full-word match RAW (tangkap *zhu, ＊zhu dll)  │
│     2) Strip noise depan/belakang                      │
│     3) Full-word match setelah strip                   │
│     4) Char substitusi: 6→ó, 0→ō, T→ī, D→ù, J→ū    │
│     5) Merge pasangan: zh+ù→zhù, xi+an→xiān dll       │
│                                                         │
│  C. QWEN KOREKSI (hanya kata yang masih needs_check):  │
│     • needs_check = tidak ada tanda nada setelah rule  │
│     • Kirim batch ke qwen3-vl-plus via DashScope API  │
│     • System prompt: ahli ortografi Pinyin Buddhis     │
│     • Aturan wajib dalam prompt:                       │
│       - "南無" = ná mó (transliterasi Skt, bukan nā)  │
│       - "無" bermakna = wú                             │
│       - Output hanya JSON array, panjang sama          │
│     • Response divalidasi panjang sebelum diterima     │
│                                                         │
│  Simpan → 02_PINYIN_FIXED\KATERN XXX\                  │
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 4 — MASKING PINYIN (fill putih)                ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Hapus tulisan Pinyin dari PNG, Hanzi aman   │
│                                                         │
│  Langkah:                                               │
│  1. Baca PNG original dengan OpenCV                    │
│  2. Hitung scale factor (jika dimensi berbeda saat OCR)│
│     scale_x = width_actual / img_w_saat_OCR            │
│  3. Untuk setiap box Pinyin di JSON fixed:             │
│     a. Scale koordinat ke dimensi actual               │
│     b. Tambah padding 3px di sekeliling box            │
│     c. Clip agar tidak keluar batas gambar             │
│     d. Fill area dengan putih (255, 255, 255)          │
│  4. Simpan PNG hasil masking                           │
│                                                         │
│  MENGAPA HANZI AMAN:                                   │
│  • Hanya box yang terklasifikasi "Pinyin" yang dihapus │
│  • Box Hanzi jauh lebih besar dari box Pinyin         │
│  • Box Hanzi tidak masuk ke JSON fixed (sudah dibuang) │
│                                                         │
│  Simpan → 03_PNG_CLEAN\KATERN XXX\                     │
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 5 — FAILSAFE DIFF                               ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Verifikasi matematis bahwa Hanzi tidak hilang│
│                                                         │
│  Metode perbandingan kontur:                           │
│  1. Baca gambar ORIGINAL dan gambar CLEAN              │
│  2. Threshold + dilate dengan kernel 5×5 (2 iterasi)  │
│  3. findContours → filter area ≥ 800px² (ukuran Hanzi) │
│  4. Hitung: jumlah kontur + total area piksel          │
│  5. loss_ratio = (area_orig - area_clean) / area_orig  │
│  6. Jika loss_ratio > 5% → STATUS ERROR               │
│                                                         │
│  Contoh laporan OK:                                    │
│    Original  : 847 kontur, area = 4.200.000 px²        │
│    After mask: 847 kontur, area = 4.192.000 px²        │
│    Kehilangan: 0.19% → OK ✓                           │
│                                                         │
│  Contoh laporan ERROR:                                 │
│    Original  : 847 kontur, area = 4.200.000 px²        │
│    After mask: 791 kontur, area = 3.900.000 px²        │
│    Kehilangan: 7.14% → !! PERIKSA MANUAL ✗            │
│                                                         │
│  Simpan → 04_FAILSAFE_REPORT\KATERN XXX\               │
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 6 — VBA: INJECT PNG BERSIH KE CDR             ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Macro CorelDraw untuk import PNG bersih      │
│                                                         │
│  Generate file .bas berisi:                            │
│  • Sub InjectCleanPNG() — satu Sub untuk semua halaman │
│  • Setiap PNG: Import sebagai bitmap linked            │
│  • Posisi: (0,0) = sudut kiri bawah halaman CDR       │
│  • Ukuran: sama dengan ukuran halaman CDR             │
│  • Error handling per gambar                          │
│  • Laporan akhir: berhasil/gagal berapa               │
│                                                         │
│  Simpan → 05_VBA_INJECT_PNG\KATERN XXX\               │
              │
              ▼
╔═════════════════════════════════════════════════════════╗
║  STAGE 7 — VBA: INJECT TEKS PINYIN KE CDR            ║
╚═════════════════════════════════════════════════════════╝
│  Tujuan : Macro CorelDraw untuk inject teks Pinyin     │
│                                                         │
│  Konversi koordinat pixel → milimeter CDR:             │
│    x_mm = (cx_px / img_w) × 297.638                   │
│    y_mm = 230.119 − (cy_px / img_h) × 210.269         │
│                                                         │
│  Generate file .bas berisi:                            │
│  • Sub InjectPinyin() — entry point                    │
│  • 1 Sub per halaman (hindari "Procedure too large")   │
│  • Function AddPinyinText() — helper teks artistik     │
│  • Font: Noto Sans Condensed, 12pt                    │
│  • Setiap kata: CreateArtisticText di posisi tepat     │
│  • Auto-center horizontal per kata                    │
│  • Laporan akhir: berhasil/gagal berapa               │
│                                                         │
│  Simpan → 06_VBA_INJECT_PINYIN\KATERN XXX\            │
```

---

## 4. STRUKTUR FILE OUTPUT LENGKAP

```
D:\PROJECT-15\OUTPUT\TENCENT\
│
├── 01_OCR_JSON\
│   └── KATERN 6\
│       ├── 123.json      ← Tencent raw: semua box (Hanzi+Pinyin+koordinat)
│       ├── 124.json
│       └── ...
│
├── 02_PINYIN_FIXED\
│   └── KATERN 6\
│       ├── 123.json      ← Hanya Pinyin bersih, tanda nada sudah baku
│       ├── 124.json
│       └── ...
│
├── 03_PNG_CLEAN\
│   └── KATERN 6\
│       ├── 123.png       ← PNG tanpa Pinyin, Hanzi 100% utuh
│       ├── 124.png
│       └── ...
│
├── 04_FAILSAFE_REPORT\
│   └── KATERN 6\
│       ├── 123.txt       ← laporan OK / ERROR + persentase kehilangan
│       ├── 124.txt
│       └── ...
│
├── 05_VBA_INJECT_PNG\
│   └── KATERN 6\
│       └── inject_png_katern6.bas    ← macro import PNG bersih ke CDR
│
├── 06_VBA_INJECT_PINYIN\
│   └── KATERN 6\
│       └── inject_pinyin_katern6.bas ← macro inject teks Pinyin ke CDR
│
└── LOGS\
    └── pipeline_KATERN_6_20260629_143022.log  ← log lengkap per sesi
```

---

## 5. TABEL KONVERSI TANDA NADA (FULL_WORD_FIXES UTAMA)

| Input Tencent | Output Baku | Keterangan |
|---------------|-------------|-----------|
| `*zhu`, `＊zhu` | `zhū` | Karakter 諸, noise asterisk |
| `m6` | `mó` | OCR `ó` → `6` |
| `qTng` | `qīng` | OCR `ī` → `T` |
| `zhD` | `zhù` | OCR `ù` → `D` |
| `e` | `è` | Karakter 惡 |
| `lou` | `lóu` | Karakter 樓 |
| `xu` | `xū` | Karakter 虛 |
| `jin` | `jīn` | Karakter 金 (nada 1, bukan jìn) |
| `na mo` | `ná mó` | 南無, transliterasi Skt |
| `gong` | `gōng` | Karakter 功/宮 |
| `qing` | `qīng` | Karakter 清/請 |
| `zh`+`ù` | `zhù` | Merge fragmen |
| `xi`+`an` | `xiān` | Merge fragmen |

---

## 6. ATURAN KHUSUS BUDDHIST

| Frasa | Pinyin Baku | Penjelasan |
|-------|-------------|-----------|
| 南無 | **ná mó** | Transliterasi Sansekerta "Namas", BUKAN "nā mó" |
| 無量 | wú liàng | "無" bermakna = wú |
| 無上 | wú shàng | "無" bermakna = wú |
| 菩薩 | pú sà | Bodhisattva |
| 阿彌陀 | ā mí tuó | Amitābha |
| 觀世音 | guān shì yīn | Avalokiteśvara |

---

## 7. PARAMETER TEKNIS CORELDRAW VBA

| Parameter | Nilai |
|-----------|-------|
| `PAGE_W_MM` | 297.638 mm |
| `PAGE_H_MM` | 210.269 mm |
| `Y_OFFSET_MM` | 230.119 mm |
| Font | Noto Sans Condensed |
| Ukuran font | 12 pt |
| Unit CDR | `cdrMillimeter` (nilai = 4) |

---

## 8. HARAPAN HASIL AKHIR

Setelah pipeline selesai untuk satu katern:

```
SEBELUM pipeline:
  CDR katern 6 → halaman dengan Hanzi + Pinyin menyatu di gambar PNG
  → susah edit, font berbeda-beda, tidak bisa search teks

SESUDAH pipeline:
  CDR katern 6 → halaman dengan:
  [LAYER 1] PNG bersih (Hanzi saja, tanpa Pinyin asal)
  [LAYER 2] Teks Pinyin sebagai objek vektor, font seragam,
            posisi tepat di atas/samping Hanzi yang sesuai
  → bisa edit, font konsisten, bisa search, bisa resize
```

**Manfaat konkret:**
- Pinyin yang selama ini "terjebak" di gambar raster kini jadi teks sejati di CDR
- Tanda nada sudah benar menurut standar baca Buddhis baku
- Semua 6 Katern (6–12+) bisa diproses batch otomatis
- Failsafe memastikan tidak ada Hanzi yang ikut hilang

---

## 9. ALUR KERJA OPERATOR (SOP)

```
1. Jalankan pipeline:
   python project15_pipeline.py --katern "KATERN 6" --verbose

2. Cek failsafe report di 04_FAILSAFE_REPORT\
   → Jika ada ERROR: buka PNG original vs PNG clean, cek visual

3. Buka CDR katern yang sesuai di CorelDraw

4. Stage 6 — Import PNG bersih:
   Tools → Macros → Edit Macros → File → Import
   → Pilih inject_png_katern6.bas
   → Jalankan Sub InjectCleanPNG()

5. Stage 7 — Inject teks Pinyin:
   Tools → Macros → Edit Macros → File → Import
   → Pilih inject_pinyin_katern6.bas
   → Jalankan Sub InjectPinyin()

6. Review hasil visual di CorelDraw
   → Jika ada Pinyin yang posisinya kurang tepat: edit manual di CDR
   → Simpan CDR

7. Export PDF/print
```

---

*Dokumen ini dibuat otomatis oleh rekap session PROJECT-15 — 29 Juni 2026*
