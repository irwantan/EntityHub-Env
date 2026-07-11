# ═══════════ UPDATE 33 (9 Juli 2026) — PIVOT PIPELINE + STATUS MILKYWAY ═══════════

> **PRINSIP UPDATE 33**: Melengkapi Update 32. Tidak menghapus Update 30–32.
> Update 33 mencatat: (1) keputusan pivot pipeline baru PDF→PDF, (2) hasil cleanup
> server Milkyway, (3) script pipeline yang sudah ditulis, (4) status API key Qwen,
> (5) gap baru #15. Bagian Update 30–32 yang tidak disebut di sini = TIDAK BERUBAH.

---

## 1. PIVOT ARSITEKTUR — "THE EYE, THE BRAIN, THE HAND"

Pipeline baru diadopsi sepenuhnya. Tidak ada lagi CorelDraw, VBA, COM object model.

```
PDF KATERN (input, dari /root/PROJECT-15/IRWAN/PDF-ORI/)
        │
        ▼
┌────────────────────┐
│   THE EYE          │  qwen-vl-ocr (Alibaba Cloud MaaS)
│                    │  Baca Hanzi + koordinat dari raster PDF
│                    │  Pinyin lama DIABAIKAN total
└────────┬───────────┘
         │ JSON: [{char, col, row, bbox}]
         ▼
┌────────────────────┐
│   THE BRAIN        │  qwen3.7-max (Alibaba Cloud MaaS)
│                    │  Hanzi → Pinyin benar (konteks Buddhis)
│                    │  Rule-based untuk kasus kritis, AI untuk sisanya
└────────┬───────────┘
         │ JSON: [{hanzi, pinyin}]
         ▼
┌────────────────────┐
│   THE HAND         │  PyMuPDF (Python, lokal di Milkyway)
│                    │  Mask pinyin lama → tulis pinyin baru
│                    │  Font: NotoSans_Condensed-Bold.ttf
└────────┬───────────┘
         │
         ▼
/root/PROJECT-15/REPLIT-QWEN/{nama-katern}.pdf
```

**Keputusan model (final):**
- EYE : `qwen-vl-ocr` — model OCR khusus Alibaba, bukan vision umum
- BRAIN: `qwen3.7-max` — model terbaru generasi 3.7, temperature=0.0 (deterministic)
- HAND : PyMuPDF — pure Python, CPU-only, cukup di Milkyway

---

## 2. STATUS SERVER (diperbarui 9 Juli 2026)

| Server | Hostname | IP | Spec | Fungsi |
|---|---|---|---|---|
| **Milkyway** | milkyway.entityhub.web.id | 172.104.190.61 | 48GB RAM, CPU-only, SG | Pipeline utama (BRAIN + HAND) |
| **Bintang** | bintang.entityhub.web.id | 104.64.219.186 | 4GB RAM, SG2 | Standby |
| **EntityHub CGK** | entityhub.linode.cgk | 172.235.246.34 | 2GB RAM, Jakarta | Standby |

**Catatan Milkyway:** CPU-only, tidak ada GPU. EYE dan BRAIN berjalan via API cloud
(tidak butuh GPU lokal). HAND (PyMuPDF) cukup dengan CPU + 48GB RAM.

---

## 3. CLEANUP MILKYWAY (dilakukan 9 Juli 2026)

### Yang DIHAPUS:
- Semua pilot_*.py dan pilot_*.log (cnocr, easyocr ×3, gotocr ×2, paddle ×8 versi)
- /root/PROJECT-15/REPLIT/ (test images lama + mineru_test/)
- /root/PROJECT-15/IRWAN/REPLIT/ (test images dari Irwan)
- /root/PROJECT-15/venv310/ (Python 3.10 venv, PaddleOCR dicoret)
- /root/PROJECT-15/venv/ (Python 3.12 lama, diganti fresh)
- /root/PROJECT-15/REKAP_UPDATE30.md
- /root/GOT-OCR2/ (model dicoret)
- /root/magic-pdf-models/ (MinerU dicoret)
- /root/.EasyOCR/, /root/.paddleocr/, /root/.paddlex/ (semua dicoret)
- /root/.cnocr/, /root/.cnstd/, /root/.modelscope/
- /root/hunyuanocr.zip (file kosong 0 bytes)

