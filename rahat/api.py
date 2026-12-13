"""Rahat API + dashboard host. SYNTHETIC-trained model; demo use only.

Production notes
- Stateless: plan actions and merchant cases are HMAC-signed tokens (rahat.security), so any instance can serve any call
  (works on serverless). Set RAHAT_SECRET in production.
- Model weights are frozen in rahat/model.json (no training at start-up).
- Security headers, request-size cap, best-effort per-IP rate limit, strict input validation.
Run locally: uvicorn rahat.api:app --port 8000      Docs: /docs
"""
import json, logging, os, pathlib, time, uuid
from collections import defaultdict, deque
from datetime import date
from typing import List

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from . import channels as CH, consent as C, policy as P, security as S
from .detector import model_from_dict

VERSION = "1.0.0"
ROOT = pathlib.Path(__file__).resolve().parent.parent
log = logging.getLogger("rahat")
MAX_BODY = 64 * 1024
RATE_LIMIT, RATE_WINDOW = int(os.environ.get("RAHAT_RATE_LIMIT", "120")), 60

app = FastAPI(title="Rahat", version=VERSION,
              description="Local-shock detector + lender relief workflow + merchant consent loop. SYNTHETIC demo: no real merchant, lender or Paytm data.")
POLICY = P.LenderPolicy()
_model = {"m": None}
_hits = defaultdict(deque)


def model():
    if _model["m"] is None:
        try:
            from ._model_data import MODEL      # importable module: always bundled, no file I/O
            _model["m"] = model_from_dict(MODEL)
        except ImportError:                      # dev fallback only
            from .evaluate import train
            _model["m"] = train()
    return _model["m"]


@app.middleware("http")
async def guard(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    ip = (request.headers.get("x-forwarded-for", "") or (request.client.host if request.client else "?")).split(",")[0].strip()
    now = time.time(); q = _hits[ip]
    while q and q[0] < now - RATE_WINDOW:
        q.popleft()
    if request.url.path not in ("/health",) and len(q) >= RATE_LIMIT:
        return JSONResponse({"error": "rate limit"}, status_code=429, headers={"Retry-After": str(RATE_WINDOW)})
    q.append(now)
    if len(_hits) > 5000:
        _hits.clear()
    t0 = time.time()
    resp = await call_next(request)
    resp.headers.update({
        "X-Request-ID": rid, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY", "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    })
    if request.url.path not in ("/docs", "/redoc"):      # Swagger UI loads assets from a CDN; keep CSP strict everywhere else
        resp.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; frame-ancestors 'none'")
    log.info("%s %s %s %dms rid=%s", request.method, request.url.path, resp.status_code, int((time.time() - t0) * 1000), rid)
    return resp


class Features(BaseModel):
    drop: float = Field(ge=-1.0, le=1.0)
    offline: float = Field(ge=0.0, le=1.0)
    local: float = Field(ge=-1.0, le=1.0)
    surge: float = Field(0.0, ge=-1.0, le=1.0)
    alert: float = Field(0.0, ge=0.0, le=1.0)
    offline_paying: float = Field(0.0, ge=0.0, le=1.0)
    persist: float = Field(0.0, ge=-1.0, le=1.0)


class BorrowerIn(BaseModel):
    merchant_id: str = Field(min_length=1, max_length=40)
    cluster: str = Field("c", max_length=40)
    days_past_due: int = Field(0, ge=0, le=3650)
    asset_class: str = Field("Standard", max_length=20)
    outstanding: float = Field(0.0, ge=0, le=1e9)


class PlanIn(BaseModel):
    borrowers: List[BorrowerIn] = Field(max_length=500)
    declared: bool = False


class ApproveIn(BaseModel):
    action_token: str = Field(max_length=4000)
    approver: str = Field(min_length=1, max_length=80)


class OfferIn(BaseModel):
    merchant_id: str = Field(min_length=1, max_length=40)
    offer: str = Field("restart_microcredit_offer", max_length=60)
    message: str = Field("", max_length=500)


class ReplyIn(BaseModel):
    case_token: str = Field(max_length=4000)
    text: str = Field(max_length=500)


class ExecIn(BaseModel):
    case_token: str = Field(max_length=4000)
    approver: str = Field(min_length=1, max_length=80)


def _verified(token):
    try:
        return S.verify(token)
    except ValueError as e:
        raise HTTPException(400, f"invalid token: {e}")


@app.get("/", include_in_schema=False)
def home():
    f = ROOT / "dashboard" / "index.html"
    if f.exists():
        return FileResponse(f, media_type="text/html")
    try:
        from ._dashboard import HTML          # embedded copy (generated by build_demo.py)
        return HTMLResponse(HTML)
    except ImportError:
        pass
    return HTMLResponse("<h1>Rahat API</h1><p>See <a href='/docs'>/docs</a>. Dashboard not built: run python build_demo.py</p>")


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION, "synthetic_data": True, "model_loaded": _model["m"] is not None,
            "secret_configured": S.secret_configured(), "live_channels": bool(os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("SLACK_WEBHOOK_URL"))}


