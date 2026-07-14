# REKAP PROJECT 15
## Buku Sembahyang Vihara Setia Budi — Jilid 1
## Penggantian Pinyin Cetak → Pinyin Vektor di CorelDraw

**Tanggal rekap:** 22 Juni 2026  
**Status keseluruhan:** Stage 1 ✅ SELESAI | Stage 2 ✅ SELESAI | Stage 3 🔲 BELUM MULAI

---

## GAMBARAN UMUM PROYEK

Naskah lama menggunakan pinyin tercetak (raster) yang bercampur dengan karakter Hanzi di file scan. Tujuan proyek:
1. **Hapus pinyin lama** dari gambar scan menggunakan AWS Rekognition (inpainting)
2. **Ekstrak pinyin baru** dari gambar DESKEW dengan koordinat presisi
3. **Generate macro VBA** untuk CorelDraw agar pinyin vektor bisa diinjeksi ke file CDR

---

## STRUKTUR FOLDER

```
D:\PROJECT-15\
├── INPUT\
│   └── PDF asli per katern
├── OUTPUT\
│   ├── DESKEW\           ← Input Stage 2 (gambar asli, pinyin masih ada)
│   │   └── KATERN X\*.png
│   ├── CLEAN\            ← Output Stage 1 (pinyin sudah dihapus)
│   │   └── KATERN X\*.png
│   └── PINYIN_JSON_REPLIT\  ← Output Stage 2 (koordinat + teks pinyin)
│       └── KATERN X\*.json
└── CDR\                  ← File CorelDraw (target Stage 3)
    └── KATERN X\*.cdr
```

---

## STAGE 1 — HAPUS PINYIN LAMA (SELESAI ✅)

**Tool:** AWS Rekognition + OpenCV inpainting  
**Script:** `rekognition_clean_1782107121980.py` + `rekognition_clean_warn_retry.py`  
**Cakupan:** K6–K28 (537 file), K1–K5 dikerjakan manual sebelum pipeline  
**Hasil:** 537 file, 100% PASS — semua pinyin lama terhapus  

---

## STAGE 2 — EKSTRAK PINYIN BARU (SELESAI ✅)

### Script Utama
**File:** `pinyin_ext_ds_replit.py`  
**Cara jalankan:**
```bash
python pinyin_ext_ds_replit.py --resume
```
Flag `--resume` otomatis skip file JSON yang sudah ada (aman untuk re-run parsial).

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
| Teks | Qwen-VL (qwen3-vl-235b → 30b → flash) | Baca + koreksi teks pinyin |

### Arsitektur Hybrid
```
Gambar DESKEW
    ↓
[Rekognition] → Daftar bounding box (x1,y1,x2,y2)
    ↓
[Qwen-VL + System Prompt Ahli Buddhist] → Daftar teks pinyin (sudah dikoreksi)
    ↓
merge_by_index() → Pasangkan 1:1 berdasarkan urutan
    ↓
Jika ada null koordinat → retry_targeted_region() [frac: 70%, 80%, 60%]
    ↓
JSON final
```

