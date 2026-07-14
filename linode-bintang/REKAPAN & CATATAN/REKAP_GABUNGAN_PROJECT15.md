# REKAP GABUNGAN — PROJECT 15
**Buku Sembahyang Vihara Setia Budi, Jilid 1**
Disusun dari 12 dokumen sumber per 22 Juni 2026

---

## 🎯 ARAH EKSEKUSI (dikonfirmasi 22 Juni 2026)

- **Pivot Direct Image Generation (Qwen 3.5 Omni / Alibaba Cloud ECS) — DIHENTIKAN.** Tidak relevan, tidak perlu dirujuk lagi. Detail historisnya disimpan di Lampiran semata-mata supaya tidak hilang dari jejak proyek.
- **Yang harus dijalankan sekarang: rekomendasi terbaru dari sesi Replit** — lanjutkan pipeline AWS Rekognition (sudah selesai erase 536 halaman) → Qwen-VL baca teks pinyin → CorelDraw VBA sisip vector text. Lihat Bagian 6–7 untuk detail lengkap dan Bagian 11 untuk daftar aksi konkret berikutnya.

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

### 6.1 Hasil Erase Pinyin — SELESAI
- **Script**: `rekognition_clean.py` (AWS Rekognition → rectangular fill erase, bukan CC voting lagi)
- **Hasil**: 536 halaman diproses, Katern 6–28
- **Breakdown akhir:**

| Status | Jumlah | % |
|---|---|---|
| ✅ PASS | 494 | 92.2% |
| ⚠️ WARN | 41 | 7.6% |
| ❌ FAIL | 1 (220.png) | 0.2% |