### Struktur FINAL Milkyway:
```
/root/PROJECT-15/
├── IRWAN/
│   ├── FONTS/
│   │   ├── DFFN_J5.TTF
│   │   └── NotoSans_Condensed-Bold.ttf   ← dipakai THE HAND
│   ├── INPUT/
│   │   ├── DESKEW/   (25 item — belum diputuskan hapus/simpan)
│   │   └── ORIGINAL/ (26 item — belum diputuskan hapus/simpan)
│   └── PDF-ORI/
│       └── KATERN 1.pdf … KATERN 28.pdf  ← 28 file, INPUT pipeline
├── OUTPUT/            (kosong, tidak dipakai — output ke REPLIT-QWEN/)
├── REPLIT-QWEN/       ← OUTPUT pipeline baru
│   └── pilot_k23_pg1.png  (gambar test dari pilot — 4489×3071px @ 300 DPI)
├── eye.py             ← THE EYE script (SELESAI)
├── brain.py           ← THE BRAIN script (SELESAI)
├── pilot.py           ← Pilot test KATERN 23 pg 1 (SELESAI)
└── venv/              ← Python 3.12 venv BARU
    └── (openai, pymupdf, pdf2image, pillow — terinstall)
```

**Yang BELUM ditulis:** hand.py (THE HAND) — menunggu konfirmasi EYE berhasil dulu.

---

## 4. SCRIPT PIPELINE (status per Update 33)

### eye.py ✅ SELESAI
- Model: qwen-vl-ocr
- Input: path gambar PNG halaman PDF
- Output: JSON list [{char, col, row, bbox}]
- Prompt: instruksi eksplisit ignore pinyin Latin, ambil Hanzi vertikal kanan→kiri
- Fallback: regex extract CJK kalau JSON parse gagal
- Filter otomatis: buang karakter Latin yang lolos dari OCR

### brain.py ✅ SELESAI
- Model: qwen3.7-max, temperature=0.0
- Input: list [{char, col, row, bbox}] dari EYE
- Output: list + field "pinyin" ditambahkan per karakter
- System prompt berisi 10 aturan Buddhis eksplisit (lihat bawah)
- Strip otomatis <think>...</think> dari output model
- Fallback: regex extract JSON array kalau parse gagal

**Aturan Buddhis di BRAIN (dikonfirmasi, final):**

| Compound/Karakter | Pinyin | Catatan |
|---|---|---|
| 南無 (compound) | ná mó | Sanskrit "Namas" — BUKAN "nā mó" |
| 般若 (compound) | bō rě | Sanskrit "Prajñā" |
| 摩訶 (compound) | mó hē | Sanskrit "Mahā" |
| 波羅蜜 (compound) | bō luó mì | Sanskrit "Pāramitā" |
| 阿彌陀 (compound) | ā mí tuó | Sanskrit "Amitābha" |
| 觀世音 | guān shì yīn | Avalokiteśvara |
| 菩薩 | pú sà | Bodhisattva |
| 菩提 | pú tí | Bodhi |
| 無 (di 南無) | mó | konteks compound 南無 |
| 無 (di tempat lain) | wú | 無量, 無上, 無邊, dll. |
| 樂 (di 極樂, 安樂) | lè | bukan "yuè" |
| 降 (di 降魔) | xiáng | bukan "jiàng" |

### pilot.py ✅ SELESAI
- Orkestrasi: PDF → gambar (300 DPI) → EYE → BRAIN → log JSON + evaluasi
- Output log: /root/PROJECT-15/REPLIT-QWEN/pilot_k23_pg1.log.json
- Otomatis cek kasus kritis: 南無, 阿彌陀佛, 般若, 無量, 菩薩

