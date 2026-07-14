# REKAP FINAL GABUNGAN — PROJECT 15
**Buku Sembahyang Vihara Setia Budi, Jilid 1**
Disusun dari seluruh dokumen sumber s.d. **22 Juni 2026** (revisi: bug ditemukan di full-run Tahap 2)

---

## 🎯 ARAH EKSEKUSI (status terkini)

- **Pivot Direct Image Generation (Qwen 3.5 Omni / Alibaba Cloud ECS) — DIHENTIKAN PERMANEN.** Tidak relevan, tidak perlu dirujuk lagi. Detail historisnya disimpan di Lampiran semata-mata supaya tidak hilang dari jejak proyek.
- **Status real per tahap**: Tahap 1 (erase pinyin) — ✅ **SATU-SATUNYA TAHAP YANG BENAR-BENAR SELESAI**, 537 file 100% PASS. Tahap 2 (ekstrak teks+koordinat pinyin) — 🔴 **PENDING/DIHENTIKAN SEMENTARA**, ditemukan bug kritis di logika merge saat full-run (lihat Bagian 6.5). Tahap 3 (VBA CorelDraw) — generator script sudah dibuat tapi **tidak bisa dipakai** sampai Tahap 2 selesai dengan data valid.
- **4 pertanyaan arsitektur VBA di Bagian 7.6 sudah terjawab (Q1–Q4)** — ini tetap valid, tidak terdampak bug Tahap 2.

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
| **Catatan Customer** | Suhu pemesan sudah aware kualitas Pinyin asli yang kecil & tipis di sumber scan |

### Final Goal
- Hanzi 100% utuh — tidak boleh tergores/hilang sedikit pun.
- Tanda baca Buddhis `。` `○` dianggap satu kesatuan dengan Hanzi, ikut dilindungi.
- Pinyin lama dihapus total "sampai ke akar-akarnya" (inpaint presisi tinggi, jarak antar-pinyin sangat rapat).
- Pinyin baru disisipkan sebagai **vector text** font baru, menggantikan posisi pinyin lama persis (matching CenterX/CenterY).
- Output akhir: file CDR (CorelDraw) siap cetak.

---

## 2. RIWAYAT PERCOBAAN 1–6 (sebelum 19 Juni 2026)

- **Percobaan 1–4**: gagal — DPI/ukuran tidak konsisten antar-export; OCR lokal (PaddleOCR/Tesseract/EasyOCR) ngawur; AWS Textract/Rekognition lumayan tapi banyak Hanzi terpotong.
- **Insiden folder terhapus**: seluruh folder kerja (termasuk script VBA inject) sempat terhapus, berhasil di-restore.
- **Insiden "DESKEW gendut"**: file hasil `deskew.py` membengkak ~2.000 MB → 32.000 MB untuk satu file. Bukan kesalahan konsep deskew — diduga bug penyimpanan (bit-depth/compression `cv2.imwrite`).
- **Akibat**: saat dikirim ke berbagai model VL untuk baca Hanzi+Pinyin+koordinat, resolusi besar memboroskan token vision ekstrem → **17 model VL kehabisan kuota**, biaya tambahan ±USD 25.
- **Kualitas data dari 17 model itu**: tidak hilang tapi bervariasi — sebagian JSON terstruktur (ada `_scale`, `_image_w`, `_image_h`, terkadang `_truncated: true`), sebagian TXT mentah dengan mojibake (kerusakan encoding berlapis, bukan kesalahan baca model).

### Temuan Teknis Percobaan 6
- **Mojibake**: contoh `å—`→`南`, `nÃ¡`→`ná`, `ç„¡`→`無`. Pola korupsi tidak konsisten dalam satu file — sebagian butuh `cp1252→utf-8`, sebagian `latin-1→utf-8` dua lapis. Fix otomatis penuh berisiko; perlu validasi manual per file/batch.
- **Koordinat**: harus dikonversi balik — `koordinat_asli = koordinat_model / _scale`. `_truncated: true` artinya kuota habis di tengah, file ini tidak boleh dipakai langsung.
- **Tidak semua 17 hasil punya metadata scale** — sisanya (TXT mentah) butuh rekonstruksi manual.
- **Tool `audit_hasil_vl.py`** dibuat untuk klasifikasi otomatis (PASS/FIXABLE/TRUNCATED/BROKEN) — sudah dibuat & diuji dengan data contoh, **belum dijalankan ke 17 hasil sesungguhnya**.

---

## 3. DEBUGGING PAINT MASK (Sesi 20 Juni 2026)

- Verifikasi data Qwen: `123.json` PASS (84 Hanzi+84 Pinyin); `124.json` awalnya FAIL (overlap + pelanggaran NAMO rule), setelah rerun jadi SUCCESS (81H+81P), +3 fix NAMO rule.
- **Masalah coverage**: magenta hanya ~20% per kotak Hanzi (ekspektasi 80%+); 45 dari 84 Hanzi missing magenta.
- **3 iterasi tuning parameter — semua gagal:**

| Attempt | HANZI_PAD | PINYIN_PAD | DILATE | Coverage | Hasil |
|---|---|---|---|---|---|
| 1 (baseline) | 10 | 45 | 2 | ~10% | Jelek |
| 2 (tuning1) | 20 | 35 | – | ~16% | Sedikit lebih baik |
| 3 (tuning2) | 30 | 30 | 6 | ~21% | Masih jelek |

- **Root cause hipotesis saat itu**: koordinat Qwen = centroid/underestimate, bukan bounding box penuh; CC voting tidak tahan terhadap misalignment.
- **Solusi diusulkan**: deterministic masking — bypass ink-extraction & CC voting, isi langsung kotak JSON sebagai region warna (Hanzi=magenta, Pinyin=kuning, sisanya abu-abu).

