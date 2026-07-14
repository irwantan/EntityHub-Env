# REKAP PROJECT 15 — UPDATE 29 (6 Juli 2026)
## 🤖 Made by Replit

> **Dokumen ini adalah UPDATE atas `REKAP_PROJECT15_UPDATE28_...md`.**
> Semua isi rekap lama (termasuk UPDATE 28) tetap berlaku kecuali yang secara eksplisit direvisi di sini.
>
> **ATURAN WAJIB**: AI tidak boleh tanya ke Irwan soal hal yang sudah ada jawabannya di rekap ini. Kalau ada yang belum jelas → catat sebagai GAP bernomor di Bagian 10, lanjut kerjaan lain. Irwan hanya dihubungi untuk keputusan yang benar-benar belum pernah diputuskan.
>
> **BARU DI UPDATE 29**: Pilot test RapidOCR (CPU-only, gratis, jalan di RAM 3.8GB yang ada sekarang) sebagai kandidat alternatif HunyuanOCR untuk resolusi GAP #8. Lihat Bagian 7A dan GAP #9 (baru). Agent berikutnya: baca Bagian 7A dan Bagian 13 (Handoff) sebelum lanjut kerja.

---

## 1. GOVERNANCE (tetap berlaku penuh)

| # | Prinsip |
|---|---|
| G1 | Irwan adalah pengambil keputusan tunggal. Pivot arsitektur → konfirmasi Irwan dulu. |
| G2 | AI tidak berasumsi pada instruksi ambigu — tapi bukan berarti tanya dulu. Baca rekap tuntas. Kalau tetap ambigu → catat GAP, lanjut kerjaan lain. |
| G3 | Klaim "sudah beres" wajib disertai bukti: log output, file hasil, angka QC. |
| G4 | Riwayat pendekatan lama disimpan sebagai arsip di rekap lama — tidak dihapus, tidak diulang. |
| G5 | Setiap sesi baru: baca rekap ini dari awal sampai akhir sebelum mulai. |
| G6 | Mau usul tool/pendekatan baru → sertakan: sudah dicoba apa, kenapa gagal, kenapa ini beda. |
| G7 | AI tidak boleh tanya ke Irwan soal hal yang sudah tertulis di rekap. |

---

## 2. KONTEKS PROYEK

| Item | Detail |
|---|---|
| Pemilik | Irwan, S.H. |
| Usaha | Percetakan Bintang — Jl. Mesjid No. 166i, Kesawan, Medan Barat |
| Judul Buku | Buku Sembahyang Vihara Setia Budi, Jilid 1 |
| Ukuran halaman | 19 cm × 26 cm (portrait, per halaman tunggal) |
| Jumlah halaman | ±650 halaman, 28 Katern |
| 1 katern | 12 halaman PDF = 24 halaman buku (kecuali katern penutup) |
| Input | 28 katern PDF di Linode: `/root/PROJECT-15/IRWAN/` |
| Output folder | `/root/PROJECT-15/IRWAN/REPLIT/` (sudah dibuat) |
| Seluruh proses | **Jalan di Linode** — tidak ada proses di Replit atau lokal |
| Output akhir | **PDF per katern** — seluruh konten sebagai objek teks yang bisa diedit di CorelDraw saat diimport (bukan curve) |

---

## 3. ARSITEKTUR — CYBORG GD AI

### Nama Pipeline
**"The EYE, The BRAIN, The HAND — Cyborg GD AI"**

### Diagram Alur

```
PDF KATERN (input — 28 katern di /root/PROJECT-15/IRWAN/)
        │
        ▼
┌──────────────────────────────┐
│   THE EYE                    │
│   Baca SEMUA teks + posisi   │
│   dari setiap halaman PDF    │
└──────────┬───────────────────┘
           │ JSON: { halaman, elemen[], tipe, teks, bbox }
           ▼
┌──────────────────────────────┐
│   THE BRAIN                  │
│   · Hanzi: verifikasi bacaan │
│   · Pinyin: generate BARU    │
│     dari nol sesuai literasi │
│     Buddhist — ABAIKAN       │
│     pinyin lama di sumber    │
└──────────┬───────────────────┘
           │ JSON: { hanzi, pinyin_baru, posisi }
           ▼
┌──────────────────────────────┐
│   THE HAND                   │
│   Tulis ulang semua konten   │
│   sebagai objek TEKS (bukan  │
│   gambar) ke PDF baru        │
└──────────┬───────────────────┘
           │
           ▼
PDF OUTPUT per katern
(teks editable di CorelDraw)
```

