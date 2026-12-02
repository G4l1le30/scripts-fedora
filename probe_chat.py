import json, sys, time
sys.path.insert(0, "/Users/mac/scripts")
from perplexity_chat import extract_firefox_session
from playwright.sync_api import sync_playwright

PROFILE = "/Users/mac/Library/Application Support/Firefox/Profiles/47cpy2zp.default-release"
TARGETS = [
    ("deepseek", "https://chat.deepseek.com/"),
    ("chatgpt", "https://chatgpt.com/"),
    ("perplexity", "https://www.perplexity.ai/"),
]

cookies, ls_items = extract_firefox_session(PROFILE)
hosts = {}
for c in cookies:
    hosts[c["domain"].lstrip(".")] = hosts.get(c["domain"].lstrip("."), 0) + 1
print("cookies per domain:", json.dumps(hosts, indent=0)[:600])

with sync_playwright() as p:
    b = p.firefox.launch(headless=True)
    for name, url in TARGETS:
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        ctx.add_cookies(cookies)
        if ls_items:
            ctx.add_init_script("const items=%s;for(const[k,v]of Object.entries(items)){try{window.localStorage.setItem(k,v)}catch(e){}}" % json.dumps(ls_items))
        pg = ctx.new_page()
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=60000)
            time.sleep(8)
            title = pg.title()
            body = pg.inner_text("body")[:300].replace("\n", " | ")
            inputs = pg.evaluate("""() => ['textarea','[contenteditable=true]','input[type=text]'].map(sel =>
                [...document.querySelectorAll(sel)].slice(0,4).map(e => sel + '#' + (e.id||'') + '.' + (e.className||'').toString().slice(0,40) + ' ph=' + (e.placeholder||e.getAttribute('data-placeholder')||''))).flat().slice(0,8)""")
            print(f"\n=== {name} ===")
            print("title:", title)
            print("body:", body)
            print("inputs:", json.dumps(inputs, indent=1)[:900])
            print("login terlihat:", any(w in body.lower() for w in ["log in", "sign in", "login", "masuk"]))
        except Exception as e:
            print(f"\n=== {name} GAGAL: {e}")
        ctx.close()
    b.close()
