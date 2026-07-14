import sys, json, re
from pathlib import Path
from rapidocr import RapidOCR
from PIL import Image

engine = RapidOCR()

HANZI_RE = re.compile(r'[\u4e00-\u9fff]')
LATIN_RE = re.compile(r'^[a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü!]+$')

def is_pinyin(text):
    return bool(text) and not HANZI_RE.search(text) and bool(LATIN_RE.match(text))

def process(img_path, katern_name):
    img_path = Path(img_path)
    img = Image.open(img_path)
    img_w, img_h = img.size

    result = engine(str(img_path))
    if not result.txts:
        return {"file": img_path.name, "katern": katern_name, "img_w": img_w, "img_h": img_h,
                "model": "rapidocr", "n_pinyin": 0, "pinyin": []}

    raw_items = []
    for txt, score, box in zip(result.txts, result.scores, result.boxes):
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        raw_items.append({
            "text": txt, "score": float(score),
            "x1": float(min(xs)), "y1": float(min(ys)),
            "x2": float(max(xs)), "y2": float(max(ys)),
        })

    pinyin_items = [it for it in raw_items if is_pinyin(it["text"])]

    # urutkan: kolom kanan->kiri (cx desc), lalu dalam kolom atas->bawah (cy asc)
    for it in pinyin_items:
        it["cx"] = (it["x1"] + it["x2"]) / 2
        it["cy"] = (it["y1"] + it["y2"]) / 2

    pinyin_items.sort(key=lambda i: -i["cx"])
    col_tol = img_w * 0.02
    cols = []
    for it in pinyin_items:
        placed = False
        for col in cols:
            if abs(col[0]["cx"] - it["cx"]) < col_tol:
                col.append(it)
                placed = True
                break
        if not placed:
            cols.append([it])
    for col in cols:
        col.sort(key=lambda i: i["cy"])

    ordered = [it for col in cols for it in col]

    pinyin_out = []
    for idx, it in enumerate(ordered):
        pinyin_out.append({
            "text": it["text"], "index": idx,
            "x1": round(it["x1"], 2), "y1": round(it["y1"], 2),
            "x2": round(it["x2"], 2), "y2": round(it["y2"], 2),
        })

    return {
        "file": img_path.name, "katern": katern_name, "img_w": img_w, "img_h": img_h,
        "model": "rapidocr", "n_pinyin": len(pinyin_out), "pinyin": pinyin_out
    }

if __name__ == "__main__":
    img_path = sys.argv[1]
    katern_name = sys.argv[2] if len(sys.argv) > 2 else "UNKNOWN"
    out = process(img_path, katern_name)
    print(json.dumps(out, ensure_ascii=False, indent=2))