---

## 4. THE EYE — Spesifikasi Teknis

### Temuan Kritis dari Testing (6 Juli 2026)

| Katern | Tipe konten | Cara baca |
|---|---|---|
| **KATERN 1–5** | Embedded text penuh (Hanzi + Pinyin + posisi) — sengaja dibuat Irwan sebagai referensi agar AI tidak tanya lokasi katern tiap sesi | **PyMuPDF `get_text("rawdict")`** langsung — tanpa OCR. Koordinat presisi 100%. |
| **KATERN 6–28** | Raster — hanya header/nomor halaman yang embedded (10–20 char). Konten utama = gambar | **OCR wajib** via HunyuanOCR self-host |

### Resolusi PDF Terukur
- **3232 × 2212 px per halaman** (spread 2 sisi)
- Ukuran file: 80–102 MB per katern — **high-res, siap untuk OCR**

### Font Aktual di File PDF
- Hanzi: **`DFLiKaiShu-Md-HKSCSP-U`** (nama persis dari file — bukan `DFPLiKaiShu-Md`)
- Nomor halaman/header: `ArialMT`

### Tool yang Dipakai

| Tool | Fungsi | Status |
|---|---|---|
| **PyMuPDF (`fitz`)** | Extract teks+koordinat untuk KATERN 1–5; render halaman raster ke PNG untuk OCR | ✅ Terinstall di venv |
| **HunyuanOCR** (Tencent, self-host) | OCR utama untuk KATERN 6–28 — baca Hanzi + koordinat dari gambar raster | ⏳ Belum diinstall — butuh RAM ≥ 8GB atau GPU |

### Dicoret / Tidak Dipakai
- ~~HunyuanOCR HuggingFace demo~~ — CONFIG_ERROR, tidak reliable, tidak dipakai
- ~~Surya OCR~~ — OOM killed di Linode 3.8GB RAM. Terlalu berat untuk CPU-only 3.8GB
- ~~Tencent Cloud OCR API~~ — berbayar, dicoret
- ~~GLM-5V-turbo~~ — vision LLM, tidak keluarkan bounding box per karakter. Boleh untuk QC sampel saja
- ~~OCR offline lama (PaddleOCR, Tesseract, EasyOCR)~~ — sudah dicoba sebelumnya, gagal

### Proses Langkah demi Langkah

```
1. Buka PDF katern dengan PyMuPDF
2. Untuk setiap halaman:
   a. Coba get_text("rawdict") — hitung jumlah karakter
      - Jika > 50 char → embedded text → ekstrak langsung (KATERN 1–5)
      - Jika ≤ 50 char → raster → lanjut ke OCR
   b. [Jika raster] Deteksi tipe halaman:
      - Grid teks (Hanzi+Pinyin) → proses dengan HunyuanOCR
      - Ilustrasi (gambar Buddha/dewa) → salin halaman apa adanya ke output PDF, skip OCR
   c. [Jika raster grid] Render ke PNG (gunakan resolusi asli, tidak di-resize)
   d. Kirim ke HunyuanOCR → terima bbox + teks + confidence
3. Klasifikasi tiap elemen: Hanzi / pinyin_lama / tanda_baca (。○)
4. Simpan: katern_XX_halaman_YY_eye.json
```

### Format Output JSON (The Eye)

```json
{
  "katern": 23,
  "halaman": 1,
  "tipe_halaman": "GRID_TEKS",
  "sumber": "hunyuanocr",
  "elemen": [
    {
      "id": 1,
      "tipe": "hanzi",
      "teks": "南無",
      "bbox": { "x1": 120.5, "y1": 45.2, "x2": 158.3, "y2": 89.1 },
      "confidence": 0.97
    }
  ]
}
```

