# REKAP MASTER — PROJECT 15
## Buku Sembahyang Vihara Setia Budi, Jilid 1
### Gabungan seluruh rekap (19 Juni – 28 Juni 2026)
**Disusun: Senin, 29 Juni 2026** *(catatan: saya tidak punya akses ke jam real-time, jadi cuma tanggal yang saya cantumkan — kalau perlu jam pasti, tinggal kasih tahu)*

**6 dokumen sumber yang digabung:**
1. `REKAP_GABUNGAN_PROJECT15.md` — 22 Juni (gabungan 12 dok awal, Q1–Q4 belum terjawab)
2. `PROJECT15_-_REKAPAN_GABUNGAN_BY_CLAUDE_-_22_JUNI_2026.md` — 22 Juni (revisi: Q1–Q4 terjawab + bug kritis Tahap 2 ditemukan)
3. `REKAP_PROJECT15.md` — 22 Juni (Stage 2 sample K10 OK)
4. `REKAP_PROJECT15_UPDATE_22JUNI2026_-_REPLIT.md` — 22 Juni, sesi Replit (Stage 3 script siap)
5. `REKAP_PROJECT15_UPDATE_28JUNI2026.md` — 28 Juni (QC penuh K10–K28, konfirmasi nada "ná mó")
6. `REKAP_PROJECT15_28JUNI2026_SESI_REPLIT.md` — 28 Juni, sesi Replit (debug VBA CorelDraw, terbaru)

> Dokumen ini disusun kronologis + ditutup dengan status operasional terkini. Bagian Lampiran B mencatat semua ketidaksesuaian antar-dokumen yang saya temukan — supaya tidak hilang, dan supaya Anda bisa konfirmasi mana yang benar.

---

## 🎯 STATUS TERKINI (berdasarkan dokumen paling baru, 28 Juni 2026)

| Stage | Status |
|---|---|
| **1. Hapus pinyin lama** | ✅ **SELESAI** — 537 file, 100% PASS |
| **2. Ekstrak pinyin + koordinat** | ✅ **SELESAI** (QC selesai) — 3 file MASALAH tersisa (koordinat null), perlu di-patch |
| **3. Generate + inject VBA CorelDraw** | 🔄 **DALAM PROSES** — script jadi, debug VBA aktif, **1 masalah belum terpecahkan** (macro jalan tapi 0 pinyin masuk ke CDR) |

**Pivot "Direct Image Generation" (Qwen 3.5 Omni / Alibaba Cloud ECS) — DIBATALKAN PERMANEN.** Tidak relevan dirujuk lagi sebagai rencana aktif. Detail historis di Lampiran A.

**Blocker aktif saat ini:** dibutuhkan nilai `nOK` dan `nErr` dari MsgBox setelah macro `InjectPinyin` dijalankan di CorelDraw, untuk mendiagnosa kenapa 0 pinyin muncul walau macro tidak error. Lihat Bagian 6.

---

## 1. KONTEKS PROYEK

| | |
|---|---|
| **Pemilik Proyek** | Irwan, S.H. |
| **Usaha Percetakan** | Percetakan Bintang — Jl. Mesjid No. 166i, Kesawan, Medan Barat |
| **Kantor Hukum** | Kantor Hukum Irwan, S.H. dan Rekan — Jl. Mesjid No. 166i (Lt. 2), Kesawan, Medan Barat |
| **Profesi** | Graphic Designer (percetakan) + Advokat |
| **Judul Buku** | Buku Sembahyang Vihara Setia Budi, Jilid 1 |
| **Ukuran Halaman** | 19 cm × 26 cm |
| **Jumlah Halaman** | ±650 halaman per Jilid, 28 Katern |
| **Export PNG dari CorelDraw** | 500 DPI |
| **Skala Bisnis** | 1 edisi = 2 Jilid; nilai pesanan ±Rp 360 juta untuk 350 buku/Jilid |
| **Catatan Customer** | Sudah aware kualitas pinyin asli yang kecil & tipis di sumber scan |

### Tujuan Akhir Proyek
- Hanzi **100% utuh** — tidak boleh tergores/hilang sedikit pun.
- Tanda baca Buddhis `。` `○` dianggap satu kesatuan dengan Hanzi, ikut dilindungi.
- Pinyin lama dihapus total "sampai ke akar-akarnya" (inpaint presisi tinggi).
- Pinyin baru disisipkan sebagai **vector text** font baru, menggantikan posisi pinyin lama persis.
- Output akhir: file CDR (CorelDraw) siap cetak.

---

## 2. KEPUTUSAN ARSITEKTUR YANG SUDAH DIKONFIRMASI

| # | Pertanyaan | Jawaban Final |
|---|---|---|
| Q1 | CDR per katern sudah ada, atau dibuat dari nol? | **Sudah ada** — K6–K28 sudah ada filenya. K1–K5 sudah selesai dikerjakan manual sebelumnya; pipeline otomatis mulai dari K6. |
| Q2 | Hanzi + Pinyin satu layer atau terpisah? | **SATU LAYER gabungan** — agar saat naik plat & cetak, Hanzi dan Pinyin sinkron tercetak bersamaan. |
| Q3 | Halaman skip nomor — jadi halaman kosong atau lanjut nomor berikutnya? | **Halaman kosong** (tidak ada pinyin), bukan kesalahan urutan. Kemungkinan ada 2 halaman seperti ini. |
| — | Font & ukuran pinyin baru? | **Noto Sans Condensed, 12pt** |
| — | Logika squeeze (kompresi horizontal)? | Jika teks pinyin melebihi lebar slot (dari `x2−x1` JSON) → compress horizontal (`Stretch`). **Minimum 40%** — di bawah itu dianggap tidak terbaca. |
| — | Tanda nada "南無" — `ná mó` atau `nā mó`? | **`ná mó`** — dikonfirmasi langsung dari foto halaman 652 & 653 (28 Juni). ⚠️ Ini membalik asumsi awal di salah satu dokumen 22 Juni — lihat Lampiran B poin 1. |
| — | Sumber gambar untuk ekstraksi Tahap 2? | **DESKEW** (pinyin masih kelihatan), **BUKAN CLEAN** (sudah dihapus, deteksi jadi hampir kosong). |

