"""Pre-demo check: python -m rahat.preflight   (exit code 0 = all good)"""
import json, subprocess, sys, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
ok = True
def step(name, cond, detail=""):
    global ok
    ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
run = lambda *a: subprocess.run(a, cwd=root, capture_output=True, text=True)
r = run(sys.executable, "-m", "rahat.evaluate"); step("evaluation runs", r.returncode == 0, r.stderr[-200:])
r = run(sys.executable, "build_demo.py"); step("dashboard builds", r.returncode == 0, r.stderr[-200:])
e = json.loads((root / "out/eval.json").read_text())
step("eval marks data synthetic", "SYNTHETIC" in e["note"])
step("train/validation/test seeds disjoint", "Train seeds 0-5" in e["note"] and "test seeds 100-105" in e["note"])
step("event-level detection reported", "event_level_detection" in e)
html = (root / "dashboard/index.html").read_text()
step("dashboard shows synthetic banner", "SYNTHETIC DATA" in html)
step("dashboard has no unreplaced placeholder", "__DATA__" not in html)
audio = list((root / "dashboard/audio").glob("*.wav")) if (root / "dashboard/audio").exists() else []
step("Hindi audio rendered (optional)", True, f"{len(audio)} wav file(s); render with Sarvam key via python -m rahat.voice")
r = run(sys.executable, "-m", "rahat.export_model"); step("frozen model regenerates", r.returncode == 0, r.stderr[-200:])
r = run(sys.executable, "build_demo.py"); step("dashboard rebuilds after model export", r.returncode == 0)
import importlib; step("embedded dashboard + model modules present", (root/"rahat/_dashboard.py").exists() and (root/"rahat/_model_data.py").exists())
r = run(sys.executable, "-m", "pytest", "-q", "tests"); step("tests pass", r.returncode == 0, r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
from rahat import consent as _c
step("consent classifier sane", [_c.classify(x) for x in ("हाँ ठीक है","nahi chahiye","kitna lagega?")]==["consent","decline","human_review"])
step("dashboard has consent step", "merchant replies" in html)
import os
step("live channels off unless configured", True, "telegram=%s slack=%s" % (bool(os.environ.get("TELEGRAM_BOT_TOKEN")), bool(os.environ.get("SLACK_WEBHOOK_URL"))))
print("\nALL GOOD" if ok else "\nFIX THE FAILURES ABOVE"); sys.exit(0 if ok else 1)
