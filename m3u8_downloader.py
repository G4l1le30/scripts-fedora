#!/usr/bin/env python3
import os
import re
import subprocess
import threading
from datetime import datetime

from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DOWNLOAD_FOLDER = os.path.expanduser("~/Downloads/M3U8_Downloads")
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

LOG_FILE = os.path.expanduser("~/m3u8_downloads.log")


def log_message(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {msg}"
    print(log_entry)
    with open(LOG_FILE, "a") as f:
        f.write(log_entry + "\n")


def extract_referer(url):
    """Extract base domain for referer"""
    match = re.search(r"https?://([^/]+)", url)
    if match:
        return f"https://{match.group(1)}/"
    return "https://diupload.com/"


def download_with_ytdlp(url, output_name=None):
    try:
        # Generate output name
        if not output_name:
            # Try to extract video ID from URL
            parts = url.split("/")
            for part in parts:
                if len(part) == 40 and part.isalnum():
                    output_name = part
                    break
            if not output_name:
                output_name = f"video_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        output_name = "".join(c for c in output_name if c.isalnum() or c in " ._-")
        output_path = os.path.join(DOWNLOAD_FOLDER, output_name)

        # Extract referer from URL
        referer = extract_referer(url)

        log_message(f"Starting download: {output_name}")
        log_message(f"URL: {url}")
        log_message(f"Using Referer: {referer}")

        # yt-dlp command with headers
        cmd = [
            "yt-dlp_macos",
            url,
            "-o",
            f"{output_path}.%(ext)s",
            "-f",
            "best",
            "--add-header",
            f"Referer:{referer}",
            "--add-header",
            "Origin:https://diupload.com",
            "--add-header",
            "User-Agent:Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "--retries",
            "10",
            "--fragment-retries",
            "10",
            "--no-check-certificate",
            "--verbose",  # More details for debugging
        ]

        log_message(f"Command: {' '.join(cmd[:5])}...")  # Log partial command

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1,
        )

        last_progress = ""
        for line in process.stdout:
            print(f"  {line.strip()}")

            # Log progress but not too frequently
            if "[download]" in line and "%" in line:
                if line != last_progress:
                    log_message(f"Progress: {line.strip()}")
                    last_progress = line

            # Log errors
            if "ERROR" in line or "error" in line.lower():
                log_message(f"ERROR: {line.strip()}")

        process.wait()

        if process.returncode == 0:
            # Find downloaded file
            files = [
                f for f in os.listdir(DOWNLOAD_FOLDER) if f.startswith(output_name)
            ]
            if files:
                file_path = os.path.join(DOWNLOAD_FOLDER, files[0])
                size = os.path.getsize(file_path) / (1024 * 1024)
                log_message(f"✅ SUCCESS: {files[0]} ({size:.2f} MB)")
                return {"status": "success", "file": file_path}
            else:
                log_message("⚠️ Download completed but file not found")
                return {"status": "warning"}
        else:
            log_message(f"❌ FAILED with code {process.returncode}")
            return {"status": "failed"}

    except Exception as e:
        log_message(f"ERROR: {str(e)}")
        return {"status": "error", "error": str(e)}


@app.route("/download", methods=["POST", "OPTIONS"])
def download():
    if request.method == "OPTIONS":
        return "", 200

    data = request.json
    url = data.get("url")
    output_name = data.get("output_name")

    if not url:
        return jsonify({"error": "No URL provided"}), 400

    log_message(f"📥 Received download request: {url}")

    thread = threading.Thread(target=download_with_ytdlp, args=(url, output_name))
    thread.daemon = True
    thread.start()

    return jsonify(
        {
            "status": "downloading",
            "message": "Download started",
            "output_folder": DOWNLOAD_FOLDER,
        }
    )


@app.route("/status", methods=["GET"])
def status():
    result = subprocess.run(["pgrep", "-f", "yt-dlp_macos"], capture_output=True)
    active = len(result.stdout.split()) if result.stdout else 0

    recent_files = []
    if os.path.exists(DOWNLOAD_FOLDER):
        files = os.listdir(DOWNLOAD_FOLDER)
        files.sort(
            key=lambda x: os.path.getmtime(os.path.join(DOWNLOAD_FOLDER, x)),
            reverse=True,
        )
        recent_files = files[:5]

    return jsonify(
        {
            "status": "running",
            "active_downloads": active,
            "download_folder": DOWNLOAD_FOLDER,
            "recent_files": recent_files,
        }
    )


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║     M3U8 Download Server - WITH HEADERS FIX             ║
    ╠══════════════════════════════════════════════════════════╣
    ║  Headers added: Referer, Origin, User-Agent             ║
    ║  Server: http://localhost:8765                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    app.run(host="localhost", port=8765, debug=False, threaded=True)