@app.post("/detect")
def detect(f: Features):
    x = np.array([[f.drop, f.offline, f.local, f.surge, f.alert, f.offline_paying, f.persist]])
    m = model()
    p = float(m.proba(x)[0])
    return {"probability": round(p, 3), "flagged": bool(p > m.t), "threshold": round(m.t, 3),
            "why": [{"term": a, "contribution": round(b, 3)} for a, b in m.explain(x[0])], "synthetic_trained": True}


@app.post("/plan")
def plan(body: PlanIn):
    bs = [P.Borrower(b.merchant_id, b.cluster, b.days_past_due, b.asset_class, b.outstanding) for b in body.borrowers]
    out = []
    for a in P.plan(bs, POLICY, declared=body.declared):
        d = dict(m=a.merchant_id, k=a.kind, mm=a.money_move, r=a.reason, s=a.status)
        out.append({"action_token": S.sign(d), "merchant_id": a.merchant_id, "kind": a.kind, "money_move": a.money_move,
                    "status": a.status, "reason": a.reason})
    return {"actions": out}


@app.post("/approve")
def approve(body: ApproveIn):
    d = _verified(body.action_token)
    a = P.Action(d["m"], d["k"], d["mm"], d["r"], status=d["s"])
    try:
        P.approve(a, body.approver, POLICY)
        P.release(a)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    CH.notify(f"[Rahat] {a.kind} for {a.merchant_id} approved by {a.approver}", "approval")
    return {"merchant_id": a.merchant_id, "kind": a.kind, "status": a.status, "approver": a.approver}


@app.get("/windows/{declaration}")
def windows(declaration: date):
    w = P.windows(declaration)
    return {"invoke_by": str(w["invoke_by"]), "implement_by": str(w["implement_by"]),
            "note": "Read from public summaries of RBI Ch. VI-A; verify against the original text."}


def _case_token(c: C.Case):
    return S.sign(dict(m=c.merchant_id, o=c.offer, s=c.state, l=[list(x) for x in c.log][-20:]))


def _case(d):
    c = C.Case(d["m"], d["o"], state=d["s"])
    c.log = [tuple(x) for x in d.get("l", [])]
    return c


@app.post("/merchant/offer")
def merchant_offer(b: OfferIn):
    c = C.open_case(b.merchant_id, b.offer, b.message)
    CH.notify(f"[Rahat] offer {b.offer} sent to {b.merchant_id}", "offer")
    return {"case_token": _case_token(c), "state": c.state}


@app.post("/merchant/reply")
def merchant_reply(b: ReplyIn):
    c = _case(_verified(b.case_token))
    try:
        C.receive_reply(c, b.text)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if c.state == "needs_human":
        CH.notify(f"[Rahat] {c.merchant_id} reply needs a person", "human_review")
    return {"case_token": _case_token(c), "state": c.state}


@app.post("/merchant/execute")
def merchant_execute(b: ExecIn):
    c = _case(_verified(b.case_token))
    try:
        C.execute(c, b.approver)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    CH.notify(f"[Rahat] {c.offer} for {c.merchant_id} executed, approver {b.approver}", "executed")
    return {"case_token": _case_token(c), "state": c.state}
