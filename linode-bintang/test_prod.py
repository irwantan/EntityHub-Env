from rapidocr import RapidOCR
import numpy as np, time

engine = RapidOCR()
img_path = "/root/PROJECT-15/ORIGINAL/KATERN 23/531.png"

start = time.time()
result = engine(img_path)
print(f"Inference time: {time.time()-start:.2f}s")
print(f"Total elements: {len(result.txts)}")

items = []
for txt, score, box in zip(result.txts, result.scores, result.boxes):
    box = np.array(box)
    items.append({"text": txt, "score": float(score), "x1": float(box[:,0].min()), "y1": float(box[:,1].min()), "x2": float(box[:,0].max()), "y2": float(box[:,1].max())})

low = [i for i in items if i["score"] < 0.85]
print(f"Low confidence (<0.85): {len(low)} / {len(items)}")
for i in items[:15]:
    print(i)