- **Output bersih**: `D:\PROJECT-15\OUTPUT\REKOGNITION_CLEAN\`
- **Masalah yang sudah diperbaiki di sesi ini**: AWS credentials error (fix `aws configure`); CC voting lama hanya erase 26% piksel → diganti rectangular fill → 100% coverage; QC sisa dari 61 → 0.
- **Biaya**: ~$0.09 untuk Katern 6 (24 halaman); estimasi penuh 28 katern ~$2.50 dari credit $139.91.

### 6.2 Detail WARN (41 halaman)
- Terkonsentrasi di **Katern 9 & 10** (halaman 187–230) = 21 halaman WARN — paling bermasalah. Katern lain hanya 1–4 halaman WARN masing-masing.
- **Sebab**: format pinyin di K9/K10 berbeda — sangat padat (17–18 baris per kolom), pinyin posisinya inline/superscript kecil di samping karakter (bukan interlinear seperti Katern 6). Rekognition mendeteksi tone-mark single-character (ā, jì, rú) tapi confidence rendah → tersaring threshold 55%.
- Contoh halaman terburuk: 203.png (25 sisa), 218.png (24 sisa), 212.png (21 sisa).
- **Keputusan yang diambil**: Opsi B dipilih — terima kondisi, sentuh manual saat sisip pinyin baru di CorelDraw (jumlah sisa kecil, <0.1% dari total karakter).

### 6.3 FAIL: 220.png
- File corrupt/missing, perlu dicek manual.

### 6.4 Status Halaman 1–5
- Tidak diproses (dikonfirmasi Replit, belum dijawab apakah ini disengaja).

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

### 7.6 Pertanyaan Terbuka yang Belum Terjawab (per dokumen terakhir)
1. Halaman yang skip nomor — di CDR ada page kosong, atau lanjut langsung ke nomor berikutnya?
2. CDR file per katern sudah ada (tinggal tambah layer pinyin), atau macro yang bikin CDR baru dari nol?
3. Pinyin ditempatkan di layer terpisah di atas PNG background, atau satu layer gabungan?
4. Halaman cover/ilustrasi (mis. 000.png–002.png, `n_boxes_rekog=0`) — di-skip otomatis dari proses VBA?

---

## 8. STATUS SCRIPT TERAKHIR (Replit, "Percobaan 7")

- Base dir baru: `D:\PROJECT-15` (fresh extract dari Corel)
- 9 script keluarga "v3 PATH BARU" (20 Jun 2026) dikonfirmasi konsisten satu sama lain: `config.py`, `deskew.py`, `qwen_read.py`, `paint_mask.py`, `normalize_thickness.py`, `qc_check.py`, `qwen_qc.py`, `qwen_rerun_failed.py`, `pipeline_per_file.py`
- Command terakhir yang dijalankan: `python pipeline_per_file.py --from-katern 6 --resume` (file yang sudah selesai di-deskew otomatis di-skip)
- **Replit kehabisan kredit ("You're out of credits")** di titik ini — sesi pipeline_per_file terhenti di tengah jalan.

---

## 9. CATATAN PALING KRITIS (Gabungan Semua Sesi)

| # | Catatan |
|---|---|
| 1 | **ORIGINAL = READ ONLY** — jangan pernah dimodifikasi, ini prinsip dari awal proyek |
| 2 | **Mapping CDR TIDAK sequential** — wajib dibaca dari PDF tiap katern, tidak bisa diasumsikan (Katern 6 & 7 sudah terbukti polanya tidak baku) |
| 3 | **Y-axis harus di-invert** saat konversi pixel → CorelDraw mm (PNG: origin kiri-atas; CDR: origin kiri-bawah) |
| 4 | **220.png perlu dicek manual** — FAIL, file corrupt/missing |
| 5 | **Noto Sans Condensed** harus sudah terinstall sebelum VBA dijalankan |
| 6 | Token Qwen 30b-instruct: 988K tersisa saat estimasi, butuh ~1,07 juta → pakai `qwen3-vl-flash` sebagai backup saat habis |
| 7 | **Replit baru saja kehabisan kredit** di tengah `pipeline_per_file.py --from-katern 6 --resume` — perlu top-up/upgrade sebelum lanjut |
| 8 | Mojibake encoding dari 17 hasil model lama (Percobaan 1–6): perbaikan tidak bisa 100% otomatis, perlu validasi manual per file |
| 9 | Halaman 1–5 belum diproses Rekognition — belum dikonfirmasi apakah disengaja |
| 10 | Pivot ke Qwen 3.5 Omni/ECS **sudah dibatalkan** (dikonfirmasi 22 Juni) — jangan dirujuk lagi sebagai rencana aktif, lihat Lampiran |

---

## 10. RINGKASAN STATUS KESELURUHAN (per 22 Juni 2026)

| Tahap | Status |
|---|---|
| 1. Erase Pinyin lama (Rekognition rectangular fill) | ✅ **SELESAI** — 536 halaman, 92.2% PASS |
| 2. Review/manual touch 41 halaman WARN + 1 FAIL | ⏳ Belum dieksekusi — opsi B (manual saat CorelDraw) sudah dipilih sebagai arah, belum dijalankan |
| 3. Ekstrak `katern_map.json` untuk K8–K28 | ⏳ Belum — sedang diminta bantuan baca pola dari 2 PDF (K6 & K7) |
| 4. `qwen_pinyin_extract.py` (baca teks pinyin akurat + koordinat) | ⏳ Direncanakan, belum dibuat/dijalankan untuk skala penuh |
| 5. CorelDraw VBA macro (sisip pinyin vector) | ⏳ Direncanakan, 4 pertanyaan arsitektur belum terjawab |
| 6. Pivot Direct Image Generation (Qwen 3.5 Omni/ECS) | ❌ **DIBATALKAN** — tidak relevan, lihat Lampiran |
| Kredit Replit | ⚠️ **Habis** di tengah jalan |

---

## 11. AKSI KONKRET BERIKUTNYA (urutan eksekusi yang disarankan)

1. **Top-up/upgrade Replit** — sesi `pipeline_per_file.py --from-katern 6 --resume` berhenti karena kredit habis. Tidak ada progress baru bisa jalan sebelum ini selesai.
2. **Kirim sisa PDF katern K8–K28** agar `katern_map.json` bisa diekstrak lengkap (K6 & K7 sudah punya mapping).
3. **Jalankan `qwen_pinyin_extract.py`** per katern, mulai dari K6 sebagai kalibrasi (sudah ada 123/124 sebagai data uji) — pakai `qwen3-vl-30b-a3b-instruct`, fallback ke `qwen3-vl-flash` saat kuota menipis (lihat tabel model di Bagian 7.3).
4. **Jawab 4 pertanyaan arsitektur VBA** di Bagian 7.6 sebelum `coreldraw_macro.bas` ditulis — tanpa ini macro tidak bisa difinalisasi.
5. **Tulis & jalankan `coreldraw_macro.bas`** untuk K6 dulu sebagai pilot, validasi visual sebelum batch 28 katern.
6. **Tangani manual**: 220.png (FAIL, file corrupt) dan 41 halaman WARN (terutama K9–K10) — sesuai keputusan Opsi B, ditangani manual saat sisip pinyin di CorelDraw, bukan pass kedua otomatis.
7. **Konfirmasi halaman 1–5** — apakah disengaja tidak diproses Rekognition atau perlu ditambahkan.

---

## LAMPIRAN — Catatan Historis: Pivot Direct Image Generation (DIBATALKAN)

Bagian ini murni arsip dari `REKAP_MASTER_Project15.docx` (sesi Gemini, 21 Juni 2026). **Sudah dikonfirmasi tidak relevan dan tidak dilanjutkan** — disimpan di sini hanya supaya histori proyek tidak hilang, bukan untuk dieksekusi.

Saat itu diajukan: hentikan ketergantungan pada script Python (masking-based), pindah ke "Direct Image Generation" pakai model multimodal Qwen 3.5 Omni di Alibaba Cloud ECS — AI langsung "melihat" gambar, menghapus pinyin secara visual, dan menghasilkan PNG HD bersih tanpa koordinat perantara.

- **Infrastruktur yang sempat disiapkan**: instance 4 vCPU/16GiB RAM (Economy type e), 100GiB storage, lokasi Singapura, OS Ubuntu, environment "AgentBay".
- **Guidebook**: matikan Auto-Renewal billing → konfigurasi workspace AgentBay → struktur folder INPUT_ORIGINAL (read-only) + OUTPUT_CLEAN_PNG → eksekusi persona AI.
- **Persona AI yang disusun**: "Master Prepress Graphic Designer (Visual & Spasial Absolut)", dilarang pakai script pemrograman, misi hapus pinyin + lindungi Hanzi 100% + tanda baca dianggap satu kesatuan + output PNG HD langsung.

Karena dibatalkan, tidak ada eksekusi nyata di KATERN manapun untuk jalur ini.

---

*Rekap ini disusun dari 12 dokumen: `Paint_Mask_Procedures_-_Replit.pdf`, `REKAP_MASTER_Project15.docx`, `Project_15_experiment_7_setup_-_Claude.pdf` (+ versi text-extract `claude_extracted.txt`), `scripts-project15_PROJECT15_SCRIPTS_v7...-Replit.pdf`, `Tahap_Erase_Pinyin.txt`, `REKAP_PROJECT_15_21_Juni_2026.md`, `REKAP_PROJECT15_PERCOBAAN6.txt` & `.md`, `KATERN_6_FINAL_RESULTS.txt`, `DAFTAR_VL_TERSISA.txt`, `RECAP_CHAT-GithubCopilot.md`, `json_123_analysis.txt`.*

**Arah eksekusi tunggal mulai sekarang**: pipeline Rekognition (erase, sudah selesai) → Qwen-VL (baca pinyin) → CorelDraw VBA (sisip vector text) — lihat Bagian 11 untuk urutan aksi konkret. Pivot Omni/ECS sudah dihentikan secara permanen, tidak perlu dirujuk lagi di sesi berikutnya.
