#!/usr/bin/env python3
import argparse
import glob
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("Error: Playwright belum terinstall.")
    print("Jalankan: pip install playwright && playwright install firefox")
    sys.exit(1)

HISTORY_FILE = os.path.expanduser("~/.gemini_history.json")
IPC_MODE = False


def log(*args, **kwargs):
    if IPC_MODE:
        print(*args, file=sys.stderr, **kwargs)
    else:
        print(*args, **kwargs)


def ipc_send(data: dict):
    print(json.dumps(data), flush=True)


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_thread_url": None, "sessions": []}


def save_session_to_history(thread_url: str, prompt: str = ""):
    if not thread_url or "/app" not in thread_url:
        return

    history = load_history()
    history["last_thread_url"] = thread_url

    thread_id = thread_url.rstrip("/").split("/")[-1]
    if thread_id == "app":
        return

    sessions = history.get("sessions", [])
    existing = next((s for s in sessions if s.get("id") == thread_id or s.get("url") == thread_url), None)
    if existing:
        existing["updated_at"] = time.time()
        if prompt and (not existing.get("title") or existing.get("title") == "New Session"):
            existing["title"] = prompt[:80]
    else:
        sessions.insert(0, {
            "id": thread_id,
            "url": thread_url,
            "title": prompt[:80] if prompt else "New Session",
            "created_at": time.time(),
            "updated_at": time.time()
        })

    history["sessions"] = sessions[:50]
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f, indent=2)
    except Exception:
        pass


def find_firefox_profile():
    profiles_dir = os.path.expanduser("~/Library/Application Support/Firefox/Profiles")
    if not os.path.exists(profiles_dir):
        return None

    candidates = glob.glob(os.path.join(profiles_dir, "*"))
    best_profile = None
    latest_mtime = 0

    for candidate in candidates:
        cookie_file = os.path.join(candidate, "cookies.sqlite")
        if os.path.isfile(cookie_file):
            mtime = os.path.getmtime(cookie_file)
            if "default-release" in candidate:
                return candidate
            if mtime > latest_mtime:
                latest_mtime = mtime
                best_profile = candidate

    return best_profile


def extract_gemini_session(profile_dir):
    temp_dir = tempfile.mkdtemp(prefix="gemini_session_")
    cookies = []
    local_storage = {}

    try:
        # 1. Extract Google & Gemini Cookies
        cookie_db = os.path.join(profile_dir, "cookies.sqlite")
        if os.path.exists(cookie_db):
            temp_cookie_db = os.path.join(temp_dir, "cookies.sqlite")
            shutil.copy2(cookie_db, temp_cookie_db)

            conn = sqlite3.connect(temp_cookie_db)
            cur = conn.cursor()
            cur.execute("""
                SELECT name, value, host, path, expiry, isSecure, isHttpOnly, sameSite
                FROM moz_cookies
                WHERE host LIKE '%google.com%' OR host LIKE '%gemini%'
            """)

            for row in cur.fetchall():
                name, value, host, path, expiry, is_secure, is_http_only, same_site = row
                c = {
                    "name": name,
                    "value": value,
                    "domain": host,
                    "path": path,
                    "secure": bool(is_secure),
                    "httpOnly": bool(is_http_only),
                }

                if same_site == 1:
                    c["sameSite"] = "Lax"
                elif same_site == 2:
                    c["sameSite"] = "Strict"
                elif same_site == 0 and is_secure:
                    c["sameSite"] = "None"
                else:
                    c["sameSite"] = "Lax"

                if expiry:
                    c["expires"] = (expiry / 1000.0) if expiry > 1e11 else float(expiry)

                cookies.append(c)
            conn.close()

        # 2. Extract LocalStorage
        ls_db = os.path.join(profile_dir, "storage/default/https+++gemini.google.com/ls/data.sqlite")
        if os.path.exists(ls_db):
            temp_ls_db = os.path.join(temp_dir, "ls_data.sqlite")
            shutil.copy2(ls_db, temp_ls_db)

            conn = sqlite3.connect(temp_ls_db)
            cur = conn.cursor()
            cur.execute("SELECT key, value, compression_type FROM data")
            for k, v, comp in cur.fetchall():
                if comp == 0:
                    try:
                        local_storage[k] = v.decode("utf-8")
                    except UnicodeDecodeError:
                        try:
                            local_storage[k] = v.decode("utf-16")
                        except Exception:
                            pass
            conn.close()
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return cookies, local_storage


