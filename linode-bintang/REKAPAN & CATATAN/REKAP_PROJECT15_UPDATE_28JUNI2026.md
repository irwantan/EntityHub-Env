# REKAP PROJECT 15
## Buku Sembahyang Vihara Setia Budi — Jilid 1
## Penggantian Pinyin Cetak → Pinyin Vektor di CorelDraw

**Tanggal rekap:** 28 Juni 2026  
**Status keseluruhan:** Stage 1 ✅ SELESAI | Stage 2 ✅ SELESAI (QC + Rerun pending) | Stage 3 🔲 BELUM MULAI

---

## GAMBARAN UMUM PROYEK

Naskah lama menggunakan pinyin tercetak (raster) yang bercampur dengan karakter Hanzi di file scan. Tujuan proyek:
1. **Hapus pinyin lama** dari gambar scan menggunakan AWS Rekognition (inpainting)
2. **Ekstrak pinyin baru** dari gambar DESKEW dengan koordinat presisi
3. **Generate macro VBA** untuk CorelDraw agar pinyin vektor diinjeksi ke file CDR

---

## STRUKTUR FOLDER

```
D:\PROJECT-15\
├── INPUT\
│   └── PDF asli per katern
├── OUTPUT\
│   ├── DESKEW\              ← Input Stage 2 (gambar asli, pinyin masih ada)
│   │   └── KATERN X\*.png
│   ├── CLEAN\               ← Output Stage 1 (pinyin sudah dihapus)
│   │   └── KATERN X\*.png
│   └── PINYIN_JSON_REPLIT\  ← Output Stage 2 (koordinat + teks pinyin)
│       └── KATERN X\*.json
├── LOGS\
│   ├── qc_json_tahap2.csv           ← Hasil QC Stage 2
│   └── rerun_zero_pages.bat         ← (di-generate otomatis) perintah re-run
└── CDR\                     ← File CorelDraw (target Stage 3)
    └── KATERN X\*.cdr
```

---

## STAGE 1 — HAPUS PINYIN LAMA ✅ SELESAI

**Tool:** AWS Rekognition + OpenCV inpainting  
**Script:** `rekognition_clean_warn_retry.py`  
**Cakupan:** K6–K28 (537 file); K1–K5 dikerjakan manual sebelum pipeline  
**Hasil:** 537 file, **100% PASS** — semua pinyin lama terhapus

---

## STAGE 2 — EKSTRAK PINYIN BARU ✅ SELESAI (QC + Rerun pending)

### Script Utama
**File:** `pinyin_ext_rerun_replit.py`  

**Flag yang tersedia:**
```bash
python pinyin_ext_rerun_replit.py --resume              # lanjut tanpa overwrite
python pinyin_ext_rerun_replit.py --rerun-zero          # re-run semua yg 0 pinyin
python pinyin_ext_rerun_replit.py "KATERN 11" --pages 003,244,246
```

**API Key:** dibaca dari environment variable otomatis:
```cmd
set DASHSCOPE_API_KEY=sk-xxxx
python pinyin_ext_rerun_replit.py ...
```

### Input / Output
| | Path |
|---|---|
| **Input gambar** | `D:\PROJECT-15\OUTPUT\DESKEW\KATERN X\*.png` |
| **Output JSON** | `D:\PROJECT-15\OUTPUT\PINYIN_JSON_REPLIT\KATERN X\*.json` |

> ⚠️ Input adalah folder **DESKEW** (pinyin masih kelihatan), BUKAN folder CLEAN.

### Model yang Digunakan
| Komponen | Model/Tool | Fungsi |
|---|---|---|
| Koordinat | AWS Rekognition | Deteksi bounding box pinyin |
| Teks | Qwen-VL primary: `qwen3-vl-235b-a22b-thinking` | Baca + koreksi teks pinyin |
| Fallback 1 | `qwen3-vl-30b-a3b-thinking` | Jika primary gagal |
| Fallback 2 | `qwen3-vl-plus` | Jika fallback 1 gagal |
| Endpoint | `https://ws-4ljejcvn8v9wvmny.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` | Alibaba MaaS |