### hand.py ❌ BELUM DITULIS
- Menunggu EYE berhasil (perlu tahu format bbox yang dikembalikan)
- Rencana: PyMuPDF mask pinyin lama → tulis pinyin baru Noto Sans Condensed
- Font sudah tersedia: /root/PROJECT-15/IRWAN/FONTS/NotoSans_Condensed-Bold.ttf

---

## 5. HASIL PILOT (percobaan 9 Juli 2026)

**Langkah 1 — PDF→Gambar:** ✅ BERHASIL
- KATERN 23 pg 1 → 4489×3071px @ 300 DPI dalam 1.6 detik

**Langkah 2 — THE EYE (qwen-vl-ocr):** ❌ GAGAL — HTTP 401

**Langkah 3 — THE BRAIN:** ❌ Tidak sampai (blocked oleh EYE)

---

## 6. STATUS API QWEN (diperbarui)

| Aspek | Status |
|---|---|
| Endpoint | https://ws-p94onpqeghib8fw2.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1 |
| Secret di Replit | DASHSCOPE_API_KEY (✅ tersimpan, 115 chars, prefix ssk-ws-H.X) |
| Test curl langsung | ❌ HTTP 401 — Invalid API key |
| Key sudah di-pass | ✅ Benar (diverifikasi via pipe, bukan shell expansion) |
| Root cause | Key expired / tidak aktif di workspace ini |

---

## 7. GAP TERBUKA (diperbarui dari Update 32)

| # | GAP | Status |
|---|---|---|
| GAP #11 | Font DFLiKaiShu-Md | ⬜ Masih terbuka — tidak berubah dari Update 30/31 |
| GAP #13 | Tesseract chi_tra/chi_tra_vert | ⬜ Masih terbuka — tidak relevan lagi (pipeline baru pakai Qwen) |
| GAP #14 | API key Anthropic untuk Claude vision | ⬜ Pending — pipeline baru pakai Qwen, bukan Claude. Boleh di-deprioritisasi |
| **GAP #15 (BARU)** | API key Alibaba Cloud MaaS | ❌ **BLOCKER** — Key ssk-ws-H.X... ditolak 401. Perlu regenerate dari console Alibaba Cloud Model Studio (workspace ws-p94onpqeghib8fw2) |

---

## 8. PRIORITAS BERIKUTNYA

1. **[BLOCKER]** Irwan cek dan regenerate API key di Alibaba Cloud Model Studio console:
   - Login: maas.aliyun.com
   - Workspace: ws-p94onpqeghib8fw2
   - Generate API key baru → update Replit Secret `DASHSCOPE_API_KEY`

2. Setelah API key valid → jalankan ulang pilot.py → evaluasi hasil EYE + BRAIN

3. Kalau EYE berhasil → tulis hand.py → test pipeline end-to-end 1 halaman

4. Setelah 1 halaman OK → scale ke seluruh KATERN 23 (benchmark)

5. Kalau benchmark OK → proses semua 28 KATERN

---

## 9. REMINDER TETAP (tidak berubah dari Update sebelumnya)

- Milkyway = **172.104.190.61** (BUKAN 172.235.246.34)
- Milkyway **CPU-only, TIDAK ADA GPU** — semua AI via API cloud
- **G8**: SATU proses OCR pada satu waktu — tidak paralel
- Jangan minta API key/secret lewat chat biasa — selalu lewat Replit Secrets form
- Google Vision & Baidu OCR = **daftar hitam permanen**
- IRWAN/INPUT/DESKEW dan ORIGINAL — **belum diputuskan** apakah dihapus atau disimpan

---

*Update 33 — 9 Juli 2026. Melengkapi Update 30–32. Update 30–32 TIDAK dihapus/diringkas.*
