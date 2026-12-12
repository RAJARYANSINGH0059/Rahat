import numpy as np
import pytest
from datetime import date
from rahat.policy import (LenderPolicy, Borrower, plan, approve, release, eligible, windows)
from rahat.simulate import simulate
from rahat.detector import build_xy, ShockModel


def test_eligibility_30_day_rule():
    assert eligible(Borrower("m1", "c", 30))
    assert not eligible(Borrower("m2", "c", 31))
    assert not eligible(Borrower("m3", "c", 0, asset_class="NPA"))


def test_windows_45_135():
    w = windows(date(2026, 12, 1))
    assert (w["invoke_by"] - date(2026, 12, 1)).days == 45
    assert (w["implement_by"] - date(2026, 12, 1)).days == 135


def test_restructure_only_after_declaration():
    b = [Borrower("m1", "c", 5)]
    pol = LenderPolicy()
    assert "restructure_offer" not in [a.kind for a in plan(b, pol, declared=False)]
    assert "restructure_offer" in [a.kind for a in plan(b, pol, declared=True)]


def test_money_move_needs_approver_and_role():
    pol = LenderPolicy()
    act = [a for a in plan([Borrower("m1", "c", 5)], pol, declared=True) if a.money_move][0]
    with pytest.raises(PermissionError):
        release(act)                                   # not approved
    with pytest.raises(PermissionError):
        approve(act, "intern:ravi", pol)               # wrong role
    approve(act, "credit_manager:asha", pol)
    assert release(act).status == "executed"


def test_ineligible_borrower_is_skipped():
    acts = plan([Borrower("m9", "c", 45)], LenderPolicy(), declared=True)
    assert acts[0].status == "skipped"
    with pytest.raises(ValueError):
        approve(acts[0], "credit_manager:asha", LenderPolicy())


def test_detector_trains_and_flags_something():
    sim = simulate(seed=1, n_events=40)
    X, y, _ = build_xy(sim)
    m = ShockModel().fit(X, y, iters=800)
    p = m.flag(X)
    assert p.sum() > 0 and (p[y == 1].mean() > 0.5)


def test_no_lookahead_in_baseline():
    sim = simulate(seed=2)
    from rahat.detector import expected
    d = 60
    a = expected(sim["txn"], d)
    sim["txn"][:, :, d:] = 0                            # wipe present+future
    b = expected(sim["txn"], d)
    assert np.allclose(a, b)
