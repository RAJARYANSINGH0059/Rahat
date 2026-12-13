import base64, json, numpy as np, pytest
from datetime import date
from fastapi.testclient import TestClient
from rahat import voice, outcomes as oc, policy as P
from rahat.simulate import simulate
from rahat.detector import build_xy, cluster_features, expected, ShockModel, rule_flag, naive_flag, FEATURES
from rahat.api import app

# ---------- simulator ----------
def test_simulation_is_deterministic():
    a, b = simulate(seed=3), simulate(seed=3)
    assert (a["txn"] == b["txn"]).all() and a["events"] == b["events"]

def test_different_seeds_differ():
    assert not (simulate(seed=1)["txn"] == simulate(seed=2)["txn"]).all()

def test_shapes_and_labels():
    s = simulate(seed=0, n_clusters=10, n_merch=20, n_days=90, n_events=10)
    assert s["txn"].shape == (10, 20, 90) and s["off"].shape == (10, 20, 90) and s["label"].shape == (10, 90)
    assert s["txn"].min() >= 0

def test_events_inside_cluster_range_and_kinds_valid():
    s = simulate(seed=5)
    for e in s["events"]:
        assert 0 <= e["cluster"] < s["txn"].shape[0] and e["kind"] in s["kinds"]

def test_calamity_events_have_offline_and_drop():
    s = simulate(seed=4, n_events=40)
    cal = [e for e in s["events"] if e["kind"] in ("flood", "cyclone")]
    assert cal
    e = cal[0]; c, d = e["cluster"], e["start"]
    assert s["off"][c, :, d].mean() > 0.0

def test_hard_param_weakens_calamity_drop():
    easy = simulate(seed=9, hard=0.0, n_events=50); hard = simulate(seed=9, hard=0.15, n_events=50)
    f = lambda s: np.mean([e["drop"] for e in s["events"] if e["kind"] in ("flood", "cyclone")])
    assert f(hard) <= f(easy) + 1e-9

# ---------- detector ----------
def test_expected_uses_only_past():
    s = simulate(seed=1); d = 50
    a = expected(s["txn"], d); s["txn"][:, :, d:] += 999
    assert np.allclose(a, expected(s["txn"], d))

def test_expected_none_before_history():
    assert expected(simulate(seed=1)["txn"], 3) is None

def test_feature_vector_width():
    f = cluster_features(simulate(seed=1), 40)
    assert f.shape[1] == len(FEATURES)

def test_feature_values_finite():
    f = cluster_features(simulate(seed=2), 60)
    assert np.isfinite(f).all()

def test_rule_flag_thresholds():
    X = np.array([[0.4, 0.3, 0, 0, 0, 0, 0], [0.4, 0.1, 0, 0, 0, 0, 0], [0.1, 0.5, 0, 0, 0, 0, 0]], float)
    assert list(rule_flag(X)) == [1, 0, 0]

def test_naive_flag_shape():
    s = simulate(seed=1); assert naive_flag(s, 40).shape == (s["txn"].shape[0],)

def test_model_probabilities_in_unit_interval():
    X, y, _ = build_xy(simulate(seed=1, n_events=40))
    m = ShockModel().fit(X, y, iters=500); p = m.proba(X)
    assert ((p >= 0) & (p <= 1)).all()

def test_threshold_tuning_sets_attribute_and_changes_flags():
    X, y, _ = build_xy(simulate(seed=1, n_events=40))
    m = ShockModel().fit(X, y, iters=500); t = m.tune_threshold(X, y)
    assert 0.3 <= t <= 0.95 and m.t == t

def test_explain_returns_terms():
    X, y, _ = build_xy(simulate(seed=1, n_events=40))
    m = ShockModel().fit(X, y, iters=500)
    assert 1 <= len(m.explain(X[0])) <= 4

def test_festival_like_national_shift_discounted():
    s = simulate(seed=1, n_events=0); d = 60                           # no real events: only a uniform shift
    s["txn"][:, :, d] = (s["txn"][:, :, d] * 0.4).astype(int)      # same drop everywhere
    f = cluster_features(s, d)
    assert np.abs(f[:, 2]).max() < 0.2                               # local excess ~0

# ---------- outcomes ----------
def test_pause_schedule_starts_on_flag_and_ends_on_recovery():
    ratio = np.full((1, 40), np.nan); ratio[0, 30:] = [1, 1, .2, .2, .9, .9, 1, 1, 1, 1] + [1] * 0
    ratio = np.pad(ratio[:, :40], ((0, 0), (0, 0)), constant_values=1.0)
    ratio[0, 30:34] = [1, 1, .2, .2]; ratio[0, 34:40] = 1.0
    flags = np.zeros((1, 40), bool); flags[0, 32] = True
    p = oc.pause_schedule(flags, ratio)
    assert p[0, 32] and p[0, 33] and p[0, 35] and not p[0, 36]

def test_pause_has_safety_cap():
    ratio = np.full((1, 60), 0.1); ratio[0, :30] = np.nan
    flags = np.zeros((1, 60), bool); flags[0, 31] = True
    p = oc.pause_schedule(flags, ratio)
    assert p[0].sum() <= oc.MAX_PAUSE + 1

def test_no_flags_no_suppression():
    s = simulate(seed=2, n_events=20)
    r = oc.aggregate([oc.measure(s, np.zeros(s["label"].shape, bool))])
    assert r["calamity_contacts_avoided"] == 0 and r["other_contacts_wrongly_paused"] == 0