---

## 4. HASIL DETERMINISTIC MASKING — KATERN 6 hal.123–124 (20 Juni 2026)

**Script dibuat:** `paint_mask_deterministic.py`, `normalize_thickness_fixed.py`

| Halaman | Hanzi/Pinyin terdeteksi | Dilate (sebelum→sesudah) | Hasil QC |
|---|---|---|---|
| 123.png | 84H + 84P | 23.3px → 104px | **FAIL — 25.7% hanzi hilang** |
| 124.png | 81H + 81P | 22.6px → 104px | **FAIL — 8.0% hanzi hilang** |

**Root cause terkonfirmasi**: koordinat JSON Qwen hanya menangkap ~20–25% dari stroke tinta Hanzi sebenarnya. Box expansion 1.15x tidak cukup untuk karakter besar/kompleks. Proses dilasi over-shoot → misklasifikasi piksel terbaca sebagai "hanzi hilang".

**3 opsi yang diajukan saat itu** (Pragmatic / Research / Hybrid) — sudah tidak relevan, karena pendekatan masking-koordinat ini ditinggalkan sepenuhnya begitu pipeline pindah ke AWS Rekognition (rectangular fill) di Bagian 6, yang terbukti memberi hasil jauh lebih baik (92.2% PASS langsung).

---

## 5. INVESTIGASI KOORDINAT QWEN — Project 15 Experiment 7 (sesi Claude, 20 Juni 2026)

Sesi ini fokus mendiagnosis kenapa hasil masking tetap jelek meski JSON Qwen tampak benar:

1. **JSON `PINYIN_JSON/123.json`** (10KB) hanya berisi pinyin — itu **normal**, by design dari `save_pinyin_json()`.
2. **JSON `QWEN_DATA/123.json`** (23KB, sumber `build_mask()`) — diperiksa lebih dalam: 84 Hanzi : 84 Pinyin, rasio seimbang, `_truncated: false`. **Bukan masalah jumlah data.**
3. Dugaan awal "skala koordinat hanzi vs pinyin tidak konsisten" — **terbukti salah** setelah dicek ulang. Koordinat hanzi dan pinyin sebenarnya satu sistem skala yang sama dan benar.
4. **Bukti final via overlay visual**: box magenta (Hanzi) dan box kuning (Pinyin) **konsisten bergeser ke kiri** sekitar 1 kolom penuh dari posisi tinta asli — baik di skala besar maupun skala kecil (skala yang dilihat model). Ini membuktikan offset ada **di koordinat yang dikembalikan model itu sendiri**, bukan bug konversi skrip.
5. **3 titik kemungkinan bug kode sudah diuji dan lolos semua:**
   - ✅ Konsistensi skala antar elemen
   - ✅ Resize aspect ratio (selisih scale-x vs scale-y ≈ 0)
   - ✅ Logic konversi koordinat (`x/scale`)

**Kesimpulan sesi ini**: *Qwen3-VL-30B-instruct* sendiri yang punya kelemahan **spatial grounding** untuk layout kolom vertikal rapat — bukan bug script (`qwen_read.py`, `paint_mask.py`, `config.py` semua bersih). Kemungkinan karena resize ke `MAX_SIDE_OCR=2400px` terlalu memampatkan jarak antar-karakter.

**Data kuantitatif pendukung** (dari `json_123_analysis.txt`, analisis `QWEN_DATA/123.json`):
- Total elemen: 168 (84 hanzi + 84 pinyin) — rasio seimbang, bukan masalah jumlah.
- **83 dari 84 elemen pinyin tidak punya hanzi terdekat dalam radius 60px** — ini angka konkret yang mengonfirmasi box pinyin & hanzi memang sistematis tidak match posisinya, sejalan dengan temuan "offset ke kiri 1 kolom" di atas.
- 8 hanzi dengan area terbesar (semua area=9464, kemungkinan karakter kompleks/banyak stroke): 諸, 無 (×3), 露, 佛, 德, 成.

**Saran konkret saat itu**: uji model lebih besar (`qwen3-vl-235b-a22b-thinking`) khusus 1 halaman, bandingkan offsetnya; atau naikkan `MAX_SIDE_OCR` ke 3000–3500px.

---

## 6. PIPELINE EXTRACTION ULANG VIA AWS REKOGNITION (sesi Replit, berlanjut sampai 22 Juni 2026)

Ini jalur yang **dieksekusi sampai selesai** untuk skala penuh proyek — pipeline aktif sesuai klarifikasi di atas.

### 6.1 Hasil Erase Pinyin — ✅ SELESAI (angka final, setelah retry split-region)
- **Script**: `rekognition_clean_1782107121980.py` (run pertama, rectangular fill) + `rekognition_clean_warn_retry.py` (retry khusus WARN/FAIL, split-region — **dipastikan berbasis metode/koordinat asli yang sama**, bukan pendekatan baru)
- **Hasil akhir**: **537 file, 23 katern (K6–K28), 100% PASS**
- **Breakdown sebelum vs sesudah retry:**

| Status | Run pertama | Setelah retry split-region |
|---|---|---|
| ✅ PASS | 494 (92.2%) | **537 (100%)** |
| ⚠️ WARN | 41 (7.6%) | 0 |
| ❌ FAIL | 1 — 220.png (0.2%) | 0 (di-deskew ulang manual, lalu PASS) |