---

## 3. RIWAYAT KRONOLOGIS PROYEK

### 3.1 Percobaan 1–6 (sebelum 19 Juni 2026)
- **Percobaan 1–4 gagal**: DPI/ukuran tidak konsisten antar-export; OCR lokal (PaddleOCR/Tesseract/EasyOCR) ngawur; AWS Textract/Rekognition lumayan tapi banyak Hanzi terpotong.
- **Insiden folder terhapus**: seluruh folder kerja (termasuk script VBA inject) sempat terhapus, berhasil di-restore.
- **Insiden "DESKEW gendut"**: file hasil `deskew.py` membengkak ~2.000 MB → 32.000 MB per file. Diduga bug `cv2.imwrite` (bit-depth/compression), bukan kesalahan konsep deskew.
- **Akibat**: resolusi besar memboroskan token vision ekstrem → **17 model VL kehabisan kuota**, biaya tambahan ±USD 25.
- **Temuan Percobaan 6 — Mojibake**: contoh `å—`→`南`, `nÃ¡`→`ná`, `ç„¡`→`無`. Pola korupsi tidak konsisten dalam satu file (sebagian `cp1252→utf-8`, sebagian `latin-1→utf-8` dua lapis) — perlu validasi manual per file/batch, fix otomatis penuh berisiko.
- Koordinat dari model VL harus dikonversi balik (`koordinat_asli = koordinat_model / _scale`); `_truncated: true` artinya kuota habis di tengah, tidak boleh dipakai langsung.
- Tool `audit_hasil_vl.py` dibuat untuk klasifikasi otomatis (PASS/FIXABLE/TRUNCATED/BROKEN) — **dibuat & diuji tapi belum pernah dijalankan ke 17 hasil sesungguhnya** (sudah tidak relevan, jalur ini ditinggalkan).

### 3.2 Debugging Paint Mask & Deterministic Masking (20 Juni 2026)
- Verifikasi data Qwen: `123.json` PASS (84 Hanzi+84 Pinyin); `124.json` awalnya FAIL (overlap + pelanggaran aturan NAMO), setelah rerun → SUCCESS (81H+81P).
- **Masalah coverage**: magenta hanya ~20% per kotak Hanzi (ekspektasi 80%+). 3 iterasi tuning parameter (HANZI_PAD/PINYIN_PAD/DILATE) — semua gagal, coverage tertinggi hanya ~21%.
- **Deterministic masking** dicoba di Katern 6 hal. 123–124 (`paint_mask_deterministic.py`) — tetap **FAIL** (25.7% & 8.0% hanzi hilang). Root cause terkonfirmasi: koordinat JSON Qwen hanya menangkap ~20–25% dari stroke tinta Hanzi sebenarnya.
- Pendekatan masking-koordinat ini **ditinggalkan sepenuhnya** setelah pipeline pindah ke AWS Rekognition (Bagian 3.4), yang langsung memberi 92.2% PASS.

### 3.3 Investigasi Koordinat Qwen — Experiment 7 (20 Juni 2026, sesi Claude)
- 3 titik kemungkinan bug kode (skala antar-elemen, resize aspect ratio, logic konversi `x/scale`) — **semua diuji dan lolos**, bukan bug script.
- **Bukti via overlay visual**: box Hanzi & Pinyin konsisten bergeser ke kiri ~1 kolom penuh dari posisi tinta asli — offset ada di koordinat yang dikembalikan model Qwen sendiri.
- **Data kuantitatif**: 83 dari 84 elemen pinyin tidak punya hanzi terdekat dalam radius 60px.
- **Kesimpulan**: Qwen3-VL-30B-instruct punya kelemahan **spatial grounding** untuk layout kolom vertikal rapat — kemungkinan karena resize `MAX_SIDE_OCR=2400px` terlalu memampatkan jarak antar-karakter.
- **Ini jadi dasar keputusan arsitektur final**: Qwen-VL dipakai untuk teks saja, AWS Rekognition untuk koordinat (lihat 3.5).

