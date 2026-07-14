# Rekapan Sesi — CorelDRAW VBA Inject PNG Tool

## Tujuan Proyek

Membuat web tool (React + Vite) yang generate VBA script untuk CorelDRAW 2022.
Workflow:
1. Upload `katern_map.json` → pilih KATERN → generate VBA
2. VBA membaca posisi bitmap lama di CorelDRAW, menghapusnya, lalu inject PNG baru di posisi & ukuran yang sama persis

---

## Fase 1 — Bangun Tool Web ✅

**Yang dibangun:**
- React + Vite app di `artifacts/pdf-cdr-tool/`
- Upload `katern_map.json` drag & drop
- Selector KATERN, konfigurasi folder base
- Generate VBA script otomatis
- Copy to clipboard + download `.bas`

**Struktur JSON:**
```json
{
  "KATERN 6": {
    "_halaman_range": "...",
    "cdr_pages": [
      { "page": 1, "kiri": "167.png", "kanan": "150.png" },
      { "page": 4, "kiri": null, "kanan": "166.png" }
    ]
  }
}
```

**Folder convention:** `D:\PROJECT-15\OUTPUT\DESKEW\{KATERN NAME}\{file}.png`

**VBA terdiri dari 3 bagian:**
- `Function PadFile()` — helper zero-pad nama file
- `Sub Diagnosa_KATERN_X()` — debug: tampilkan info bitmap per halaman
- `Sub InjectPNG_KATERN_X()` — sub utama inject PNG

**Status: ✅ Selesai**

---

## Error 1 — "Tidak ada bitmap ditemukan" ✅ Fixed

**Gejala:** Script berjalan tapi melaporkan tidak ada bitmap di setiap halaman.

**Penyebab:**
```vba
' SALAH — hanya cek shapes di top level, bitmap di dalam group tidak kelihatan
For j = 1 To pg.Shapes.Count
    If pg.Shapes(j).Type = cdrBitmap Then ...
Next j
```

**Fix:**
```vba
' BENAR — FindShapes recursive, menemukan bitmap di dalam group sekalipun
Set bmpRange = pg.FindShapes(, cdrBitmap)
' + tambah pg.Activate sebelum scan
pg.Activate
```

**Status: ✅ Fixed**

---

## Error 2 — Runtime Error 438 pada `ParentShape` ✅ Fixed

**Gejala:** Error 438 "Object doesn't support this property or method"

**Baris bermasalah:**
```vba
Set parentShp = bmpRange(i).ParentShape
```

**Penyebab:** Property `ParentShape` tidak ada di CorelDRAW VBA object model.

**Fix:** Hapus seluruh logika cek parent/group. Gunakan `bmpRange.Delete` langsung — ShapeRange bisa hapus semua shape sekaligus tanpa perlu traversal parent:
```vba
bmpRange.Delete
```

**Status: ✅ Fixed**

---

## Error 3 — Runtime Error 9 pada `bmpX(i-1)` ✅ Fixed

**Gejala:** Error 9 "Subscript out of range"

**Baris bermasalah:**
```vba
bmpX(i - 1) = bmpRange(i).PositionX
```

**Penyebab:** Array dideklarasikan dengan ukuran fixed:
```vba
Dim bmpX(10) As Double  ' hanya 11 slot (index 0–10)
```
Kalau halaman punya >11 bitmap (misal sisa inject sebelumnya yang belum bersih), langsung out of range.

**Fix:** Ganti ke dynamic array dengan `ReDim` setelah tahu `bmpCount`:
```vba
Dim bmpX() As Double
ReDim bmpX(bmpCount - 1)  ' ukuran pas sesuai jumlah bitmap aktual
```

**Status: ✅ Fixed**

---

## Fitur Tambahan — Zero-Padding Nama File ✅

**Masalah:** JSON mapping punya `1.png` tapi file di folder bernama `001.png`.

**Contoh data KATERN 7:**
| Hal CDR | Kiri (JSON) | Kanan (JSON) | File aktual |
|---------|-------------|--------------|-------------|
| 13 | `1.png` | `2.png` | `001.png` / `002.png` |
| 14 | `998.png` | `999.png` | `998.png` / `999.png` |

