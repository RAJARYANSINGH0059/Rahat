"""Local-shock detector: per-merchant seasonal forecast -> cluster features -> learned classifier.

Remove the learned part and you are left with a fixed threshold rule (see `rule_flag`),
which this repo's evaluation shows produces far more false alarms.
"""
import numpy as np

FEATURES = ["drop", "off", "local", "surge", "alert", "off_paying", "persist"]


def expected(txn, d, lookback=28):
    """Trailing same-weekday median per merchant (no look-ahead)."""
    idx = [d - 7 * k for k in range(1, lookback // 7 + 1) if d - 7 * k >= 0]
    if not idx:
        return None
    return np.median(txn[:, :, idx], axis=2) + 1e-6


def cluster_features(sim, d):
    txn, off, alert = sim["txn"], sim["off"], sim["alert"]
    ex = expected(txn, d)
    if ex is None:
        return None
    drop_m = 1 - txn[:, :, d] / ex                     # merchant-level shortfall
    drop = np.median(drop_m, axis=1)                    # cluster median
    nat = np.median(drop)                               # national shift (festival-like) is discounted
    local = drop - nat
    off_f = off[:, :, d].mean(1)
    paying = (txn[:, :, d] >= 0.7 * ex) & off[:, :, d]
    off_paying = paying.sum(1) / np.maximum(off[:, :, d].sum(1), 1)
    ex1 = expected(txn, d - 1) if d >= 29 else ex
    surge = np.median(txn[:, :, d - 1] / ex1, axis=1) - 1 if d >= 1 else np.zeros(len(drop))
    persist = np.median(1 - txn[:, :, d - 1] / ex1, axis=1) if d >= 1 else np.zeros(len(drop))
    return np.c_[drop, off_f, local, surge, alert[:, d].astype(float), off_paying, persist]


def build_xy(sim, start=30):
    X, y, idx = [], [], []
    for d in range(start, sim["txn"].shape[2]):
        f = cluster_features(sim, d)
        for c in range(f.shape[0]):
            X.append(f[c]); idx.append((c, d))
            y.append(int(sim["label"][c, d] in (0, 1)))   # kinds[0:2] = flood, cyclone
    return np.array(X), np.array(y), idx


def naive_flag(sim, d):
    """True no-AI baseline: raw drop vs yesterday + offline share, no seasonal forecast, no national discount."""
    t = sim["txn"]
    drop = np.median(1 - (t[:, :, d] + 1) / (t[:, :, d - 1] + 1), axis=1)
    return ((drop > 0.30) & (sim["off"][:, :, d].mean(1) > 0.20)).astype(int)


def rule_flag(X):
    """The no-AI baseline: fixed thresholds."""
    return ((X[:, 0] > 0.30) & (X[:, 1] > 0.20)).astype(int)


def _design(X):
    d, o, l, s, a, op, p = X.T
    return np.c_[np.ones(len(X)), X, d * o, l * o, o * (1 - op), a * d, (d > .2) * (o > .15) * (1 - op), s * p]


class ShockModel:
    """Logistic regression with interactions, trained by gradient descent (numpy only)."""

    def fit(self, X, y, iters=4000, lr=0.1, l2=1e-3):
        F = _design(X)
        self.mu, self.sd = F[:, 1:].mean(0), F[:, 1:].std(0) + 1e-9
        Fn = self._norm(F)
        w = np.zeros(F.shape[1])
        pw = (len(y) - y.sum()) / max(y.sum(), 1)         # class balance
        wt = np.where(y == 1, min(pw, 5.0), 1.0)
        for _ in range(iters):
            p = 1 / (1 + np.exp(-Fn @ w))
            w -= lr * (Fn.T @ (wt * (p - y)) / wt.sum() + l2 * w)
        self.w = w
        return self

    def _norm(self, F):
        F = F.copy(); F[:, 1:] = (F[:, 1:] - self.mu) / self.sd
        return F

    def proba(self, X):
        return 1 / (1 + np.exp(-self._norm(_design(X)) @ self.w))

    def tune_threshold(self, X, y, grid=None):
        """Pick the decision threshold maximising F1 on VALIDATION data (never the test set)."""
        grid = np.linspace(0.3, 0.95, 27) if grid is None else grid
        p = self.proba(X); best, bt = -1, 0.6
        for t in grid:
            f = (p > t)
            tp = int((f & (y == 1)).sum()); fp = int((f & (y == 0)).sum()); fn = int((~f & (y == 1)).sum())
            f1 = 2 * tp / max(2 * tp + fp + fn, 1)
            if f1 > best: best, bt = f1, float(t)
        self.t = bt
        return bt

    def flag(self, X, t=None):
        t = getattr(self, "t", 0.6) if t is None else t
        return (self.proba(X) > t).astype(int)

    def explain(self, x):
        """Why flagged: signed contribution of each raw feature to the logit (approximate)."""
        F = self._norm(_design(x[None, :]))[0]
        names = ["bias"] + FEATURES + ["drop*off", "local*off", "off*(1-paying)", "alert*drop", "calamity_pattern", "surge*persist"]
        contrib = F * self.w
        order = np.argsort(-np.abs(contrib))[:4]
        return [(names[i], float(contrib[i])) for i in order if names[i] != "bias"]


def model_to_dict(m):
    return dict(w=[float(x) for x in m.w], mu=[float(x) for x in m.mu], sd=[float(x) for x in m.sd], t=float(m.t), features=list(FEATURES))


def model_from_dict(d):
    if list(d["features"]) != list(FEATURES):
        raise ValueError("model/feature mismatch: retrain with python -m rahat.export_model")
    m = ShockModel()
    m.w, m.mu, m.sd, m.t = np.array(d["w"]), np.array(d["mu"]), np.array(d["sd"]), float(d["t"])
    return m
