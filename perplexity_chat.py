#!/usr/bin/env python3
import argparse
import glob
import json
import os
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


HISTORY_FILE = os.path.expanduser("~/.perplexity_history.json")


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_thread_url": None, "sessions": []}


def save_session_to_history(thread_url: str, prompt: str = ""):
    if not thread_url or "/search/" not in thread_url:
        return

    history = load_history()
    history["last_thread_url"] = thread_url

    thread_id = thread_url.rstrip("/").split("/")[-1]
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


def list_sessions():
    history = load_history()
    sessions = history.get("sessions", [])
    print("\n" + "=" * 65)
    print("RIWAYAT SESI PERPLEXITY (Tersimpan di CLI)")
    print("=" * 65)
    if not sessions:
        print("Belum ada riwayat sesi yang tersimpan.")
    else:
        for idx, s in enumerate(sessions[:15], 1):
            is_last = " ⭐ (Sesi Terakhir)" if s.get("url") == history.get("last_thread_url") else ""
            date_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(s.get("updated_at", time.time())))
            print(f"[{idx}] {s.get('title')}{is_last}")
            print(f"    ID   : {s.get('id')}")
            print(f"    URL  : {s.get('url')}")
            print(f"    Waktu: {date_str}")
            print("-" * 65)
    print("\nTip:")
    print("  • Lanjutkan sesi terakhir : ./perplexity_chat.py -c \"pesan lanjutan\"")
    print("  • Buka sesi tertentu      : ./perplexity_chat.py -t <id_atau_url> \"pesan lanjutan\"")
    print("  • Mode interaktif         : ./perplexity_chat.py -i (atau -i -c)")
    print()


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


