from rapidocr import RapidOCR
engine = RapidOCR()
result = engine("/root/PROJECT-15/IRWAN/REPLIT/k23_pg1.png")
full_text = "".join(result.txts)
print("=== FULL TEXT (concatenated, reading order) ===")
print(full_text)
print()
print(f"Total elements: {len(result.txts)}")
scores = result.scores
low_conf = [(t,s) for t,s in zip(result.txts, scores) if s < 0.85]
print(f"Elements with confidence < 0.85: {len(low_conf)}")
for t,s in low_conf[:30]:
    print(f"  {t!r} -> {s:.3f}")
