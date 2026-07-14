import time
from rapidocr import RapidOCR

start = time.time()
engine = RapidOCR()
load_time = time.time() - start
print(f"Model load time: {load_time:.2f}s")

img_path = "/root/PROJECT-15/IRWAN/REPLIT/k23_pg1.png"

start = time.time()
result = engine(img_path)
infer_time = time.time() - start
print(f"Inference time: {infer_time:.2f}s")

if result.txts:
    print(f"Total elements detected: {len(result.txts)}")
    for i in range(min(20, len(result.txts))):
        print(f"[{i}] text={result.txts[i]!r} score={result.scores[i]:.3f} box={result.boxes[i].tolist()}")
else:
    print("No text detected")