---

## 5. THE BRAIN — Spesifikasi Teknis

### Tool yang Dipakai

| Tool | Fungsi | Install |
|---|---|---|
| **pypinyin** | Generate pinyin dari Hanzi (base rule) | `pip install pypinyin` |
| **`buddhist_dict.json`** | Override kasus multi-bacaan Buddhist | File JSON lokal di Linode |
| **DeepSeek API / Qwen via Ollama** | Fallback untuk kasus ambigu — hanya kalau rule-based tidak cukup | Opsional |

### Kamus Buddhist — FINAL, TIDAK BISA DIUBAH TANPA KONFIRMASI IRWAN

| Hanzi | Pinyin BENAR | Catatan |
|---|---|---|
| 南無 | **ná mó** | Transliterasi Sansekerta "Namas" — BUKAN "nā mó". Dikonfirmasi dari foto hal. 652–653 buku asli |
| 無量 | wú liàng | 無 di konteks ini = wú |
| 無上 | wú shàng | 無 di konteks ini = wú |
| 菩薩 | pú sà | Bodhisattva |
| 阿彌陀 | ā mí tuó | Amitābha |
| 觀世音 | guān shì yīn | Avalokiteśvara |

### Prinsip
- Rule-based + kamus dulu. AI fallback hanya untuk kasus yang benar-benar tidak terselesaikan.
- Pinyin lama di file sumber **diabaikan total** — generate baru dari nol berdasarkan Hanzi.

---

## 6. THE HAND — Spesifikasi Teknis

### Format Output: **PDF** (SVG dicoret — positioning PDF lebih presisi)

### Font

| Elemen | Font | Ukuran | Catatan |
|---|---|---|---|
| Hanzi | **DFLiKaiShu-Md-HKSCSP-U** | **31pt** | Nama font aktual di file. Harus dicopy dari PC Irwan ke Linode |
| Pinyin | **Noto Sans Condensed** | **12pt** | Wajib Condensed |
| Tanda baca Buddhis (。○) | DFLiKaiShu-Md-HKSCSP-U | 31pt | Sama dengan Hanzi |

### Setup Font di Linode
```bash
# Noto Sans Condensed
apt install -y fonts-noto-core
# ATAU download NotoSans_Condensed dari Google Fonts

# DFLiKaiShu-Md-HKSCSP-U
# Irwan copy file .ttf dari PC ke Linode:
# scp DFLiKaiShu-Md.ttf root@LINODE_IP:/usr/local/share/fonts/
fc-cache -f
```

### Aturan Layout Pinyin — KRITIS

```
CEK per Hanzi:
  Hitung lebar teks pinyin dengan Noto Sans Condensed 12pt
  Bandingkan dengan lebar bbox Hanzi

  Kalau muat → tulis normal
  Kalau overflow (menimpa Hanzi tetangga):
    → Compress horizontal (scale X) sampai muat
    → JANGAN pindah posisi
    → JANGAN kecilkan font size
    → Minimum scale X: 0.6 (60%)
    → Kalau masih overflow di 60% → flag QC_OVERFLOW, tetap tulis di 60%
```

### Tool

| Tool | Fungsi | Install |
|---|---|---|
| **PyMuPDF (`fitz`)** | Tulis teks ke PDF baru dengan font embedding | `pip install pymupdf` |
| **fonttools** | Hitung metrik font untuk collision detection | `pip install fonttools` |

### Catatan Penting
- Gunakan `insert_text()` / `insert_textbox()` — **BUKAN** `insert_image()`. Output harus teks, bukan gambar.
- Font wajib di-embed (`fontfile=` diisi path .ttf di Linode) supaya CorelDraw bisa edit.
- Ukuran halaman output: **19cm × 26cm per sisi** (bukan A4). 1 halaman PDF katern = spread 38cm × 26cm.
- Semua halaman dari PDF asli wajib ada di output (untuk naik cetak). Halaman ilustrasi = salin apa adanya.

---

## 7. INFRASTRUKTUR LINODE

