import sys, json, time, re
sys.path.insert(0, "/Users/mac/scripts")
from perplexity_chat import find_firefox_profile, extract_firefox_session
from playwright.sync_api import sync_playwright

url = sys.argv[1]
profile = find_firefox_profile()
cookies, ls_items = extract_firefox_session(profile)

with sync_playwright() as p:
    b = p.firefox.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 1200})
    ctx.add_cookies(cookies)
    if ls_items:
        ctx.add_init_script("const items=%s;for(const[k,v]of Object.entries(items)){try{window.localStorage.setItem(k,v)}catch(e){}}" % json.dumps(ls_items))
    pg = ctx.new_page()
    pg.goto(url, wait_until="domcontentloaded", timeout=90000)
    time.sleep(25)
    html = pg.content()
    open("/Users/mac/scripts/pplx_page.html","w").write(html)
    # cari potongan teks panjang yang khas jawaban
    hits = re.findall(r'"text":"([^"]{400,4000})"', html)
    print("html:", len(html), "kandidat:", len(hits))
    with open("/Users/mac/scripts/pplx_dump_out.txt","w") as f:
        for h in hits[:20]:
            f.write(h.replace("\\n","\n") + "\n\n-----\n\n")
    b.close()
