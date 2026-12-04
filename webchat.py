#!/usr/bin/env python3
"""webchat.py - kirim pesan ke chat web (Perplexity, DeepSeek, ChatGPT) lewat sesi Firefox.

Satu peluncuran browser untuk semua situs sekaligus, supaya hemat CPU dan tidak
memicu Gatekeeper berulang kali.

Contoh:
  ./webchat.py --batch perplexity,deepseek,chatgpt --probe --headless
  ./webchat.py --site perplexity --headless "jelaskan X"
  ./webchat.py --site perplexity --last "lanjutkan"      # sesi terakhir situs itu
  ./webchat.py --url https://chat.deepseek.com/a/chat/s/ID "lanjut"  # sesi tertentu
  ./webchat.py --sessions                                # daftar sesi tersimpan
  ./webchat.py --site chatgpt -f laporan.pdf "ringkas file ini"  # lampirkan file
  ./webchat.py --site perplexity --last --read           # baca isi percakapan
"""
import argparse, json, os, shutil, sqlite3, sys, tempfile, time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

PROFILE = "/Users/mac/Library/Application Support/Firefox/Profiles/47cpy2zp.default-release"
SESSIONS = os.path.expanduser("~/.webchat_sessions.json")

SITES = {
    "perplexity": {
        "url": "https://www.perplexity.ai/",
        "input": ["div[contenteditable=true]", "textarea"],
        "answer": ["div.prose", "div[class*=prose]"],
        "user": ["div[data-message-bubble]"],
        "logged_out": ["Sign up", "Log in"],
        "cookie_hosts": ["perplexity.ai"],
        "ls_origins": ["https+++www.perplexity.ai"],
    },
    "deepseek": {
        "url": "https://chat.deepseek.com/",
        "input": ["textarea#chat-input", "textarea", "div[contenteditable=true]"],
        "answer": ["div.ds-markdown", "div[class*=markdown]"],
        "user": ["div.ds-message:not(:has(.ds-markdown))"],
        "logged_out": ["Log in with Google", "Sign up"],
        "cookie_hosts": ["deepseek.com"],
        "ls_origins": ["https+++chat.deepseek.com"],  # login = userToken di localStorage
    },
    "chatgpt": {
        "url": "https://chatgpt.com/",
        # textarea#pending-home-input cuma placeholder sebelum editor ProseMirror dimuat
        "input": ["div.ProseMirror", "#prompt-textarea"],
        "ready": "div.ProseMirror",
        "answer": ["div[data-markdown-text-style=assistant-message]",
                   "div[data-message-author-role=assistant]"],
        "user": ["div[data-user-message-bubble]", "div[data-message-author-role=user]"],
        "logged_out": ["Log in", "Sign up for free"],
        "cookie_hosts": ["chatgpt.com", "openai.com"],
        "ls_origins": ["https+++chatgpt.com"],
    },
}


def _copy_db(src, tmp, name):
    dst = os.path.join(tmp, name)
    shutil.copy2(src, dst)
    for ext in ("-wal", "-shm"):  # data terbaru bisa masih di WAL saat Firefox terbuka
        if os.path.exists(src + ext):
            shutil.copy2(src + ext, dst + ext)
    return dst


def extract_session(profile, site):
    """Ambil cookies + localStorage satu situs dari profil Firefox.
    Cookie dari profil biasa didahulukan; cookie dari container tab hanya mengisi yang kurang."""
    tmp = tempfile.mkdtemp(prefix="webchat_")
    cookies, ls = {}, {}
    try:
        db = _copy_db(os.path.join(profile, "cookies.sqlite"), tmp, "cookies.sqlite")
        conn = sqlite3.connect(db)
        where = " OR ".join("host LIKE ?" for _ in site["cookie_hosts"])
        rows = conn.execute(
            "SELECT name, value, host, path, expiry, isSecure, isHttpOnly, sameSite, originAttributes "
            "FROM moz_cookies WHERE " + where + " ORDER BY (originAttributes != '')",
            ["%" + h for h in site["cookie_hosts"]]).fetchall()
        conn.close()
        for name, value, host, path, expiry, sec, http, same, _origin in rows:
            key = (name, host, path)
            if key in cookies:
                continue
            c = {"name": name, "value": value, "domain": host, "path": path,
                 "secure": bool(sec), "httpOnly": bool(http),
                 "sameSite": {1: "Lax", 2: "Strict"}.get(same, "None" if sec else "Lax")}
            if expiry:
                c["expires"] = expiry / 1000.0 if expiry > 1e11 else float(expiry)
            cookies[key] = c
        for origin in site["ls_origins"]:
            src = os.path.join(profile, "storage/default", origin, "ls/data.sqlite")
            if not os.path.exists(src):
                continue
            conn = sqlite3.connect(_copy_db(src, tmp, origin + ".sqlite"))
            for k, v, comp in conn.execute("SELECT key, value, compression_type FROM data"):
                if comp != 0:
                    continue  # terkompresi snappy, lewati
                for enc in ("utf-8", "utf-16"):
                    try:
                        ls[k] = v.decode(enc); break
                    except (UnicodeDecodeError, AttributeError):
                        continue
            conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return list(cookies.values()), ls