### Status Server

| Item | Detail |
|---|---|
| Hostname | `bintang.entityhub.web.id` |
| IP | `104.64.219.186` |
| OS | Ubuntu Linux 6.8.0, x86_64 |
| RAM | 3.8GB total — **TIDAK CUKUP untuk OCR model berat (HunyuanOCR, Surya)** |
| Disk | 79GB total, 60GB free |
| Python | 3.12.3 |

### Keputusan yang Masih Pending (GAP #8)

RAM 3.8GB terbukti tidak cukup untuk OCR. Pilihan:
1. **Upgrade RAM Linode ke ≥ 8GB** — untuk pilot CPU-only
2. **Sewa GPU instance** (Lambda Labs/Vast.ai, ~$0.5–1/jam) — langsung untuk batch penuh

### Setup yang Sudah Ada di Linode

```
/root/PROJECT-15/
├── venv/                    ← Python venv (PyMuPDF, gradio_client, requests, surya terinstall)
├── IRWAN/
│   ├── KATERN 1.pdf ... KATERN 28.pdf   ← input (semua ada, 80–102MB per file)
│   ├── INPUT/               ← arsip lama
│   └── REPLIT/              ← output folder (sudah dibuat)
│       ├── k23_pg1.png      ← sample PNG KATERN 23 halaman 2
│       ├── k23_pg2.png
│       ├── k23_pg3.png
│       ├── k25_pg1.png ... k25_pg3.png
│       ├── k23_pg1_small.png
│       ├── k23_pg1_coords.json   ← hasil PyMuPDF extraction (20 char — header only)
│       └── setup.log
├── test_surya2.py ... test_surya4.py    ← script test (bisa dihapus)
└── test_hunyuan.py
```

### Akses SSH dari Replit
- **Kredensial**: tersimpan sebagai Replit Secrets (`LINODE_HOST`, `LINODE_ROOT_PASSWORD`)
- **SSH key Replit**: public key ditambahkan ke `/root/.ssh/authorized_keys` (lihat Bagian 11)
- **PENTING (UPDATE 29)**: `LINODE_HOST` di Replit Secrets mengarah ke server **Entity Hub Networking** (172.235.246.34), BUKAN server Project15. Server Project15 (`bintang.entityhub.web.id`, 104.64.219.186) diakses manual pakai `root@104.64.219.186` + `$LINODE_ROOT_PASSWORD` (password root sama untuk kedua server, dikonfirmasi Irwan). Jangan asumsikan `$LINODE_HOST` = server Project15.

---

## 7A. PILOT TEST RAPIDOCR (UPDATE 29 — 6 Juli 2026)

### Latar belakang
GAP #8 belum diputuskan Irwan (upgrade RAM vs sewa GPU untuk HunyuanOCR). Sambil menunggu, dicoba **RapidOCR** (engine ONNX ringan, turunan PaddleOCR PP-OCRv6, CPU-only) sebagai kandidat yang tidak butuh infrastruktur tambahan sama sekali — jalan langsung di RAM 3.8GB yang sudah ada.

**Kenapa ini beda dari yang sudah dicoret** (sesuai G6): PaddleOCR versi lama yang dicoba sebelumnya adalah versi server penuh (berat, mirip masalah Surya). RapidOCR memakai model PP-OCRv6 versi "small/mobile" (~beberapa MB, ONNX runtime) — footprint memori jauh lebih kecil, belum pernah dites di histori project ini.

### Setup yang dilakukan
- Install `rapidocr` + `onnxruntime` di venv yang sama (`/root/PROJECT-15/venv`)
- **Konflik dependency**: `rapidocr` butuh `opencv-python-headless`, tapi `surya-ocr` (sudah terpasang) mensyaratkan versi `<5.0.0`. **Fix**: pin `opencv-python-headless==4.11.0.86` di venv yang sama. Jangan install `opencv-python` biasa (non-headless) — akan crash `libGL.so.1 not found` di server tanpa GUI.