### Format JSON Output
```json
{
  "file": "222.png",
  "katern": "KATERN 10",
  "img_w": 2498,
  "img_h": 4006,
  "model": "hybrid",
  "n_pinyin": 80,
  "n_koordinat_null": 0,
  "pinyin": [
    { "text": "nā", "index": 0, "x1": 2280, "y1": 84, "x2": 2362, "y2": 153 }
  ],
  "daftar_koreksi": ["nā (ná)", "mó (mou)"]
}
```

---

## HASIL QC STAGE 2 (Analisis 28 Juni 2026)

### Temuan Penting — Tanda Nada
> **KONFIRMASI:** Buku ini menggunakan **"ná mó"** (南ná 無mó), **BUKAN "nā mó"**.  
> Dikonfirmasi langsung dari foto halaman 652 dan 653.  
> Semua peringatan "NADA SALAH" di QC script adalah **FALSE POSITIVE** dan sudah dihapus.

### Ringkasan Masalah Nyata

| Jenis Masalah | Jumlah Halaman | Tindakan |
|---|---|---|
| 0 pinyin (Qwen gagal) | ≥12 halaman | RE-RUN |
| Koordinat null | 2 file (K11/247: 57 null, K18/419: 2 null) | RE-RUN |
| Bug Qwen mǒ berulang | 2 file (K18/425, K20/479) | RE-RUN |
| "NADA SALAH" ná mó | Ratusan entri | ❌ FALSE POSITIVE — ABAIKAN |

### Daftar Halaman Perlu Di-Rerun (dari QC CSV)

| Katern | Halaman | Alasan |
|--------|---------|--------|
| K10 | 000, 229 | 0 pinyin |
| K11 | 003, 244, 246 | 0 pinyin |
| K11 | 247 | 57 koordinat null |
| K15 | 355 | 0 pinyin |
| K17 | 409 | 0 pinyin |
| K18 | 416 | 0 pinyin |
| K18 | 419 | 2 koordinat null |
| K18 | 425 | Bug mǒ (12x) |
| K20 | 465, 478 | 0 pinyin |
| K20 | 479 | Bug mǒ (13x) |
| K21 | 496, 498, 500 | 0 pinyin |
| K22 | 510 | 0 pinyin |
| K22–K28 | (lihat CSV) | Cek manual |

---

## LANGKAH BERIKUTNYA (URUTAN PRIORITAS)

### ⬜ LANGKAH A — Jalankan Re-run Otomatis

```cmd
set DASHSCOPE_API_KEY=sk-xxxx
python generate_rerun_commands.py
```
→ Script ini baca `qc_json_tahap2.csv` → cetak semua perintah → simpan `rerun_zero_pages.bat`

Lalu jalankan:
```cmd
D:\PROJECT-15\LOGS\rerun_zero_pages.bat
```

### ⬜ LANGKAH B — QC Ulang Setelah Rerun

```cmd
python qc_json_analyzer.py
```
→ Pastikan tidak ada lagi halaman dengan `n_pinyin == 0` (kecuali halaman dekoratif/judul)

### ⬜ LANGKAH C — Stage 3: Generate VBA Macro

Script `json_to_coreldraw.py` (belum dibuat) — baca semua JSON → generate file `.bas` per katern.

---

## STAGE 3 — GENERATE VBA MACRO CORELDRAW 🔲 BELUM MULAI

### Spesifikasi Teknis CorelDraw
| Parameter | Nilai |
|---|---|
| Font | Noto Sans Condensed |
| Ukuran font | 12pt |
| Layer | Hanzi + Pinyin dalam SATU layer |
| Ruang kerja | sesuai dimensi katern (mm) |
| Resolusi gambar | sesuai img_w / img_h di JSON |

