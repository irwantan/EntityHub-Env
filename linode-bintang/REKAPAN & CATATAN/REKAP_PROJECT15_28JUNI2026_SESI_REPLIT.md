# REKAP PROJECT 15 — SESI REPLIT
## Buku Sembahyang Vihara Setia Budi — Jilid 1
## Update: 28 Juni 2026

**Status keseluruhan:**
| Stage | Status |
|-------|--------|
| Stage 1 — Hapus pinyin lama | ✅ SELESAI (537 file, 100% PASS) |
| Stage 2 — Ekstrak pinyin + koordinat | ✅ SELESAI (QC done, 3 MASALAH tersisa) |
| Stage 3 — Generate VBA CorelDraw | 🔄 DALAM PROSES (script dibuat, debug VBA ongoing) |

---

## HASIL QC STAGE 2 (28 Juni 2026)

### Ringkasan
- Total halaman: ±530 JSON
- **OK:** mayoritas
- **WARN (normal):** 2 halaman dekoratif tanpa pinyin
  - `KATERN 12 / 999.json` — halaman judul/dekoratif
  - `KATERN 20 / 475.json` — halaman judul/dekoratif
- **MASALAH (koordinat null):** 3 halaman

### 3 MASALAH Tersisa

| File | n_pinyin | n_null | Tindakan |
|------|----------|--------|----------|
| `KATERN 11 / 247.json` | 83 | 57 | Rerun atau patch null |
| `KATERN 18 / 419.json` | 5 | 2 | Patch null (sedikit) |
| `KATERN 26 / 610.json` | 79 | 20 | Rerun atau patch null |

### Cara Patch Null (tanpa rerun)
```cmd
python patch_null_json.py --dry-run   ← cek dulu
python patch_null_json.py             ← patch beneran
```
Script menghapus entry dengan `x1/y1/x2/y2 = null`, update `n_pinyin` dan `n_koordinat_null`.

---

## STAGE 3 — VBA CORELDRAW

### Script yang Dibuat Sesi Ini

| Script | Fungsi | Status |
|--------|--------|--------|
| `json_to_coreldraw.py` | Baca JSON → generate `.bas` per katern | ✅ Siap |
| `patch_null_json.py` | Hapus entry koordinat null dari JSON | ✅ Siap |

### Cara Jalankan Stage 3
```cmd
python json_to_coreldraw.py
```
Output: `D:\PROJECT-15\OUTPUT\VBA_MACROS\KATERN X\inject_katernX.bas`

### Formula Konversi Koordinat (pixel → mm CDR)
```
cx_px = (x1 + x2) / 2
cy_px = (y1 + y2) / 2

x_cdr = (cx_px / img_w) × 297.638
y_cdr = 230.119 − (cy_px / img_h) × 210.269
```
Font: **Noto Sans Condensed 12pt**

---

## RIWAYAT ERROR VBA & SOLUSINYA (sesi ini)

| # | Error | Penyebab | Fix |
|---|-------|----------|-----|
| 1 | Compile: "User-defined type not defined" | `Dim txt As TextObject` — tipe tidak ada di CDR VBA | Hapus deklarasi `txt As TextObject` |
| 2 | Runtime 438 pada `ActivePage.CreateArtisticText` | Method `CreateArtisticText` ada di `Layer`, bukan `Page` | Ganti ke `ActiveLayer.CreateArtisticText(...)` |
| 3 | Runtime 438 pada `.Text.Story.Characters` | Property chain `.Story` tidak valid di versi CDR ini | Hapus `.With` block, set font langsung di parameter `CreateArtisticText` |
| 4 | Konstanta `cdrLanguageNone` / `cdrCharSetANSI` tidak dikenal | Konstanta bergantung versi CDR | Ganti dengan angka `0, 0` |
| 5 | Macro jalan tapi 0 pinyin muncul | Penyebab sedang didiagnosa | Tambah diagnostik: cek `doc Is Nothing`, cek `ActiveLayer.Locked`, counter nOK/nErr, MsgBox akhir |

### VBA Helper Function — Versi Terkini (yang di-generate script)
```vba
Function AddPinyinText(sText As String, xMm As Double, yMm As Double) As Boolean
    Dim shp As Shape
    On Error GoTo ErrHandler

    ' Language=0, CharSet=0 (angka, aman semua versi CDR)
    Set shp = ActiveLayer.CreateArtisticText(xMm, yMm, sText, 0, 0, "Noto Sans Condensed", 12)

    If shp Is Nothing Then
        AddPinyinText = False : Exit Function
    End If

    ' Center teks di titik (xMm, yMm)
    shp.SetPosition xMm - shp.SizeWidth / 2, yMm
    AddPinyinText = True
    Exit Function

ErrHandler:
    AddPinyinText = False
End Function
```