### Hasil pilot (Katern 23, halaman 531 — resolusi produksi asli 2886×4144px @ 500 DPI, BUKAN sample PNG lama di REPLIT/)
- Waktu inferensi: **~4–7 detik/halaman** di CPU 3.8GB (jauh lebih cepat dari estimasi kebutuhan GPU)
- 88 elemen terdeteksi, 79/88 confidence >0.85 (banyak 0.99+)
- Blok Hanzi per kolom terbaca **utuh sebagai satu baris** (bukan pecah per-karakter) — kualitas jauh lebih baik dibanding tes awal di sample PNG lama (yang levelnya per-karakter dan urutan pinyinnya kacau, karena sample PNG lama itu resolusi/DPI beda dari file produksi)
- Perbandingan posisi kasar vs `OUTPUT/PINYIN_JSON_REPLIT/KATERN 23/531.json` (hasil Tencent + koreksi manual, 50 suku kata pinyin final): RapidOCR mentah menghasilkan 72 kandidat token pinyin (belum difilter/dikoreksi) — **belum divalidasi rigor per-suku-kata**, jangan anggap ini angka akurasi final.

### ⚠️ CATATAN PENTING SOAL DPI/RESOLUSI (jangan ulangi kesalahan ini)
File sample lama di `IRWAN/REPLIT/k23_pg1.png` dkk itu **render gabungan 2-halaman (landscape spread) di ~216 DPI**, BEDA dengan file produksi asli di `ORIGINAL/KATERN <N>/<halaman>.png` yang **per-halaman tunggal di 500 DPI** (2886×4144px). Koordinat OCR HARUS diambil dari file 500 DPI produksi, bukan sample lama — kalau tidak, hasil koordinat tidak akan align saat dipetakan balik ke posisi asli (dibutuhkan utk The Hand / VBA `AddPinyinText` yang pakai satuan mm).

### Script yang dibuat (ada di server Linode Project15, BELUM di-commit ke mana pun selain server itu sendiri)
- `/root/PROJECT-15/rapidocr_pinyin_extract.py` — ambil hasil RapidOCR, filter token yang berupa pinyin (regex huruf latin+diakritik) vs Hanzi, urutkan per-kolom (kanan→kiri, atas→bawah pakai posisi x/y), output JSON dengan skema **sama persis** seperti `OUTPUT/PINYIN_JSON_REPLIT/KATERN <N>/<halaman>.json` yang sudah ada (`file`, `katern`, `img_w`, `img_h`, `model`, `n_pinyin`, `pinyin: [{text, index, x1, y1, x2, y2}]`)
- Script test/scratch tambahan (bisa dihapus atau dijadikan referensi): `test_rapidocr.py`, `test_reorder.py`, `test_prod.py`, `test_prod_full.py`, `get_full_text.py` — semua di `/root/PROJECT-15/`

---

## 8. QC — ATURAN VALIDASI

| Check | Target |
|---|---|
| Rasio Hanzi:Pinyin | 1:1 per halaman. Lebih atau kurang → flag |
| Jumlah Hanzi per halaman | Normal: 30–80 karakter. Jauh di bawah → flag |
| QC_OVERFLOW count | Pinyin yang di-compress. Jika > 20% → log peringatan |
| Halaman ilustrasi | Log nama halaman yang di-skip OCR (tapi tetap masuk output) |
| Low confidence | Elemen HunyuanOCR confidence < 0.75 → flag untuk QC manual |
| Katern khusus | KATERN 7 (outlier), KATERN 11 (historis data sedikit), KATERN 26–27 (error rate tinggi) → report terpisah |

---

## 9. URUTAN EKSEKUSI

