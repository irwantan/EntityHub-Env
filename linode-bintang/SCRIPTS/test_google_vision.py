"""
test_google_vision.py — Script test Google Vision API (via API Key)

════════════════════════════════════════════════════════════════
SETUP GOOGLE CLOUD PAKAI AKUN GMAIL PRIBADI (bukan akun kantor)
Ikuti langkah ini PERSIS — sekitar 5-10 menit
════════════════════════════════════════════════════════════════

LANGKAH 1 — Buat project baru di GCP:
  1. Buka: https://console.cloud.google.com/
  2. Klik foto profil (pojok kanan atas) → pastikan akun yang aktif
     adalah GMAIL PRIBADI (bukan @perusahaan)
     → Kalau perlu, klik "Switch account" dulu
  3. Klik dropdown project (pojok kiri atas, di sebelah logo Google Cloud)
  4. Klik "NEW PROJECT"
  5. Isi nama bebas, mis: "my-vision-project" → klik CREATE
  6. Tunggu sebentar → klik notifikasi "Select Project" atau pilih dari dropdown

LANGKAH 2 — Aktifkan Cloud Vision API:
  1. Pastikan project baru Anda aktif (cek nama di dropdown kiri atas)
  2. Buka: https://console.cloud.google.com/apis/library/vision.googleapis.com
  3. Klik tombol biru "ENABLE"
  4. Tunggu sampai muncul halaman dashboard Vision API

LANGKAH 3 — Aktifkan Billing (GRATIS $300 credit untuk akun baru):
  1. Buka: https://console.cloud.google.com/billing
  2. Klik "ADD BILLING ACCOUNT" atau "Link a billing account"
  3. Ikuti wizard → masukkan kartu kredit/debit
     (Google TIDAK membebankan biaya tanpa konfirmasi manual)
  4. Akun baru dapat FREE CREDIT $300 — lebih dari cukup untuk project ini
  CATATAN: Jika tidak mau masukkan kartu, Vision API tetap bisa dipakai
           untuk 1000 unit/bulan GRATIS tanpa billing aktif.

LANGKAH 4 — Buat API Key:
  1. Buka: https://console.cloud.google.com/apis/credentials
  2. Klik "+ CREATE CREDENTIALS" → pilih "API key"
  3. API key muncul (format: AIzaSy...) → COPY
  4. (Opsional) Klik "RESTRICT KEY" → APIs → pilih "Cloud Vision API"
     untuk keamanan lebih

LANGKAH 5 — Isi API Key di bawah dan jalankan script ini:
  python test_google_vision.py

════════════════════════════════════════════════════════════════
"""

from __future__ import annotations

import os
import sys
import json
import base64

# ══════════════════════════════════════════════════════════════
#  KONFIGURASI — ISI API KEY DI SINI
# ══════════════════════════════════════════════════════════════

GOOGLE_API_KEY = ""   # Isi jika pakai API Key: "AIzaSy..."

# OAuth2 credentials (dipakai jika API Key kosong)
OAUTH2_CREDENTIALS_PATH = r"D:\PROJECT-15\client_secret_504576040839-d6tsfnjluu6e5l695a6ridh37h7jsieb.apps.googleusercontent.com.json"
OAUTH2_TOKEN_PATH        = r"D:\PROJECT-15\token_personal.json"

# (Opsional) Kalau mau test dengan gambar nyata dari file lokal:
TEST_IMAGE_PATH = ""  # contoh: r"D:\PROJECT-15\sample.png"

# ══════════════════════════════════════════════════════════════

VISION_ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"


def print_ok(msg):   print(f"  [OK]    {msg}")
def print_err(msg):  print(f"  [ERROR] {msg}")
def print_info(msg): print(f"  [INFO]  {msg}")
def sep(c="─", n=60): print(c * n)


def make_test_image() -> bytes:
    """Gambar dengan teks Latin + angka — mudah dideteksi Vision."""
    # Coba dari file lokal dulu jika diisi
    if TEST_IMAGE_PATH and os.path.exists(TEST_IMAGE_PATH):
        with open(TEST_IMAGE_PATH, "rb") as f:
            data = f.read()
        print_info(f"Pakai gambar: {TEST_IMAGE_PATH}")
        return data

    # Buat gambar dengan OpenCV
    try:
        import numpy as np
        import cv2
        img = np.ones((140, 560, 3), dtype=np.uint8) * 255
        cv2.putText(img, "Google Vision API Test",
                    (15, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 2)
        cv2.putText(img, "ni hao 1234 ABC",
                    (15, 110), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 2)
        _, buf = cv2.imencode(".png", img)
        print_info("Gambar test dibuat dengan OpenCV.")
        return buf.tobytes()
    except ImportError:
        pass

    # Fallback PNG 1×1 putih
    print_info("Pakai gambar dummy (OpenCV tidak tersedia).")
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
        "AAAADUlEQVR42mP8z8BQDwADhQGAWjR9awAAAABJRU5ErkJggg=="
    )


