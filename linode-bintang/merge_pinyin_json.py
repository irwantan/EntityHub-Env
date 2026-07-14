import os
import json
import shutil
from pathlib import Path

# Konfigurasi Path
BASE_DIR = Path.home() / "PROJECT-15"
SOURCE_A = BASE_DIR / "OUTPUT/IRWAN/02_PINYIN_FIXED"
SOURCE_B = BASE_DIR / "OUTPUT/IRWAN/PINYIN_JSON_REPLIT"
OUTPUT_DIR = BASE_DIR / "OUTPUT/GEMINI/MERGED_PINYIN"

def merge_json_data(data_a, data_b):
    """
    Logika penggabungan:
    Membuat union dari kedua dict. Jika kunci sama, data_a dianggap master.
    """
    merged = data_b.copy()
    merged.update(data_a)
    return merged

def run():
    # Buat direktori output
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Asumsi struktur folder per Katern
    katerns = [d.name for d in SOURCE_A.iterdir() if d.is_dir()]
    
    for katern in katerns:
        target_katern_dir = OUTPUT_DIR / katern
        target_katern_dir.mkdir(exist_ok=True)
        
        path_a_dir = SOURCE_A / katern
        path_b_dir = SOURCE_B / katern
        
        if not path_b_dir.exists():
            continue
            
        # Proses file JSON yang ada di kedua lokasi
        files_a = {f.name for f in path_a_dir.glob("*.json")}
        files_b = {f.name for f in path_b_dir.glob("*.json")}
        all_files = files_a.union(files_b)
        
        for json_file in all_files:
            file_a = path_a_dir / json_file
            file_b = path_b_dir / json_file
            
            data_a = json.loads(file_a.read_text()) if file_a.exists() else {}
            data_b = json.loads(file_b.read_text()) if file_b.exists() else {}
            
            final_data = merge_json_data(data_a, data_b)
            
            with open(target_katern_dir / json_file, 'w', encoding='utf-8') as f:
                json.dump(final_data, f, ensure_ascii=False, indent=2)
                
    print(f"Merge selesai. Output tersimpan di: {OUTPUT_DIR}")

if __name__ == "__main__":
    run()