```
LANGKAH 1 — Keputusan infrastruktur (PENDING GAP #8)
  → Irwan pilih: upgrade RAM Linode atau sewa GPU instance
  → AI tidak ambil keputusan ini

LANGKAH 2 — Setup compute
  → Install HunyuanOCR di Linode (dari GitHub repo, bukan HuggingFace demo)
  → Copy font DFLiKaiShu-Md.ttf dari PC Irwan ke /usr/local/share/fonts/ di Linode
  → Install Noto Sans Condensed
  → pip install fonttools pypinyin

LANGKAH 3 — Pilot 1 halaman
  → Pilih 1 halaman grid teks dari KATERN 23 (sudah ada PNG di REPLIT/)
  → The Eye → The Brain → The Hand
  → Output: 1 halaman PDF
  → QC: visual + rasio Hanzi:Pinyin + collision check

LANGKAH 4 — Pilot 1 katern penuh (12 halaman)
  → Setelah pilot 1 halaman disetujui Irwan
  → Termasuk uji deteksi halaman ilustrasi

LANGKAH 5 — Scale 28 katern
  → Setelah pilot 1 katern disetujui
  → Evaluasi throughput dan waktu total
```

---

## 10. GAP — YANG BELUM DIPUTUSKAN

| # | GAP | Konteks |
|---|---|---|
| ~~GAP #1~~ | ~~Halaman ilustrasi: kosong atau skip?~~ | ✅ **TUTUP** — Semua halaman wajib ada. Ilustrasi = salin apa adanya. |
| ~~GAP #2~~ | ~~Path direktori Linode~~ | ✅ **TUTUP** — Input: `/root/PROJECT-15/IRWAN/` \| Output: `/root/PROJECT-15/IRWAN/REPLIT/` |
| ~~GAP #3~~ | ~~Resolusi PDF~~ | ✅ **TUTUP** — High-res confirmed, 3232×2212px, 80–102MB/katern |
| ~~GAP #4~~ | ~~Font DFLiKaiShu-Md di Linode~~ | ✅ **TUTUP** — Belum ada di Linode. Irwan copy manual via scp |
| ~~GAP #5~~ | ~~PDF atau SVG?~~ | ✅ **TUTUP** — **PDF** |
| ~~GAP #6~~ | ~~OCR engine~~ | ✅ **TUTUP** — HunyuanOCR self-host di Linode |
| ~~GAP #7~~ | ~~Nomor 5 katern embedded text~~ | ✅ **TUTUP** — Pipeline auto-detect. KATERN 1–5 confirmed embedded (sengaja oleh Irwan) |
| **GAP #8** | **Infrastruktur OCR: upgrade RAM Linode (≥8GB) atau sewa GPU instance?** | RAM 3.8GB terbukti tidak cukup untuk HunyuanOCR/Surya (OOM killed). Masih pending — TAPI lihat GAP #9, mungkin jadi tidak relevan kalau RapidOCR dipilih |
| **GAP #9 (baru, UPDATE 29)** | **Tetap pakai HunyuanOCR (butuh GAP #8 diselesaikan dulu) atau pindah ke RapidOCR (CPU-only, gratis, sudah jalan di RAM 3.8GB sekarang)?** | Pilot RapidOCR di Katern 23 hlm 531: confidence tinggi (>0.85 di 79/88 elemen), ~5 detik/halaman, TAPI akurasi per-suku-kata pinyin belum divalidasi rigor (baru bandingan posisi kasar, lihat Bagian 7A). Kalau Irwan pilih RapidOCR → GAP #8 otomatis tidak perlu diputuskan (tidak butuh upgrade RAM/GPU). Keputusan Irwan. |

---

## 11. AKSES SSH — HANDOFF

### Koneksi dari Replit ke Linode
```bash
# Credentials tersimpan sebagai Replit Secrets:
# LINODE_HOST = IP/hostname server
# LINODE_ROOT_PASSWORD = root password

# Cara connect dari Replit (pakai sshpass):
sshpass -p "$LINODE_ROOT_PASSWORD" ssh -o StrictHostKeyChecking=no root@$LINODE_HOST

# Atau pakai SSH key Replit (lihat di bawah):
ssh -i /tmp/project15_key root@$LINODE_HOST
```

### SSH Key Replit (tanpa password)
Public key Replit sudah ditambahkan ke `/root/.ssh/authorized_keys` di Linode.
Private key tersimpan sebagai Replit Secret: `LINODE_SSH_PRIVATE_KEY`.

### Aktivasi venv di Linode
```bash
source /root/PROJECT-15/venv/bin/activate
```

---

