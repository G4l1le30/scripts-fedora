#!/usr/bin/env python3
"""
view_firebase_data.py
Script untuk melihat dan mengekspor seluruh data yang tersimpan di Firebase Realtime Database.
"""

import argparse
import json
import os
import urllib.request
from pathlib import Path
from dotenv import load_dotenv

# Load .env
dotenv_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=dotenv_path)

DATABASE_URL = os.getenv("FIREBASE_DATABASE_URL")
if not DATABASE_URL:
    print("[Error] FIREBASE_DATABASE_URL belum diatur di .env")
    exit(1)


def fetch_node(node: str = ""):
    clean_node = node.strip("/")
    url = f"{DATABASE_URL}/{clean_node}.json" if clean_node else f"{DATABASE_URL}/.json"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req) as resp:
            data = resp.read().decode("utf-8")
            return json.loads(data)
    except Exception as e:
        print(f"[Error fetching {node}]: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="Lihat isi Firebase Realtime Database.")
    parser.add_argument("node", nargs="?", default="", help="Nama node yang ingin dilihat (misal: users, deposits, withdrawals, players)")
    parser.add_argument("--save", "-s", action="store_true", help="Simpan seluruh data ke file firebase_export.json")

    args = parser.parse_args()

    print(f"[*] Mengambil data dari: {DATABASE_URL} ...")
    data = fetch_node(args.node)

    if data is None:
        print("[!] Tidak ada data atau gagal mengambil data.")
        return

    if args.save or not args.node:
        output_file = Path(__file__).resolve().parent / "firebase_export.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"[✓] Seluruh data berhasil disimpan ke: {output_file}")

    if args.node:
        print(f"\n--- ISI NODE: {args.node} ---")
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print("\n--- RINGKASAN STRUKTUR DATA DI FIREBASE ---")
        if isinstance(data, dict):
            for k, v in data.items():
                count = len(v) if isinstance(v, (dict, list)) else 1
                print(f"  • {k:<15}: {count} data")
        print("\nUntuk melihat isi node tertentu, jalankan:")
        print("  python3 view_firebase_data.py users")
        print("  python3 view_firebase_data.py deposits")
        print("  python3 view_firebase_data.py withdrawals")
        print("  python3 view_firebase_data.py players")


if __name__ == "__main__":
    main()