### 3.4 Pipeline AWS Rekognition (sesi Replit, sampai 22 Juni 2026)
- **Hasil Erase Pinyin final**: script `rekognition_clean_1782107121980.py` (rectangular fill) + `rekognition_clean_warn_retry.py` (retry split-region) → **537 file, 23 katern (K6–K28), 100% PASS**.
- **Breakdown sebelum vs sesudah retry**: run pertama PASS 494 (92.2%), WARN 41 (7.6%), FAIL 1 — 220.png (0.2%). Setelah retry split-region: **PASS 537 (100%)**, WARN 0, FAIL 0.
- **Root cause 41 WARN ditemukan**: AWS Rekognition `detect_text()` membatasi maksimal ±100 deteksi teks per panggilan API. Halaman K9/K10 sangat padat (≈240 elemen) → begitu limit tercapai, sisa baris bawah tidak pernah masuk respons (bukan soal kualitas scan atau threshold model).
- **Solusi**: split halaman jadi 2 region vertikal (atas 0–57% / bawah 50–100%, overlap ~7%), panggil `detect_text()` 2× per halaman, gabungkan + dedup IoU. Hanya dijalankan untuk halaman WARN/FAIL.
- **220.png FAIL** → file CLEAN sempat corrupt, tapi file DESKEW (sumber asli) tidak rusak → deskew manual ulang → PASS.
- **K1–K5** sudah selesai dikerjakan manual sebelumnya — sengaja tidak masuk pipeline otomatis.
- **Biaya**: ~$0.09 untuk Katern 6 (24 halaman); estimasi penuh 28 katern ~$2.50 dari kredit $139.91.

### 3.5 Bug Kritis Merge Logic Tahap 2 (22 Juni 2026)
- **Pembagian tugas OCR yang diputuskan**: Rekognition untuk koordinat (akurat, tapi miss baca teks ~15–25/halaman di K9–K10), Qwen-VL untuk teks (100% akurat, tapi koordinat meleset — lihat 3.3).
- **Model dipilih saat itu**: `qwen3-vl-30b-a3b-instruct` (988K token tersisa), cadangan `qwen3-vl-flash` (999K token tersisa).
- **Format CDR**: 1 file CDR = 1 Katern = 12 CDR page = 24 halaman buku. Mapping halaman→CDR page **TIDAK sequential** — wajib dibaca dari PDF tiap katern (Katern 6 & 7 sudah membuktikan ini).
- **🔴 Bug ditemukan saat full-run `pinyin_extractor.py`**: skema merge yang dipakai adalah *"merge by text match"* — Qwen-VL hanya dipakai untuk *mengoreksi teks* pada box yang **sudah ditemukan Rekognition** lebih dulu. Final count = jumlah hasil Rekognition, bukan jumlah hasil Qwen.
  - Contoh log: `244.png` — Rekognition: 0 box, Qwen-VL: 94 valid, merge 0/0 cocok → **FINAL: 0** (walau Qwen berhasil baca 94 pinyin lengkap).
  - Begitu Rekognition gagal deteksi box sama sekali di suatu halaman, hasil Qwen-VL yang sebenarnya valid ikut terbuang — karena tidak ada "slot" koordinat untuk menaruhnya.
- **Keputusan saat itu**: Tahap 2 dihentikan sampai ada jalur fallback (bukan menjadikan Qwen sumber koordinat — itu sudah terbukti tidak bisa diandalkan — melainkan memastikan Rekognition tetap mendapat koordinat layak, misalnya lewat retry split-region sebelum proses merge, seperti yang sudah berhasil di Tahap 1).
### 3.6 Perbaikan Arsitektur Merge — `merge_by_index` + `retry_targeted_region` (sesi berikutnya, 22 Juni 2026)

*(Koreksi atas catatan saya sebelumnya — ternyata penjelasan fix-nya ADA, di dokumen `REKAP_PROJECT15.md`. Saya lewatkan di rekap pertama, sekarang sudah dimasukkan.)*

Skema merge diganti total dari "merge by text match" (yang buggy di 3.5) menjadi alur baru:
```
Gambar DESKEW
    ↓
[Rekognition] → Daftar bounding box (x1,y1,x2,y2)
    ↓
[Qwen-VL + System Prompt "Ahli Literasi Buddhist"] → Daftar teks pinyin (sudah dikoreksi)
    ↓
merge_by_index() → Pasangkan 1:1 berdasarkan URUTAN, bukan berdasarkan cocok-teks
    ↓
Jika ada null koordinat → retry_targeted_region() [coba ulang dengan crop frac: 70%, 80%, 60%]
    ↓
JSON final
```
**Kunci perbaikannya**: dulu pemasangan Qwen↔Rekognition berdasarkan *kecocokan teks* (kalau tidak cocok/box-nya 0, data Qwen dibuang). Sekarang dipasangkan berdasarkan **urutan/posisi** — jadi count akhir tidak lagi bergantung penuh pada jumlah box Rekognition. Slot yang masih `null` koordinatnya ditangani lewat retry crop bertahap (`retry_targeted_region`), bukan langsung dibuang. Ini yang menjelaskan kenapa di QC 28 Juni (3.7) masalahnya berubah jadi "koordinat null sebagian" — bukan lagi "final = 0 walau Qwen sukses baca".

**System Prompt Qwen** dikonfigurasi sebagai *"ahli literasi Hanzi-Pinyin spesialisasi teks Buddhis"*: zero error tolerance untuk akurasi nada, proses 2-tahap (ekstraksi visual mentah → verifikasi & koreksi), setiap koreksi dicatat di field `daftar_koreksi`.

### 3.7 QC Penuh & Konfirmasi Nada "ná mó" (28 Juni 2026)
- Full run Tahap 2 selesai untuk **K10–K28** (±530 halaman JSON).
- **Konfirmasi nada**: buku ini memakai **"ná mó"** (南**ná** 無**mó**), bukan "nā mó" — dikonfirmasi langsung dari foto halaman 652 & 653. Semua peringatan "NADA SALAH" sebelumnya di QC script adalah **false positive** dan sudah dihapus dari aturan QC.
- **Masalah nyata yang ditemukan**: ≥12 halaman dengan 0 pinyin (Qwen gagal baca sama sekali), 2 file dengan koordinat null (K11/247, K18/419), bug Qwen `mǒ` berulang di 2 file (K18/425, K20/479).
- 2 halaman dekoratif tanpa pinyin dianggap **WARN normal**: K12/999, K20/475.
- Script `generate_rerun_commands.py` dibuat untuk auto-generate perintah rerun dari `qc_json_tahap2.csv`.