def wait_ready(page, site, need_answer=False, timeout=25):
    """Tunggu sampai halaman benar-benar siap, bukan sekadar sleep tetap."""
    sel = ", ".join(site["answer"]) if need_answer else site.get("ready") or ", ".join(site["input"])
    try:
        page.wait_for_selector(sel, timeout=timeout * 1000)
    except Exception:
        pass
    time.sleep(2)  # beri waktu render selesai


def load_sessions():
    try:
        with open(SESSIONS) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_session(name, url):
    data = load_sessions()
    hist = [u for u in data.get(name, []) if u != url]
    data[name] = [url] + hist[:19]  # simpan 20 terakhir, terbaru di depan
    with open(SESSIONS, "w") as f:
        json.dump(data, f, indent=2)


def site_from_url(url):
    host = urlparse(url).hostname or ""
    for nm, site in SITES.items():
        if urlparse(site["url"]).hostname.removeprefix("www.") in host:
            return nm
    return None


def answer_blocks(page, site):
    for a in site["answer"]:
        blocks = page.query_selector_all(a)
        if blocks:
            return blocks
    return []


READ_JS = """([userSels, ansSels]) => {
  const first = sels => { for (const s of sels) { const n = [...document.querySelectorAll(s)];
    if (n.length) return n; } return []; };
  const items = first(userSels).map(e => ['user', e]).concat(first(ansSels).map(e => ['ai', e]));
  items.sort((a, b) => a[1].compareDocumentPosition(b[1]) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
  return items.map(([r, e]) => [r, e.innerText.trim()]);
}"""


def read_chat(page, name, site):
    msgs = page.evaluate(READ_JS, [site.get("user", []), site["answer"]])
    if not msgs:
        return "(tidak ada pesan terbaca)"
    out = []
    for role, txt in msgs:
        out.append(("### Kamu" if role == "user" else "### " + name) + "\n" + txt)
    if not site.get("user"):
        out.append("(catatan: pesan pengguna tidak terbaca untuk situs ini, hanya jawaban)")
    return "\n\n".join(out)


def pick(page, selectors):
    for sel in selectors:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                return el, sel
        except Exception:
            continue
    return None, None


def probe(page, site):
    body = page.inner_text("body")[:4000].lower()
    hits = [w for w in site["logged_out"] if w.lower() in body]
    _, sel = pick(page, site["input"])
    return {"login_wall": hits, "input_found": sel}


FILE_INPUT_JS = """() => {
  const ins = [...document.querySelectorAll('input[type=file]')];
  // utamakan input tanpa filter accept (ChatGPT punya beberapa: gambar saja vs semua file)
  const i = ins.findIndex(e => !e.accept) >= 0 ? ins.findIndex(e => !e.accept)
          : ins.findIndex(e => e.multiple) >= 0 ? ins.findIndex(e => e.multiple) : 0;
  return ins.length ? i : -1;
}"""


def attach(page, files):
    idx = page.evaluate(FILE_INPUT_JS)
    if idx < 0:
        raise RuntimeError("tombol lampiran tidak ditemukan di halaman ini")
    inp = page.locator("input[type=file]").nth(idx)
    if len(files) > 1 and not inp.evaluate("e => e.multiple"):
        raise RuntimeError("situs ini hanya menerima satu file per pesan")
    inp.set_input_files(files)
    # tunggu sampai nama file tampil sebagai lampiran
    for f in files:
        name = os.path.basename(f)
        try:
            page.get_by_text(name[:40], exact=False).first.wait_for(timeout=30000)
        except Exception:
            pass


def input_text(el):
    return el.evaluate("e => (e.value !== undefined ? e.value : e.innerText) || ''").strip()


