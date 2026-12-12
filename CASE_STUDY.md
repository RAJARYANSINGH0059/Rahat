# Rahat: case study draft

## 1. Customer
Credit and collections heads at NBFCs and banks lending to small merchants through a payments network, with books in flood/cyclone districts (Bihar, Odisha, Kerala, Assam, coastal Andhra). Secondary: the compliance officer who answers for collection conduct.

## 2. The problem, with evidence
- Kerala 2018 floods, 27,000 loans, 9 districts: collection efficiency 96% to 60%, PAR 0 0.20% to 23%, PAR 30 unaffected, recovery next month. Cyclone Fani 2019: 97% to 90%, back in ~2 months (Northern Arc / World Bank, as read).
- Sept 2025 appeal by 112 signatories asked for automatic moratoria and recovery curbs after disasters. It did not ask to identify affected borrowers; that is the gap Rahat fills.
- Therefore the claimed value is **conduct and retention**, not default prevention.

## 3. Solution
Five stages: Detect, Attribute, Relieve, Recover, Measure. Mode A (no declaration): contact pause + voluntary fee-only relief. Mode B (declared): restructure offers inside the 45/135-day windows for eligible accounts. Merchant replies in Hindi/Hinglish/English; consent AND a named approver are both required before money moves; ambiguity goes to a person.

## 4. Why not existing products
Paytm sells merchant income protection (pays the merchant). Parametric cover vendors pay on triggers. Neither tells the *lender* to stop wrongful contact. Patent note: US11842407 (card-volume zones + automatic payout) - Rahat does no payout; get counsel's view before commercial use.

## 5. Regulatory route
RBI Ch. VI-A (1 Jul 2026): government declaration, Standard and <=30 DPD eligibility, 45-day invoke, 135-day implement, borrower opt-out; para 105A fee waivers up to a year. Verify against the Directions text; the "15-day committee" timeline is unconfirmed and not used.

## 6. Business case (formula, not figures)
Value/lender/yr = borrowers in prone districts x P(event) x [wrongful contacts avoided x cost + complaint/penalty exposure avoided + retention uplift x margin + default reduction x avg loss] - platform cost. Last term expected small. Fill with lender data.

## 7. Evidence from the prototype (synthetic only)
Held-out seeds 100-105; 121 calamity events. Events flagged: learned 96.7%, rule 94.2%, naive 88.4%. Calamity contacts avoided 94.7% vs 91.0% naive. Non-calamity contacts wrongly paused 19.8% vs 25.2%. 42 of 47 false alarms are outages. Pauses run ~2.1 days past event end.

## 8. Risks
Synthetic data only; outage confusion; pause overrun; rules read from summaries; patent; no lender or merchant validation; consent classifier unvalidated on real replies.

## 9. Pilot
30-60 days, shadow mode, one lender, one district, one metric (wrongful contacts avoided vs complaint log). Success = the lender's reviewer agrees with at least X% of flagged clusters (X set with the lender up front).