- **Output bersih**: `D:\PROJECT-15\OUTPUT\REKOGNITION_CLEAN\KATERN X\`
- **QC report per katern**: `D:\PROJECT-15\OUTPUT\REKOGNITION_QC\KATERN X\qc_report.csv`
- **Log gabungan**: `D:\PROJECT-15\LOGS\qc_report6.csv` – `qc_report28.csv`
- **Masalah yang sudah diperbaiki di sesi ini**: AWS credentials error (fix `aws configure`); CC voting lama hanya erase 26% piksel → diganti rectangular fill → 100% coverage; QC sisa dari 61 → 0; **akar masalah 41 WARN ditemukan & diperbaiki** (lihat 6.2).
- **Biaya**: ~$0.09 untuk Katern 6 (24 halaman); estimasi penuh 28 katern ~$2.50 dari credit $139.91.

### 6.2 Root Cause 41 Halaman WARN — DITEMUKAN & DIPERBAIKI (analisis pixel-level)
Diagnosis lama ("confidence rendah karena tone-mark kecil") **ternyata kurang tepat**. Setelah Anda mengirim file ORIGINAL + script, dilakukan analisis pixel pada `202_QC.png` dan `187_QC.png`:

- **Temuan visual**: bagian atas tiap kolom pinyin terhapus (merah di QC), tapi 6–8 baris terakhir tiap kolom **tidak terdeteksi sama sekali** (tetap hitam) — bukan tersebar acak, tapi blok bawah gagal total secara berurutan, dan titik potongnya jatuh di **Y absolut yang hampir sama di semua kolom** (~66–82% tinggi gambar).
- **Tidak ada penurunan kualitas scan** (kontras/ketebalan/blur sama antara atas-bawah) — menyingkirkan hipotesis "scan menurun ke bawah".
- **Root cause terkonfirmasi**: AWS Rekognition `detect_text()` (synchronous, non-document) **membatasi maksimal ±100 deteksi teks per panggilan API**. Halaman K9/K10 sangat padat (7 kolom × ~17 baris × hanzi+pinyin ≈ 240 elemen) — begitu mencapai limit deteksi mentah, AWS berhenti scan dan sisa baris bawah tidak pernah masuk respons. Ini **bukan soal model/threshold**, tapi arsitektur pemanggilan API.
- **Solusi yang diterapkan**: `rekognition_clean_warn_retry.py` — split halaman jadi 2 region vertikal (atas 0–57% / bawah 50–100%, overlap ~7% supaya tidak ada baris terpotong di batas), panggil `detect_text()` 2× per halaman, gabungkan hasil + dedup by IoU. **Hanya dijalankan untuk halaman yang berstatus WARN/FAIL** (dibaca dari `qc_report.csv` yang sudah ada) — halaman PASS tidak disentuh sama sekali, sesuai keputusan eksplisit Anda.
- **Hasil retry**: semua 41 WARN + 1 FAIL → PASS. Contoh log K9: 1 file WARN (207.png) → diproses dengan split-region → gabungan 104 box → PASS.

### 6.3 FAIL: 220.png — ✅ SELESAI
- File CLEAN sempat corrupt, tapi file DESKEW (sumber asli, pinyin masih ada) ternyata **tidak rusak**. Diselesaikan dengan deskew manual ulang khusus file ini, lalu diproses normal via `rekognition_clean_warn_retry.py` — hasil akhir PASS.

### 6.4 Status Halaman 1–5
- K1–K5 **sudah selesai dikerjakan manual** sebelumnya (dikonfirmasi 22 Juni 2026, jawaban Q1) — bukan terlewat, memang sengaja tidak masuk pipeline otomatis karena sudah jadi. Pipeline otomatis mulai dari K6.

---

## 7. RENCANA TAHAP BERIKUTNYA (Pinyin Baru → CorelDraw)

### 7.1 Masalah mendasar yang diidentifikasi
Yang **sudah ada**: gambar CLEAN (pinyin lama terhapus) + koordinat kotak pinyin yang dihapus.
Yang **belum ada**: teks pinyin itu sendiri — `rekognition_clean.py` cuma pakai Rekognition untuk verifikasi Latin/bukan-Latin, tidak menyimpan teksnya.

### 7.2 Keputusan pembagian tugas OCR
| | Rekognition | Qwen |
|---|---|---|
| **Baca teks pinyin** | ❌ Miss ~15–25/halaman di K9–K10 | ✅ 100% akurat |
| **Koordinat posisi** | ✅ Akurat | ❌ Meleset (lihat Bagian 5) |

**Keputusan**: pakai keduanya — Rekognition untuk koordinat, Qwen untuk teks. Hasil digabung lewat sort-by-posisi + match 1:1.

### 7.3 Model Qwen yang dipilih
**`qwen3-vl-30b-a3b-instruct`** — akurat, 988K token tersisa, output JSON terstruktur. Cadangan: `qwen3-vl-flash` (999K tersisa). Estimasi konsumsi: 536 halaman × ~2.000 token ≈ ~1,07 juta token (akan exceed kuota 30b-instruct, lanjut ke flash).

*(Catatan: opsi `qwen3-vl-235b-a22b-thinking` disebut juga di sesi sebelumnya untuk grounding lebih akurat, tapi hanya tersisa 255K token — Anda pilih instruct 30B di sesi ini, "bukan thinking lagi" dikonfirmasi di chat Replit terakhir.)*

**Daftar lengkap model VL tersisa, diurutkan dari paling canggih ke paling ringan** (`DAFTAR_VL_TERSISA.txt`) — berguna sebagai referensi fallback kalau kuota model utama habis di tengah batch 28 katern:

| # | Model |
|---|---|
| 1 | qvq-max |
| 2 | qwen3-vl-plus-2025-12-19 |
| 3 | qwen3-vl-plus-2025-09-23 |
| 4 | qwen3-vl-30b-a3b-thinking |
| 5 | **qwen3-vl-30b-a3b-instruct** ← dipilih sebagai model utama |
| 6 | qwen3-vl-flash-2026-01-22 |
| 7 | qwen3-vl-flash-2025-10-15 |
| 8 | qwen3-vl-flash ← cadangan utama |
| 9 | qwen3-vl-8b-thinking |
| 10 | qwen3-vl-8b-instruct |
| 11 | qwen-vl-plus |
| 12 | wan2.2-kf2v-flash |

### 7.4 Spesifikasi Final Pipeline

**Format file CorelDraw:**
- 1 file CDR = 1 Katern = 12 CDR page = 24 halaman buku
- CDR page N = halaman buku (2N−1) [kiri] + (2N) [kanan]
- ⚠️ **PENTING**: mapping halaman→CDR page **TIDAK sequential** untuk semua katern — Katern 6 & 7 polanya beda dari asumsi awal (kiri=ganjil, kanan=genap tidak selalu berlaku). **Wajib dibaca dari PDF katern asli**, tidak bisa diasumsikan otomatis. (Pekerjaan ini terakhir diserahkan ke Claude untuk dicek dari 2 PDF Katern 6 & 7 yang diupload — status di luar cakupan dokumen yang saya terima.)

**Font & layout pinyin baru:**
- Font: **Noto Sans Condensed, 12pt** (ukuran CorelDraw)
- 1 set tulisan = 1 kolom Hanzi + 1 kolom Pinyin
- Posisi pinyin baru = di sebelah Hanzi pasangannya (mengikuti posisi lama)
- Squeeze logic: jika pinyin baru menimpa Hanzi tetangga → compress horizontal (`StretchX`) sampai fit slot

**Dimensi workspace CorelDraw (per halaman):**
- Ukuran layout: 380.0mm × 260.0mm
- Sisi kiri (halaman ganjil secara default, tapi cek mapping per katern): x 20.145mm–175.54mm, y 19.85mm–230.119mm → lebar 155.39mm × tinggi 217.269mm... *(catatan: ada inkonsistensi angka tinggi 210.269mm vs 217.269mm di sumber berbeda — perlu klarifikasi)*
- Sisi kanan: x 204.459mm–359.855mm, y sama
- **Batas keras**: PNG/teks tidak boleh melewati batas workspace ini

**Formula konversi koordinat (Y harus di-invert: PNG origin kiri-atas, CDR origin kiri-bawah):**
```
Halaman KIRI:
  x_cdr = 20.145 + (x_px / img_w) × 155.39   [mm]
  y_cdr = 230.119 - (y_px / img_h) × 210.269 [mm]

