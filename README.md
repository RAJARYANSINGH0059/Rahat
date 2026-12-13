# Rahat: credit that shows up when the shop goes dark

**Live demo:** https://rahat-six.vercel.app  |  API docs: https://rahat-six.vercel.app/docs  (synthetic data)

> **All data in this repo is synthetic.** Paytm's real Soundbox heartbeat and UPI telemetry is internal.
> Rahat is a *method* built to run on that telemetry. Nothing below says anything about real-world accuracy.

**The problem in one line:** to a lender's system, a flooded shop and a defaulter look identical.
After the 2018 Kerala floods (27,000 microfinance loans, 9 districts) collection efficiency fell from 96% to 60% in a month and
0-day delinquency (PAR 0) jumped from 0.20% to 23%, yet PAR 30 was unaffected and collections recovered the next month
(Northern Arc data, World Bank blog). After Cyclone Fani (2019): 97% to 90%, back to normal in about two months. The damage is a brief, loud spike,
and it lands exactly when recovery contacts run. Value is therefore **not** "preventing defaults" (most borrowers repay anyway)
but not treating a flood as a default: fewer wrongful contacts, kept relationships, faster restart.

Rahat detects when a cluster of merchants has gone dark, separates it from look-alikes (festival, bandh, outage, device-batch fault),
and runs five stages: **Detect → Attribute → Relieve → Recover → Measure**, with a named human approving every money move.

## What it does and does not claim
- It **never declares a calamity**. Under RBI's NBFC calamity framework (Chapter VI-A, effective 1 Jul 2026, read from public summaries; verify against the RBI text),
  relief starts from a Central/State Government declaration. Eligible accounts are Standard and not in default more than 30 days; invoke within 45 days, implement within 135.
- **Mode A (early warning, no declaration):** contact pause and voluntary fee-only relief. No claim of legal entitlement.
- **Mode B (after a declaration):** restructure offers for eligible borrowers.
- **Recover:** restart-credit offers only after payments are back at >= 80% of expectation for 2 days; always human-approved and voluntary.
- No insurance payout and no parametric trigger.

## Layout
```
rahat/simulate.py   synthetic telemetry (flood, cyclone, festival, bandh, outage, device batch)
rahat/detector.py   per-merchant seasonal forecast -> cluster features -> learned classifier (+ no-AI baselines)
rahat/policy.py     lender-owned policy, Chapter VI-A eligibility, approval queue, recovery offers
rahat/outcomes.py   contacts avoided vs wrongly paused (synthetic proxy)
rahat/evaluate.py   train seeds 0-5, threshold tuned on validation seeds 50-53, test seeds 100-105 (milder calamities)
rahat/voice.py      Sarvam Bulbul TTS hook with offline replay cache (NOT tested live)
rahat/api.py        FastAPI: /detect /plan /approve /windows
build_demo.py       builds dashboard/index.html;  scripts/preflight.py checks everything before a demo
tests/              91 tests
```

## Run
```bash
pip install -r requirements.txt
python -m rahat.preflight                  # evaluation + dashboard + tests
open dashboard/index.html                     # add ?auto=1 for autoplay
uvicorn rahat.api:app --port 8000             # optional API
SARVAM_API_KEY=... RAHAT_VOICE_MODE=live python -m rahat.voice   # render Hindi/English audio into dashboard/audio, then python build_demo.py
```

## Honest results (synthetic; 12,960 cluster-days, 409 calamity cluster-days, 121 calamity events)
**Day-level detection**

| Detector | Precision | Recall | False alarms |
|---|---|---|---|
| No AI: raw drop vs yesterday + offline share | 70.1% | 26.9% | 47 |
| Fixed rule on seasonal-forecast residuals | 83.6% | 87.0% | 70 |
| Rahat learned detector (threshold 0.8) | 88.5% | 88.0% | 47 |
| Rahat, public alert feed removed | 91.0% | 78.7% | 32 |

**Event-level detection (was each calamity flagged at least once?):** no-AI 107/121 (88.4%),
fixed rule 114/121 (94.2%), learned 117/121 (96.7%).

**Recovery contacts (proxy: a merchant is "contacted" on a day its payments are < 50% of its own expectation; pause lasts until recovery, 14-day cap)**

