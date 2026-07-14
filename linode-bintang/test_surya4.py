import os, json
from PIL import Image
from surya.common.surya.schema import TaskNames
from surya.detection import DetectionPredictor
from surya.recognition import RecognitionPredictor

IMG_PATH = "/root/PROJECT-15/IRWAN/REPLIT/k23_pg1.png"
OUT_PATH = "/root/PROJECT-15/IRWAN/REPLIT/k23_surya_result.json"

print("Load gambar...", flush=True)
image = Image.open(IMG_PATH)
print(f"Ukuran: {image.size}", flush=True)

print("Load models...", flush=True)
det_predictor = DetectionPredictor()
rec_predictor = RecognitionPredictor()
print("Models loaded.", flush=True)

print("Jalankan OCR...", flush=True)
task_names = [TaskNames.ocr_with_boxes]
results = rec_predictor(
    [image],
    task_names=task_names,
    det_predictor=det_predictor,
)

page = results[0]
lines = page.text_lines
print(f"\nTotal baris: {len(lines)}", flush=True)
print("\n=== PREVIEW 40 BARIS PERTAMA ===", flush=True)
for i, line in enumerate(lines[:40]):
    print(f"[{i:03d}] conf={round(line.confidence,3)} | '{line.text}' | bbox={[round(x) for x in line.bbox]}", flush=True)

all_out = [{"text": l.text, "bbox": [round(x,2) for x in l.bbox], "confidence": round(l.confidence,4)} for l in lines]
with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(all_out, f, ensure_ascii=False, indent=2)

print(f"\nTotal: {len(all_out)} baris | Disimpan: {OUT_PATH}", flush=True)