Halaman KANAN:
  x_cdr = 204.459 + (x_px / img_w) × 155.39  [mm]
  y_cdr = 230.119 - (y_px / img_h) × 210.269 [mm]
```

**Input untuk Qwen**: gambar ORIGINAL (lengkap, pinyin masih ada) — bukan CLEAN — supaya pinyin mudah dibaca.

### 7.5 Arsitektur Script yang Direncanakan

**Script 1 — `qwen_pinyin_extract.py`**
- Input: `ORIGINAL\KATERN X\{nnn}.png`
- Proses: kirim ke Qwen3-VL-30b-instruct → JSON terstruktur; Rekognition re-detect ORIGINAL → koordinat; sort + match by posisi baca (atas→bawah, kiri→kanan)
- Output: `PINYIN_DATA\{nnn}.json` — `[{"hanzi","pinyin","x_px","y_px","w_px","h_px"}, ...]`

**Script pendukung — `katern_map.json`**
- Mapping fisik tiap katern ke daftar halaman buku (termasuk halaman yang skip nomor, tetap ikut urutan fisik CDR)
- K6 & K7 sudah diketahui mappingnya; K8–K28 perlu diekstrak dari PDF masing-masing katern

**Script 2 — `coreldraw_macro.bas` (VBA)**
- Loop CDR page 1–12 per katern
- Import CLEAN PNG kiri & kanan ke posisi workspace yang benar
- Loop item pinyin per halaman → `CreateArtisticText`, set font, posisi (convert px→mm + invert Y), cek overlap → squeeze jika perlu, clamp ke batas workspace

### 7.6 Pertanyaan Arsitektur — ✅ SUDAH TERJAWAB SEMUA (dikonfirmasi 22 Juni 2026)

| # | Pertanyaan | Jawaban |
|---|---|---|
| Q1 | CDR per katern sudah ada, atau macro bikin baru dari nol? | **Sudah ada.** K6–K28 sudah ada filenya; **K1–K5 sudah selesai dikerjakan manual** sebelumnya, jadi pipeline otomatis mulai dari K6. |
| Q2 | Pinyin di layer terpisah atau satu layer gabungan dengan Hanzi? | **Satu layer gabungan** — agar saat naik plat & cetak, Hanzi dan Pinyin sinkron tercetak bersamaan. Font pinyin baru: **Noto Sans Condensed, 12pt**. Logika: jika pinyin bersenggolan/menimpa Hanzi tetangga → baris pinyin tersebut di-squeeze. |
| Q3 | Halaman skip nomor — jadi halaman kosong di CDR, atau lanjut ke nomor berikutnya? | **Ada halaman yang di-squeeze**, kemungkinan hanya 2 halaman. Halaman yang terskip nomornya = halaman kosong (tidak ada pinyin di situ), bukan kesalahan urutan. |
| Q4 | (sama dengan Q1) | Terjawab di Q1. |

---

### 7.7 Status Tahap 2 — Script `pinyin_extractor.py` 🔴 PENDING (bug ditemukan saat full-run)

**Lokasi**: `D:\PROJECT-15\SCRIPTS\pinyin_extractor.py`

**Prinsip kritis**: sumber deteksi = **DESKEW** (pinyin masih ada), **BUKAN CLEAN** (pinyin sudah dihapus, Rekognition hanya dapat 0–2 deteksi di situ).

**Alur internal (seharusnya)**:
```
DESKEW\KATERN X\{nnn}.png
  → [1] Rekognition split-region (TOP 0–58% + BOT 50–100%) → koordinat (x1,y1,x2,y2)
  → [2] Dedup IoU + sort by kolom (kiri→kanan, atas→bawah)
  → [3] Qwen-VL baca teks dari gambar yang sama (flag --qwen), model qwen3-vl-30b-a3b-instruct
  → [4] Merge: koordinat dari Rekognition, teks dikoreksi Qwen
  → [5] Simpan JSON per halaman → OUTPUT\PINYIN_JSON\KATERN X\{nnn}.json
