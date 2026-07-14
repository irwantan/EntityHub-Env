from rapidocr import RapidOCR
import numpy as np

engine = RapidOCR()
result = engine("/root/PROJECT-15/IRWAN/REPLIT/k23_pg1.png")

items = []
for txt, score, box in zip(result.txts, result.scores, result.boxes):
    box = np.array(box)
    cx = box[:,0].mean()
    cy = box[:,1].mean()
    height = box[:,1].max() - box[:,1].min()
    width = box[:,0].max() - box[:,0].min()
    items.append({"text": txt, "score": score, "cx": cx, "cy": cy, "w": width, "h": height})

# Kelompokkan jadi kolom berdasarkan cx (toleransi lebar kolom besar, karena Hanzi tinggi/besar)
items_sorted_by_x = sorted(items, key=lambda i: -i["cx"])  # kanan ke kiri

cols = []
col_tol = 60  # px toleransi
for it in items_sorted_by_x:
    placed = False
    for col in cols:
        if abs(col[0]["cx"] - it["cx"]) < col_tol:
            col.append(it)
            placed = True
            break
    if not placed:
        cols.append([it])

print(f"Jumlah kolom terdeteksi: {len(cols)}")
for i, col in enumerate(cols):
    col_sorted = sorted(col, key=lambda i: i["cy"])
    texts = [c["text"] for c in col_sorted]
    print(f"Kolom {i} (cx~{col[0]['cx']:.0f}): {''.join(texts)}")
