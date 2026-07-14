# REKAP GABUNGAN — PROJECT 15 (UPDATE FINAL)
**Buku Sembahyang Vihara Setia Budi, Jilid 1**
**Update: 22 Juni 2026 — Sesi Replit**

---

## STATUS KESELURUHAN

| Tahap | Status | Keterangan |
|-------|--------|-----------|
| **1. Erase Pinyin lama** | ✅ **SELESAI** | 537 file, 100% PASS, K6–K28 |
| **2. Ekstrak teks + koordinat pinyin** | 🔄 **SIAP JALAN** | Script OK, test PASS, tunggu API key baru |
| **3. Generate + inject VBA CorelDraw** | ✅ **SCRIPT SIAP** | `json_to_coreldraw.py` sudah dibuat |

---

## KEPUTUSAN ARSITEKTUR (dikonfirmasi 22 Juni 2026)

| Pertanyaan | Jawaban |
|-----------|---------|
| CDR per katern sudah ada? | **YA** — K6–K28 sudah ada, K1–K5 selesai manual kemarin |
| Hanzi + Pinyin di layer apa? | **SATU LAYER** — supaya sinkron saat naik plat & cetak |
| Font pinyin baru? | **Noto Sans Condensed, 12pt** |
| Halaman skip nomor? | **Ada**, kemungkinan 2 halaman. Jika terskip = halaman kosong, tidak ada pinyin |
| Squeeze kapan? | Jika teks pinyin **melebihi lebar slot** (x2−x1 dari JSON) → compress horizontal. Minimum 40% |

---

## TAHAP 1 — ERASE PINYIN LAMA ✅ SELESAI

### Ringkasan Final
- **Script**: `rekognition_clean_1782107121980.py` + `rekognition_clean_warn_retry.py`
- **Metode**: AWS Rekognition DetectText → rectangular fill erase + split-region (2× API call per halaman)
- **Hasil**: **537 file, 23 katern (K6–K28), 100% PASS**
- **Output**: `D:\PROJECT-15\OUTPUT\REKOGNITION_CLEAN\KATERN X\`
- **QC report**: `D:\PROJECT-15\OUTPUT\REKOGNITION_QC\KATERN X\qc_report.csv`
- **Log gabungan**: `D:\PROJECT-15\LOGS\qc_report6.csv` – `qc_report28.csv`

### Masalah yang Diperbaiki
| Masalah | Solusi |
|---------|--------|
| AWS Rekognition limit ~100 deteksi/halaman | Split-region: TOP (0–58%) + BOT (50–100%), dedup IoU |
| K9/K10 halaman padat (240+ elemen) | Split-region → 104–116 box/halaman |
| 41 WARN + 1 FAIL dari run pertama | `rekognition_clean_warn_retry.py` → semua PASS |
| 207.png K9 butuh 3× retry | PASS di run ke-3 |

---

## TAHAP 2 — EKSTRAK TEKS + KOORDINAT PINYIN 🔄

### Script: `pinyin_extractor.py`
**Lokasi**: `D:\PROJECT-15\SCRIPTS\pinyin_extractor.py`

### Prinsip KRITIS
> **Sumber deteksi = DESKEW (pinyin masih ada), BUKAN CLEAN**
> CLEAN images sudah dihapus pinyinnya → Rekognition hanya dapat 0–2 deteksi
> DESKEW images → Rekognition dapat 100–116 deteksi/halaman ✅

### Alur Internal
```
DESKEW\KATERN X\{nnn}.png
  ↓
[1] Rekognition split-region (TOP 0–58% + BOT 50–100%)
    → teks + koordinat (x1,y1,x2,y2) tiap pinyin
  ↓
[2] Dedup IoU + sort by kolom (kiri→kanan, atas→bawah)
  ↓
[3] Qwen-VL baca teks dari gambar yang sama (flag --qwen)
    Model: qwen3-vl-30b-a3b-instruct (988K token)
    Backup: qwen3-vl-flash (999K token)
  ↓
[4] Merge: koordinat dari Rekognition, teks dikoreksi Qwen
  ↓
[5] Simpan JSON per halaman
    → D:\PROJECT-15\OUTPUT\PINYIN_JSON\KATERN X\{nnn}.json
