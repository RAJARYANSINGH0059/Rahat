import json, pathlib, time, pytest
from fastapi.testclient import TestClient
from rahat import api, security as S
from rahat.detector import model_from_dict

ROOT = pathlib.Path(__file__).resolve().parent.parent
cl = TestClient(api.app)

def test_token_roundtrip_and_tamper():
    t = S.sign({"a": 1}); assert S.verify(t)["a"] == 1
    raw, sig = t.split("."); bad = raw + "." + ("A" if sig[0] != "A" else "B") + sig[1:]
    with pytest.raises(ValueError): S.verify(bad)
    with pytest.raises(ValueError): S.verify("garbage")

def test_token_expiry():
    t = S.sign({"a": 1}, ttl=10, now=1000)
    assert S.verify(t, now=1005)["a"] == 1
    with pytest.raises(ValueError): S.verify(t, now=2000)

def test_token_wrong_secret(monkeypatch):
    t = S.sign({"a": 1}); monkeypatch.setenv("RAHAT_SECRET", "other")
    with pytest.raises(ValueError): S.verify(t)

def test_tampered_plan_token_rejected():
    a = cl.post("/plan", json=dict(declared=True, borrowers=[dict(merchant_id="m", days_past_due=1)])).json()["actions"][0]
    t = a["action_token"]; bad = t[:-3] + ("AAA" if not t.endswith("AAA") else "BBB")
    assert cl.post("/approve", json=dict(action_token=bad, approver="credit_manager:a")).status_code == 400

def test_skipped_action_cannot_be_approved():
    a = [x for x in cl.post("/plan", json=dict(borrowers=[dict(merchant_id="m", days_past_due=90)])).json()["actions"]][0]
    assert a["status"] == "skipped"
    assert cl.post("/approve", json=dict(action_token=a["action_token"], approver="credit_manager:a")).status_code == 409

def test_security_headers_and_request_id():
    r = cl.get("/health")
    for h in ("x-content-type-options", "x-frame-options", "content-security-policy", "referrer-policy", "x-request-id"):
        assert h in r.headers
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]

def test_oversize_body_413():
    r = cl.post("/detect", content=b"x" * 70000, headers={"content-length": "70000", "content-type": "application/json"})
    assert r.status_code == 413

@pytest.mark.parametrize("body", [dict(drop=5, offline=0, local=0), dict(drop=0, offline=-1, local=0), dict(offline=0, local=0)])
def test_detect_validation_422(body):
    assert cl.post("/detect", json=body).status_code == 422

def test_plan_limits():
    assert cl.post("/plan", json=dict(borrowers=[dict(merchant_id="m")] * 501)).status_code == 422
    assert cl.post("/plan", json=dict(borrowers=[dict(merchant_id="")])).status_code == 422

def test_rate_limit(monkeypatch):
    monkeypatch.setattr(api, "RATE_LIMIT", 3); api._hits.clear()
    codes = [cl.get("/windows/2026-12-01").status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and 429 in codes[3:]
    assert cl.get("/health").status_code == 200          # health is exempt
    api._hits.clear()

def test_dashboard_served():
    r = cl.get("/"); assert r.status_code == 200 and "SYNTHETIC DATA" in r.text

def test_openapi_available():
    assert cl.get("/openapi.json").json()["info"]["title"] == "Rahat"

def test_frozen_model_matches_eval_threshold_and_features():
    d = json.loads((ROOT / "rahat/model.json").read_text()); e = json.loads((ROOT / "out/eval.json").read_text())
    assert abs(d["t"] - e["tuned_threshold"]) < 1e-9
    m = model_from_dict(d); assert m.t == d["t"]

def test_frozen_model_equals_fresh_training():
    import numpy as np
    from rahat.evaluate import train
    fresh = train(); frozen = model_from_dict(json.loads((ROOT / "rahat/model.json").read_text()))
    assert np.allclose(fresh.w, frozen.w, atol=1e-9) and abs(fresh.t - frozen.t) < 1e-9

def test_health_reports_secret_state(monkeypatch):
    monkeypatch.delenv("RAHAT_SECRET", raising=False); assert cl.get("/health").json()["secret_configured"] is False
    monkeypatch.setenv("RAHAT_SECRET", "x"); assert cl.get("/health").json()["secret_configured"] is True