def extract_firefox_session(profile_dir):
    temp_dir = tempfile.mkdtemp(prefix="pplx_session_")
    cookies = []
    local_storage = {}

    try:
        # 1. Extract Cookies
        cookie_db = os.path.join(profile_dir, "cookies.sqlite")
        if os.path.exists(cookie_db):
            temp_cookie_db = os.path.join(temp_dir, "cookies.sqlite")
            shutil.copy2(cookie_db, temp_cookie_db)

            conn = sqlite3.connect(temp_cookie_db)
            cur = conn.cursor()
            cur.execute("""
                SELECT name, value, host, path, expiry, isSecure, isHttpOnly, sameSite
                FROM moz_cookies
                WHERE host LIKE '%perplexity.ai%'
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
        ls_db = os.path.join(profile_dir, "storage/default/https+++www.perplexity.ai/ls/data.sqlite")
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


def send_message_in_page(page, message: str, files: list = None, timeout: int = 30) -> str:
    # 1. Lampirkan file jika ada
    if files:
        valid_files = []
        for f in files:
            expanded = os.path.abspath(os.path.expanduser(f))
            if os.path.exists(expanded):
                valid_files.append(expanded)
            else:
                print(f"[!] Warning: File tidak ditemukan: {f}")

        if valid_files:
            try:
                print(f"[*] Melampirkan {len(valid_files)} file: {', '.join(os.path.basename(f) for f in valid_files)} ...")
                file_input = page.locator("input[type='file']").first
                file_input.set_input_files(valid_files)
                # Berikan jeda sejenak agar chip file selesai di-upload/render
                time.sleep(2.5)
            except Exception as e:
                print(f"[!] Gagal melampirkan file: {e}")

    input_selector = "#ask-input, [contenteditable='true'], textarea[placeholder*='Ask'], textarea[placeholder*='follow-up']"
    box = page.wait_for_selector(input_selector, timeout=timeout * 1000)

    initial_prose_count = len(page.query_selector_all(".prose"))

    print(f"[*] Mengirim pesan: '{message}' ...")
    box.click()
    box.fill(message)
    time.sleep(0.5)
    box.press("Enter")

    print("[*] Menunggu respons dari Perplexity...")

    # Jika navigasi URL terjadi (misal dari / ke /search/<id>)
    try:
        page.wait_for_url(lambda u: "/search/" in u, timeout=12000)
    except Exception:
        pass

    # Tunggu respons elemen .prose bertambah
    start_wait = time.time()
    while time.time() - start_wait < timeout:
        current_prose = page.query_selector_all(".prose")
        if len(current_prose) > initial_prose_count:
            break
        time.sleep(0.5)

    # Tunggu hingga proses streaming jawaban selesai
    last_len = 0
    stable_count = 0
    final_text = ""
    for _ in range(40):
        time.sleep(1)
        prose_list = page.query_selector_all(".prose")
        if prose_list:
            current_text = prose_list[-1].inner_text()
            if len(current_text) == last_len and len(current_text) > 0:
                stable_count += 1
                if stable_count >= 2:
                    final_text = current_text
                    break
            else:
                stable_count = 0
                last_len = len(current_text)
                final_text = current_text

    return final_text


def view_existing_chat(page):
    """Lihat isi chat yang sudah ada di halaman."""
    try:
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_selector(".prose", timeout=12000)
    except Exception:
        pass

    # Ambil pasangan pertanyaan dan jawaban
    turns = page.evaluate("""() => {
        const results = [];
        const proseList = Array.from(document.querySelectorAll('.prose'));
        const userBubbles = Array.from(document.querySelectorAll('span[class*="whitespace-pre-line"], div[class*="whitespace-pre-line"]'))
            .map(e => e.innerText.trim())
            .filter(t => t.length > 0 && !t.startsWith('Researched') && !t.includes('sources'));

        for (let i = 0; i < proseList.length; i++) {
            results.push({
                user: userBubbles[i] || (i === 0 ? document.title.replace(' - Perplexity', '').trim() : null),
                assistant: proseList[i].innerText.trim()
            });
        }
        return results;
    }""")

    if not turns:
        # Fallback jika selector khusus tidak cocok
        elements = page.query_selector_all('.prose, [class*="message"]')
        found_any = False
        for el in elements:
            txt = el.inner_text().strip()
            if txt:
                print(txt)
                found_any = True
        if not found_any:
            print("[!] Tidak ada pesan sebelumnya yang ditemukan di halaman ini.")
        return

    print("\n" + "=" * 65)
    print("RIWAYAT PERCAKAPAN DI THREAD INI:")
    print("=" * 65)
    for idx, t in enumerate(turns, 1):
        if t.get("user"):
            print(f"\n💬 [Kamu - Turn {idx}]:")
            print(t["user"])
        print(f"\n🤖 [Perplexity - Turn {idx}]:")
        print(t["assistant"])
        print("-" * 65)
    print()


def run_chat(
    message: str = None,
    files: list = None,
    headless: bool = False,
    profile_dir: str = None,
    timeout: int = 30,
    continue_session: bool = False,
    thread: str = None,
    interactive: bool = False,
    view_only: bool = False,
):

    if not profile_dir:
        profile_dir = find_firefox_profile()

    if not profile_dir or not os.path.exists(profile_dir):
        print("Error: Profil Firefox tidak ditemukan.")
        sys.exit(1)

    # Tentukan URL target (lanjutkan sesi sebelumnya atau mulai baru)
    target_url = "https://www.perplexity.ai"
    history = load_history()

    if thread:
        if thread.startswith("http://") or thread.startswith("https://"):
            target_url = thread
        else:
            target_url = f"https://www.perplexity.ai/search/{thread}"
        print(f"[*] Melanjutkan sesi thread: {target_url}")
    elif continue_session:
        last_url = history.get("last_thread_url")
        if last_url:
            target_url = last_url
            print(f"[*] Melanjutkan sesi terakhir: {target_url}")
        else:
            print("[!] Belum ada sesi sebelumnya yang tersimpan. Memulai percakapan baru...")

    print(f"[*] Menggunakan profil Firefox: {profile_dir}")
    cookies, ls_items = extract_firefox_session(profile_dir)
    print(f"[*] Berhasil memuat {len(cookies)} cookies & {len(ls_items)} data local storage.")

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
        print(f"[*] Membuka {target_url} ...")
        page.goto(target_url, wait_until="domcontentloaded")

        # Jika hanya ingin melihat percakapan sebelumnya
        if view_only:
            view_existing_chat(page)
            browser.close()
            return

        # Jika ada pesan di CLI arguments, kirimkan dulu (beserta file jika ada)
        if message:
            ans = send_message_in_page(page, message, files=files, timeout=timeout)
            print(f"[✓] Thread aktif: {page.url}")
            save_session_to_history(page.url, message)

            print("\n" + "=" * 50)
            print("JAWABAN PERPLEXITY:")
            print("=" * 50)
            print(ans if ans else "(Jawaban tidak terbaca)")
            print("=" * 50 + "\n")

        # Jika masuk mode interaktif (stay in session)
        if interactive:
            # Jika melanjutkan thread yang sudah ada, tampilkan riwayat sebelumnya
            if "/search/" in target_url:
                view_existing_chat(page)

            print("[+] Masuk ke Mode Interaktif (Stay in session).")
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
                # Cek jika pengguna mengetik perintah /file atau /upload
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
                print("JAWABAN PERPLEXITY:")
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
    if "perplexity.ai/search/" in val:
        return True
    import re
    if re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", val):
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description="Kirim chat ke Perplexity menggunakan sesi Firefox Anda.")
    parser.add_argument("inputs", nargs="*", default=[], help="Pesan chat, atau [URL/ID thread] diikuti [pesan opsional]")
    parser.add_argument("-m", "--message", dest="opt_message", type=str, default=None, help="Pesan yang ingin dikirim via flag")
    parser.add_argument("-f", "--file", dest="files", action="append", help="File yang ingin dilampirkan (bisa dipanggil berkali-kali: -f file1 -f file2)")
    parser.add_argument("-c", "--continue", dest="continue_session", action="store_true", help="Lanjutkan sesi/chat Perplexity terakhir")
    parser.add_argument("-t", "--thread", type=str, default=None, help="ID atau URL thread sesi yang ingin dilanjutkan")
    parser.add_argument("-v", "--view", action="store_true", help="Lihat riwayat percakapan sebelumnya di thread tanpa mengirim pesan baru")
    parser.add_argument("-i", "--interactive", action="store_true", help="Mode interaktif (tetap stay di sesi yang sama)")
    parser.add_argument("-l", "--list", action="store_true", help="Lihat daftar riwayat sesi sebelumnya")
    parser.add_argument("--headless", action="store_true", help="Jalankan browser di background tanpa GUI")
    parser.add_argument("--profile", type=str, default=None, help="Path kustom ke profil Firefox")
    parser.add_argument("--timeout", type=int, default=30, help="Batas waktu tunggu selector (detik)")

    args = parser.parse_args()

    if args.list:
        list_sessions()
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
                # Jika hanya memberikan URL tanpa pesan dan bukan view-only, masuk ke interactive mode secara default
                is_interactive = True
        else:
            if not msg:
                msg = " ".join(args.inputs)

    if not msg and not is_interactive and not args.view:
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
    )


if __name__ == "__main__":
    main()


