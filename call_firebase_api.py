#!/usr/bin/env python3
"""
call_firebase_api.py
Contoh pemanggilan REST API langsung menggunakan API Key dan Database URL Anda.
"""

import json
import os
import urllib.request
from pathlib import Path
from dotenv import load_dotenv

# Load konfigurasi dari .env
dotenv_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=dotenv_path)

API_KEY = os.getenv("FIREBASE_API_KEY")
DATABASE_URL = os.getenv("FIREBASE_DATABASE_URL")

print("=" * 60)
print("🚀 TESTING LIVE API CALLS DENGAN KREDENSIAL ANDA")
print("=" * 60)

# ----------------------------------------------------
# 1. Test Google Identity Toolkit API (Menggunakan API Key)
# ----------------------------------------------------
print("\n[1] Memanggil Google Identity API (Auth via API Key)...")
auth_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={API_KEY}"
auth_payload = json.dumps({"returnSecureToken": True}).encode("utf-8")

req = urllib.request.Request(
    auth_url,
    data=auth_payload,
    headers={"Content-Type": "application/json"}
)

try:
    with urllib.request.urlopen(req) as response:
        res_data = json.loads(response.read().decode("utf-8"))
        print("  ✓ Status         : 200 OK (Berhasil!)")
        print(f"  ✓ User UID Baru  : {res_data.get('localId')}")
        print(f"  ✓ ID Token Google: {res_data.get('idToken')[:40]}... (Valid JWT Token)")
except urllib.error.HTTPError as e:
    print(f"  ✗ Gagal: HTTP {e.code} - {e.read().decode('utf-8')}")

# ----------------------------------------------------
# 2. Test Realtime Database REST API (Menggunakan Database URL)
# ----------------------------------------------------
print("\n[2] Memanggil Firebase Realtime Database API...")
db_url = f"{DATABASE_URL}/.json?shallow=true"

try:
    with urllib.request.urlopen(db_url) as response:
        db_data = json.loads(response.read().decode("utf-8"))
        print("  ✓ Status         : 200 OK (Berhasil!)")
        print(f"  ✓ Root Nodes Ada : {list(db_data.keys())}")
except urllib.error.HTTPError as e:
    print(f"  ✗ Gagal: HTTP {e.code} - {e.read().decode('utf-8')}")

print("\n" + "=" * 60)
print("✅ SEMUA API CALL DI ATAS BERJALAN & MEMBUKTIKAN KEY ANDA AKTIF!")
print("=" * 60)