def run_test(api_key: str) -> bool:
    try:
        import requests
    except ImportError:
        print_err("Library 'requests' belum ada. Jalankan: pip install requests")
        return False

    image_bytes = make_test_image()
    body = {
        "requests": [{
            "image": {"content": base64.b64encode(image_bytes).decode()},
            "features": [
                {"type": "TEXT_DETECTION",          "maxResults": 20},
                {"type": "DOCUMENT_TEXT_DETECTION", "maxResults": 1},
            ],
        }]
    }

    print_info(f"Endpoint : {VISION_ENDPOINT}")
    print_info(f"API Key  : {api_key[:8]}...{api_key[-4:]}")
    print_info("Mengirim request...")

    try:
        resp = requests.post(
            VISION_ENDPOINT,
            params={"key": api_key},
            json=body,
            timeout=30,
        )
        resp.raise_for_status()
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else "?"
        try:
            err_body = e.response.json()
            msg  = err_body.get("error", {}).get("message", str(e))
            code = err_body.get("error", {}).get("code", status)
        except Exception:
            msg, code = str(e), status
        print_err(f"HTTP {status}: {msg}")
        _hint(code, msg)
        return False
    except requests.exceptions.ConnectionError:
        print_err("Tidak bisa konek ke internet. Cek koneksi jaringan.")
        return False
    except Exception as e:
        print_err(f"Request gagal: {e}")
        return False

    # Parse response
    result = resp.json()
    responses = result.get("responses", [])
    if not responses:
        print_err("Response kosong dari API.")
        return False

    r = responses[0]
    if "error" in r:
        err = r["error"]
        print_err(f"API error {err.get('code')}: {err.get('message')}")
        _hint(err.get("code", 0), err.get("message", ""))
        return False

    annotations = r.get("textAnnotations", [])
    full_text   = r.get("fullTextAnnotation", {}).get("text", "").strip()

    print_ok(f"HTTP {resp.status_code} — API merespons!")
    print_ok(f"Text annotations terdeteksi : {len(annotations)}")

    if full_text:
        print_ok(f"Teks OCR hasil             : {repr(full_text[:100])}")
    else:
        print_info("Tidak ada teks terdeteksi (normal untuk gambar dummy 1×1).")
        print_info("Isi TEST_IMAGE_PATH dengan gambar nyata untuk test OCR penuh.")

    # Tampilkan bounding box pertama kalau ada
    if annotations:
        first = annotations[0]
        verts = first.get("boundingPoly", {}).get("vertices", [])
        print_ok(f"BoundingPoly teks pertama  : {verts}")

    print()
    sep("═")
    print("  ✓  GOOGLE VISION API AKTIF DAN SIAP DIPAKAI!")
    print("     Pipeline Pinyin-Hanzi bisa dilanjutkan.")
    sep("═")
    return True


def _hint(code, message: str):
    msg_l = message.lower()
    print()
    if "api not enabled" in msg_l or "has not been used" in msg_l:
        print("  ► FIX: Cloud Vision API belum diaktifkan di project ini.")
        print("         Buka dan klik ENABLE:")
        print("         https://console.cloud.google.com/apis/library/vision.googleapis.com")
        print("         Pastikan project yang aktif = project tempat API Key dibuat.")
    elif "api key" in msg_l and ("invalid" in msg_l or "not valid" in msg_l or "bad" in msg_l):
        print("  ► FIX: API Key tidak valid.")
        print("         Buat ulang di: https://console.cloud.google.com/apis/credentials")
    elif "requests_per_day" in msg_l or "quota" in msg_l:
        print("  ► FIX: Quota harian habis. Aktifkan billing untuk limit lebih tinggi:")
        print("         https://console.cloud.google.com/billing")
    elif "billing" in msg_l:
        print("  ► FIX: Aktifkan billing (gratis $300 credit untuk akun baru):")
        print("         https://console.cloud.google.com/billing")
    elif "permission" in msg_l or "caller does not have permission" in msg_l:
        print("  ► FIX: API Key diblokir untuk Vision API.")
        print("         Cek restriction di: https://console.cloud.google.com/apis/credentials")
        print("         Atau pastikan project sudah diset ke Gmail pribadi, bukan akun kantor.")
    else:
        print(f"  ► Kode: {code}")
        print(f"  ► Pesan: {message}")
        print("  ► Cek project di: https://console.cloud.google.com/")
    print()