def send(page, site, message, timeout=90, files=None):
    el, _ = pick(page, site["input"])
    if not el:
        raise RuntimeError("kolom input tidak ditemukan, kemungkinan belum login")
    # di sesi lanjutan jawaban lama sudah ada; tunggu blok baru, jangan baca yang lama
    before = answer_blocks(page, site)
    n_before = len(before)
    old_last = before[-1].inner_text() if before else ""
    if files:
        # lampirkan dulu: DeepSeek membuat ulang kolom input setelah file dilampirkan
        attach(page, files)
        el, _ = pick(page, site["input"])
    el.click()
    if el.evaluate("e => e.tagName === 'TEXTAREA'"):
        el.fill(message)
    else:
        # insert_text: newline tidak memicu Enter, jadi pesan multi-baris tidak terkirim setengah
        page.keyboard.insert_text(message)
    time.sleep(0.4)
    # situs mengabaikan Enter selama file masih diunggah: ulangi sampai kolom input kosong
    t_end = time.time() + (120 if files else 10)
    while True:
        el, _ = pick(page, site["input"])
        if not el:
            break  # kolom input hilang = halaman sudah pindah ke percakapan
        el.focus()
        page.keyboard.press("Enter")
        time.sleep(2)
        el, _ = pick(page, site["input"])
        if not el or not input_text(el) or time.time() > t_end:
            break
    deadline = time.time() + timeout
    last, stable = "", 0
    while time.time() < deadline:
        time.sleep(2)
        blocks = answer_blocks(page, site)
        txt = blocks[-1].inner_text() if blocks else ""
        if len(blocks) <= n_before and txt == old_last:
            continue  # jawaban baru belum muncul
        if txt and txt == last:
            stable += 1
            if stable >= 2:
                return txt
        else:
            stable = 0
        last = txt
    return last or "(jawaban tidak terbaca)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", choices=list(SITES), default="perplexity")
    ap.add_argument("--batch", help="situs dipisah koma, diproses dalam satu browser")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--last", action="store_true", help="lanjutkan sesi terakhir tiap situs")
    ap.add_argument("--url", help="lanjutkan sesi dari URL percakapan (situs dideteksi otomatis)")
    ap.add_argument("--sessions", action="store_true", help="tampilkan sesi tersimpan")
    ap.add_argument("--read", action="store_true", help="baca isi percakapan (pakai --last atau --url)")
    ap.add_argument("-f", "--file", action="append", default=[],
                    help="lampirkan file (bisa diulang: -f a.pdf -f b.png)")
    ap.add_argument("message", nargs="?", default="", help="pesan; '-' = baca dari stdin")
    a = ap.parse_args()

    if a.message == "-":
        a.message = sys.stdin.read().strip()
    files = [os.path.abspath(os.path.expanduser(f)) for f in a.file]
    missing = [f for f in files if not os.path.isfile(f)]
    if missing:
        print("file tidak ditemukan:", missing); sys.exit(1)

    store = load_sessions()
    if a.sessions:
        for nm, urls in store.items():
            print(nm)
            for u in urls:
                print("  ", u)
        return

    if a.read and not (a.url or a.last):
        print("--read butuh --last atau --url"); sys.exit(1)

    if a.url:
        nm = site_from_url(a.url)
        if not nm:
            print("URL bukan dari situs yang dikenal:", a.url); sys.exit(1)
        names = [nm]
    else:
        names = [n.strip() for n in a.batch.split(",")] if a.batch else [a.site]
    bad = [n for n in names if n not in SITES]
    if bad:
        print("situs tidak dikenal:", bad); sys.exit(1)

    with sync_playwright() as p:
        b = p.firefox.launch(headless=a.headless)
        for nm in names:
            site = SITES[nm]
            cookies, ls = extract_session(PROFILE, site)
            ctx = b.new_context(viewport={"width": 1280, "height": 900})
            ctx.add_cookies(cookies)
            if ls:
                origin = "https://" + urlparse(site["url"]).hostname
                ctx.add_init_script(
                    "if(location.origin===%s){const items=%s;for(const[k,v]of Object.entries(items))"
                    "{try{if(localStorage.getItem(k)===null)localStorage.setItem(k,v)}catch(e){}}}"
                    % (json.dumps(origin), json.dumps(ls))
                )
            pg = ctx.new_page()
            target = site["url"]
            if a.url:
                target = a.url
            elif a.last:
                if store.get(nm):
                    target = store[nm][0]
                else:
                    print(nm, ": belum ada sesi tersimpan, mulai chat baru")
            try:
                pg.goto(target, wait_until="domcontentloaded", timeout=60000)
                wait_ready(pg, site, need_answer=a.read)
                if a.read:
                    if len(names) > 1:
                        print("=====", nm, "=====")
                    print(read_chat(pg, nm, site))
                    print("URL:", pg.url)
                elif a.probe:
                    print(nm, json.dumps(probe(pg, site), ensure_ascii=False))
                else:
                    if not a.message:
                        print("pesan kosong"); sys.exit(1)
                    if len(names) > 1:
                        print("=====", nm, "=====")
                    print(send(pg, site, a.message, a.timeout, files))
                    print("URL:", pg.url)
                    if pg.url.rstrip("/") != site["url"].rstrip("/"):
                        save_session(nm, pg.url)
            except Exception as e:
                print(nm, "GAGAL:", e)
            ctx.close()
        b.close()


if __name__ == "__main__":
    main()