def dismiss_popups(page):
    """Menutup modal atau popup promosi yang menghalangi input."""
    try:
        popups = page.locator('button:has-text("Lain kali"), button:has-text("Batal"), button:has-text("Tutup"), button:has-text("Dismiss"), button:has-text("Close")')
        count = popups.count()
        for i in range(count):
            btn = popups.nth(i)
            if btn.is_visible():
                btn.click()
                time.sleep(0.5)
    except Exception:
        pass


def view_existing_chat(page):
    """Lihat isi chat yang sudah ada di halaman."""
    dismiss_popups(page)
    try:
        page.wait_for_selector("message-content, model-response", timeout=12000)
    except Exception:
        pass

    turns = page.evaluate(r"""() => {
        const results = [];
        const responses = Array.from(document.querySelectorAll('message-content'))
            .map(e => e.innerText.trim())
            .filter(t => t.length > 0);

        const userQueries = Array.from(document.querySelectorAll('user-query')).map(uq => {
            const line = uq.querySelector('.query-text-line, .query-text');
            if (line) return line.innerText.trim();
            const lines = uq.innerText.split('\n').map(l => l.trim()).filter(l => l && !l.startsWith('Anda berkata'));
            return lines.length > 0 ? lines[0] : uq.innerText.replace(/^Anda berkata\s*/i, '').trim();
        });

        for (let i = 0; i < responses.length; i++) {
            results.push({
                user: userQueries[i] || null,
                assistant: responses[i]
            });
        }
        return results;
    }""")

    if not turns:
        elements = page.query_selector_all("message-content, model-response")
        found = False
        for el in elements:
            txt = el.inner_text().strip()
            if txt:
                print(txt)
                found = True
        if not found:
            print("[!] Belum ada riwayat percakapan yang ditemukan di halaman ini.")
        return

    print("\n" + "=" * 65)
    print("RIWAYAT PERCAKAPAN DI THREAD GEMINI:")
    print("=" * 65)
    for idx, t in enumerate(turns, 1):
        if t.get("user"):
            print(f"\n💬 [Kamu - Turn {idx}]:")
            print(t["user"])
        print(f"\n✨ [Gemini - Turn {idx}]:")
        print(t["assistant"])
        print("-" * 65)
    print()


def fetch_sidebar_sessions(page):
    """Mengambil daftar riwayat obrolan langsung dari sidebar Gemini."""
    try:
        page.wait_for_selector('a[href*="/app/"]', timeout=8000)
    except Exception:
        pass

    items = page.evaluate("""() => {
        const links = document.querySelectorAll('a[href*="/app/"]');
        return Array.from(links).map(a => {
            const href = a.getAttribute('href') || '';
            const id = href.replace('/app/', '').trim();
            const label = a.getAttribute('aria-label') || a.innerText.trim().replace(/\\n/g, ' ');
            return { id, url: 'https://gemini.google.com' + href, title: label };
        }).filter(x => x.id && x.id !== 'app' && x.title);
    }""")

    seen = set()
    unique_items = []
    for item in items:
        if item["id"] not in seen:
            seen.add(item["id"])
            unique_items.append(item)
    return unique_items


def list_sessions(profile_dir=None):
    """Menampilkan daftar riwayat percakapan Gemini."""
    history = load_history()
    print("\n" + "=" * 65)
    print("RIWAYAT SESI GOOGLE GEMINI")
    print("=" * 65)

    if not profile_dir:
        profile_dir = find_firefox_profile()

    sidebar_items = []
    if profile_dir:
        print("[*] Memuat daftar sesi terbaru langsung dari Gemini...")
        cookies, ls_items = extract_gemini_session(profile_dir)
        with sync_playwright() as p:
            browser = p.firefox.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 850})
            if cookies:
                context.add_cookies(cookies)
            page = context.new_page()
            page.goto("https://gemini.google.com/app", wait_until="domcontentloaded")
            dismiss_popups(page)
            sidebar_items = fetch_sidebar_sessions(page)
            browser.close()

    if sidebar_items:
        for idx, s in enumerate(sidebar_items[:15], 1):
            is_last = " ⭐ (Sesi Terakhir)" if s.get("url") == history.get("last_thread_url") else ""
            print(f"[{idx}] {s.get('title')}{is_last}")
            print(f"    ID : {s.get('id')}")
            print(f"    URL: {s.get('url')}")
            print("-" * 65)
    else:
        sessions = history.get("sessions", [])
        if not sessions:
            print("Belum ada riwayat sesi yang tersimpan.")
        else:
            for idx, s in enumerate(sessions[:15], 1):
                is_last = " ⭐ (Sesi Terakhir)" if s.get("url") == history.get("last_thread_url") else ""
                print(f"[{idx}] {s.get('title')}{is_last}")
                print(f"    ID : {s.get('id')}")
                print(f"    URL: {s.get('url')}")
                print("-" * 65)

    print("\nTip:")
    print("  • Lanjutkan sesi terakhir : ./gemini_chat.py -c \"pesan lanjutan\"")
    print("  • Buka sesi tertentu      : ./gemini_chat.py <id_atau_url> \"pesan lanjutan\"")
    print("  • Mode interaktif         : ./gemini_chat.py -i (atau -i -c)")
    print()