### VBA InjectPinyin — Diagnostik yang Ditambahkan
```vba
Sub InjectPinyin()
    Dim doc As Document
    Dim nOK As Long, nErr As Long
    Set doc = ActiveDocument

    ' Guard: tidak ada dokumen aktif
    If doc Is Nothing Then
        MsgBox "Tidak ada dokumen aktif!", vbCritical : Exit Sub
    End If

    ' Guard: layer terkunci
    If ActiveLayer.Locked Then
        MsgBox "Layer aktif terkunci! Buka kunci layer dulu.", vbCritical : Exit Sub
    End If

    ' ... loop semua pinyin ...

    ' Ringkasan akhir
    MsgBox "Selesai!" & vbCrLf & _
           "Berhasil : " & nOK & " pinyin" & vbCrLf & _
           "Gagal    : " & nErr & " pinyin", vbInformation
End Sub
```

---

## STATUS MASALAH AKTIF (belum selesai)

### Masalah: Macro jalan tanpa error, tapi 0 pinyin masuk ke CDR

**Kemungkinan penyebab:**
1. Koordinat `x_cdr` / `y_cdr` di luar batas halaman CDR → teks dibuat tapi tidak terlihat
2. Layer aktif di CDR salah (bukan layer yang terlihat)
3. `CreateArtisticText` gagal diam-diam dan `ErrHandler` menangkapnya → nErr > 0

**Langkah diagnosa:**
1. Jalankan `.bas` terbaru → lihat MsgBox: berapa `nOK` dan `nErr`?
2. Jika `nOK > 0` → teks ada, tapi di luar area pandang → Edit → Select All → lihat apakah ada objek terpilih
3. Jika `nOK = 0` → `CreateArtisticText` gagal → kemungkinan layer protected

**Perlu info dari user:** Nilai `nOK` dan `nErr` dari MsgBox setelah macro selesai.

---

## KONFIGURASI PENTING

| Parameter | Nilai |
|-----------|-------|
| `PAGE_W_MM` | 297.638 |
| `PAGE_H_MM` | 210.269 |
| `Y_OFFSET_MM` | 230.119 |
| Font | Noto Sans Condensed |
| Size | 12pt |
| Skip null | Ya (entry null di-skip, di-log sebagai komentar VBA) |

---

## STRUKTUR FOLDER

```
D:\PROJECT-15\
├── OUTPUT\
│   ├── DESKEW\KATERN X\*.png          ← Input Stage 2
│   ├── CLEAN\KATERN X\*.png           ← Output Stage 1
│   ├── PINYIN_JSON_REPLIT\KATERN X\*.json ← Output Stage 2
│   └── VBA_MACROS\KATERN X\inject_katernX.bas ← Output Stage 3
├── LOGS\
│   ├── qc_json_tahap2.csv
│   └── audit_json_vs_png.csv
└── SCRIPTS\
    ├── pinyin_ext_rerun_replit.py
    ├── qc_json_analyzer.py
    ├── generate_rerun_commands.py
    ├── audit_json_vs_png.py
    ├── patch_null_json.py          ← BARU (sesi ini)
    └── json_to_coreldraw.py        ← BARU (sesi ini)
```

---

## LANGKAH BERIKUTNYA (URUTAN PRIORITAS)

```
[1] PATCH 3 file MASALAH:
    python patch_null_json.py
    → KATERN 11/247.json, KATERN 18/419.json, KATERN 26/610.json

[2] REGENERATE .bas terbaru:
    python json_to_coreldraw.py

[3] DEBUG VBA — jalankan macro, catat nOK & nErr dari MsgBox:
    - nOK > 0 → teks ada, cek posisi (mungkin di luar halaman)
    - nOK = 0 → CreateArtisticText gagal → cek lock layer

[4] Jika posisi meleset → kalibrasi konstanta PAGE_W_MM & Y_OFFSET_MM
    (ukur 1 titik referensi di CDR, bandingkan dengan nilai hitung)

[5] Setelah 1 katern pilot OK → batch semua katern K10–K28
```

---

## CATATAN TEKNIS

- **Script `json_to_coreldraw.py` hanya 1 file `.bas` per katern** (semua halaman katern itu dalam satu Sub InjectPinyin). Berbeda dengan desain lama (1 bas per halaman).
- **Halaman dekoratif (0 pinyin)** otomatis di-skip — tidak ada Call AddPinyinText yang di-generate untuk halaman itu.
- **Entry null** di-generate sebagai komentar VBA (`' [NULL] index=? text="..."`) sehingga tetap terlacak.
- **Model order Stage 2:** PRIMARY=`qwen3-vl-30b-a3b-thinking`, FALLBACK1=`qwen-vl-ocr`, FALLBACK2=`qwen3-vl-plus`.
- **Endpoint Alibaba MaaS:** `https://ws-4ljejcvn8v9wvmny.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`

---

*Rekap dibuat 28 Juni 2026 — mencakup sesi Replit hari ini.*
*Script baru: `json_to_coreldraw.py` + `patch_null_json.py`*
*VBA error yang sudah diperbaiki: 4 jenis error (lihat tabel di atas)*
