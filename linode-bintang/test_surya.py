import os
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

from PIL import Image
from surya.recognition import batch_recognition
from surya.detection import batch_text_detection
from surya.model.detection.model import load_model as load_det_model, load_processor as load_det_processor
from surya.model.recognition.model import load_model as load_rec_model
from surya.model.recognition.processor import load_processor as load_rec_processor
import json

IMG_PATH = "/root/PROJECT-15/IRWAN/REPLIT/k23_pg1.png"
OUT_PATH = "/root/PROJECT-15/IRWAN/REPLIT/k23_surya_result.json"

print("Load gambar...")
image = Image.open(IMG_PATH)
print(f"Ukuran: {image.size}")

print("Load detection model...")
det_processor = load_det_processor()
det_model = load_det_model()

print("Deteksi text regions...")
det_results = batch_text_detection([image], det_model, det_processor)
print(f"Regions ditemukan: {len(det_results[0].bboxes)}")

print("Load recognition model...")
rec_model = load_rec_model()
rec_processor = load_rec_processor()

print("Jalankan OCR (bahasa: zh, en)...")
langs = [["zh", "en"]]
rec_results = batch_recognition([image], langs, rec_model, rec_processor, det_results)

# Kumpulkan hasil
lines = rec_results[0].text_lines
print(f"\nTotal baris teks: {len(lines)}")
print("\n=== PREVIEW 30 BARIS PERTAMA ===")
output = []
for i, line in enumerate(lines[:30]):
    print(f"[{i:03d}] '{line.text}' | bbox={[round(x) for x in line.bbox]} | conf={round(line.confidence,3)}")
    output.append({
        "text": line.text,
        "bbox": [round(x, 2) for x in line.bbox],
        "confidence": round(line.confidence, 4)
    })

# Simpan semua hasil
all_output = [{"text": l.text, "bbox": [round(x,2) for x in l.bbox], "confidence": round(l.confidence,4)} for l in lines]
with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(all_output, f, ensure_ascii=False, indent=2)

print(f"\nTotal semua baris: {len(lines)}")
print(f"Hasil lengkap: {OUT_PATH}")
