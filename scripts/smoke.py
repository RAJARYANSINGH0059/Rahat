"""Post-deploy smoke test: python scripts/smoke.py https://your-app.vercel.app   (exit 0 = healthy)"""
import json, sys, urllib.request

base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
ok = True

def call(path, body=None):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.read().decode(), dict(r.headers)

def check(name, cond, detail=""):
    global ok
    ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))

try:
    s, t, h = call("/"); check("dashboard loads", s == 200 and "SYNTHETIC DATA" in t)
    check("security headers", "content-security-policy" in {k.lower() for k in h})
    s, t, _ = call("/health"); d = json.loads(t); check("health", d["ok"] and d["synthetic_data"], f"secret_configured={d['secret_configured']}")
    s, t, _ = call("/detect", dict(drop=.75, offline=.5, local=.75, surge=.15, alert=1, offline_paying=0, persist=.3)); check("detect flags calamity-like day", json.loads(t)["flagged"])
    s, t, _ = call("/detect", dict(drop=0, offline=0, local=0)); check("detect ignores normal day", not json.loads(t)["flagged"])
    s, t, _ = call("/plan", dict(declared=True, borrowers=[dict(merchant_id="smoke", days_past_due=2)])); check("plan", len(json.loads(t)["actions"]) >= 3)
    s, t, _ = call("/merchant/offer", dict(merchant_id="smoke")); tok = json.loads(t)["case_token"]
    s, t, _ = call("/merchant/reply", dict(case_token=tok, text="haan ठीक है")); check("consent loop", json.loads(t)["state"] == "consented")
except Exception as e:
    check("no exception", False, repr(e))
print("\nSMOKE OK" if ok else "\nSMOKE FAILED"); sys.exit(0 if ok else 1)
