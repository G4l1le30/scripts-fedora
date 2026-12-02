#!/usr/bin/env python3
import os
import re
import subprocess
import threading
import unicodedata
from datetime import datetime

from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DOWNLOAD_FOLDER = os.path.expanduser("~/Downloads/Codepolitan_Courses")
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

LOG_FILE = os.path.expanduser("~/codepolitan_downloads.log")


def sanitize_filename(filename):
    """Remove invalid characters from filename"""
    # Normalize unicode characters
    filename = (
        unicodedata.normalize("NFKD", filename)
        .encode("ASCII", "ignore")
        .decode("ASCII")
    )
    # Remove invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', "", filename)
    # Limit length
    if len(filename) > 100:
        filename = filename[:100]
    return filename.strip()


def log_message(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {msg}"
    print(log_entry)
    with open(LOG_FILE, "a") as f:
        f.write(log_entry + "\n")


def download_with_ytdlp(url, output_name=None):
    try:
        # Use custom output name or generate from URL
        if output_name:
            filename = sanitize_filename(output_name)
        else:
            filename = f"video_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        output_path = os.path.join(DOWNLOAD_FOLDER, filename)

        # Extract referer from URL
        referer_match = re.search(r"(https?://[^/]+)", url)
        referer = (
            referer_match.group(1) if referer_match else "https://www.codepolitan.com"
        )

        log_message(f"Downloading: {filename}")
        log_message(f"URL: {url}")

        # yt-dlp command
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
            "Origin:https://www.codepolitan.com",
            "--add-header",
            "User-Agent:Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "--retries",
            "5",
            "--fragment-retries",
            "5",
        ]

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1,
        )

        for line in process.stdout:
            if "[download]" in line:
                log_message(f"Progress: {line.strip()}")
            print(f"  {line.strip()}")

        process.wait()

        if process.returncode == 0:
            log_message(f"✅ Success: {filename}")
            return {"status": "success", "file": f"{output_path}.mp4"}
        else:
            log_message(f"❌ Failed with code {process.returncode}")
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

    log_message(f"📥 Received: {output_name or 'unnamed'} - {url}")

    thread = threading.Thread(target=download_with_ytdlp, args=(url, output_name))
    thread.daemon = True
    thread.start()

    return jsonify(
        {
            "status": "downloading",
            "message": f"Download started: {output_name}",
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
        recent_files = files[:10]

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
    ╔══════════════════════════════════════════════════════════════╗
    ║     Codepolitan Course Downloader - Server Ready!           ║
    ╠══════════════════════════════════════════════════════════════╣
    ║  Server: http://localhost:8765                              ║
    ║  Download folder: ~/Downloads/Codepolitan_Courses/          ║
    ║  Log file: ~/codepolitan_downloads.log                      ║
    ╠══════════════════════════════════════════════════════════════╣
    ║  Videos will be saved with lesson titles as filenames!      ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(host="localhost", port=8765, debug=False, threaded=True)
