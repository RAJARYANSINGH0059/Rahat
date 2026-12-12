# Rahat — credit that shows up when the shop goes dark

> **All data in this repo is synthetic.** Paytm's real Soundbox heartbeat and UPI telemetry is internal.
> Rahat is a *method* designed to run on that telemetry; the numbers below say nothing about real-world accuracy.

Rahat is a local-shock detector plus a lender-owned relief workflow for micro-merchant lending.
It detects when a cluster of merchants has gone dark (flood, cyclone), separates that from look-alikes
(festival, bandh, power/telecom outage, device-batch fault), and prepares an evidence pack, an
eligible-borrower list and relief actions — with a named human approving every money move.

## What it does and does not claim
- It **never declares a calamity**. Under RBI's NBFC calamity framework (Chapter VI-A, effective 1 Jul 2026, as read from
  public summaries — verify against the RBI text) relief starts from a Central/State Government declaration.
  Rahat helps identify eligible borrowers fast inside the 45-day invoke / 135-day implement windows.
- **Mode A, early warning (no declaration):** contact pause + voluntary fee-only relief. No claim of legal entitlement.
- **Mode B, after a declaration:** restructure offers for borrowers that are *Standard* and not >30 days past due.
- No insurance payout and no parametric trigger.

## Layout
```
rahat/simulate.py   synthetic cluster/merchant telemetry (flood, cyclone, festival, bandh, outage, device batch)
rahat/detector.py   per-merchant seasonal forecast -> cluster features -> learned classifier (+ no-AI baselines)
rahat/policy.py     lender-owned policy, Chapter VI-A eligibility, approval queue (money moves need approver+role)
rahat/evaluate.py   held-out evaluation (different seeds, milder calamities than training)
build_demo.py       builds out/demo.json and dashboard/index.html
dashboard/index.html  self-contained demo (open in a browser; add ?auto=1 for autoplay)
tests/              pytest
```

## Run
```bash
pip install numpy pytest
python -m rahat.evaluate      # writes out/eval.json
python build_demo.py          # builds dashboard/index.html
python -m pytest -q tests
```

## Honest results (synthetic, held-out seeds, 12,960 cluster-days, 409 calamity cluster-days)
| Detector | Precision | Recall | False alarms |
|---|---|---|---|
| No AI: raw drop vs yesterday + offline share | 70.1% | 26.9% | 47 |
| Fixed rule on seasonal-forecast residuals | 83.6% | 87.0% | 70 |
| Rahat learned detector | 83.0% | 96.6% | 81 |
| Rahat, public alert feed removed | 83.7% | 95.4% | 76 |

- Removing the forecast+model (no-AI baseline) loses ~70 points of recall: the AI is what makes detection work.
- The learned classifier adds ~10 points of recall over a fixed rule on the same forecast residuals, at similar precision and slightly more false alarms.
- **Power/telecom outages cause 73 of the 81 false alarms.** They look like calamities on day one.
- The public alert feed (NDMA SACHET/IMD) added **no measurable gain** in this simulation.
- "Lead time vs declaration" in `out/eval.json` rests on an **assumed** 7-day declaration lag, not a measurement.
- The generator was written by the author; classes overlap by design but this is not independent ground truth.

## Business-case formula (inputs are variables, none asserted)
`value/lender/yr = borrowers_in_calamity_prone_districts × P(event per yr) × (default-rate reduction × avg loss per default + collection cost avoided) − platform cost`

## Limits
Synthetic data; US patent landscape (e.g. US11842407, card-transaction zone drop with automatic payout) is avoided by
not offering parametric payouts; relief decisions belong to lenders; DPDP consent and data-sharing terms are open items.

MIT licensed.
