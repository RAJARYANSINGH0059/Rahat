"""Synthetic merchant-telemetry generator.

ALL DATA IS SYNTHETIC. Real Soundbox heartbeat / UPI data is internal to Paytm.
Drop magnitudes are calibrated to public findings (e.g. Visa: card spending ~47%
below expected in worst-hit flood areas) and then widened so classes overlap.
"""
import numpy as np

CAL = ("flood", "cyclone")                     # target class (natural calamity)
NON = ("festival", "bandh", "outage", "device_batch")


def _event_params(kind, rng, hard):
    """Per-event effect sizes. `hard`>0 shrinks calamity severity (distribution shift)."""
    u = rng.uniform
    if kind in CAL:
        return dict(drop=u(0.30 - hard, 0.80 - hard), off=u(0.15, 0.60), dur=int(rng.integers(2, 6)),
                    surge=u(0.0, 0.35), alert=rng.random() < 0.6)
    if kind == "festival":
        return dict(drop=u(-0.45, 0.45), off=u(0.0, 0.08), dur=int(rng.integers(1, 4)),
                    surge=u(0.0, 0.3), alert=rng.random() < 0.05)
    if kind == "bandh":
        return dict(drop=u(0.25, 0.75), off=u(0.0, 0.10), dur=int(rng.integers(1, 3)),
                    surge=u(0.0, 0.2), alert=rng.random() < 0.10)
    if kind == "outage":
        return dict(drop=u(0.10, 0.50), off=u(0.15, 0.60), dur=int(rng.integers(1, 3)),
                    surge=u(0.0, 0.1), alert=rng.random() < 0.20)
    return dict(drop=u(0.0, 0.10), off=u(0.15, 0.45), dur=int(rng.integers(2, 5)),  # device_batch
                surge=0.0, alert=rng.random() < 0.02)


def simulate(seed=0, n_clusters=24, n_merch=100, n_days=120, n_events=18, hard=0.0):
    rng = np.random.default_rng(seed)
    base = rng.gamma(4.0, 8.0, (n_clusters, n_merch)) + 2
    wk = np.array([1.0, 0.95, 0.95, 1.0, 1.05, 1.2, 1.15])
    lam = np.zeros((n_clusters, n_merch, n_days))
    for d in range(n_days):
        lam[:, :, d] = base * wk[d % 7] * (1 + 0.1 * np.sin(d / 40))
    mult = np.ones((n_clusters, n_merch, n_days))
    off = np.zeros((n_clusters, n_merch, n_days), bool)
    label = np.full((n_clusters, n_days), -1, int)      # -1 normal, else index into KINDS
    alert = np.zeros((n_clusters, n_days), bool)
    kinds = CAL + NON
    events = []
    slots = rng.choice(np.arange(35, n_days - 8), n_events, replace=False)
    for s in sorted(slots):
        kind = kinds[int(rng.integers(len(kinds)))]
        c = int(rng.integers(n_clusters))
        p = _event_params(kind, rng, hard)
        # prior-day surge (people stock up before a calamity)
        if kind in CAL and p["surge"] > 0:
            mult[c, :, s - 1] *= 1 + p["surge"]
        for d in range(s, min(s + p["dur"], n_days)):
            mult[c, :, d] *= (1 - p["drop"])
            who = rng.random(n_merch) < p["off"]
            if kind == "device_batch":
                pass                                     # offline but payments keep arriving
            elif kind != "festival":
                pass
            off[c, who, d] = True
            if kind in CAL or kind == "outage":
                mult[c, who, d] *= 0.15                  # offline merchants mostly cannot trade
            label[c, d] = kinds.index(kind)
            alert[c, d] = p["alert"]
        events.append(dict(kind=kind, cluster=c, start=int(s), dur=p["dur"], **{k: float(v) if not isinstance(v, bool) else v for k, v in p.items() if k not in ("dur",)}))
    # festivals can also hit many clusters at once (national shift) -> spatial deviation must discount it
    for _ in range(3):
        d = int(rng.integers(35, n_days - 3)); f = rng.uniform(0.7, 1.4)
        mult[:, :, d] *= f
    txn = rng.poisson(np.clip(lam * mult, 0, None))
    return dict(txn=txn, off=off, label=label, alert=alert, events=events, kinds=kinds, base=base)
