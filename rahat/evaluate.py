"""Held-out evaluation: learned detector vs fixed rule. Synthetic data only.

Train seeds and test seeds differ, and the test set uses a milder calamity severity
(distribution shift) so the result is not just fitting the generator.
"""
import json
import sys
import numpy as np
from .simulate import simulate
from .detector import build_xy, rule_flag, naive_flag, ShockModel
from . import outcomes as oc

DECLARATION_LAG_DAYS = 7     # ASSUMPTION: days from calamity start to government declaration + lender identification


def prf(y, p):
    tp = int(((y == 1) & (p == 1)).sum()); fp = int(((y == 0) & (p == 1)).sum()); fn = int(((y == 1) & (p == 0)).sum())
    return dict(precision=round(tp / max(tp + fp, 1), 3), recall=round(tp / max(tp + fn, 1), 3), false_alarms=fp, tp=tp, fn=fn)


def train(seeds=range(0, 6)):
    Xs, ys = [], []
    for s in seeds:
        X, y, _ = build_xy(simulate(seed=s, n_events=60))
        Xs.append(X); ys.append(y)
    m = ShockModel().fit(np.vstack(Xs), np.concatenate(ys))
    Xv, yv = [], []
    for s in range(50, 54):                          # VALIDATION seeds (disjoint from train 0-5 and test 100-105)
        X, y, _ = build_xy(simulate(seed=s, hard=0.04, n_events=60))
        Xv.append(X); yv.append(y)
    m.tune_threshold(np.vstack(Xv), np.concatenate(yv))
    return m


def event_detection(model, sim, X, y, idx, kind_filter=("flood", "cyclone")):
    """Event-level: was each real calamity detected, and how many days after its start."""
    p = model.flag(X)
    res = []
    for e in sim["events"]:
        if e["kind"] not in kind_filter:
            continue
        days = [d for (c, d), pp in zip(idx, p) if c == e["cluster"] and e["start"] <= d < e["start"] + e["dur"] and pp]
        res.append(dict(cluster=e["cluster"], start=e["start"], detected=bool(days), delay=(min(days) - e["start"]) if days else None))
    return res


def main(out="out/eval.json"):
    model = train()
    X_all, y_all, per_seed = [], [], []
    for s in range(100, 106):                      # held-out seeds, milder calamities
        sim = simulate(seed=s, hard=0.08, n_events=60)
        X, y, idx = build_xy(sim)
        X_all.append(X); y_all.append(y)
        per_seed.append(dict(seed=s, **{k: v for k, v in prf(y, model.flag(X)).items()}))
    X, y = np.vstack(X_all), np.concatenate(y_all)
    nv, conf = [], {k: dict(learned=0, rule=0, naive=0, days=0) for k in ("festival", "bandh", "outage", "device_batch", "normal")}
    for s_ in range(100, 106):
        sim_ = simulate(seed=s_, hard=0.08, n_events=60)
        _, _, idx_ = build_xy(sim_)
        Xs_, _, _ = build_xy(sim_)
        pl, pr = model.flag(Xs_), rule_flag(Xs_)
        for (c, d), a, b in zip(idx_, pl, pr):
            nvf = int(naive_flag(sim_, d)[c]); nv.append((nvf, int(sim_["label"][c, d] in (0, 1))))
            lab = sim_["label"][c, d]
            if lab in (0, 1): continue
            k = "normal" if lab < 0 else sim_["kinds"][lab]
            conf[k]["learned"] += int(a); conf[k]["rule"] += int(b); conf[k]["naive"] += nvf; conf[k]["days"] += 1
    nvp = np.array([a for a, _ in nv]); nvy = np.array([b for _, b in nv])
    naive = prf(nvy, nvp)
    learned, rule = prf(y, model.flag(X)), prf(y, rule_flag(X))
    # ablation: remove public alert feed
    Xa = X.copy(); Xa[:, 4] = 0
    no_alert = prf(y, model.flag(Xa))
    # event-level detection delay on first held-out seed
    sim = simulate(seed=100, hard=0.08, n_events=60); Xs, ys, idx = build_xy(sim)
    ev = event_detection(model, sim, Xs, ys, idx)
    det = [e for e in ev if e["detected"]]
    n_cd = int((y == 0).sum())
    # ---- outcome metric: contacts avoided vs wrongly paused (synthetic proxy) ----
    res = {"learned": [], "rule": [], "naive": [], "no_rahat_baseline": []}
    evs = {k: dict(n=0, hit=0, delay=[]) for k in ("learned", "rule", "naive")}
    for s_ in range(100, 106):
        sim_ = simulate(seed=s_, hard=0.08, n_events=60)
        Xs_, _, idx_ = build_xy(sim_)
        C, D = sim_["txn"].shape[0], sim_["txn"].shape[2]
        fl = {k: np.zeros((C, D), bool) for k in ("learned", "rule", "naive")}
        pl, pr = model.flag(Xs_), rule_flag(Xs_)
        for (c, d), a, b in zip(idx_, pl, pr):
            fl["learned"][c, d] = bool(a); fl["rule"][c, d] = bool(b)
        for d in range(30, D):
            fl["naive"][:, d] = naive_flag(sim_, d).astype(bool)
        for k in fl:
            res[k].append(oc.measure(sim_, fl[k]))
            for e in sim_["events"]:
                if e["kind"] in ("flood", "cyclone"):
                    days_ = [d for d in range(e["start"], min(e["start"] + e["dur"], D)) if fl[k][e["cluster"], d]]
                    evs[k]["n"] += 1; evs[k]["hit"] += int(bool(days_))
                    if days_: evs[k]["delay"].append(min(days_) - e["start"])
        res["no_rahat_baseline"].append(oc.measure(sim_, np.zeros((C, D), bool)))
    outcome = {k: oc.aggregate(v) for k, v in res.items()}
    event_level = {k: dict(calamity_events=v["n"], detected=v["hit"], detection_rate=round(v["hit"] / max(v["n"], 1), 3),
                           mean_first_detection_delay_days=round(float(np.mean(v["delay"])), 2) if v["delay"] else None) for k, v in evs.items()}
    summary = dict(
        note="SYNTHETIC DATA. Train seeds 0-5; threshold tuned on validation seeds 50-53; test seeds 100-105 with milder calamities.",
        tuned_threshold=round(float(model.t), 3),
        cluster_days=int(len(y)), calamity_cluster_days=int(y.sum()), non_calamity_cluster_days=n_cd,
        learned=learned, rule_on_forecast_residuals=rule, naive_no_forecast_baseline=naive, false_alarms_by_confuser=conf, learned_without_public_alert_feed=no_alert,
        false_alarm_ratio_naive_over_learned=round(naive["false_alarms"] / max(learned["false_alarms"], 1), 2),
        per_seed=per_seed, outcomes_contacts=outcome, event_level_detection=event_level,
        outcomes_note="Synthetic proxy: a merchant is 'contacted' on a day its payments fall below 50% of its own expectation. Pause lasts until payments >= 80% of expectation on 2 consecutive days (14-day cap).",
        events_seed100=dict(calamity_events=len(ev), detected=len(det),
                            mean_delay_days=round(float(np.mean([e["delay"] for e in det])), 2) if det else None),
        assumed_declaration_lag_days=DECLARATION_LAG_DAYS,
        lead_time_days_vs_declaration=(DECLARATION_LAG_DAYS - round(float(np.mean([e["delay"] for e in det])), 2)) if det else None,
    )
    with open(out, "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: v for k, v in summary.items() if k in ('learned','event_level_detection')}, indent=2))
    return summary


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/eval.json")