```

### Format JSON Output
```json
{
  "file": "187.png",
  "katern": "KATERN 9",
  "img_w": 2860,
  "img_h": 4080,
  "model": "hybrid",
  "n_pinyin": 107,
  "pinyin": [
    {
      "text": "pú",
      "x1": 239, "y1": 731, "x2": 326, "y2": 810,
      "cx": 282, "cy": 770,
      "confidence": 98.8,
      "source": "hybrid"
    }
  ]
}
```

### Cara Pakai
```powershell
# Test 1 gambar konten dulu:
python pinyin_extractor.py "KATERN 9" --test --qwen

# Full run 1 katern:
python pinyin_extractor.py "KATERN 9" --qwen

# SEMUA katern + resume (skip JSON yang sudah ada):
python pinyin_extractor.py --qwen --resume
```

### Konfigurasi di Atas Script (edit sebelum run)
```python
DASHSCOPE_API_KEY  = "ISI_API_KEY_BARU"   # ← generate key baru di DashScope
DASHSCOPE_BASE_URL = "https://ws-ti8up1s96zt8mvq6.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
```

### Perbaikan yang Sudah Dilakukan Sesi Ini
| # | Masalah | Perbaikan |
|---|---------|-----------|
| 1 | Test mode pilih `000.png` (cover, 0 pinyin) | Baca QC report → pilih `n_pinyin_cc > 50` |
| 2 | Sumber = CLEAN → hanya 2 deteksi | Ganti ke DESKEW → 107 deteksi ✅ |
| 3 | Qwen 401 error (URL salah) | Hardcode `DASHSCOPE_BASE_URL` workspace MaaS |
| 4 | API key env var tidak terbaca | Konstanta di script, env var sebagai fallback |

### Hasil Test (22 Juni 2026, 15:21 WIB)
```
Gambar     : KATERN 9 / 187.png (2860×4080px)
Rekognition: 107 deteksi ← cocok persis dengan QC report
Qwen-VL    : 91 valid
Merge      : 58/107 cocok teks, 49 pakai Rekognition
Final      : 107 entri, model=hybrid ✅

Contoh:
  'pú'    @ (239,731)–(326,810) conf=98.8 hybrid
  'sà'    @ (243,941)–(324,1013) conf=98.9 hybrid
  'zhì'   @ (243,315)–(356,387) conf=96.3 hybrid
  'chēng' @ (239,527)–(435,602) conf=95.8 hybrid
```

### Estimasi Full Run
| Item | Angka |
|------|-------|
| Total halaman konten | ~480 halaman |
| Waktu per halaman | ~15 detik |
| Total estimasi | **~2 jam** |
| Token 30b-instruct | 988K → cukup ~490 halaman |
| Overflow ke flash | `qwen3-vl-flash` (999K tersisa) |

---

## TAHAP 3 — CORELDRAW VBA SISIP PINYIN VEKTOR ✅ SCRIPT SIAP

### Dua Script yang Dibutuhkan

| Script | Bahasa | Fungsi |
|--------|--------|--------|
| `json_to_coreldraw.py` | Python | Baca JSON → generate file `.bas` VBA |
| `Inject_KATERN_X.bas` | VBA | Dijalankan di CorelDraw → sisip teks pinyin |

---

### Script 1: `json_to_coreldraw.py`

**Cara Pakai**:
```powershell
# Generate VBA untuk 1 katern:
python json_to_coreldraw.py "KATERN 9"

# Preview tanpa tulis file:
python json_to_coreldraw.py "KATERN 9" --dry

# Generate semua katern sekaligus:
python json_to_coreldraw.py
```

**Output**: `D:\PROJECT-15\VBA_MACROS\Inject_KATERN_9.bas`

**Yang dilakukan script ini**:
1. Baca semua `*.json` dari `PINYIN_JSON\KATERN X\`
2. Baca `katern_map.json` → tahu halaman mana = sisi kiri/kanan CDR
3. Hitung `x_cdr`, `y_cdr` per entri pinyin (dengan **Y-invert**)
4. Hitung `available_width_mm` = slot lebar dari JSON
5. Clamp koordinat ke batas workspace
6. Generate kode VBA lengkap → `Inject_KATERN_X.bas`

---

### Script 2: `Inject_KATERN_X.bas` (Auto-generated)

**Cara Pakai di CorelDraw**:
```
1. Buka file CDR KATERN X di CorelDraw
2. Tools → Macros → Run Macro
3. Pilih file Inject_KATERN_X.bas
4. Jalankan Sub InjectPinyinKATERNX
```

**Struktur VBA**:
```
Sub InjectPinyinKATERN9()        ← entry point utama
  Sub InjectPage1_KATERN9()     ← per CDR page
  Sub InjectPage2_KATERN9()
  ...
  Sub InsertOnePinyin()         ← sisip 1 entri (helper)
  Function GetOrCreateLayer()   ← buat layer jika belum ada