## 12. RIWAYAT DIARSIPKAN (jangan diulang)

Lihat rekap lama untuk detail lengkap:
- OCR offline (PaddleOCR, Tesseract, EasyOCR, WinOCR) — sudah dicoba, sudah gagal
- Jalur A (Rekognition + Qwen-VL + CorelDraw VBA) — diarsipkan
- Jalur B (Tencent OCR terpadu + CorelDraw VBA) — diarsipkan
- CorelDraw VBA — ditinggalkan permanen
- HunyuanOCR HuggingFace Space — tidak reliable (CONFIG_ERROR), jangan dipakai
- Surya OCR di Linode 3.8GB — OOM killed, tidak feasible tanpa RAM ≥ 8GB

---

## 13. HANDOFF UNTUK AGENT BERIKUTNYA (UPDATE 29 — 6 Juli 2026)

### Status saat berhenti
Sedang di tengah validasi pilot RapidOCR (Bagian 7A) sebagai kandidat resolusi GAP #8/#9. Irwan minta hasil akhir dulu (bukan proses full 1 katern) + rekap di-update untuk handoff — sesi dihentikan di titik ini atas permintaan Irwan.

### Yang SUDAH selesai
1. RapidOCR + onnxruntime terinstall dan jalan di venv Project15 (`/root/PROJECT-15/venv`), termasuk fix konflik `opencv-python-headless` (lihat Bagian 7A)
2. Pilot test di halaman produksi asli (Katern 23, hlm 531, 500 DPI) — hasil confidence tinggi, Hanzi per-kolom terbaca utuh
3. Script `rapidocr_pinyin_extract.py` dibuat — extract pinyin + koordinat, format JSON sama dengan skema produksi (`OUTPUT/PINYIN_JSON_REPLIT`)
4. Ditemukan & didokumentasikan: perbedaan DPI antara sample lama (`REPLIT/*.png`, ~216 DPI, gabungan 2 halaman) vs file produksi asli (`ORIGINAL/KATERN <N>/*.png`, 500 DPI, per-halaman) — **selalu pakai yang 500 DPI untuk tes/produksi**

### Yang BELUM selesai — lanjutkan di sini
1. **Validasi akurasi rigor**: perbandingan yang sudah dilakukan cuma "matching posisi terdekat" kasar (72 kandidat RapidOCR vs 50 pinyin final produksi) — hasil sementara terlihat banyak mismatch, tapi kemungkinan besar itu bug di logic pencocokan index (bukan berarti OCR-nya salah baca), belum sempat di-debug tuntas. **Perlu**: bikin ulang script komparasi yang benar (align berdasarkan kolom yang sama dulu, baru urutan dalam kolom), baru bisa klaim angka akurasi % yang valid.
2. **Belum ada keputusan Irwan** soal GAP #9 (pilih RapidOCR vs HunyuanOCR) — JANGAN putuskan sendiri, tunggu Irwan setelah data akurasi lebih solid.
3. **Belum dibuat**: script batch penuh (loop semua halaman/katern), pipeline penuh The Eye→Brain→Hand pakai RapidOCR, dan uji halaman ilustrasi/katern outlier (KATERN 7, 11, 26-27 sesuai Bagian 8 QC).
4. File test/scratch di server (`test_rapidocr.py`, `test_reorder.py`, `test_prod.py`, `test_prod_full.py`, `get_full_text.py` di `/root/PROJECT-15/`) belum dibereskan/dihapus — boleh dipakai referensi tapi sebaiknya dirapikan sebelum lanjut ke pipeline produksi.

### Reminder penting
- Server Project15 (104.64.219.186) BEDA dengan server yang dituju `$LINODE_HOST` secret (itu server Entity Hub Networking, 172.235.246.34) — lihat Bagian 7 catatan SSH.
- Ikuti G5: baca rekap ini dari awal sebelum lanjut kerja.

---

*Dokumen ini dibuat dan dipelihara oleh Replit untuk Project 15 — Percetakan Bintang, Medan.*
*Update berikutnya ditambahkan langsung di file ini. Jangan buat file rekap baru.*
