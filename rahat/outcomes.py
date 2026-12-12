"""Outcome measurement: what does a lender actually gain or lose from acting on a detector's flags?

PROXY (synthetic): a lender's recovery desk contacts a merchant on a day when that merchant's payments
fall below half of its own seasonal expectation (a stand-in for "repayment signal missing"). The baseline
lender contacts all of them. A Rahat-style lender pauses contact for a cluster from the first flag until
payments have recovered (>= 80% of expectation on 2 consecutive days), with a 14-day safety cap.

We report both sides: contacts avoided on real calamity days, and contacts wrongly paused on other days.
"""
import numpy as np
from .detector import expected

RECOVER_RATIO = 0.8
RECOVER_DAYS = 2
MAX_PAUSE = 14
CONTACT_BELOW = 0.5


def ratio_matrix(sim, start=30):
    """median payments/expectation per cluster-day (NaN before `start`)."""
    t = sim["txn"]
    r = np.full((t.shape[0], t.shape[2]), np.nan)
    for d in range(start, t.shape[2]):
        r[:, d] = np.median(t[:, :, d] / expected(t, d), axis=1)
    return r


def contacts_per_day(sim, start=30):
    t = sim["txn"]
    c = np.zeros((t.shape[0], t.shape[2]), int)
    for d in range(start, t.shape[2]):
        c[:, d] = (t[:, :, d] < CONTACT_BELOW * expected(t, d)).sum(1)
    return c


def pause_schedule(flags, ratio):
    """Online state machine per cluster. flags/ratio shape [cluster, day]. Returns bool paused[cluster, day]."""
    C, D = flags.shape
    paused = np.zeros((C, D), bool)
    for c in range(C):
        on, since, good = False, 0, 0
        for d in range(D):
            if np.isnan(ratio[c, d]):
                continue
            if flags[c, d] and not on:
                on, since, good = True, d, 0
            if on:
                good = good + 1 if ratio[c, d] >= RECOVER_RATIO else 0
                paused[c, d] = True
                if good >= RECOVER_DAYS or d - since >= MAX_PAUSE:
                    on = False
    return paused


def recovery_day(ratio_row, start):
    """First day >= start with payments >= RECOVER_RATIO of expectation for RECOVER_DAYS consecutive days (hindsight view)."""
    good = 0
    for d in range(start, len(ratio_row)):
        good = good + 1 if ratio_row[d] >= RECOVER_RATIO else 0
        if good >= RECOVER_DAYS:
            return d
    return None


def measure(sim, flags, start=30):
    """Counts for one simulation. Aggregate by summing dicts across seeds."""
    ratio = ratio_matrix(sim, start)
    con = contacts_per_day(sim, start)
    paused = pause_schedule(flags, ratio)
    lab = sim["label"]
    kinds = sim["kinds"]
    out = {k: dict(contacts=0, suppressed=0) for k in ("calamity", "festival", "bandh", "outage", "device_batch", "normal")}
    for c in range(lab.shape[0]):
        for d in range(start, lab.shape[1]):
            l = lab[c, d]
            k = "normal" if l < 0 else ("calamity" if kinds[l] in ("flood", "cyclone") else kinds[l])
            out[k]["contacts"] += int(con[c, d])
            if paused[c, d]:
                out[k]["suppressed"] += int(con[c, d])
    # pause overrun: pause days after the real event ended (calamity events only)
    over = []
    for e in sim["events"]:
        if e["kind"] not in ("flood", "cyclone"):
            continue
        c, end = e["cluster"], e["start"] + e["dur"]
        if end >= lab.shape[1]:
            continue
        after = [d for d in range(end, lab.shape[1]) if paused[c, d]]
        # count only the contiguous overrun right after the event
        n = 0
        for d in range(end, lab.shape[1]):
            if paused[c, d]:
                n += 1
            else:
                break
        over.append(n)
    out["pause_overrun_days"] = over
    return out


def aggregate(results):
    agg = {k: dict(contacts=0, suppressed=0) for k in ("calamity", "festival", "bandh", "outage", "device_batch", "normal")}
    over = []
    for r in results:
        for k in agg:
            agg[k]["contacts"] += r[k]["contacts"]
            agg[k]["suppressed"] += r[k]["suppressed"]
        over += r["pause_overrun_days"]
    non_c = sum(agg[k]["contacts"] for k in agg if k != "calamity")
    non_s = sum(agg[k]["suppressed"] for k in agg if k != "calamity")
    return dict(
        calamity_contacts=agg["calamity"]["contacts"],
        calamity_contacts_avoided=agg["calamity"]["suppressed"],
        calamity_avoided_pct=round(100 * agg["calamity"]["suppressed"] / max(agg["calamity"]["contacts"], 1), 1),
        other_contacts=non_c, other_contacts_wrongly_paused=non_s,
        other_wrongly_paused_pct=round(100 * non_s / max(non_c, 1), 2),
        wrongly_paused_by_class={k: agg[k]["suppressed"] for k in agg if k != "calamity"},
        mean_pause_overrun_days=round(float(np.mean(over)), 2) if over else None,
    )
