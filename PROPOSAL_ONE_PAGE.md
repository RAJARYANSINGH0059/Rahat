# Rahat: one-page proposal  (Raj Aryan Singh, B.Tech ECE, University of Delhi)

1. **Theme/track:** Merchant lending - AI-assisted lender operations (fit to the event's actual theme list once confirmed).
2. **Customer & problem:** NBFC / bank lenders to small merchants in flood- and cyclone-prone districts. After Kerala 2018 (27,000 loans) collection efficiency fell 96% to 60% and PAR 0 jumped 0.20% to 23%, with recovery next month (Northern Arc / World Bank). The lender's system sees defaulters; the shops were flooded.
3. **Idea:** Detect a local shock from payment and Soundbox-offline patterns, attribute it (calamity vs festival / bandh / outage / device fault), pause collection contact, offer voluntary fee-only relief, restart credit after sales recover, and measure. A named human approves every money move; the merchant consents in her language.
4. **Market / who captures value:** Lenders carrying merchant books in calamity-prone districts. Value per lender = borrowers in such districts x event probability x (wrongful contacts avoided x cost + complaint exposure avoided + retention uplift) - platform cost. Figures are to be filled from a lender's own data; none are asserted here.
5. **Why Paytm:** Verified anchors: 1.57 crore subscription merchants (Q1 FY27); lending reaches ~7% of them; over half of merchant-loan disbursals go to repeat borrowers, so retention matters. Only a payments network sees the whole-cluster pattern early.
6. **Regulatory route:** RBI Ch. VI-A (effective 1 Jul 2026): government declares; eligible = Standard, not >30 days overdue; invoke in 45 days, implement in 135. Rahat never declares; before declaration it only pauses contact and offers fee-only relief. (Read from public summaries; verify.)
7. **First pilot (30-60 days):** shadow mode on one lender's book in one district; one metric: wrongful collection contacts avoided vs the lender's complaint log.
8. **What we need:** a lender partner, anonymised cluster-level payment data, and a compliance reviewer.

**Evidence so far (synthetic, held-out seeds):** 96.7% of calamity events flagged (naive no-AI 88.4%); wrongly paused non-calamity contacts 19.8% (naive 25.2%). Outages are the main failure. Repo: 74 tests, `python -m rahat.preflight`.
