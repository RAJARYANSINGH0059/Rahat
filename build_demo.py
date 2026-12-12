"""Build the dashboard data (out/demo.json) and inject it into dashboard/index.html.
SYNTHETIC DATA ONLY. Run:  python build_demo.py
"""
import json
import numpy as np
from datetime import date
from rahat.simulate import simulate
from rahat.detector import build_xy, cluster_features, expected, ShockModel
from rahat.evaluate import train
from rahat.policy import LenderPolicy, Borrower, plan, approve, release, windows

model = train()
sim = simulate(seed=100, hard=0.08, n_events=60)
X, y, idx = build_xy(sim)
p = model.proba(X)
events = [e for e in sim["events"] if e["kind"] == "cyclone"] or [e for e in sim["events"] if e["kind"] == "flood"]
ev = events[0]
c, s = ev["cluster"], ev["start"]
d0 = s
feat = cluster_features(sim, d0)[c]
lookup = {k: i for i, k in enumerate(idx)}
prob = float(p[lookup[(c, d0)]])
why = model.explain(feat)

# 1 merchant story: pick an offline merchant in the cluster on event day
off_m = np.where(sim["off"][c, :, d0])[0]
m = int(off_m[0]) if len(off_m) else 0
days = list(range(max(30, s - 21), min(sim["txn"].shape[2], s + 14)))
series = [dict(day=int(d), actual=int(sim["txn"][c, m, d]), expected=round(float(expected(sim["txn"], d)[c, m]), 1),
               offline=bool(sim["off"][c, m, d])) for d in days]
cluster_series = [dict(day=int(d), drop=round(float(cluster_features(sim, d)[c, 0]), 3),
                       offline=round(float(cluster_features(sim, d)[c, 1]), 3),
                       prob=round(float(p[lookup[(c, d)]]), 3)) for d in days if (c, d) in lookup]
# all clusters on event day for the map
grid = [dict(cluster=int(k), prob=round(float(p[lookup[(k, d0)]]), 3),
             truth=sim["kinds"][sim["label"][k, d0]] if sim["label"][k, d0] >= 0 else "normal") for k in range(sim["txn"].shape[0])]

# lender borrowers (synthetic DPD)
rng = np.random.default_rng(5)
borrowers = [Borrower(f"M{c:02d}-{i:03d}", f"Cluster {c:02d}", int(rng.choice([0, 0, 3, 8, 15, 28, 40, 62], p=[.4, .15, .1, .1, .08, .07, .06, .04])),
                      outstanding=float(rng.integers(20, 150) * 1000)) for i in range(40)]
policy = LenderPolicy()
early = plan(borrowers, policy, declared=False)
declared = plan(borrowers, policy, declared=True)
def summarise(acts):
    out = {}
    for a in acts:
        out[a.kind] = out.get(a.kind, 0) + 1
    return out
# approval demo
act = [a for a in declared if a.money_move][0]
approve(act, "credit_manager:asha", policy, when="Day 2")
release(act)
win = windows(date(2026, 12, 9))

ev_json = json.load(open("out/eval.json"))
data = dict(
    synthetic=True, event=ev, cluster=c, merchant=m, day=int(d0), probability=round(prob, 3), explanation=why,
    features=dict(zip(["drop", "offline", "local", "surge", "alert", "offline_paying", "persist"], [round(float(v), 3) for v in feat])),
    series=series, cluster_series=cluster_series, grid=grid,
    eligible=sum(1 for b in borrowers if b.days_past_due <= 30), total=len(borrowers),
    early=summarise(early), declared=summarise(declared),
    approved=dict(merchant=act.merchant_id, kind=act.kind, approver=act.approver, status=act.status),
    windows=dict(declaration="2026-12-09", invoke_by=str(win["invoke_by"]), implement_by=str(win["implement_by"])),
    eval=ev_json,
)
json.dump(data, open("out/demo.json", "w"), indent=1, default=str)
html = open("dashboard/template.html").read().replace("__DATA__", json.dumps(data, default=str))
open("dashboard/index.html", "w").write(html)
print("ok", ev["kind"], "cluster", c, "start", s, "prob", prob, "why", why)
