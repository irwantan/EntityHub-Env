import time, json
from rapidocr import RapidOCR
from rapidocr.utils.typings import ModelType, OCRVersion

params = {
    "Det.model_type": ModelType.SERVER,
    "Det.ocr_version": OCRVersion.PPOCRV5,
    "Rec.model_type": ModelType.SERVER,
    "Rec.ocr_version": OCRVersion.PPOCRV5,
}
engine = RapidOCR(params=params)

img_path = "/root/PROJECT-15/ORIGINAL/KATERN 23/531.png"
start = time.time()
result = engine(img_path)
print(f"Inference time: {time.time()-start:.2f}s")
print(f"Total elements: {len(result.txts)}")

import numpy as np
items = []
for txt, score, box in zip(result.txts, result.scores, result.boxes):
    box = np.array(box)
    items.append({"text": txt, "score": float(score), "x1": float(box[:,0].min()), "y1": float(box[:,1].min()), "x2": float(box[:,0].max()), "y2": float(box[:,1].max())})

low = [i for i in items if i["score"] < 0.85]
print(f"Low confidence (<0.85): {len(low)}/{len(items)}")
json.dump({"file":"531.png","katern":"KATERN 23","img_w":2886,"img_h":4144,"model":"rapidocr-server","items":items}, open("/root/PROJECT-15/rapidocr_server_531_raw.json","w"), ensure_ascii=False, indent=2)
print("saved raw to rapidocr_server_531_raw.json")