### Formula Konversi Koordinat (pixel → mm CDR)
```
cx_px = (x1 + x2) / 2
cy_px = (y1 + y2) / 2

x_cdr = (cx_px / img_w) × lebar_halaman_mm
y_cdr = 230.119 − (cy_px / img_h) × 210.269    ← Y di-invert (CDR Y=0 di bawah)
```

### Output Stage 3
```
D:\PROJECT-15\OUTPUT\VBA_MACROS\
└── KATERN X\inject_katernX.bas    ← satu file per katern
```

### Alur Penggunaan di CorelDraw
1. Buka file CDR katern yang sudah bersih (dari Stage 1)
2. Tools → Macros → Load VBA → pilih file `.bas`
3. Jalankan macro → pinyin vektor otomatis ditempatkan di posisi yang tepat
4. Validasi visual → koreksi manual posisi jika perlu

---

## KONFIGURASI API & TOOLS

```
AWS_REGION  : ap-southeast-1
AWS_PROFILE : default
DASHSCOPE_API_KEY : dari env variable (set DASHSCOPE_API_KEY=sk-xxx)
```

---

## PETA KATERN — STATUS TERKINI

| Katern | Stage 1 | Stage 2 JSON | QC | Rerun needed |
|--------|---------|---------------|----|--------------|
| K1–K5  | ✅ Manual | 🔲 Belum | — | — |
| K6–K9  | ✅ | 🔲 Belum (asumsi sudah run) | — | Cek |
| K10    | ✅ | ✅ OK (sample) | ✅ | 000, 229 |
| K11    | ✅ | ✅ | ✅ | 003, 244, 246, 247 |
| K12    | ✅ | ✅ | ✅ | — |
| K13    | ✅ | ✅ | ✅ | — |
| K14    | ✅ | ✅ | ✅ | — |
| K15    | ✅ | ✅ | ✅ | 355 |
| K16    | ✅ | ✅ | ✅ | — |
| K17    | ✅ | ✅ | ✅ | 409 |
| K18    | ✅ | ✅ | ✅ | 416, 419, 425 |
| K19    | ✅ | ✅ | ✅ | — |
| K20    | ✅ | ✅ | ✅ | 465, 478, 479 |
| K21    | ✅ | ✅ | ✅ | 496, 498, 500 |
| K22    | ✅ | ✅ | ✅ | 510 + cek sisa |
| K23–K28| ✅ | ✅ | ⬜ Cek sisa CSV | — |

---

## SCRIPT & FILE PENTING

| File | Fungsi | Status |
|------|--------|--------|
| `pinyin_ext_rerun_replit.py` | Ekstrak pinyin + re-run (Stage 2) | ✅ Siap pakai |
| `rekognition_clean_warn_retry.py` | Hapus pinyin (Stage 1) | ✅ Selesai |
| `qc_json_analyzer.py` | QC hasil JSON | ✅ Diupdate (NADA SALAH dihapus) |
| `generate_rerun_commands.py` | Generate BAT rerun otomatis | ✅ Baru dibuat |
| `katern_map.json` | Peta nomor halaman per katern | ✅ Ada |
| `json_to_coreldraw.py` | Generate VBA macro (Stage 3) | 🔲 Belum dibuat |

---

## RINGKASAN STATUS & LANGKAH BERIKUTNYA

```
[✅] Stage 1 : Hapus pinyin lama — 537 file, 100% PASS
[✅] Stage 2 : Ekstrak pinyin baru — full run K10–K28 selesai
     ⬜ A. Jalankan generate_rerun_commands.py → dapat rerun_zero_pages.bat
     ⬜ B. Jalankan rerun_zero_pages.bat (DASHSCOPE_API_KEY harus di-set di env)
     ⬜ C. QC ulang: python qc_json_analyzer.py → pastikan 0 MASALAH tersisa
[🔲] Stage 3 : Generate VBA macro
     ⬜ D. Buat json_to_coreldraw.py
     ⬜ E. Test pilot 1 katern di CorelDraw
     ⬜ F. Batch full semua katern
```

---

*Rekap diperbarui 28 Juni 2026 — berdasarkan analisis QC CSV 517 baris.*
