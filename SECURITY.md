# Security notes
- Synthetic demo: no real merchant, lender or Paytm data is processed. Do not feed it real PII.
- Stateless HMAC-signed tokens (rahat/security.py) carry plan actions and merchant cases; set `RAHAT_SECRET` (long random) in production. The dev fallback secret is public and `/health` shows `secret_configured`.
- Money-affecting actions need a named approver in an allowed role (`role:name`); wrong role = 403; skipped actions = 409.
- Strict input validation (pydantic bounds), 64 KB body cap, per-IP rate limit (best-effort in-memory; use an edge/WAF limit in production), strict CSP and security headers.
- Telegram / Slack hooks are log-only unless env vars are set; never point them at real merchants. Not tested live.
- Secrets live in env vars only (`.env.example`); never commit them.
- Report issues: open a GitHub issue (no private data).