```

**Logika Squeeze (per entri pinyin)**:
```vba
' Ukur lebar teks aktual setelah disisip
actualW = shp.SizeWidth

' Hitung squeeze jika melebihi slot
scaleX = 100.0
If actualW > avail_w_mm Then
    scaleX = (avail_w_mm / actualW) * 100
    If scaleX < 40.0 Then scaleX = 40.0   ' minimum 40%
End If

' Terapkan squeeze horizontal
If scaleX < 99.9 Then shp.Stretch scaleX, 100.0

' Center di posisi cx
shp.SetPosition cx_mm - (shp.SizeWidth / 2), cy_mm
```

---

### Formula Konversi Koordinat (KRITIS — Y di-invert)
```
PNG origin   = kiri-atas
CDR origin   = kiri-bawah
→ Y HARUS di-invert

Workspace per CDR page:
  Sisi KIRI  : x 20.145mm – 175.54mm  | y 19.85mm – 230.119mm
  Sisi KANAN : x 204.459mm – 359.855mm | y sama
  Lebar/Tinggi: 155.39mm × 210.269mm

Halaman KIRI:
  x_cdr = 20.145  + (cx_px / img_w) × 155.39   [mm]
  y_cdr = 230.119 − (cy_px / img_h) × 210.269  [mm]

Halaman KANAN:
  x_cdr = 204.459 + (cx_px / img_w) × 155.39   [mm]
  y_cdr = 230.119 − (cy_px / img_h) × 210.269  [mm]
```

---

### File Pendukung: `katern_map.json`
**Lokasi**: `D:\PROJECT-15\SCRIPTS\katern_map.json`

Berisi mapping halaman buku → CDR page + sisi kiri/kanan:
```json
"KATERN 9": {
  "cdr_pages": [
    {"page": 1, "kiri": "195.png", "kanan": "196.png"},
    {"page": 2, "kiri": "198.png", "kanan": "200.png"},
    ...
  ]
}
```

⚠️ **Mapping K6–K10 sudah diisi (estimasi dari QC report).**
⚠️ **K11–K28 WAJIB diverifikasi dari PDF katern asli sebelum generate VBA.**
Jika `katern_map.json` tidak punya entry untuk katern tertentu → script pakai mapping sequential otomatis.

---

## IMPLEMENTASI TAHAP 3 — LANGKAH EKSEKUSI

```
[A] Generate API key baru di DashScope
    → isi DASHSCOPE_API_KEY di pinyin_extractor.py

[B] Full run Tahap 2:
    python pinyin_extractor.py --qwen --resume
    (~2 jam untuk semua katern)

[C] Verifikasi katern_map.json untuk K11–K28
    → buka PDF tiap katern, konfirmasi urutan halaman kiri/kanan

[D] Generate VBA untuk semua katern:
    python json_to_coreldraw.py
    → output: D:\PROJECT-15\VBA_MACROS\Inject_KATERN_6.bas ... Inject_KATERN_28.bas

[E] PILOT di CorelDraw — KATERN 9 dulu (paling banyak data):
    1. Pastikan Noto Sans Condensed terinstall
    2. Buka CDR KATERN 9
    3. Tools → Macros → Run → Inject_KATERN9.bas
    4. Validasi visual:
       ✓ Pinyin di posisi benar (atas/samping Hanzi)?
       ✓ Tidak ada pinyin keluar workspace?
       ✓ Squeeze berjalan untuk 'zhuāng', 'chéng', dll?
       ✓ Halaman cover ter-skip?

[F] Batch semua katern setelah pilot OK:
    Jalankan Inject_KATERN_X.bas satu per satu di CorelDraw