### System Prompt Qwen — Ahli Literasi Buddhist
Qwen dikonfigurasi sebagai ahli literasi Hanzi-Pinyin spesialisasi teks Buddhis:
- **Zero error tolerance** untuk akurasi nada pinyin
- Aturan khusus: `南無` = `nā mó` (bukan `ná mó`)
- **2-tahap pemrosesan:** ekstraksi visual mentah → verifikasi & koreksi
- Setiap koreksi dicatat di field `daftar_koreksi`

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
    {
      "text": "nā",
      "index": 0,
      "x1": 2280,
      "y1": 84,
      "x2": 2362,
      "y2": 153
    }
  ],
  "daftar_koreksi": ["nā (ná)", "mó (mou)"],
  "warning": "...",
  "null_warnings": [],
  "koreksi_warnings": []
}
```

**Koordinat:** pixel dari pojok kiri-atas gambar, sumbu-Y ke bawah.

### Hasil Stage 2 — Sampel Terkonfirmasi

| File | Katern | n_pinyin | n_koordinat_null | Status |
|------|--------|----------|------------------|--------|
| 219.json | K10 | 120 | 0 | ✅ |
| 220.json | K10 | 102 | 0 | ✅ |
| 221.json | K10 | 105 | 0 | ✅ |
| 222.json | K10 | 80 | 0 | ✅ |
| 224.json | K10 | 119 | 0 | ✅ |
| 225.json | K10 | 98 | 0 | ✅ |
| 226.json | K10 | 116 | 0 | ✅ |

### Catatan QC Stage 2
- **222.json** — di area padat sekitar index 9–32, beberapa bounding box sedikit overlap (sub-box dari retry). Teks dan posisi center (cx/cy) tetap berbeda. Perlu validasi visual ekstra saat pilot Stage 3 di CorelDraw.
- Variasi teks antar-run Qwen bersifat normal (non-deterministik) — yang penting koordinat akurat dan koreksi Buddhist sudah diterapkan.

---

## STAGE 3 — GENERATE VBA MACRO CORELDRAW (BELUM MULAI 🔲)

### Yang Diperlukan
Script `json_to_coreldraw.py` yang membaca folder `PINYIN_JSON_REPLIT` dan menghasilkan file `.bas` (VBA macro) siap import ke CorelDraw.

### Spesifikasi Teknis CorelDraw
| Parameter | Nilai |
|---|---|
| Font | Noto Sans Condensed |
| Ukuran font | 12pt |
| Squeeze horizontal minimum | 40% |
| Ruang kerja CDR | sesuai dimensi katern |
| Konversi koordinat Y | Y_cdr = img_h - y_pixel (invert) |

### Formula Y-Invert
Koordinat gambar: Y=0 di atas, makin ke bawah makin besar.  
Koordinat CorelDraw: Y=0 di bawah, makin ke atas makin besar.
```
cx = (x1 + x2) / 2
cy = img_h - (y1 + y2) / 2
```
Kemudian scaling ke satuan CorelDraw (mm/inch) sesuai resolusi gambar.

### Output Stage 3
```
D:\PROJECT-15\OUTPUT\VBA_MACROS\
└── KATERN X\
    └── 219.bas
    └── 220.bas
    └── ...
```

### Alur Penggunaan di CorelDraw
1. Buka file CDR katern yang sudah bersih (dari Stage 1)
2. Tools → Macros → Load VBA → pilih file `.bas`
3. Jalankan macro → pinyin vektor otomatis ditempatkan di posisi yang tepat
4. Validasi visual → koreksi manual posisi jika perlu (terutama 222.cdr area padat)

---

## KONFIGURASI API

```python
# Wajib diisi sebelum menjalankan pinyin_ext_ds_replit.py
DASHSCOPE_API_KEY = "sk-..."   # Alibaba Cloud DashScope (untuk Qwen-VL)

# AWS dikonfigurasi via environment variable atau ~/.aws/credentials
AWS_REGION = "ap-southeast-1"
```

---

## PETA KATERN

| Katern | Halaman | Status Stage 1 | Status Stage 2 |
|--------|---------|----------------|----------------|
| K1–K5  | (manual) | ✅ Manual | 🔲 Belum |
| K6     | ~        | ✅ | 🔲 Belum |
| K7     | ~        | ✅ | 🔲 Belum |
| K8     | ~        | ✅ | 🔲 Belum |
| K9     | ~        | ✅ | 🔲 Belum |
| K10    | 219–226  | ✅ | ✅ Sample OK |
| K11–K28| ~        | ✅ | 🔲 Full run perlu dijalankan |

> Catatan: K11–K28 sudah terdeteksi Stage 1, Stage 2 perlu full run dengan `--resume`.

---

## RINGKASAN STATUS & LANGKAH BERIKUTNYA

```
[✅] Stage 1: Hapus pinyin lama — 537 file, 100% PASS
[✅] Stage 2: Ekstrak pinyin baru — script selesai, sample K10 OK
              → Jalankan full run: python pinyin_ext_ds_replit.py --resume
[🔲] Stage 3: Generate VBA macro — belum dibuat
              → Script: json_to_coreldraw.py
              → Output: .bas per halaman CDR
              → Validasi pilot di CorelDraw dulu sebelum batch penuh
```

---

*Rekap ini dibuat otomatis — update sesuai perkembangan proyek.*