def send_message_in_page(page, message: str, files: list = None, timeout: int = 40, on_chunk=None) -> str:
    dismiss_popups(page)

    # 1. Lampirkan file jika ada
    if files:
        valid_files = []
        for f in files:
            expanded = os.path.abspath(os.path.expanduser(f))
            if os.path.exists(expanded):
                valid_files.append(expanded)
            else:
                log(f"[!] Warning: File tidak ditemukan: {f}")

        if valid_files:
            try:
                log(f"[*] Melampirkan {len(valid_files)} file: {', '.join(os.path.basename(f) for f in valid_files)} ...")
                # Klik tombol 'Upload & alat'
                tool_btn = page.locator('button[aria-label*="Upload & alat"], button[aria-label*="Upload"]').first
                tool_btn.click()
                time.sleep(1)

                # Buka file chooser lewat 'Upload file'
                with page.expect_file_chooser() as fc_info:
                    upload_file_btn = page.locator('button[aria-label*="Upload file"], mat-menu-item:has-text("Upload file"), button:has-text("Upload file")').first
                    upload_file_btn.click()
                file_chooser = fc_info.value
                file_chooser.set_files(valid_files)
                log("[*] File berhasil diunggah. Menunggu persiapan input...")
                time.sleep(3)
            except Exception as e:
                log(f"[!] Gagal melampirkan file: {e}")

    # 2. Input teks
    input_selector = ".ql-editor, rich-textarea .ql-editor, div[role='textbox'], [contenteditable='true']"
    box = page.wait_for_selector(input_selector, timeout=timeout * 1000)

    initial_responses_count = len(page.query_selector_all("message-content"))

    log(f"[*] Mengirim pesan: '{message}' ...")
    box.click()
    box.fill(message)
    time.sleep(0.5)
    box.press("Enter")

    log("[*] Menunggu respons dari Gemini...")

    # Tunggu update URL jika pindah dari /app ke /app/<id>
    try:
        page.wait_for_url(lambda u: len(u.rstrip("/").split("/")[-1]) >= 8 and u.rstrip("/").split("/")[-1] != "app", timeout=12000)
    except Exception:
        pass

    # Tunggu respons dimulai
    start_time = time.time()
    while time.time() - start_time < timeout:
        current_responses = page.query_selector_all("message-content")
        if len(current_responses) > initial_responses_count:
            break
        # Jika tombol stop aktif, berarti sedang generate
        stop_btn = page.locator('button[aria-label*="Hentikan"], button[aria-label*="Stop"]')
        if stop_btn.count() > 0 and stop_btn.first.is_visible():
            break
        time.sleep(0.5)

    # Tunggu proses streaming / generation selesai (tombol stop menghilang)
    last_chunk = ""
    for _ in range(120):
        stop_btn = page.locator('button[aria-label*="Hentikan"], button[aria-label*="Stop"]')
        is_generating = stop_btn.count() > 0 and stop_btn.first.is_visible()

        if on_chunk:
            responses = page.query_selector_all("message-content")
            if responses:
                curr = responses[-1].inner_text().strip()
                if curr and curr != last_chunk:
                    last_chunk = curr
                    on_chunk(curr)

        if is_generating:
            time.sleep(0.5)
        else:
            time.sleep(1.0)
            break

    # Ekstrak jawaban terbaru
    final_text = ""
    responses = page.query_selector_all("message-content")
    if responses:
        final_text = responses[-1].inner_text().strip()

    return final_text