### 3.8 Debug VBA CorelDraw (28 Juni 2026, sesi terbaru — paling update)
- QC Stage 2 diperbarui: tinggal **3 file MASALAH** koordinat null (K26/610 ikut ditemukan, total jadi 3 — lihat Bagian 5).
- Script baru: `json_to_coreldraw.py` (generate `.bas` VBA per katern) dan `patch_null_json.py` (hapus entry koordinat null tanpa rerun).
- **5 error VBA ditemukan & diperbaiki** satu per satu (lihat Bagian 6.2) — sampai macro bisa dijalankan tanpa error.
- **Masalah aktif terkini**: macro berhasil jalan tanpa error, tapi **0 pinyin muncul** di file CDR. Diagnosa ditambahkan (counter `nOK`/`nErr`, guard layer locked), tapi belum ada hasil dari user — ini blocker utama saat ini.

---

## 4. STAGE 1 — HAPUS PINYIN LAMA ✅ SELESAI

| | |
|---|---|
| **Tool** | AWS Rekognition (`detect_text`) + OpenCV inpainting (rectangular fill) |
| **Script utama** | `rekognition_clean_1782107121980.py` |
| **Script retry** | `rekognition_clean_warn_retry.py` (split-region utk WARN/FAIL) |
| **Cakupan** | K6–K28 (537 file); K1–K5 manual sebelum pipeline |
| **Hasil final** | **537 file, 100% PASS** |
| **Output** | `D:\PROJECT-15\OUTPUT\CLEAN\KATERN X\*.png` *(sebelumnya bernama `REKOGNITION_CLEAN`)* |
| **QC report** | `D:\PROJECT-15\OUTPUT\REKOGNITION_QC\KATERN X\qc_report.csv` |
| **Log gabungan** | `qc_report6.csv` – `qc_report28.csv` |
| **Biaya** | ~$2.50 dari kredit $139.91 (estimasi 28 katern) |

---

## 5. STAGE 2 — EKSTRAK PINYIN + KOORDINAT ✅ SELESAI (3 file masih perlu di-patch)

### Script Aktif Saat Ini
**`pinyin_ext_rerun_replit.py`** *(evolusi dari `pinyin_extractor.py` → `pinyin_ext_ds_replit.py` — lihat Lampiran B poin 3)*

```bash
python pinyin_ext_rerun_replit.py --resume              # lanjut tanpa overwrite
python pinyin_ext_rerun_replit.py --rerun-zero          # re-run semua yg 0 pinyin
python pinyin_ext_rerun_replit.py "KATERN 11" --pages 003,244,246
```

API key: `set DASHSCOPE_API_KEY=sk-xxxx` (environment variable).

### Input / Output
| | Path |
|---|---|
| **Input gambar** | `D:\PROJECT-15\OUTPUT\DESKEW\KATERN X\*.png` |
| **Output JSON** | `D:\PROJECT-15\OUTPUT\PINYIN_JSON_REPLIT\KATERN X\*.json` |

> ⚠️ Sumber **wajib DESKEW**, bukan CLEAN — CLEAN sudah dihapus pinyinnya, deteksi jadi hampir kosong.

### Model yang Digunakan (konfigurasi terbaru, 28 Juni)
| Komponen | Model/Tool |
|---|---|
| Koordinat | AWS Rekognition |
| Teks — PRIMARY | `qwen3-vl-30b-a3b-thinking` |
| Teks — FALLBACK 1 | `qwen-vl-ocr` |
| Teks — FALLBACK 2 | `qwen3-vl-plus` |
| Endpoint Alibaba MaaS | `https://ws-4ljejcvn8v9wvmny.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` |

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

### Hasil QC Terkini (28 Juni 2026)
- Total halaman: ±530 JSON — mayoritas **OK**.
- **WARN normal** (halaman dekoratif tanpa pinyin): K12/999, K20/475.
- **3 MASALAH tersisa (koordinat null):**

| File | n_pinyin | n_null | Tindakan |
|------|----------|--------|----------|
| `KATERN 11 / 247.json` | 83 | 57 | Rerun atau patch null |
| `KATERN 18 / 419.json` | 5 | 2 | Patch null (sedikit) |
| `KATERN 26 / 610.json` | 79 | 20 | Rerun atau patch null |

**Cara patch (tanpa rerun):**
```cmd
python patch_null_json.py --dry-run   ← cek dulu
python patch_null_json.py             ← patch beneran
```

### 5.1 Daftar Halaman Perlu Rerun (detail per katern, dari QC CSV 28 Juni)

*(Ini terlewat di versi rekap pertama saya — sekarang sudah masuk.)*

| Katern | Halaman | Alasan |
|--------|---------|--------|
| K10 | 000, 229 | 0 pinyin |
| K11 | 003, 244, 246 | 0 pinyin |
| K11 | 247 | 57 koordinat null |
| K15 | 355 | 0 pinyin |
| K17 | 409 | 0 pinyin |
| K18 | 416 | 0 pinyin |
| K18 | 419 | 2 koordinat null |
| K18 | 425 | Bug `mǒ` berulang (12×) |
| K20 | 465, 478 | 0 pinyin |
| K20 | 479 | Bug `mǒ` berulang (13×) |
| K21 | 496, 498, 500 | 0 pinyin |
| K22 | 510 | 0 pinyin |
| K22–K28 | (lihat CSV) | Cek manual |
| K26 | 610 | 20 koordinat null *(ditemukan di QC lanjutan, lihat tabel 3 MASALAH di atas)* |