```

**Perbaikan yang sudah dilakukan sebelum full-run**:
| # | Masalah | Perbaikan |
|---|---------|-----------|
| 1 | Test mode pilih `000.png` (cover, 0 pinyin) | Baca QC report → pilih halaman `n_pinyin_cc > 50` |
| 2 | Sumber awal = CLEAN → hanya 2 deteksi | Ganti ke DESKEW → 107 deteksi ✅ |
| 3 | Qwen 401 error (URL DashScope standar salah) | Hardcode `DASHSCOPE_BASE_URL` ke workspace MaaS custom: `https://ws-ti8up1s96zt8mvq6.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` |
| 4 | API key env var tidak terbaca | Konstanta `DASHSCOPE_API_KEY` langsung di script, env var sebagai fallback |

**Hasil test 1 halaman (187.png, KATERN 9, 22 Juni 15:21 WIB)** — saat itu terlihat berhasil:
```
Rekognition : 107 deteksi (cocok persis dengan QC report)
Qwen-VL      : 91 valid
Merge        : 58/107 cocok teks, 49 sisanya pakai teks Rekognition
Final        : 107 entri, model=hybrid
```

#### 🔴 BUG KRITIS ditemukan saat full-run — final count = 0 walau Qwen-VL berhasil baca

Begitu full-run dijalankan ke katern lain, muncul pola yang konsisten dan jauh lebih buruk dari test 1 halaman:

```
[3/24] 003.png — Rekognition: 2 box | Qwen-VL: 92 valid | Merge by text match: 0/2 cocok | FINAL: 2
[4/24] 244.png — Rekognition: 0 box | Qwen-VL: 94 valid | Merge by text match: 0/0 cocok | FINAL: 0  ← Qwen baca 94 pinyin, hasil akhir NOL
```

**Analisis akar masalah** — ini bukan kesalahan Qwen-VL maupun kesalahan keputusan strategi di Bagian 7.2; itu strategi yang sudah benar berdasarkan apa yang terbukti dari awal:

- **Qwen-VL terbukti handal di teks** (Hanzi+Pinyin terbaca sempurna) tapi **terbukti buta koordinat** — ini sudah dikonfirmasi gagal total sejak Percobaan 6 / Bagian 5 (offset sistematis ke kiri 1 kolom, 83 dari 84 pinyin tidak punya hanzi terdekat dalam radius 60px). Karena itu Qwen-VL **tidak pernah dimaksudkan** jadi sumber koordinat — keputusan di Bagian 7.2 sudah tepat: Rekognition untuk koordinat, Qwen-VL untuk teks.
- **Gap-nya ada di implementasi**, bukan di strategi: skema merge yang dipakai adalah **"merge by text match"** — Qwen-VL hanya dipakai untuk *mengoreksi teks* pada box yang **sudah ditemukan Rekognition** lebih dulu. Final count = `len(hasil Rekognition)`, bukan `len(hasil Qwen)`.
- Begitu Rekognition gagal mendeteksi box sama sekali di suatu halaman (0 box, seperti 244.png) — Qwen-VL berhasil membaca 94 pinyin lengkap dengan teksnya, tapi **karena Qwen-VL memang tidak punya koordinat sendiri yang bisa dipercaya**, tidak ada "slot" untuk menaruh 94 hasil itu, dan semuanya **dibuang**.
- Ini bukan kasus tepi (edge case) langka — log menunjukkan ini terjadi berulang di banyak halaman. Yang belum diantisipasi di implementasi: skenario "Rekognition = 0 box" itu sendiri sudah diketahui bisa terjadi (lihat Bagian 6.2, limit deteksi per API call), tapi script belum punya jalur fallback untuk kasus ini — padahal halaman seperti ini justru yang paling butuh data Qwen-VL tetap terpakai.
- **Dampak**: kalau full-run diteruskan tanpa fix, JSON yang tersimpan akan kehilangan mayoritas data pinyin di halaman manapun yang kebetulan rendah/nol deteksi Rekognition-nya — walau Qwen-VL sebenarnya berhasil membaca teksnya dengan baik. Ini akan membuat data Tahap 3 (sisip VBA) jadi tidak lengkap secara diam-diam, tanpa ada warning di log.

**Keputusan**: **Tahap 2 dihentikan untuk full-run** sampai ada jalur fallback ditambahkan ke logika merge. Yang perlu ditambahkan bukan mengubah peran Qwen-VL jadi "sumber koordinat" (itu sudah terbukti tidak bisa diandalkan) — melainkan: ketika Rekognition mendeteksi 0/sangat sedikit box di suatu halaman, sistem perlu strategi lain untuk halaman itu (misalnya retry split-region seperti yang sudah berhasil dipakai di Tahap 1 Bagian 6.2, bukan langsung membuang hasil Qwen-VL begitu saja).

