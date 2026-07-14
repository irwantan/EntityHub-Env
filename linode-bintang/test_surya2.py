import os
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

from PIL import Image
from surya.recognition import RecognitionPredictor
import json

IMG_PATH = "/root/PROJECT-15/IRWAN/REPLIT/k23_pg1.png"
OUT_PATH = "/root/PROJECT-15/IRWAN/REPLIT/k23_surya_result.json"

print("Load gambar...", flush=True)
image = Image.open(IMG_PATH)
print(f"Ukuran: {image.size}", flush=True)

print("Load RecognitionPredictor...", flush=True)
predictor = RecognitionPredictor()

print("Jalankan OCR full-page...", flush=True)
results = predictor([image], full_page=True)

page = results[0]
print(f"Tipe result: {type(page)}", flush=True)
print(f"Attrs: {[a for a in dir(page) if not a.startswith('_')]}", flush=True)

# Ekstrak text lines
lines = getattr(page, 'text_lines', None) or getattr(page, 'lines', None) or []
print(f"\nTotal baris: {len(lines)}", flush=True)

output = []
print("\n=== PREVIEW 30 BARIS PERTAMA ===", flush=True)
for i, line in enumerate(lines[:30]):
    txt = getattr(line, 'text', str(line))
    bbox = getattr(line, 'bbox', getattr(line, 'polygon', []))
    conf = getattr(line, 'confidence', 0)
    print(f"[{i:03d}] '{txt}' | conf={round(float(conf),3)}", flush=True)
    output.append({"text": txt, "bbox": bbox, "confidence": float(conf)})

all_out = []
for line in lines:
    all_out.append({
        "text": getattr(line, 'text', str(line)),
        "bbox": getattr(line, 'bbox', []),
        "confidence": float(getattr(line, 'confidence', 0))
    })

with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(all_out, f, ensure_ascii=False, indent=2)

print(f"\nTotal baris tersimpan: {len(all_out)}", flush=True)
print(f"File: {OUT_PATH}", flush=True)