def auth_oauth2_and_call() -> bool:
    """Login OAuth2 lewat browser lalu panggil Vision API."""
    print("\n=== [MODE] OAuth2 Client Credentials ===")

    if not os.path.exists(OAUTH2_CREDENTIALS_PATH):
        print_err(f"File tidak ditemukan: {OAUTH2_CREDENTIALS_PATH}")
        return False

    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request as GRequest
        import google.auth.transport.requests
        import requests
    except ImportError:
        print_err("Library belum ada. Jalankan:")
        print("     pip install google-auth google-auth-oauthlib google-auth-httplib2 requests")
        return False

    SCOPES = ["https://www.googleapis.com/auth/cloud-vision"]
    creds  = None

    # Load token lama
    if os.path.exists(OAUTH2_TOKEN_PATH):
        try:
            creds = Credentials.from_authorized_user_file(OAUTH2_TOKEN_PATH, SCOPES)
            print_ok("Token lama ditemukan — mencoba dipakai.")
        except Exception:
            creds = None

    # Refresh jika expired
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(GRequest())
            print_ok("Token di-refresh otomatis.")
        except Exception:
            creds = None

    # Login baru lewat browser
    if not creds or not creds.valid:
        print_info("Membuka browser untuk login Google...")
        print_info("Login dengan AKUN GMAIL PRIBADI yang membuat project GCP ini.")
        try:
            flow  = InstalledAppFlow.from_client_secrets_file(OAUTH2_CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
            print_ok("Login berhasil!")
        except Exception as e:
            err_str = str(e)
            print_err(f"Login gagal: {err_str}")
            if "org_internal" in err_str:
                print()
                print("  ► Masih org_internal: pastikan project GCP ini dibuat dengan")
                print("    akun GMAIL PRIBADI, bukan akun kantor/organisasi.")
                print("    Atau gunakan API Key saja (isi GOOGLE_API_KEY di atas).")
            return False

    # Simpan token
    try:
        with open(OAUTH2_TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
        print_ok(f"Token disimpan: {OAUTH2_TOKEN_PATH}")
    except Exception:
        pass

    # Refresh bearer token
    try:
        creds.refresh(google.auth.transport.requests.Request())
    except Exception:
        pass

    # Panggil Vision API
    image_bytes = make_test_image()
    body = {
        "requests": [{
            "image": {"content": base64.b64encode(image_bytes).decode()},
            "features": [
                {"type": "TEXT_DETECTION",          "maxResults": 20},
                {"type": "DOCUMENT_TEXT_DETECTION", "maxResults": 1},
            ],
        }]
    }
    print_info("Mengirim ke Google Vision API...")
    try:
        resp = requests.post(
            VISION_ENDPOINT,
            headers={"Authorization": f"Bearer {creds.token}",
                     "Content-Type": "application/json"},
            json=body,
            timeout=30,
        )
        resp.raise_for_status()
        return _handle_response(resp.json(), resp.status_code)
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else "?"
        try:
            err_body = e.response.json()
            msg  = err_body.get("error", {}).get("message", str(e))
            code = err_body.get("error", {}).get("code", status)
        except Exception:
            msg, code = str(e), status
        print_err(f"HTTP {status}: {msg}")
        _hint(code, msg)
        return False
    except Exception as e:
        print_err(f"Request gagal: {e}")
        return False


def _handle_response(result: dict, status_code: int) -> bool:
    responses = result.get("responses", [])
    if not responses:
        print_err("Response kosong dari API.")
        return False
    r = responses[0]
    if "error" in r:
        err = r["error"]
        print_err(f"API error {err.get('code')}: {err.get('message')}")
        _hint(err.get("code", 0), err.get("message", ""))
        return False
    annotations = r.get("textAnnotations", [])
    full_text   = r.get("fullTextAnnotation", {}).get("text", "").strip()
    print_ok(f"HTTP {status_code} — API merespons!")
    print_ok(f"Text annotations terdeteksi : {len(annotations)}")
    if full_text:
        print_ok(f"Teks OCR hasil             : {repr(full_text[:100])}")
    else:
        print_info("Tidak ada teks terdeteksi (normal untuk gambar dummy).")
    if annotations:
        verts = annotations[0].get("boundingPoly", {}).get("vertices", [])
        print_ok(f"BoundingPoly teks pertama  : {verts}")
    print()
    sep("═")
    print("  ✓  GOOGLE VISION API AKTIF DAN SIAP DIPAKAI!")
    print("     Pipeline Pinyin-Hanzi bisa dilanjutkan.")
    sep("═")
    return True


def main():
    sep("═")
    print("   TEST GOOGLE VISION API")
    sep("═")

    key = GOOGLE_API_KEY.strip()

    if key:
        # MODE 1: API Key
        print(f"\n  Mode     : API Key")
        print(f"  API Key  : {key[:8]}...{key[-4:]}\n")
        success = run_test(key)
    else:
        # MODE 2: OAuth2
        print(f"\n  Mode     : OAuth2")
        print(f"  File     : {os.path.basename(OAUTH2_CREDENTIALS_PATH)}\n")
        success = auth_oauth2_and_call()

    if not success:
        print("\n[GAGAL] Lihat pesan error dan langkah fix di atas.\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