**Cara pakai (setelah fix nanti)**:
```powershell
python pinyin_extractor.py "KATERN 9" --test --qwen      # test 1 gambar
python pinyin_extractor.py "KATERN 9" --qwen             # full 1 katern
python pinyin_extractor.py --qwen --resume                # SEMUA katern, skip yang sudah ada JSON
```

**Estimasi full run** (setelah fix): ~480 halaman konten × ~15 detik ≈ **±2–2.5 jam**. Token `30b-instruct` 988K cukup untuk ~490 halaman, overflow otomatis fallback ke `qwen3-vl-flash` (999K tersisa).

**Status saat ini**: 🔴 **Logika merge harus diperbaiki dulu** sebelum full-run dilanjutkan/diulang. JSON yang sudah tersimpan dari halaman yang sempat diproses (003.png, 244.png, dll) **berisiko tidak lengkap** dan sebaiknya tidak dipakai sampai dipastikan valid ulang.

### 7.8 Status Tahap 3 — Script `json_to_coreldraw.py` ⏸️ DIBUAT, BELUM BISA DIPAKAI

Dua script yang dibutuhkan:

| Script | Bahasa | Fungsi | Status |
|--------|--------|--------|--------|
| `json_to_coreldraw.py` | Python | Baca JSON pinyin → generate file `.bas` VBA | ✅ **Sudah dibuat** |
| `Inject_KATERN_X.bas` | VBA | Dijalankan di CorelDraw → sisip teks pinyin vector | ⏳ Auto-generated oleh script di atas (belum dijalankan ke CorelDraw) |

**Cara pakai `json_to_coreldraw.py`**:
```powershell
python json_to_coreldraw.py "KATERN 9"     # generate VBA untuk 1 katern
python json_to_coreldraw.py "KATERN 9" --dry   # preview tanpa tulis file
python json_to_coreldraw.py                # generate semua katern sekaligus
```
Output: `D:\PROJECT-15\VBA_MACROS\Inject_KATERN_9.bas`

**Yang dilakukan script ini**: baca semua `*.json` dari `PINYIN_JSON\KATERN X\` → baca `katern_map.json` untuk tahu sisi kiri/kanan → hitung `x_cdr`, `y_cdr` (dengan Y-invert) → hitung `available_width_mm` dari slot JSON → clamp ke batas workspace → generate kode VBA lengkap.

**Struktur VBA yang dihasilkan**:
```
Sub InjectPinyinKATERN9()        ← entry point utama
  Sub InjectPage1_KATERN9()      ← per CDR page
  Sub InjectPage2_KATERN9()
  ...
  Sub InsertOnePinyin()          ← sisip 1 entri (helper)
  Function GetOrCreateLayer()    ← buat layer jika belum ada
```

**Logika squeeze otomatis (dikonfirmasi via Q&A teknis 22 Juni)** — VBA menentukan perlu-squeeze-atau-tidak murni dari data yang sudah ada di JSON, tanpa perlu logika manual baru:
```vba
' [1] Sisip teks dulu, ukur lebar aktual
actualW = shp.SizeWidth

' [2] Bandingkan dengan slot yang tersedia (dari x2-x1 JSON)
scaleX = 100.0
If actualW > avail_w_mm Then
    scaleX = (avail_w_mm / actualW) * 100
    If scaleX < 40.0 Then scaleX = 40.0   ' minimum 40%, jangan sampai tak terbaca
