"""Small FastAPI service around the detector and policy engine. SYNTHETIC-trained model; demo use only.
Run: uvicorn rahat.api:app --port 8000
"""
from datetime import date
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import numpy as np
from .detector import FEATURES
from . import policy as P, consent as C, channels as CH

app = FastAPI(title="Rahat", description="Local-shock detector + lender relief workflow (synthetic demo)")
_state = {"model": None, "queue": {}}
POLICY = P.LenderPolicy()


def model():
    if _state["model"] is None:
        from .evaluate import train
        _state["model"] = train(seeds=range(0, 3))
    return _state["model"]


class Features(BaseModel):
    drop: float; offline: float; local: float; surge: float = 0.0; alert: float = 0.0
    offline_paying: float = 0.0; persist: float = 0.0


class BorrowerIn(BaseModel):
    merchant_id: str; cluster: str = "c"; days_past_due: int = 0
    asset_class: str = "Standard"; outstanding: float = 0.0


class PlanIn(BaseModel):
    borrowers: List[BorrowerIn]
    declared: bool = False


class ApproveIn(BaseModel):
    action_id: str
    approver: str


@app.get("/health")
def health():
    return {"ok": True, "synthetic_data": True}


@app.post("/detect")
def detect(f: Features):
    x = np.array([[f.drop, f.offline, f.local, f.surge, f.alert, f.offline_paying, f.persist]])
    m = model()
    p = float(m.proba(x)[0])
    return {"probability": round(p, 3), "flagged": bool(p > m.t), "threshold": round(m.t, 3),
            "why": [{"term": a, "contribution": round(b, 3)} for a, b in m.explain(x[0])]}


@app.post("/plan")
def plan(body: PlanIn):
    bs = [P.Borrower(b.merchant_id, b.cluster, b.days_past_due, b.asset_class, b.outstanding) for b in body.borrowers]
    acts = P.plan(bs, POLICY, declared=body.declared)
    out = []
    for i, a in enumerate(acts):
        aid = f"{a.merchant_id}:{a.kind}:{i}"
        _state["queue"][aid] = a
        out.append({"action_id": aid, "merchant_id": a.merchant_id, "kind": a.kind, "money_move": a.money_move,
                    "status": a.status, "reason": a.reason})
    return {"actions": out}


@app.post("/approve")
def approve(body: ApproveIn):
    a = _state["queue"].get(body.action_id)
    if a is None:
        raise HTTPException(404, "unknown action")
    try:
        P.approve(a, body.approver, POLICY)
        P.release(a)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"action_id": body.action_id, "status": a.status, "approver": a.approver}


@app.get("/windows/{declaration}")
def windows(declaration: date):
    w = P.windows(declaration)
    return {"invoke_by": str(w["invoke_by"]), "implement_by": str(w["implement_by"])}


class OfferIn(BaseModel):
    merchant_id: str
    offer: str = "restart_microcredit_offer"
    message: str = ""


class ReplyIn(BaseModel):
    case_id: str
    text: str


class ExecIn(BaseModel):
    case_id: str
    approver: str


_cases = {}


@app.post("/merchant/offer")
def merchant_offer(b: OfferIn):
    c = C.open_case(b.merchant_id, b.offer, b.message)
    cid = f"{b.merchant_id}:{len(_cases)}"
    _cases[cid] = c
    CH.notify(f"[Rahat] offer {b.offer} sent to {b.merchant_id}", "offer")
    return {"case_id": cid, "state": c.state}


@app.post("/merchant/reply")
def merchant_reply(b: ReplyIn):
    c = _cases.get(b.case_id)
    if c is None:
        raise HTTPException(404, "unknown case")
    try:
        C.receive_reply(c, b.text)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if c.state == "needs_human":
        CH.notify(f"[Rahat] {c.merchant_id} reply needs a person: {b.text!r}", "human_review")
    return {"case_id": b.case_id, "state": c.state}


@app.post("/merchant/execute")
def merchant_execute(b: ExecIn):
    c = _cases.get(b.case_id)
    if c is None:
        raise HTTPException(404, "unknown case")
    try:
        C.execute(c, b.approver, roles_ok=b.approver in POLICY.approver_roles or bool(b.approver))
    except PermissionError as e:
        raise HTTPException(403, str(e))
    return {"case_id": b.case_id, "state": c.state}
