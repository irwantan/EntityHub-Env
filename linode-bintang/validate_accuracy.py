import json, difflib
from pathlib import Path

prod = json.load(open("/root/PROJECT-15/OUTPUT/PINYIN_JSON_REPLIT/KATERN 23/531.json"))
mine = json.load(open("/root/PROJECT-15/rapidocr_531_result.json"))

def group_columns(pinyin_list, tol_frac=0.02, img_w=2886):
    tol = img_w * tol_frac
    items = []
    for p in pinyin_list:
        cx = (p["x1"] + p["x2"]) / 2
        cy = (p["y1"] + p["y2"]) / 2
        items.append({**p, "cx": cx, "cy": cy})
    items.sort(key=lambda i: -i["cx"])
    cols = []
    for it in items:
        placed = False
        for col in cols:
            if abs(col[0]["cx"] - it["cx"]) < tol:
                col.append(it)
                placed = True
                break
        if not placed:
            cols.append([it])
    for col in cols:
        col.sort(key=lambda i: i["cy"])
    cols.sort(key=lambda c: -c[0]["cx"])
    return cols

prod_cols = group_columns(prod["pinyin"], img_w=prod["img_w"])
mine_cols = group_columns(mine["pinyin"], img_w=mine["img_w"])

print(f"Kolom di produksi (ground truth): {len(prod_cols)}")
print(f"Kolom di RapidOCR (mentah): {len(mine_cols)}")

# match kolom berdasarkan cx terdekat
used_mine = set()
col_pairs = []
for pc in prod_cols:
    pcx = pc[0]["cx"]
    best_i, best_d = None, 1e9
    for i, mc in enumerate(mine_cols):
        if i in used_mine: continue
        d = abs(mc[0]["cx"] - pcx)
        if d < best_d:
            best_d, best_i = d, i
    if best_i is not None and best_d < prod["img_w"]*0.03:
        used_mine.add(best_i)
        col_pairs.append((pc, mine_cols[best_i]))
    else:
        col_pairs.append((pc, None))

total_syllables = 0
total_correct = 0
total_missed = 0
total_extra = 0

for pc, mc in col_pairs:
    prod_texts = [x["text"] for x in pc]
    mine_texts = [x["text"] for x in mc] if mc else []
    sm = difflib.SequenceMatcher(None, prod_texts, mine_texts, autojunk=False)
    correct = sum(block.size for block in sm.get_matching_blocks())
    total_syllables += len(prod_texts)
    total_correct += correct
    total_missed += len(prod_texts) - correct
    total_extra += len(mine_texts) - correct
    print(f"Kolom cx~{pc[0]['cx']:.0f}: GT={prod_texts} | RapidOCR={mine_texts} | cocok={correct}/{len(prod_texts)}")

print()
print(f"=== HASIL AKHIR ===")
print(f"Total suku kata ground truth: {total_syllables}")
print(f"Cocok persis (setelah alignment per kolom): {total_correct}")
print(f"Akurasi: {total_correct/total_syllables*100:.1f}%")
print(f"Hilang (ground truth ada, RapidOCR tidak deteksi/salah): {total_missed}")
print(f"Ekstra (RapidOCR deteksi tapi tidak ada di ground truth / salah tambah): {total_extra}")