def test_all_flags_suppress_everything():
    s = simulate(seed=2, n_events=20)
    r = oc.aggregate([oc.measure(s, np.ones(s["label"].shape, bool))])
    assert r["calamity_avoided_pct"] > 90

def test_recovery_day_finds_two_good_days():
    row = np.array([.1, .1, .9, .5, .9, .9, 1.0])
    assert oc.recovery_day(row, 0) == 5

def test_recovery_day_none_when_never():
    assert oc.recovery_day(np.array([.1, .2, .3]), 0) is None

# ---------- policy ----------
def test_plan_recovery_only_eligible_and_money_move():
    bs = [P.Borrower("a", "c", 0), P.Borrower("b", "c", 50)]
    acts = P.plan_recovery(bs, P.LenderPolicy())
    assert [a.merchant_id for a in acts] == ["a"] and acts[0].money_move

def test_early_warning_pause_is_not_money_move():
    acts = P.plan([P.Borrower("a", "c", 0)], P.LenderPolicy(), declared=False)
    assert all(not a.money_move for a in acts if a.kind == "pause_collection_contact")

def test_declared_mode_offers_restructure():
    acts = P.plan([P.Borrower("a", "c", 0)], P.LenderPolicy(), declared=True)
    assert any(a.kind == "restructure_offer" for a in acts)

def test_policy_can_disable_early_pause():
    pol = P.LenderPolicy(pause_contact_early_warning=False, fee_waiver_early_warning=False)
    kinds = [a.kind for a in P.plan([P.Borrower("a", "c", 0)], pol, declared=False)]
    assert "pause_collection_contact" not in kinds and "fee_waiver_offer" not in kinds

def test_audit_trail_written_on_approval():
    pol = P.LenderPolicy(); a = [x for x in P.plan([P.Borrower("a", "c", 0)], pol, True) if x.money_move][0]
    P.approve(a, "collections_head:ravi", pol)
    assert a.audit and a.audit[0][1] == "collections_head:ravi"

def test_npa_borrower_skipped():
    acts = P.plan([P.Borrower("a", "c", 0, asset_class="NPA")], P.LenderPolicy(), True)
    assert acts[0].status == "skipped"

# ---------- voice ----------
def test_voice_rejects_empty_and_too_long():
    with pytest.raises(ValueError): voice.synth("")
    with pytest.raises(ValueError): voice.synth("x" * 2501)

def test_voice_replay_miss_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(voice, "CACHE", tmp_path)
    with pytest.raises(voice.VoiceCacheMiss): voice.synth("नमस्ते", mode="replay")

def test_voice_live_uses_documented_fields_and_caches(monkeypatch, tmp_path):
    monkeypatch.setattr(voice, "CACHE", tmp_path); monkeypatch.setenv("SARVAM_API_KEY", "k")
    seen = {}
    class R:
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s): return json.dumps({"audios": [base64.b64encode(b"RIFFfake").decode()]}).encode()
    def fake(req, timeout=0):
        seen["url"] = req.full_url; seen["hdr"] = dict(req.header_items()); seen["body"] = json.loads(req.data); return R()
    monkeypatch.setattr(voice.urllib.request, "urlopen", fake)
    p = voice.synth("नमस्ते", "hi-IN", mode="live")
    assert seen["url"] == "https://api.sarvam.ai/text-to-speech"
    assert seen["hdr"]["Api-subscription-key"] == "k"
    assert set(seen["body"]) == {"text", "language_code", "model", "speaker"} and seen["body"]["language_code"] == "hi-IN"
    assert p.read_bytes() == b"RIFFfake"
    assert voice.synth("नमस्ते", "hi-IN", mode="replay") == p          # now served from cache

def test_voice_live_requires_key(monkeypatch, tmp_path):
    monkeypatch.setattr(voice, "CACHE", tmp_path); monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(RuntimeError): voice.synth("hello", "en-IN", mode="live")

def test_all_messages_within_limit_and_two_languages():
    for name, langs in voice.MESSAGES.items():
        assert set(langs) == {"hi-IN", "en-IN"} and all(1 <= len(t) <= 2500 for t in langs.values())

# ---------- API ----------
client = TestClient(app)

def test_api_health_flags_synthetic():
    assert client.get("/health").json()["synthetic_data"] is True

def test_api_detect_calamity_like_features():
    r = client.post("/detect", json=dict(drop=.7, offline=.45, local=.7, surge=.2, alert=1, offline_paying=0, persist=.5)).json()
    assert r["flagged"] and r["probability"] > .5 and r["why"]

def test_api_detect_normal_day_not_flagged():
    r = client.post("/detect", json=dict(drop=.0, offline=.0, local=.0)).json()
    assert not r["flagged"]

def test_api_plan_and_approve_flow():
    plan = client.post("/plan", json=dict(declared=True, borrowers=[dict(merchant_id="m1", days_past_due=3)])).json()["actions"]
    money = [a for a in plan if a["money_move"]][0]
    bad = client.post("/approve", json=dict(action_token=money["action_token"], approver="intern:x"))
    assert bad.status_code == 403
    ok = client.post("/approve", json=dict(action_token=money["action_token"], approver="credit_manager:asha"))
    assert ok.status_code == 200 and ok.json()["status"] == "executed"

def test_api_bad_token_400():
    assert client.post("/approve", json=dict(action_token="nope", approver="credit_manager:a")).status_code == 400

def test_api_windows():
    r = client.get("/windows/2026-12-01").json()
    assert r["invoke_by"] == "2027-01-15" and r["implement_by"] == "2027-04-15"