**Cara generate ulang perintah rerun otomatis:**
```cmd
set DASHSCOPE_API_KEY=sk-xxxx
python generate_rerun_commands.py
→ baca qc_json_tahap2.csv → cetak perintah → simpan rerun_zero_pages.bat
D:\PROJECT-15\LOGS\rerun_zero_pages.bat   ← jalankan
python qc_json_analyzer.py                ← QC ulang setelah rerun
```

### 5.2 Peta Status Per Katern (gabungan, terakhir diupdate 28 Juni)

| Katern | Stage 1 | Stage 2 JSON | QC | Rerun/Patch needed |
|--------|---------|--------------|----|--------------------|
| K1–K5  | ✅ Manual | 🔲 Tidak masuk pipeline otomatis | — | — |
| K6–K9  | ✅ | 🔲 Belum dikonfirmasi penuh (asumsi sudah run) | — | Perlu dicek ulang |
| K10    | ✅ | ✅ | ✅ | 000, 229 |
| K11    | ✅ | ✅ | ✅ | 003, 244, 246, 247 |
| K12    | ✅ | ✅ | ✅ | — (999 = halaman dekoratif, WARN normal) |
| K13–K14| ✅ | ✅ | ✅ | — |
| K15    | ✅ | ✅ | ✅ | 355 |
| K16    | ✅ | ✅ | ✅ | — |
| K17    | ✅ | ✅ | ✅ | 409 |
| K18    | ✅ | ✅ | ✅ | 416, 419, 425 |
| K19    | ✅ | ✅ | ✅ | — |
| K20    | ✅ | ✅ | ✅ | 465, 478, 479 (+475 dekoratif, WARN normal) |
| K21    | ✅ | ✅ | ✅ | 496, 498, 500 |
| K22    | ✅ | ✅ | ✅ | 510 + cek sisa |
| K23–K25| ✅ | ✅ | ⬜ Cek sisa CSV | — |
| K26    | ✅ | ✅ | ✅ | 610 (20 koordinat null) |
| K27–K28| ✅ | ✅ | ⬜ Cek sisa CSV | — |

> ⚠️ **K6–K9 dan K23–K25/K27–K28 statusnya "asumsi"/"belum dicek tuntas"** di dokumen sumber — bukan dikonfirmasi 100% bersih. Kalau belum pernah di-cross-check manual, ini layak masuk antrian QC juga.

### Konfigurasi API & Tools
```
AWS_REGION        : ap-southeast-1
AWS_PROFILE       : default
DASHSCOPE_API_KEY : dari environment variable (set DASHSCOPE_API_KEY=sk-xxx)
```

---

## 6. STAGE 3 — GENERATE & DEBUG VBA CORELDRAW 🔄 DALAM PROSES

### Script
| Script | Fungsi |
|--------|--------|
| `json_to_coreldraw.py` | Baca JSON → generate `.bas` **satu file per katern** (semua halaman dalam satu `Sub InjectPinyin`) |
| `patch_null_json.py` | Hapus entry koordinat null dari JSON |

```cmd
python json_to_coreldraw.py
```
Output: `D:\PROJECT-15\OUTPUT\VBA_MACROS\KATERN X\inject_katernX.bas`

### Formula Konversi Koordinat (pixel → mm CDR) — versi terkini
```
cx_px = (x1 + x2) / 2
cy_px = (y1 + y2) / 2

x_cdr = (cx_px / img_w) × 297.638
y_cdr = 230.119 − (cy_px / img_h) × 210.269
```

| Parameter | Nilai |
|-----------|-------|
| `PAGE_W_MM` | 297.638 |
| `PAGE_H_MM` | 210.269 |
| `Y_OFFSET_MM` | 230.119 |
| Font | Noto Sans Condensed |
| Size | 12pt |
| Skip null | Ya (entry null di-skip, di-log sebagai komentar VBA) |

> ⚠️ Formula ini berbeda dari rencana awal 22 Juni yang membagi koordinat ke sisi kiri/kanan per CDR page (lihat Lampiran B poin 2) — sepertinya arsitektur sudah disederhanakan jadi per-halaman tunggal. **Perlu dikonfirmasi** apakah konsep spread 2-halaman/CDR page masih relevan.

> **Catatan tambahan**: halaman dekoratif (0 pinyin) otomatis di-skip oleh `json_to_coreldraw.py` — tidak ada `Call AddPinyinText` yang di-generate untuk halaman itu.

### 6.1 Helper VBA Terkini
```vba
Function AddPinyinText(sText As String, xMm As Double, yMm As Double) As Boolean
    Dim shp As Shape
    On Error GoTo ErrHandler

    Set shp = ActiveLayer.CreateArtisticText(xMm, yMm, sText, 0, 0, "Noto Sans Condensed", 12)

    If shp Is Nothing Then
        AddPinyinText = False : Exit Function
    End If

    shp.SetPosition xMm - shp.SizeWidth / 2, yMm
    AddPinyinText = True
    Exit Function

ErrHandler:
    AddPinyinText = False
End Function
```

