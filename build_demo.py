"""Build dashboard data (out/demo.json) and inject it into dashboard/index.html. SYNTHETIC DATA ONLY.
Run:  python build_demo.py     (needs out/eval.json from `python -m rahat.evaluate`)
"""
import json, os
import numpy as np
from datetime import date
from rahat.simulate import simulate
from rahat.detector import build_xy, cluster_features, expected
from rahat.evaluate import train
from rahat import outcomes as oc, voice, consent
from rahat.policy import LenderPolicy, Borrower, plan, plan_recovery, approve, release, windows

model = train()
sim = simulate(seed=100, hard=0.08, n_events=60)
X, y, idx = build_xy(sim)
p = model.proba(X)
lookup = {k: i for i, k in enumerate(idx)}
ratio = oc.ratio_matrix(sim)
D = sim["txn"].shape[2]


def pick(kinds):
    for e in sim["events"]:
        if e["kind"] in kinds and e["start"] + e["dur"] + 8 < D and e["start"] > 35:
            return e


def scenario(e):
    c, s = e["cluster"], e["start"]
    feat = cluster_features(sim, s)[c]
    days = list(range(max(30, s - 14), min(D, s + 16)))
    cs = [dict(day=int(d), drop=round(float(cluster_features(sim, d)[c, 0]), 3), offline=round(float(cluster_features(sim, d)[c, 1]), 3),
               prob=round(float(p[lookup[(c, d)]]), 3), ratio=round(float(ratio[c, d]), 3)) for d in days]
    grid = [dict(cluster=int(k), prob=round(float(p[lookup[(k, s)]]), 3)) for k in range(sim["txn"].shape[0])]
    return dict(kind=e["kind"], cluster=c, day=int(s), dur=e["dur"], probability=round(float(p[lookup[(c, s)]]), 3),
                flagged=bool(p[lookup[(c, s)]] > model.t), threshold=round(float(model.t), 3),
                explanation=model.explain(feat), features=dict(zip(["drop", "offline", "local", "surge", "alert", "offline_paying", "persist"], [round(float(v), 3) for v in feat])),
                cluster_series=cs, grid=grid)


chosen = {k: pick(v) for k, v in dict(calamity=("cyclone", "flood"), festival=("festival",), bandh=("bandh",), outage=("outage",), device_batch=("device_batch",)).items()}
scen = {k: scenario(e) for k, e in chosen.items() if e}
ev = chosen["calamity"]
c, s = ev["cluster"], ev["start"]
rec = oc.recovery_day(ratio[c], s + 1)
off_m = np.where(sim["off"][c, :, s])[0]; m = int(off_m[0]) if len(off_m) else 0
days = list(range(max(30, s - 14), min(D, s + 16)))
series = [dict(day=int(d), actual=int(sim["txn"][c, m, d]), expected=round(float(expected(sim["txn"], d)[c, m]), 1), offline=bool(sim["off"][c, m, d])) for d in days]

rng = np.random.default_rng(5)
borrowers = [Borrower(f"M{c:02d}-{i:03d}", f"Cluster {c:02d}", int(rng.choice([0, 0, 3, 8, 15, 28, 40, 62], p=[.4, .15, .1, .1, .08, .07, .06, .04])), outstanding=float(rng.integers(20, 150) * 1000)) for i in range(40)]
pol = LenderPolicy()
count = lambda acts: {k: sum(1 for a in acts if a.kind == k) for k in sorted({a.kind for a in acts})}
early, decl, restart = plan(borrowers, pol, False), plan(borrowers, pol, True), plan_recovery(borrowers, pol)
act = [a for a in decl if a.money_move][0]
approve(act, "credit_manager:asha", pol, when="Day 2"); release(act)
win = windows(date(2026, 12, 9))

audio = {}
for name, langs in voice.MESSAGES.items():
    for lang, text in langs.items():
        pth = voice.cache_path(text, lang)
        audio[f"{name}:{lang}"] = f"audio/{pth.name}" if pth.exists() else None

data = dict(synthetic=True, scenarios=scen, merchant=m, cluster=c, day=int(s), recovery_day=rec, series=series,
            eligible=sum(1 for b in borrowers if b.days_past_due <= 30), total=len(borrowers),
            early=count(early), declared=count(decl), restart=count(restart),
            approved=dict(merchant=act.merchant_id, kind=act.kind, approver=act.approver, status=act.status),
            windows=dict(declaration="2026-12-09", invoke_by=str(win["invoke_by"]), implement_by=str(win["implement_by"])),
            audio=audio, consent_lists=dict(consent=consent.CONSENT, decline=consent.DECLINE, unsure=consent.UNSURE, neg=consent.NEG_OVERRIDE), messages=voice.MESSAGES, eval=json.load(open("out/eval.json")))
json.dump(data, open("out/demo.json", "w"), indent=1, default=str)
open("dashboard/index.html", "w").write(open("dashboard/template.html").read().replace("__DATA__", json.dumps(data, default=str)))
print("ok scenarios:", {k: (v["kind"], v["probability"], v["flagged"]) for k, v in scen.items()}, "recovery_day", rec, "event day", s)