def run_chat(
    message: str = None,
    files: list = None,
    headless: bool = False,
    profile_dir: str = None,
    timeout: int = 40,
    continue_session: bool = False,
    thread: str = None,
    interactive: bool = False,
    view_only: bool = False,
    ipc_mode: bool = False,
):
    global IPC_MODE
    if ipc_mode:
        IPC_MODE = True

    if not profile_dir:
        profile_dir = find_firefox_profile()

    if not profile_dir or not os.path.exists(profile_dir):
        log("Error: Profil Firefox tidak ditemukan.")
        if ipc_mode:
            ipc_send({"event": "error", "error": "Profil Firefox tidak ditemukan."})
        sys.exit(1)

    target_url = "https://gemini.google.com/app"
    history = load_history()

    if thread:
        if thread.startswith("http://") or thread.startswith("https://"):
            target_url = thread
        else:
            target_url = f"https://gemini.google.com/app/{thread}"
        log(f"[*] Melanjutkan sesi thread: {target_url}")
    elif continue_session:
        last_url = history.get("last_thread_url")
        if last_url:
            target_url = last_url
            log(f"[*] Melanjutkan sesi terakhir: {target_url}")
        else:
            log("[!] Belum ada sesi sebelumnya yang tersimpan. Memulai percakapan baru...")

    log(f"[*] Menggunakan profil Firefox: {profile_dir}")
    cookies, ls_items = extract_gemini_session(profile_dir)
    log(f"[*] Berhasil memuat {len(cookies)} Google cookies & {len(ls_items)} data local storage.")

    with sync_playwright() as p:
        browser = p.firefox.launch(headless=headless)
        context = browser.new_context(viewport={"width": 1280, "height": 850})

        if cookies:
            context.add_cookies(cookies)

        if ls_items:
            init_script = f"""
            const items = {json.dumps(ls_items)};
            for (const [k, v] of Object.entries(items)) {{
                try {{
                    window.localStorage.setItem(k, v);
                }} catch (e) {{}}
            }}
            """
            context.add_init_script(init_script)

        page = context.new_page()
        log(f"[*] Membuka {target_url} ...")
        page.goto(target_url, wait_until="domcontentloaded")
        dismiss_popups(page)

        # Mode IPC untuk integrasi Node / Desktop App
        if ipc_mode:
            ipc_send({"event": "ready", "url": page.url})
            while True:
                line = sys.stdin.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                except Exception as e:
                    ipc_send({"event": "error", "error": f"Invalid JSON: {e}"})
                    continue

                action = payload.get("type", "chat")
                if action in ("exit", "quit"):
                    ipc_send({"event": "exit"})
                    break
                elif action == "ping":
                    ipc_send({"event": "pong"})
                elif action == "chat":
                    msg = payload.get("message", "")
                    fls = payload.get("files", None)
                    ipc_send({"event": "start", "message": msg})
                    try:
                        def handle_chunk(chunk_text):
                            ipc_send({"event": "chunk", "text": chunk_text})

                        ans = send_message_in_page(page, msg, files=fls, timeout=timeout, on_chunk=handle_chunk)
                        save_session_to_history(page.url, msg)
                        ipc_send({"event": "response", "text": ans, "url": page.url})
                    except Exception as e:
                        ipc_send({"event": "error", "error": str(e)})
            browser.close()
            return

        # Jika hanya ingin melihat percakapan
        if view_only:
            view_existing_chat(page)
            browser.close()
            return

        # Jika ada pesan di CLI arguments, kirimkan dulu
        if message:
            ans = send_message_in_page(page, message, files=files, timeout=timeout)
            log(f"[✓] Thread aktif: {page.url}")
            save_session_to_history(page.url, message)

            print("\n" + "=" * 50)
            print("JAWABAN GOOGLE GEMINI:")
            print("=" * 50)
            print(ans if ans else "(Jawaban tidak terbaca)")
            print("=" * 50 + "\n")

        # Jika masuk mode interaktif
        if interactive:
            # Jika membuka thread yang sudah ada, tampilkan riwayatnya dulu
            if target_url.rstrip("/").split("/")[-1] != "app":
                view_existing_chat(page)

            print("[+] Masuk ke Mode Interaktif Gemini (Stay in session).")
            print("    • Ketik pertanyaan langsung untuk mengobrol.")
            print("    • Lampirkan file: '/file <path> [pesan opsional]'")
            print("    • Lihat riwayat: '/view' atau '/history'")
            print("    • Ketik 'exit' atau 'quit' untuk keluar.\n")
            while True:
                try:
                    user_input = input("Kamu > ").strip()
                except (KeyboardInterrupt, EOFError):
                    print("\n[*] Sesi diakhiri.")
                    break

                if not user_input:
                    continue
                if user_input.lower() in ("exit", "quit", "q"):
                    print("[*] Sesi diakhiri.")
                    break

                if user_input.lower() in ("/view", "/history"):
                    view_existing_chat(page)
                    continue

                current_files = None
                if user_input.startswith("/file ") or user_input.startswith("/upload "):
                    parts = user_input.split(maxsplit=2)
                    target_file = os.path.expanduser(parts[1])
                    if not os.path.exists(target_file):
                        print(f"[!] File tidak ditemukan: {target_file}")
                        continue
                    current_files = [target_file]
                    if len(parts) > 2:
                        user_input = parts[2]
                    else:
                        prompt_msg = input("Pesan untuk file ini (default: 'Analisis file ini'): ").strip()
                        user_input = prompt_msg if prompt_msg else "Analisis file ini."

                ans = send_message_in_page(page, user_input, files=current_files, timeout=timeout)
                save_session_to_history(page.url, user_input)

                print("\n" + "=" * 50)
                print("JAWABAN GOOGLE GEMINI:")
                print("=" * 50)
                print(ans if ans else "(Jawaban tidak terbaca)")
                print("=" * 50 + "\n")
        elif not message:
            print("[!] Tidak ada pesan yang diberikan. Gunakan '-i' untuk mode interaktif atau sertakan teks pesan.")

        if not headless and not interactive:
            print("[*] Browser terbuka. Menunggu 5 detik sebelum ditutup...")
            page.wait_for_timeout(5000)

        browser.close()


