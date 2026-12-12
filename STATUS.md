# STATUS: what is real, what is simulated (read before demoing)

| Part | Status |
|---|---|
| Transaction data, merchants, clusters, calamities | **SIMULATED** (rahat/simulate.py). No Paytm data. |
| Detector (forecast residuals + local/national separation + alert feed, logistic regression) | Real code, trained and tested on simulated data only. Train seeds 0-5, threshold tuned on validation seeds 50-53, test seeds 100-105 (milder, harder). |
| Evaluation numbers (README) | Real computation on simulated held-out seeds. Not evidence about real floods. |
| Contact-pause outcome | **Proxy**: a merchant counts as "contacted" when payments < 50% of her own expectation. Not real collections data. |
| Policy engine (eligibility, 45/135-day windows, approval) | Real logic; rules read from public summaries of RBI Ch. VI-A (effective 1 Jul 2026). **Verify against the RBI text.** |
| Approval gate | Real: release raises PermissionError without a named approver. |
| Merchant consent classifier | Real, deterministic, tested (74 tests incl. JS parity). Word lists are hand-written; not validated on real merchant replies. |
| API (FastAPI) | Real, runs locally; synthetic-trained model. |
| Telegram / Slack hooks | Code + unit tests with a fake sender. **Not tested live.** Default is log-only. |
| Sarvam Hindi TTS | Code follows the documented API. **Never run live** (no key). Dashboard uses browser speech or pre-rendered audio if you supply it. |
| Browser Hindi speech | Depends on the viewer's OS having a hi-IN voice. Test on the demo laptop. |
| Paytm / lender / Soundbox integration | **None.** Needs a lender partner and Paytm APIs. |
| Problem validation with Patna merchants or lenders | **Not done.** Public evidence only (Northern Arc / World Bank on Kerala 2018 and Fani 2019). |