End If
If scaleX < 99.9 Then shp.Stretch scaleX, 100.0
shp.SetPosition cx_mm - (shp.SizeWidth / 2), cy_mm   ' center di posisi cx
```

**File pendukung `katern_map.json`** (`D:\PROJECT-15\SCRIPTS\katern_map.json`) — mapping halaman buku → CDR page + sisi kiri/kanan. **K6–K10 sudah diisi** (estimasi dari QC report); **K11–K28 wajib diverifikasi dari PDF katern asli** sebelum generate VBA. Jika entry katern tidak ada → script pakai mapping sequential otomatis (berisiko, lihat Risiko R1 & R5 di Bagian 9).

⚠️ **Catatan dependency**: script `json_to_coreldraw.py` sudah jadi dan logikanya benar, tapi **tidak ada gunanya dijalankan dulu** — inputnya (`PINYIN_JSON\KATERN X\*.json`) datang dari Tahap 2 yang sedang pending karena bug merge (lihat 7.7). Menjalankan generator VBA dari JSON yang datanya tidak lengkap hanya akan menghasilkan macro yang menyisip sebagian pinyin saja, tanpa ada tanda kesalahan yang terlihat.

---

## 8. STATUS SCRIPT TERDAHULU (Replit, "Percobaan 7" — historis, sudah digantikan pipeline Bagian 6–7)

- Base dir baru: `D:\PROJECT-15` (fresh extract dari Corel)
- 9 script keluarga "v3 PATH BARU" (20 Jun 2026) dikonfirmasi konsisten satu sama lain: `config.py`, `deskew.py`, `qwen_read.py`, `paint_mask.py`, `normalize_thickness.py`, `qc_check.py`, `qwen_qc.py`, `qwen_rerun_failed.py`, `pipeline_per_file.py`
- Command terakhir yang dijalankan: `python pipeline_per_file.py --from-katern 6 --resume` (file yang sudah selesai di-deskew otomatis di-skip)
- **Replit kehabisan kredit ("You're out of credits")** di titik ini — sesi pipeline_per_file terhenti di tengah jalan.
- **Catatan**: kredit Replit sudah dilanjutkan dan jalur kerja berikutnya **berpindah ke pipeline Rekognition** (Bagian 6) yang akhirnya berhasil sampai selesai 100%. Script-script di atas (`paint_mask.py`, `qwen_read.py`, dst — pendekatan masking-koordinat) sudah ditinggalkan, lihat Bagian 4–5.

---

## 9. CATATAN PALING KRITIS (Gabungan Semua Sesi)

| # | Catatan |
|---|---|
| 1 | **ORIGINAL = READ ONLY** — jangan pernah dimodifikasi, ini prinsip dari awal proyek |
| 2 | **Mapping CDR TIDAK sequential** — wajib dibaca dari PDF tiap katern, tidak bisa diasumsikan (Katern 6 & 7 sudah terbukti polanya tidak baku). **K6–K10 sudah diisi di `katern_map.json`; K11–K28 masih wajib diverifikasi** dari PDF katern asli sebelum generate VBA. |
| 3 | **Y-axis harus di-invert** saat konversi pixel → CorelDraw mm (PNG: origin kiri-atas; CDR: origin kiri-bawah) |
| 4 | **220.png — ✅ SELESAI**, sudah dideskew ulang manual dan PASS |
| 5 | **Noto Sans Condensed** harus sudah terinstall sebelum VBA dijalankan (masih relevan untuk nanti, tapi VBA belum bisa dijalankan — lihat #13) |
| 6 | Token Qwen 30b-instruct: 988K tersisa, cukup ~490 halaman → otomatis fallback ke `qwen3-vl-flash` (999K tersisa) saat habis |
| 7 | Pipeline Rekognition (Tahap 1) sudah selesai 100% PASS — **ini satu-satunya tahap yang valid dipakai sekarang** |
| 8 | Mojibake encoding dari 17 hasil model lama (Percobaan 1–6): sudah tidak relevan, jalur ini ditinggalkan total sejak pindah ke Rekognition |
| 9 | **Halaman 1–5 (K1–K5) — sudah selesai dikerjakan manual** sebelumnya, sengaja tidak masuk pipeline otomatis (dikonfirmasi Q1, 22 Juni) |
| 10 | Pivot ke Qwen 3.5 Omni/ECS **sudah dibatalkan permanen** (dikonfirmasi 22 Juni) — jangan dirujuk lagi sebagai rencana aktif, lihat Lampiran |
| 11 | **41 halaman WARN + 1 FAIL — ✅ SUDAH DISELESAIKAN** lewat root-cause fix (limit 100 deteksi/API call AWS Rekognition) + script retry split-region, bukan lagi via "manual touch saat CorelDraw" seperti rencana awal |
| 12 | DASHSCOPE API key untuk Qwen-VL sudah ada dan terhubung — **bukan lagi blocker**, tapi bug merge (#13) yang sekarang jadi blocker utama |
| 13 | 🔴 **BARU — gap implementasi (bukan kesalahan model) di logika merge `pinyin_extractor.py`**: Qwen-VL sudah terbukti dari awal buta koordinat (Bagian 5) sehingga sengaja tidak dijadikan sumber koordinat — tapi saat Rekognition mendeteksi 0/sedikit box di suatu halaman, belum ada jalur fallback, sehingga hasil baca Qwen-VL yang valid (puluhan entri) ikut terbuang. **Tahap 2 dihentikan sampai ini diperbaiki** — lihat Bagian 7.7. |
| 14 | JSON yang sudah tersempat tersimpan dari sesi full-run yang terhenti (003.png, 244.png, dst) **tidak boleh dipakai langsung** — berisiko data pinyin tidak lengkap secara diam-diam |

---

## 10. RINGKASAN STATUS KESELURUHAN (per 22 Juni 2026, revisi setelah bug ditemukan)

| Tahap | Status |
|---|---|
| 1. Erase Pinyin lama (Rekognition rectangular fill + retry split-region) | ✅ **SELESAI 100%** — 537 file, K6–K28, semua PASS. **Satu-satunya tahap yang final.** |
| 2. `pinyin_extractor.py` (baca teks pinyin akurat + koordinat, Rekognition+Qwen hybrid) | 🔴 **PENDING — bug kritis di logika merge.** Test 1 halaman (187.png) terlihat OK, tapi full-run membuktikan: kalau Rekognition deteksi 0/sedikit box, hasil Qwen-VL (yang valid) dibuang semua → final count salah jadi 0. Perlu fix logika merge sebelum dilanjut/diulang. |
| 3. Verifikasi `katern_map.json` untuk K11–K28 | ⏳ Belum — K6–K10 sudah diisi (estimasi QC report). Tidak terdampak bug Tahap 2, bisa dikerjakan paralel. |
| 4. `json_to_coreldraw.py` (generator VBA dari JSON) | ⏸️ **Script sudah dibuat, tapi belum bisa dipakai** — inputnya (JSON Tahap 2) belum valid/lengkap |
| 5. CorelDraw VBA macro (sisip pinyin vector + squeeze) | ⏸️ Logika & 4 pertanyaan arsitektur **sudah terjawab semua** (Q1–Q4) — tapi macro tidak bisa di-generate sampai Tahap 2 selesai dengan benar |
| 6. Pivot Direct Image Generation (Qwen 3.5 Omni/ECS) | ❌ **DIBATALKAN PERMANEN** — tidak relevan, lihat Lampiran |

---

## 11. AKSI KONKRET BERIKUTNYA (urutan eksekusi yang disarankan)

1. **Tambahkan jalur fallback di `pinyin_extractor.py` untuk halaman dengan Rekognition 0/sedikit box** — ini blocker utama sekarang. Karena Qwen-VL sudah terbukti tidak bisa diandalkan untuk koordinat (Bagian 5), solusinya bukan menjadikan Qwen-VL sumber koordinat, melainkan memastikan Rekognition tetap mendapat koordinat yang layak di halaman itu — misalnya dengan retry split-region (pendekatan yang sudah terbukti berhasil di Tahap 1, Bagian 6.2) sebelum proses merge, bukan langsung membuang hasil Qwen-VL begitu deteksi awal Rekognition kosong.
2. **Validasi ulang dengan kasus yang sudah terbukti bermasalah** — uji ulang khusus 003.png dan 244.png (atau halaman serupa dengan Rekognition rendah) setelah fix, pastikan jumlah final mendekati jumlah Qwen-VL valid, bukan 0.
3. **Hapus/abaikan JSON yang sudah tersimpan dari sesi full-run yang terhenti** sebelum sebelum fix — datanya berpotensi tidak lengkap secara diam-diam.
4. **Full run ulang Tahap 2** setelah fix terverifikasi: `python pinyin_extractor.py --qwen --resume`.
5. **Verifikasi `katern_map.json` untuk K11–K28** — buka PDF tiap katern, konfirmasi urutan fisik halaman kiri/kanan per CDR page (K6–K10 sudah diisi). Bisa dikerjakan paralel sambil menunggu fix Tahap 2.
6. **Generate VBA untuk semua katern** (setelah Tahap 2 valid): `python json_to_coreldraw.py` → output `Inject_KATERN_6.bas` ... `Inject_KATERN_28.bas`.
7. **PILOT di CorelDraw — KATERN 9 dulu** (paling banyak data/paling kompleks):
   - Pastikan **Noto Sans Condensed** sudah terinstall.
   - Buka CDR KATERN 9 → Tools → Macros → Run → `Inject_KATERN9.bas`.
   - Validasi visual: posisi pinyin benar (atas/samping Hanzi)? Tidak ada pinyin keluar workspace? Squeeze berjalan untuk pinyin panjang ('zhuāng', 'chéng', dll)? Halaman cover ter-skip?
8. **Batch semua katern** (K6–K28) setelah pilot K9 OK — jalankan `Inject_KATERN_X.bas` satu per satu di CorelDraw.

---

## LAMPIRAN — Catatan Historis: Pivot Direct Image Generation (DIBATALKAN)

Bagian ini murni arsip dari `REKAP_MASTER_Project15.docx` (sesi Gemini, 21 Juni 2026). **Sudah dikonfirmasi tidak relevan dan tidak dilanjutkan** — disimpan di sini hanya supaya histori proyek tidak hilang, bukan untuk dieksekusi.

Saat itu diajukan: hentikan ketergantungan pada script Python (masking-based), pindah ke "Direct Image Generation" pakai model multimodal Qwen 3.5 Omni di Alibaba Cloud ECS — AI langsung "melihat" gambar, menghapus pinyin secara visual, dan menghasilkan PNG HD bersih tanpa koordinat perantara.

- **Infrastruktur yang sempat disiapkan**: instance 4 vCPU/16GiB RAM (Economy type e), 100GiB storage, lokasi Singapura, OS Ubuntu, environment "AgentBay".
- **Guidebook**: matikan Auto-Renewal billing → konfigurasi workspace AgentBay → struktur folder INPUT_ORIGINAL (read-only) + OUTPUT_CLEAN_PNG → eksekusi persona AI.
- **Persona AI yang disusun**: "Master Prepress Graphic Designer (Visual & Spasial Absolut)", dilarang pakai script pemrograman, misi hapus pinyin + lindungi Hanzi 100% + tanda baca dianggap satu kesatuan + output PNG HD langsung.

Karena dibatalkan, tidak ada eksekusi nyata di KATERN manapun untuk jalur ini.

---

*Rekap final ini disusun dari seluruh dokumen sumber proyek, termasuk 12 dokumen rekap sebelumnya (`Paint_Mask_Procedures_-_Replit.pdf`, `REKAP_MASTER_Project15.docx`, `Project_15_experiment_7_setup_-_Claude.pdf` + `claude_extracted.txt`, `scripts-project15_PROJECT15_SCRIPTS_v7...-Replit.pdf`, `Tahap_Erase_Pinyin.txt`, `REKAP_PROJECT_15_21_Juni_2026.md`, `REKAP_PROJECT15_PERCOBAAN6.txt` & `.md`, `KATERN_6_FINAL_RESULTS.txt`, `DAFTAR_VL_TERSISA.txt`, `RECAP_CHAT-GithubCopilot.md`, `json_123_analysis.txt`), digabung dengan update per 22 Juni 2026: penyelesaian Tahap 1 100%, pembuatan script Tahap 3, jawaban Q1–Q4 arsitektur VBA, dan **revisi terbaru** — bug kritis pada logika merge `pinyin_extractor.py` ditemukan saat full-run Tahap 2 (final count mengikuti jumlah box Rekognition, bukan Qwen-VL, sehingga hasil Qwen-VL yang valid terbuang di halaman dengan deteksi Rekognition rendah/nol).*

**Status eksekusi terkini**: pipeline Rekognition (erase, ✅ selesai 100%) → Qwen-VL (baca pinyin, 🔴 **PENDING**, bug merge harus diperbaiki dulu) → CorelDraw VBA (sisip vector text, ⏸️ menunggu Tahap 2 valid). Lihat Bagian 11 untuk urutan aksi konkret. Pivot Omni/ECS tetap dihentikan secara permanen, tidak perlu dirujuk lagi di sesi berikutnya.