```

---

## RISIKO & MITIGASI

| # | Risiko | Dampak | Mitigasi |
|---|--------|--------|---------|
| R1 | Mapping kiri/kanan salah | Tinggi | Verifikasi `katern_map.json` dari PDF sebelum generate VBA |
| R2 | Y-invert tidak presisi | Sedang | Test pilot 1 halaman, bandingkan dengan posisi scan asli |
| R3 | Font Noto Sans belum install | Tinggi | Install dulu sebelum jalankan macro |
| R4 | Squeeze < 40% → teks tidak terbaca | Sedang | Batas MIN_SQUEEZE=40% di script; manual touch jika ada |
| R5 | Halaman skip nomor → CDR page off-by-one | Tinggi | Konfirmasi di `katern_map.json` per PDF |
| R6 | Token Qwen 30b habis di tengah run | Rendah | Auto-fallback ke `qwen3-vl-flash` (999K tersisa) |
| R7 | 49/107 entri pakai teks Rekognition (tanpa nada akurat) | Rendah | Cek manual di CorelDraw; atau rerun dengan `--qwen` lebih agresif |
| R8 | 220.png FAIL/corrupt | Rendah | Skip otomatis; tangani manual di CorelDraw |
| R9 | VBA timeout halaman >100 entri | Rendah | Macro sudah dibagi per CDR page (sub terpisah) |

---

## DAFTAR SCRIPT AKTIF (per 22 Juni 2026)

| Script | Lokasi | Fungsi | Status |
|--------|--------|--------|--------|
| `rekognition_clean_1782107121980.py` | SCRIPTS\ | Erase pinyin pipeline utama | ✅ Selesai |
| `rekognition_clean_warn_retry.py` | SCRIPTS\ | Retry WARN/FAIL split-region | ✅ Selesai |
| `collect_qc_reports.py` | SCRIPTS\ | Kumpulkan qc_report.csv ke LOGS | ✅ Selesai |
| `pinyin_extractor.py` | SCRIPTS\ | Baca teks+koordinat dari DESKEW | 🔄 Siap, tunggu API key |
| `json_to_coreldraw.py` | SCRIPTS\ | Generate VBA .bas dari JSON | ✅ **Baru dibuat** |
| `katern_map.json` | SCRIPTS\ | Mapping halaman→CDR page | ✅ **Baru dibuat** (K6–K10, K11–K28 perlu verifikasi) |
| `Inject_KATERN_X.bas` | VBA_MACROS\ | Macro sisip pinyin CorelDraw | ⏳ Di-generate oleh `json_to_coreldraw.py` |

---

## STRUKTUR FOLDER OUTPUT

```
D:\PROJECT-15\
├── OUTPUT\
│   ├── DESKEW\KATERN X\          ← sumber deteksi Tahap 2 (pinyin masih ada)
│   ├── REKOGNITION_CLEAN\KATERN X\ ← hasil Tahap 1 (pinyin sudah dihapus)
│   ├── REKOGNITION_QC\KATERN X\  ← QC report per katern
│   └── PINYIN_JSON\KATERN X\     ← output Tahap 2 (JSON teks+koordinat)
├── VBA_MACROS\
│   ├── Inject_KATERN6.bas        ← output Tahap 3 (auto-generated)
│   ├── Inject_KATERN7.bas
│   └── ... dst
├── SCRIPTS\
│   ├── pinyin_extractor.py
│   ├── json_to_coreldraw.py
│   └── katern_map.json
└── LOGS\
    ├── qc_report6.csv – qc_report28.csv
    └── pinyin_extractor_KATERN_X.log
```

---

## AKSI KONKRET SEKARANG (urutan)

```
1. ▶️  GENERATE API KEY BARU di DashScope/MaaS
       → isi DASHSCOPE_API_KEY di pinyin_extractor.py
       → jalankan: python pinyin_extractor.py --qwen --resume

2. 📋  VERIFIKASI katern_map.json untuk K11–K28
       → buka PDF tiap katern
       → konfirmasi urutan fisik halaman kiri/kanan per CDR page

3. ⚙️  GENERATE VBA (setelah Tahap 2 selesai):
       python json_to_coreldraw.py

4. 🖥️  PILOT CORELDRAW — KATERN 9:
       → install Noto Sans Condensed jika belum
       → jalankan Inject_KATERN9.bas
       → validasi visual

5. 🔁  BATCH KATERN 6–28 setelah pilot OK
```

---

*Rekap ini menggantikan versi sebelumnya (22 Juni 2026, 15:30 WIB).*
*Pivot ECS/Omni tetap DIBATALKAN. K1–K5 sudah selesai manual.*
