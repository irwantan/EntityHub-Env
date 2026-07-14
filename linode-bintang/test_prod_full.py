from rapidocr import RapidOCR
engine = RapidOCR()
result = engine("/root/PROJECT-15/ORIGINAL/KATERN 23/531.png")
print("=== FULL TEXT (reading order bawaan RapidOCR) ===")
print(" | ".join(result.txts))
