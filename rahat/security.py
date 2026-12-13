"""Stateless signed tokens so the API works on serverless (no shared memory between instances).
HMAC-SHA256 over a JSON payload with an expiry. Set RAHAT_SECRET in production; the dev fallback is public."""
import base64, hashlib, hmac, json, os, time

DEV_SECRET = "rahat-dev-secret-change-me"
TTL = 24 * 3600


def secret():
    return os.environ.get("RAHAT_SECRET") or DEV_SECRET


def secret_configured():
    return bool(os.environ.get("RAHAT_SECRET"))


def _b(x): return base64.urlsafe_b64encode(x).rstrip(b"=").decode()
def _u(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(payload: dict, ttl: int = TTL, now=None) -> str:
    body = dict(payload, exp=int((now or time.time()) + ttl))
    raw = _b(json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode())
    sig = _b(hmac.new(secret().encode(), raw.encode(), hashlib.sha256).digest())
    return f"{raw}.{sig}"


def verify(token: str, now=None) -> dict:
    """Return payload or raise ValueError (bad format / bad signature / expired)."""
    try:
        raw, sig = token.split(".")
        good = _b(hmac.new(secret().encode(), raw.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            raise ValueError("bad signature")
        body = json.loads(_u(raw))
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("malformed token") from e
    if body.get("exp", 0) < (now or time.time()):
        raise ValueError("token expired")
    return body