```vba
Sub InjectPinyin()
    Dim doc As Document
    Dim nOK As Long, nErr As Long
    Set doc = ActiveDocument

    If doc Is Nothing Then
        MsgBox "Tidak ada dokumen aktif!", vbCritical : Exit Sub
    End If

    If ActiveLayer.Locked Then
        MsgBox "Layer aktif terkunci! Buka kunci layer dulu.", vbCritical : Exit Sub
    End If

    ' ... loop semua pinyin ...

    MsgBox "Selesai!" & vbCrLf & _
           "Berhasil : " & nOK & " pinyin" & vbCrLf & _
           "Gagal    : " & nErr & " pinyin", vbInformation
End Sub
```

### 6.2 Riwayat Error VBA & Solusinya
| # | Error | Penyebab | Fix |
|---|-------|----------|-----|
| 1 | Compile: "User-defined type not defined" | `Dim txt As TextObject` tidak ada di CDR VBA | Hapus deklarasi tipe itu |
| 2 | Runtime 438 pada `ActivePage.CreateArtisticText` | Method ada di `Layer`, bukan `Page` | Ganti ke `ActiveLayer.CreateArtisticText(...)` |
| 3 | Runtime 438 pada `.Text.Story.Characters` | Property chain `.Story` tidak valid di versi CDR ini | Hapus `.With` block, set font langsung di parameter `CreateArtisticText` |
| 4 | Konstanta `cdrLanguageNone`/`cdrCharSetANSI` tidak dikenal | Konstanta bergantung versi CDR | Ganti dengan angka `0, 0` |
| 5 | 🔴 **Macro jalan tapi 0 pinyin muncul** | **Belum terdiagnosa final** | Diagnostik ditambah: cek `doc Is Nothing`, cek `ActiveLayer.Locked`, counter `nOK`/`nErr`, MsgBox akhir |

### 6.3 ⚠️ MASALAH AKTIF — Belum Selesai

**Macro jalan tanpa error, tapi 0 pinyin masuk ke CDR.**

Kemungkinan penyebab:
1. Koordinat `x_cdr`/`y_cdr` di luar batas halaman CDR → teks dibuat tapi tidak terlihat.
2. Layer aktif di CDR salah (bukan layer yang terlihat).
3. `CreateArtisticText` gagal diam-diam dan `ErrHandler` menangkapnya → `nErr > 0`.

**Langkah diagnosa:**
1. Jalankan `.bas` terbaru → lihat MsgBox: berapa `nOK` dan `nErr`?
2. Jika `nOK > 0` → teks ada tapi mungkin di luar area pandang → Edit → Select All → cek ada objek terpilih.
3. Jika `nOK = 0` → `CreateArtisticText` gagal → kemungkinan layer protected.

**📌 Info yang dibutuhkan dari Anda:** nilai `nOK` dan `nErr` dari MsgBox setelah macro selesai dijalankan.

---

## 7. DAFTAR SEMUA SCRIPT (status terkini)

### Stage 1 — Erase Pinyin
| Script | Fungsi | Status |
|--------|--------|--------|
| `rekognition_clean_1782107121980.py` | Erase pinyin (run pertama, rectangular fill) | ✅ Selesai |
| `rekognition_clean_warn_retry.py` | Retry split-region khusus WARN/FAIL | ✅ Selesai |
| `collect_qc_reports.py` | Kumpulkan `qc_report.csv` ke LOGS | ✅ Selesai |

### Stage 2 — Ekstrak Pinyin (evolusi nama, lihat Lampiran B poin 3)
| Script | Fungsi | Status |
|--------|--------|--------|
| `pinyin_extractor.py` | Versi awal (22 Juni) | ⚠️ Ditinggalkan — bug merge kritis (Bagian 3.5) |
| `pinyin_ext_ds_replit.py` | Versi pertengahan | ⚠️ Superseded |
| `pinyin_ext_rerun_replit.py` | **Versi aktif terkini** — ekstrak + rerun (`--resume`/`--rerun-zero`/`--pages`) | ✅ Siap pakai |
| `qc_json_analyzer.py` | QC hasil JSON (aturan "NADA SALAH" sudah dihapus) | ✅ Diupdate |
| `generate_rerun_commands.py` | Generate BAT rerun otomatis dari CSV QC | ✅ Siap |
| `audit_json_vs_png.py` | Audit JSON vs PNG | ✅ Ada |
| `katern_map.json` | Mapping halaman→CDR page kiri/kanan | ⚠️ Status tidak jelas di arsitektur terbaru — lihat Lampiran B poin 5 |
| `audit_hasil_vl.py` | Klasifikasi otomatis hasil 17 model VL lama | 🗄️ Arsip historis, tidak relevan lagi |

### Stage 3 — VBA CorelDraw
| Script | Fungsi | Status |
|--------|--------|--------|
| `json_to_coreldraw.py` | Baca JSON → generate `.bas` per katern | ✅ Siap (desain terbaru: 1 bas/katern) |
| `patch_null_json.py` | Hapus entry koordinat null dari JSON | ✅ Siap |
| `inject_katernX.bas` | Auto-generated, dijalankan di CorelDraw | 🔄 Debug aktif |

### Historis — Ditinggalkan Total (Percobaan 7 / pendekatan masking-koordinat)
`config.py`, `deskew.py`, `qwen_read.py`, `paint_mask.py`, `normalize_thickness.py`, `qc_check.py`, `qwen_qc.py`, `qwen_rerun_failed.py`, `pipeline_per_file.py`, `paint_mask_deterministic.py`, `normalize_thickness_fixed.py` — semua digantikan pipeline AWS Rekognition (Bagian 3.4).