| Driving the pause | Calamity-day contacts avoided | Non-calamity contacts wrongly paused |
|---|---|---|
| No AI | 91.0% | 25.16% |
| Fixed rule | 94.7% | 25.44% |
| Rahat learned | 94.7% | 19.78% |

What this does and does not show:
- The no-AI baseline already detects most events (day-level recall is low, but one flagged day starts a pause). The learned model adds about 8 points of event detection and about 4 points of contacts avoided, with fewer false alarms than the fixed rule. That is a modest gain on easy, severe synthetic events.
- **Outages cause most false alarms** (42 of 47; 2460 of 3318 wrongly paused contacts). Merchants also cannot trade in an outage, so a pause is arguably benign, but it is still a false attribution.
- Pauses ran ~2.1 days past the real event end.
- The public alert feed raised recall at this threshold at some cost in precision; the effect depends on the threshold.
- "Lead time vs declaration" in `out/eval.json` rests on an **assumed** 7-day declaration lag.
- The generator was written by the author; classes overlap by design but this is not independent ground truth.

## Real vs simulated
| Part | Status |
|---|---|
| Merchant telemetry (payments, Soundbox heartbeat) | **Simulated** |
| Detector, features, policy engine, approval gate, recovery logic, outcome metric | **Real code**, unit-tested |
| RBI eligibility (Standard, <= 30 DPD) and 45/135-day windows | Real rule logic, read from public summaries |
| Lender loan book | **Simulated** (40 synthetic borrowers) |
| Soundbox voice | **Hook only**: Sarvam TTS client written to the documented API, never run live |
| Payments, money movement, lender systems | **Not integrated** |
| Government declarations, public alert feeds (NDMA SACHET, IMD) | Not integrated; alert is a synthetic input |

## Business-case formula (inputs are variables, none asserted)
`value per lender per year = borrowers in calamity-prone districts x P(event/yr) x [ wrongful contacts avoided x cost per contact + complaint and penalty exposure avoided + repeat-borrower retention uplift x margin + default-rate reduction x avg loss ] - platform cost`.
Public data suggests the last term is small (most borrowers repay within weeks), so lead with the other three.

## Limits
Synthetic data; a US patent family (e.g. US11842407, card-transaction zone drop with automatic payout) is avoided by offering no parametric payout;
relief decisions belong to lenders; DPDP consent and data-sharing terms are open items; the problem has not yet been validated with Patna merchants or lenders.

MIT licensed.

## Merchant consent loop, channels, judge kit
- `rahat/consent.py`: Hindi / Hinglish / English reply classifier (consent / decline / human review) + state machine. Nothing executes without merchant consent AND a named approver. Unclear replies go to a person. JS copy in the dashboard is parity-tested against Python.
- `rahat/channels.py`: Telegram / Slack hooks. Default writes `out/outbox.jsonl` only. Live sends only if `TELEGRAM_BOT_TOKEN`+`TELEGRAM_CHAT_ID` or `SLACK_WEBHOOK_URL` are set, to a chat YOU control. Not tested live.
- Dashboard step 6: Soundbox offer with browser hi-IN speech and a live reply classifier.
- `JUDGE_PITCH.md` (3-minute script, hard questions, never-claim list), `STATUS.md` (real vs simulated), `PROPOSAL_ONE_PAGE.md`, `CASE_STUDY.md`.
- `python -m rahat.preflight` runs everything before a demo.


## Deploy (production-ready, stateless)
**Vercel (zero-config FastAPI):** import the repo, leave defaults (entrypoint is set in `pyproject.toml`), add env `RAHAT_SECRET`, deploy. Then:
`python scripts/smoke.py https://YOUR-APP.vercel.app` (dashboard, headers, detect, plan, consent loop; exit 0 = healthy).
**Docker:** `docker build -t rahat . && docker run -p 8000:8000 -e RAHAT_SECRET=... rahat`.
**Local:** `pip install -r requirements-dev.txt && uvicorn rahat.api:app --port 8000` (dashboard at `/`, API docs at `/docs`).

Design for serverless: model weights are frozen (`rahat/model.json`, `rahat/_model_data.py`), the dashboard is also embedded (`rahat/_dashboard.py`), and plan/case state travels in signed tokens, so any instance can serve any request. Regenerate after changing the detector: `python -m rahat.preflight` (exports model, rebuilds dashboard, runs all tests).
See `SECURITY.md`, `STATUS.md` (real vs simulated), `JUDGE_PITCH.md`.