**Fix — VBA helper:**
```vba
Function PadFile(filename As String, padTo As Long) As String
    ' "1.png"   + padTo=3  →  "001.png"
    ' "998.png" + padTo=3  →  "998.png"  (tidak berubah, sudah 3 digit)
    If padTo <= 0 Or filename = "" Then PadFile = filename : Exit Function
    Dim dotPos As Long : dotPos = InStrRev(filename, ".")
    If dotPos = 0 Then PadFile = filename : Exit Function
    Dim numStr As String : numStr = Left(filename, dotPos - 1)
    Dim ext As String : ext = Mid(filename, dotPos)
    If IsNumeric(numStr) Then
        PadFile = Format(CLng(numStr), String(padTo, "0")) & ext
    Else
        PadFile = filename
    End If
End Function
```

**Fix — UI:** Dropdown "Zero-pad digit" di Step 2 (default: 3 digit). Preview langsung: `1.png → 001.png`.

**Status: ✅ Selesai**

---

## Error 4 — Runtime Error 438 pada `doc.Import` ⚠️ BELUM KONFIRMASI

**Gejala:** Error 438 "Object doesn't support this property or method"

**Baris bermasalah:**
```vba
doc.Import imgPath
```

**Percobaan 1 — ganti ke `pg.Import`:**
```vba
Set importedSR = pg.Import(imgPath)  ' → masih Error 438
```

**Penyebab root cause:**
VBA *early binding* (`Dim doc As Document`, `Dim pg As Page`) hanya melihat satu COM interface (vtable utama). Method `Import` di CorelDRAW 2022 ada di sub-interface yang tidak terlihat oleh early binding → Error 438.

**Fix yang diterapkan — Late Binding (`As Object`):**
```vba
' SALAH (early binding):
Dim doc As Document
Dim pg As Page
Dim bmpRange As ShapeRange
Dim newShp As Shape

' BENAR (late binding — VBA pakai IDispatch, cari method di semua interface):
Dim doc As Object
Dim pg As Object
Dim bmpRange As Object
Dim newShp As Object
```

**Import call yang baru:**
```vba
Set importedSR = doc.Import(imgPath)
If Not importedSR Is Nothing Then
    Set newShp = importedSR(1)
Else
    ' Fallback: ambil shape terakhir di halaman
    Set newShp = pg.Shapes(pg.Shapes.Count)
End If
```

**Status: ⚠️ Fix sudah di-apply, BELUM DIKONFIRMASI user apakah berhasil**

---

## Ringkasan Status Semua Error

| # | Error | Baris | Penyebab | Fix | Status |
|---|-------|-------|----------|-----|--------|
| 1 | "Tidak ada bitmap" | `pg.Shapes(j).Type` | Tidak recursive, miss bitmap dalam group | `pg.FindShapes(, cdrBitmap)` + `pg.Activate` | ✅ Fixed |
| 2 | Error 438 `ParentShape` | `bmpRange(i).ParentShape` | Property tidak ada di CorelDRAW VBA | `bmpRange.Delete` langsung | ✅ Fixed |
| 3 | Error 9 array | `bmpX(i - 1)` | Fixed array size `(10)`, bisa overflow | `ReDim bmpX(bmpCount - 1)` | ✅ Fixed |
| 4 | Error 438 `Import` | `doc.Import imgPath` | Early binding tidak lihat method `Import` | Late binding `As Object` | ⚠️ **Belum konfirmasi** |

---

## Stack & File Penting

- **Tool:** React + Vite (`artifacts/pdf-cdr-tool/`)
- **File utama:** `artifacts/pdf-cdr-tool/src/App.tsx`
- **Target CorelDRAW:** 2022 (v24)
- **VBA output:** File `.bas` siap paste ke Alt+F11 → Insert Module

## Langkah Selanjutnya

1. Generate ulang script dari tool (JSON upload → pilih KATERN → Copy)
2. Paste ke CorelDRAW VBA Editor (Alt+F11 → Insert Module → Paste → F5)
3. Jalankan `Sub InjectPNG_KATERN_X`
4. Konfirmasi apakah **Error 4** (`doc.Import`) sudah resolved dengan late binding
5. Jika masih error → perlu investigasi method import alternatif di CorelDRAW 2022