---

## 8. STRUKTUR FOLDER (terkini)

```
D:\PROJECT-15\
├── INPUT\
│   └── PDF asli per katern
├── OUTPUT\
│   ├── DESKEW\KATERN X\*.png              ← Input Stage 2 (pinyin masih ada)
│   ├── CLEAN\KATERN X\*.png               ← Output Stage 1 (dulu: REKOGNITION_CLEAN)
│   ├── PINYIN_JSON_REPLIT\KATERN X\*.json ← Output Stage 2 (dulu: PINYIN_JSON)
│   └── VBA_MACROS\KATERN X\inject_katernX.bas ← Output Stage 3
├── LOGS\
│   ├── qc_report6.csv – qc_report28.csv   ← QC Stage 1 (historis)
│   ├── qc_json_tahap2.csv                 ← QC Stage 2
│   ├── audit_json_vs_png.csv
│   └── rerun_zero_pages.bat               ← auto-generated
├── SCRIPTS\
│   └── (lihat daftar lengkap Bagian 7)
└── CDR\KATERN X\*.cdr                     ← Target akhir Stage 3
```

---

## 9. RISIKO & MITIGASI (gabungan semua sesi)

| # | Risiko | Dampak | Mitigasi |
|---|--------|--------|---------|
| R1 | Mapping kiri/kanan CDR salah (jika konsep ini masih dipakai) | Tinggi | Verifikasi dari PDF asli per katern sebelum generate VBA |
| R2 | Y-invert tidak presisi | Sedang | Test pilot 1 halaman, bandingkan dengan posisi scan asli |
| R3 | Font Noto Sans Condensed belum terinstall | Tinggi | Install dulu sebelum jalankan macro |
| R4 | Squeeze < 40% → teks tidak terbaca | Sedang | Batas minimum 40% sudah di script; manual touch jika perlu |
| R5 | Halaman skip nomor → CDR page off-by-one | Tinggi | Konfirmasi per PDF katern |
| R6 | Token Qwen primer habis di tengah run | Rendah | Auto-fallback berjenjang (lihat Bagian 5) |
| R7 | Macro jalan tapi 0 pinyin masuk CDR | **Aktif sekarang** | Diagnosa nOK/nErr — lihat Bagian 6.3 |
| R8 | Koordinat null pada 3 file JSON | Aktif | `patch_null_json.py` atau rerun (Bagian 5) |
| R9 | VBA timeout di halaman padat (>100 entri) | Rendah | Macro dibagi per katern, bukan per file tunggal raksasa |

---

## 10. LANGKAH BERIKUTNYA (urutan prioritas)

```
[1] PATCH 3 file MASALAH koordinat null:
    python patch_null_json.py
    → KATERN 11/247.json, KATERN 18/419.json, KATERN 26/610.json

[2] REGENERATE .bas terbaru:
    python json_to_coreldraw.py

[3] 🔴 DEBUG VBA — jalankan macro, catat nOK & nErr dari MsgBox:
    - nOK > 0 → teks ada, cek posisi (mungkin di luar halaman)
    - nOK = 0 → CreateArtisticText gagal → cek lock layer
    → INI BLOCKER UTAMA SAAT INI, butuh hasil dari Anda

[4] Jika posisi meleset → kalibrasi ulang PAGE_W_MM & Y_OFFSET_MM
    (ukur 1 titik referensi di CDR, bandingkan dengan nilai hitung)

[5] Setelah 1 katern pilot OK → batch semua katern K10–K28

[+] Item lama yang masih menggantung (perlu dikonfirmasi relevansinya):
    - Verifikasi katern_map.json untuk K11–K28 (lihat Lampiran B poin 5)
    - Cek sisa QC K23–K28 dari CSV
```

---

## LAMPIRAN A — Pivot Direct Image Generation (DIBATALKAN PERMANEN)

Arsip historis, disimpan supaya tidak hilang dari jejak proyek — **tidak untuk dieksekusi**.

Sempat diajukan: hentikan ketergantungan script Python (masking-based), pindah ke "Direct Image Generation" pakai Qwen 3.5 Omni di Alibaba Cloud ECS — AI langsung "melihat" gambar, menghapus pinyin secara visual, menghasilkan PNG HD bersih tanpa koordinat perantara.

- Infrastruktur yang sempat disiapkan: instance 4 vCPU/16GiB RAM (Economy type e), 100GiB storage, Singapura, Ubuntu, environment "AgentBay".
- Persona AI yang disusun: "Master Prepress Graphic Designer (Visual & Spasial Absolut)" — dilarang pakai script, misi hapus pinyin + lindungi Hanzi 100%.
- **Tidak ada eksekusi nyata** di katern manapun untuk jalur ini — dibatalkan sebelum dijalankan.

---

## LAMPIRAN B — Catatan Ketidaksesuaian Antar-Dokumen (perlu verifikasi Anda)

Saat menggabung 6 dokumen ini, saya menemukan beberapa hal yang berbeda antar-sesi. Saya pilih versi paling baru sebagai rujukan utama di badan dokumen ini, tapi mencatatnya di sini supaya Anda bisa konfirmasi:

