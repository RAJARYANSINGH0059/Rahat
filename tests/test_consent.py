import json, subprocess, pathlib, pytest
from rahat import consent as C, channels as CH

CASES = [("हाँ ठीक है","consent"),("haan chalega","consent"),("yes","consent"),("ok","consent"),("theek hai","consent"),
 ("nahi chahiye","decline"),("nahi","decline"),("No thanks","decline"),("mat karo","decline"),("नहीं चाहिए","decline"),
 ("kitna lagega?","human_review"),("pata nahi","human_review"),("bank manager se baat karni hai","human_review"),
 ("","human_review"),("   ","human_review"),("blah","human_review"),("haan par nahi chahiye","decline"),("क्या है ये","human_review")]

@pytest.mark.parametrize("t,exp", CASES)
def test_classify(t, exp): assert C.classify(t) == exp

def test_state_machine_consent_then_execute():
    c = C.open_case("M1", "restart_microcredit_offer"); C.receive_reply(c, "haan"); assert c.state == "consented"
    C.execute(c, "credit_manager:asha"); assert c.state == "executed"

def test_no_execute_without_consent():
    for reply in ("nahi", "kitna?"):
        c = C.open_case("M1", "x"); C.receive_reply(c, reply)
        with pytest.raises(PermissionError): C.execute(c, "credit_manager:asha")

def test_no_execute_without_approver():
    c = C.open_case("M1", "x"); C.receive_reply(c, "yes")
    with pytest.raises(PermissionError): C.execute(c, "")

def test_decline_is_final():
    c = C.open_case("M1", "x"); C.receive_reply(c, "nahi")
    with pytest.raises(ValueError): C.receive_reply(c, "haan")

def test_human_resolve():
    c = C.open_case("M1", "x"); C.receive_reply(c, "kitna?"); assert c.state == "needs_human"
    with pytest.raises(PermissionError): C.human_resolve(c, "consent", "")
    C.human_resolve(c, "consent", "ops1"); assert c.state == "consented"

def test_channels_default_log_only(tmp_path, monkeypatch):
    for k in ("TELEGRAM_BOT_TOKEN","TELEGRAM_CHAT_ID","SLACK_WEBHOOK_URL"): monkeypatch.delenv(k, raising=False)
    sent = []
    r = CH.notify("hi", sender=lambda *a: sent.append(a), outbox=tmp_path/"o.jsonl")
    assert r == ["log"] and not sent and (tmp_path/"o.jsonl").read_text().count("\n") == 1

def test_channels_live_when_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN","T"); monkeypatch.setenv("TELEGRAM_CHAT_ID","1"); monkeypatch.setenv("SLACK_WEBHOOK_URL","https://h")
    sent = []
    r = CH.notify("hi", sender=lambda u, p: sent.append((u, p)), outbox=tmp_path/"o.jsonl")
    assert r == ["log","telegram","slack"] and sent[0][0].endswith("/botT/sendMessage") and sent[0][1]["chat_id"] == "1"

def test_channel_failure_does_not_raise(tmp_path, monkeypatch):
    monkeypatch.setenv("SLACK_WEBHOOK_URL","https://h")
    def boom(*a): raise OSError("x")
    assert CH.notify("hi", sender=boom, outbox=tmp_path/"o.jsonl")[-1].startswith("slack_failed")

def test_js_python_parity():
    root = pathlib.Path(__file__).resolve().parent.parent
    html = (root/"dashboard/index.html").read_text()
    start = html.index("const L=D.consent_lists"); end = html.index("const verdict")
    data = json.dumps(dict(consent=C.CONSENT, decline=C.DECLINE, unsure=C.UNSURE, neg=C.NEG_OVERRIDE))
    js = f"const D={{consent_lists:{data}}};" + html[start:end] + f"\nconsole.log(JSON.stringify({json.dumps([t for t,_ in CASES])}.map(classify)))"
    out = subprocess.run(["node","-e",js],capture_output=True,text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [C.classify(t) for t,_ in CASES]

def test_api_flow(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from rahat import api
    monkeypatch.setattr(CH, "OUTBOX", tmp_path/"o.jsonl")
    cl = TestClient(api.app)
    tok = cl.post("/merchant/offer", json={"merchant_id":"M9"}).json()["case_token"]
    assert cl.post("/merchant/execute", json={"case_token":tok,"approver":"credit_manager:asha"}).status_code == 403
    r = cl.post("/merchant/reply", json={"case_token":tok,"text":"haan"}).json(); assert r["state"] == "consented"
    assert cl.post("/merchant/execute", json={"case_token":r["case_token"],"approver":"intern:x"}).status_code == 403
    assert cl.post("/merchant/execute", json={"case_token":r["case_token"],"approver":"credit_manager:asha"}).json()["state"] == "executed"
    assert cl.post("/merchant/reply", json={"case_token":"zz","text":"x"}).status_code == 400
