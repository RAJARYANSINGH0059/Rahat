"""Merchant consent loop. Deterministic reply classifier (Hindi / Hinglish / English) + state machine.

Rules: no LLM, no numbers generated. Anything ambiguous goes to a human. A relief offer is executed only when
the merchant consented AND a named approver approved. A decline is final and logged. SYNTHETIC demo.
The same word lists live in dashboard/template.html (JS); tests/test_consent.py checks parity via node.
"""
import re
from dataclasses import dataclass, field

CONSENT = ["haan", "han", "ha", "haa", "ji haan", "theek hai", "thik hai", "thik", "theek", "manzoor", "chalega",
           "kar do", "karo", "chahiye", "chahie", "yes", "yeah", "ok", "okay", "accept", "agree", "sure", "please do",
           "हाँ", "हां", "जी हाँ", "ठीक है", "ठीक", "मंज़ूर", "मंजूर", "चलेगा", "कर दो", "करो", "चाहिए"]
DECLINE = ["nahi", "nahin", "nai", "na", "mat", "no", "not interested", "decline", "refuse", "cancel", "stop",
           "नहीं", "नही", "मत", "ना", "बंद करो"]
UNSURE = ["pata nahi", "pata nhi", "samajh nahi", "kya hai", "kitna", "kab", "kaun", "kyun", "why", "what", "how much",
          "call me", "call karo", "baat karni", "baat karna", "bank", "manager", "?", "not sure", "maybe", "dekhte hain",
          "पता नहीं", "समझ नहीं", "क्या", "कितना", "कब", "क्यों", "बात करनी", "बात करना", "देखते हैं", "शायद", "फोन करो"]
NEG_OVERRIDE = ["chahiye nahi", "nahi chahiye", "नहीं चाहिए", "चाहिए नहीं", "nahi karo", "mat karo", "नहीं करो", "मत करो",
                "nahi chahie", "nahi chahiye", "nahi chalega", "नहीं चलेगा"]


def norm(t: str) -> str:
    t = (t or "").lower().replace("।", " ").replace(",", " ").replace(".", " ").replace("!", " ")
    return re.sub(r"\s+", " ", t).strip()


def _has(t: str, words) -> bool:
    for w in words:
        if w == "?":
            if "?" in t:
                return True
        elif re.search(r"(?<![\wऀ-ॿ])" + re.escape(w) + r"(?![\wऀ-ॿ])", t):
            return True
    return False


def classify(reply: str) -> str:
    """Return 'consent' | 'decline' | 'human_review'."""
    raw = (reply or "")
    t = norm(raw)
    if not t:
        return "human_review"
    if "?" in raw or _has(t, UNSURE):
        return "human_review"
    neg = _has(t, NEG_OVERRIDE)
    dec = neg or _has(t, DECLINE)
    con = _has(t, [w for w in CONSENT if w not in ("na",)])
    if neg:
        return "decline"
    if con and dec:
        return "human_review"
    if dec:
        return "decline"
    if con:
        return "consent"
    return "human_review"


@dataclass
class Case:
    merchant_id: str
    offer: str                      # e.g. restart_microcredit_offer / fee_waiver
    message: str = ""
    state: str = "offered"          # offered -> consented | declined | needs_human -> approved(executed) | closed
    reply: str = ""
    approver: str = ""
    log: list = field(default_factory=list)


def open_case(merchant_id, offer, message=""):
    c = Case(merchant_id, offer, message)
    c.log.append(("offered", message))
    return c


def receive_reply(c: Case, text: str) -> Case:
    if c.state not in ("offered", "needs_human"):
        raise ValueError(f"case is {c.state}; reply not accepted")
    c.reply = text
    r = classify(text)
    c.state = {"consent": "consented", "decline": "declined", "human_review": "needs_human"}[r]
    c.log.append((c.state, text))
    return c


def human_resolve(c: Case, decision: str, who: str):
    """A person reads an ambiguous reply and records consent/decline after contacting the merchant."""
    if c.state != "needs_human":
        raise ValueError("nothing to resolve")
    if decision not in ("consent", "decline"):
        raise ValueError("decision must be consent or decline")
    if not who:
        raise PermissionError("resolver name required")
    c.state = "consented" if decision == "consent" else "declined"
    c.log.append((c.state + "_by_human", who))
    return c


def execute(c: Case, approver: str, roles=("credit_manager", "collections_head")):
    """Money-affecting offers run only with consent AND a named approver in an allowed role ('role:name')."""
    if c.state != "consented":
        raise PermissionError(f"no consent (state={c.state}); nothing executed")
    if not approver or approver.split(":")[0] not in roles:
        raise PermissionError("named authorised approver required")
    c.approver = approver
    c.state = "executed"
    c.log.append(("executed", approver))
    return c