1. **Nada "南無"**: dokumen `REKAP_PROJECT15.md` (22 Juni) menulis aturan "`南無` = `nā mó` (bukan `ná mó`)" sebagai benar. Dokumen `REKAP_PROJECT15_UPDATE_28JUNI2026.md` (28 Juni) justru mengonfirmasi **`ná mó`** sebagai yang benar, langsung dari foto halaman asli. → Saya pakai **`ná mó`** sebagai final di dokumen ini (lebih baru + ada bukti foto), tapi pastikan ini sudah benar-benar final.

2. **Formula koordinat Stage 3 — ada 3 versi berbeda di 3 dokumen, bukan cuma 2:**
   - **Versi A** (22 Juni, sesi Replit) — kiri/kanan split: workspace 380×260mm, sisi kiri `x_cdr = 20.145 + (x_px/img_w)×155.39`, sisi kanan `x_cdr = 204.459 + (x_px/img_w)×155.39`, butuh `katern_map.json` untuk tahu sisi kiri/kanan tiap halaman.
   - **Versi B** (22 Juni, `REKAP_PROJECT15.md`) — Y-invert sederhana di level pixel: `cy = img_h − (y1+y2)/2`, lalu "scaling ke satuan CorelDraw sesuai resolusi gambar" tanpa angka mm spesifik. Output juga disebut **per-halaman** (`219.bas`, `220.bas`, ...), bukan per-katern.
   - **Versi C** (28 Juni, terbaru) — per-halaman tunggal tanpa split kiri/kanan: `x_cdr = (cx_px/img_w) × 297.638`, `y_cdr = 230.119 − (cy_px/img_h) × 210.269`. Output **1 file `.bas` per katern** (bukan per halaman).
   - Tidak ada dokumen yang menjelaskan transisi A→B→C secara eksplisit. → **Perlu dikonfirmasi**: apakah konsep "1 CDR page = spread 2 halaman buku" (Versi A) masih dipakai, atau benar-benar sudah diganti jadi "1 PNG = 1 halaman = 1 unit kerja independen" (Versi C, yang saya pakai sebagai rujukan utama)?

3. **Nama script Stage 2 berubah 3×**: `pinyin_extractor.py` (punya bug merge kritis, Bagian 3.5) → diperbaiki dengan arsitektur `merge_by_index`+`retry_targeted_region` (Bagian 3.6, kemungkinan ini titik di mana nama berubah jadi `pinyin_ext_ds_replit.py`) → `pinyin_ext_rerun_replit.py` (versi aktif terkini, 28 Juni). Folder output juga berubah: `PINYIN_JSON` → `PINYIN_JSON_REPLIT`; `REKOGNITION_CLEAN` → `CLEAN`.

4. **Struktur VBA yang dihasilkan berubah**: versi 22 Juni menghasilkan banyak Sub per CDR page (`InjectPinyinKATERN9()` → `InjectPage1_KATERN9()`, `InjectPage2_KATERN9()`, dst, plus `GetOrCreateLayer()`). Versi 28 Juni menyederhanakan jadi **1 `Sub InjectPinyin()` saja per katern**, semua halaman di-loop di dalamnya. Logika squeeze otomatis (minimum 40%, pakai `shp.Stretch scaleX, 100.0`) konsisten di kedua versi — ini bagian yang **tidak** berubah.

5. **Endpoint DashScope MaaS berubah**: `ws-ti8up1s96zt8mvq6...` (22 Juni) → `ws-4ljejcvn8v9wvmny...` (28 Juni). Kemungkinan API key/workspace baru dibuat di tengah jalan — tidak masalah selama yang dipakai sekarang adalah endpoint 28 Juni.

6. **Status `katern_map.json`**: di dokumen 22 Juni ini krusial (K6–K10 sudah diisi, K11–K28 "wajib diverifikasi dari PDF sebelum generate VBA"). Di dokumen 28 Juni, file ini **tidak disebut sama sekali** lagi — kemungkinan karena formula koordinat sudah disederhanakan jadi per-halaman tunggal (lihat poin 2), tapi belum jelas apakah verifikasi kiri/kanan K11–K28 ini masih perlu dikerjakan atau sudah tidak relevan.

7. **Daftar model Qwen-VL berubah arah beberapa kali** dalam satu hari yang sama (28 Juni): dokumen pagi menyebut primary `qwen3-vl-235b-a22b-thinking`, dokumen sesi sore/malam (SESI_REPLIT) menyebut primary `qwen3-vl-30b-a3b-thinking` dengan fallback `qwen-vl-ocr`. Kemungkinan ini penurunan model karena kuota model besar habis di tengah hari — saya pakai versi paling akhir (SESI_REPLIT) sebagai rujukan di Bagian 5.

8. **K6–K9 dan K23–K25/K27–K28**: status QC-nya di dokumen sumber masih "asumsi sudah run" / "cek sisa CSV" — belum ada konfirmasi tertulis 100% bersih seperti K10–K22 dan K26. Lihat tabel Peta Status Per Katern di Bagian 5.2.

---

*Rekap master ini menggabungkan seluruh isi 6 dokumen sumber tanpa mengurangi detail teknis (formula, script, error log, angka QC) — hanya menghapus duplikasi dan menyusun ulang jadi satu alur kronologis + status operasional. Sudah diverifikasi ulang (29 Juni) terhadap keenam dokumen sumber baris-per-baris; tambahan dari verifikasi ini: alur perbaikan bug merge (3.6), daftar halaman rerun per katern + peta status per katern (5.1–5.2), dan detail varian formula ketiga di Lampiran B. Update selanjutnya disarankan menambah ke dokumen ini, bukan membuat file rekap baru lagi.*
