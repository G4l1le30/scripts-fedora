import sys, json
sys.path.insert(0, "/Users/mac/scripts")
from perplexity_chat import find_firefox_profile, extract_firefox_session
import urllib.request

uuid = "f5fe4d58-8505-4d84-8dee-08853d07b82b"
profile = "/Users/mac/Library/Application Support/Firefox/Profiles/47cpy2zp.default-release"
cookies, ls = extract_firefox_session(profile)
hdr = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

for path in [f"https://www.perplexity.ai/rest/thread/{uuid}?with_parent_info=true&with_schematized_response=true",
             f"https://www.perplexity.ai/rest/thread/{uuid}"]:
    req = urllib.request.Request(path, headers={
        "Cookie": hdr,
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:131.0) Gecko/20100101 Firefox/131.0",
        "Accept": "application/json",
        "Referer": f"https://www.perplexity.ai/session/{uuid}",
    })
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            data = r.read().decode("utf-8", "ignore")
        open("/Users/mac/scripts/pplx_api.json", "w").write(data)
        print(path, "OK", len(data))
        break
    except Exception as e:
        print(path, "GAGAL", e)
