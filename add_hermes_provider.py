import json, shutil, pathlib

base = pathlib.Path("/Users/mac/Documents/github/Jarvis-MK37/config/api_keys.json")
bak = base.with_suffix(".json.bak-20261118")
shutil.copy2(base, bak)

d = json.loads(base.read_text())
creds = d.setdefault("providers", {}).setdefault("creds", {})

entry = {
    "base_url": "http://100.80.142.27:8643/v1",
    "model": "hermes-agent",
    "max_tools": "",
    "max_tool_chars": "",
    "catalog": "custom",
    "api_key": "",
    "vision": "",
}
creds["openai_compat@hermes"] = entry

base.write_text(json.dumps(d, indent=2, ensure_ascii=False))
print("backup :", bak.name)
print("entri  :", json.dumps(creds["openai_compat@hermes"], indent=1))
print("semua provider keys:", list(creds.keys()))