def is_thread_identifier(val: str) -> bool:
    if not val:
        return False
    val = val.strip()
    if "gemini.google.com/app/" in val:
        return True
    # Hex ID (biasanya 16 karakter di Gemini)
    if re.match(r"^[0-9a-fA-F]{16}$", val):
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description="Kirim chat ke Google Gemini menggunakan sesi Firefox Anda.")
    parser.add_argument("inputs", nargs="*", default=[], help="Pesan chat, atau [URL/ID thread] diikuti [pesan opsional]")
    parser.add_argument("-m", "--message", dest="opt_message", type=str, default=None, help="Pesan yang ingin dikirim via flag")
    parser.add_argument("-f", "--file", dest="files", action="append", help="File yang ingin dilampirkan (bisa dipanggil berkali-kali: -f file1 -f file2)")
    parser.add_argument("-c", "--continue", dest="continue_session", action="store_true", help="Lanjutkan sesi/chat Gemini terakhir")
    parser.add_argument("-t", "--thread", type=str, default=None, help="ID atau URL thread sesi yang ingin dilanjutkan")
    parser.add_argument("-v", "--view", action="store_true", help="Lihat riwayat percakapan sebelumnya di thread tanpa mengirim pesan baru")
    parser.add_argument("-i", "--interactive", action="store_true", help="Mode interaktif (tetap stay di sesi yang sama)")
    parser.add_argument("--ipc", dest="ipc_mode", action="store_true", help="Mode IPC JSON (stdin/stdout) untuk integrasi desktop app")
    parser.add_argument("-l", "--list", action="store_true", help="Lihat daftar riwayat sesi sebelumnya")
    parser.add_argument("--headless", action="store_true", help="Jalankan browser di background tanpa GUI")
    parser.add_argument("--profile", type=str, default=None, help="Path kustom ke profil Firefox")
    parser.add_argument("--timeout", type=int, default=40, help="Batas waktu tunggu selector (detik)")

    args = parser.parse_args()

    if args.list:
        list_sessions(profile_dir=args.profile)
        return

    # Flatten file list jika ada comma separated
    file_list = []
    if args.files:
        for f in args.files:
            for item in f.split(","):
                if item.strip():
                    file_list.append(item.strip())

    thread_target = args.thread
    msg = args.opt_message
    is_interactive = args.interactive

    # Parse positional inputs
    if args.inputs:
        first = args.inputs[0]
        if is_thread_identifier(first):
            thread_target = first
            if len(args.inputs) > 1:
                msg = " ".join(args.inputs[1:])
            elif not args.view:
                is_interactive = True
        else:
            if not msg:
                msg = " ".join(args.inputs)

    if not msg and not is_interactive and not args.view and not args.ipc_mode:
        if file_list:
            msg = "Analisis file ini."
        else:
            msg = "hello world"

    run_chat(
        message=msg,
        files=file_list if file_list else None,
        headless=args.headless,
        profile_dir=args.profile,
        timeout=args.timeout,
        continue_session=args.continue_session,
        thread=thread_target,
        interactive=is_interactive,
        view_only=args.view,
        ipc_mode=args.ipc_mode,
    )


if __name__ == "__main__":
    main()
