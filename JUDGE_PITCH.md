# Judge kit: Rahat

## One line
To a lender's system, a flooded shop and a defaulter look identical. Paytm can tell them apart.

## 3-minute demo (dashboard/index.html, step by step; press arrow keys / buttons)
| Time | Step | Say |
|---|---|---|
| 0:00-0:20 | Hero + problem | "After Kerala 2018, collection efficiency fell 96% to 60% in a month and recovered the next. Lenders' systems saw defaulters. They were flooded shops." |
| 0:20-0:50 | 1-2 Shop goes quiet; cluster check | "One shop quiet is noise. A whole cluster quiet while the rest of India is normal is a local shock. Try the look-alikes: festival, bandh, outage." |
| 0:50-1:15 | 3-4 Eligibility; human approval | "RBI's calamity rules need a government declaration. Before it, Rahat only pauses contact and offers fee-only relief. Every money move needs a named human." |
| 1:15-1:50 | 5-6 Soundbox + merchant reply | "She is told in Hindi. She replies in Hindi or Hinglish. Yes or no is honoured. Unclear goes to a person. Nothing runs without her consent and our approver." Type a reply live. |
| 1:50-2:20 | 7 Recover | "Credit restarts only after her sales recover." |
| 2:20-3:00 | 8-9 Measure + honest numbers | "On held-out synthetic seeds: 96.7% of events caught vs 88.4% for a naive no-AI check; wrongly paused contacts 19.8% vs 25.2%. The edge is modest and outages are our weak spot. We say so." |

## Hard questions (short answers)
1. **Is this real data?** No. Synthetic, labelled on every screen. Real value needs a lender pilot.
2. **Does the AI matter?** Measured: naive baseline already catches 88% of events. The learned model adds ~8 points of detection and cuts wrongly paused contacts from 25% to 20%. Gains are modest; we do not claim more.
3. **Why not just use government declarations?** They arrive late (we assume 7 days in the sim) and only for declared districts. Rahat acts earlier with reversible, non-money steps.
4. **Does it declare a calamity or pay out?** Never. No insurance, no declaration.
5. **Paytm already sells merchant cover.** Different product: that pays the merchant; Rahat protects the lender's relationship and avoids wrongful collection contacts.
6. **Who pays?** The lender (platform fee per monitored borrower or per avoided complaint); value = wrongful contacts avoided, complaint exposure avoided, retention. Default reduction is the smallest term.
7. **Why would a lender trust it?** Human approves every money move, rules are lender-configured, full audit log, early-warning actions are reversible.
8. **Outages fool it.** Yes: 42 of 47 false alarms. A pause during an outage is arguably benign; still a mis-attribution, shown on screen.
9. **Privacy/consent?** Merchant must consent to any offer; a decline is final; ambiguity goes to a human; no LLM writes numbers.
10. **What would you do in 30 days with a lender?** Shadow mode on one lender's book in one flood-prone district; one metric: wrongful contacts avoided vs the lender's own complaints log.

## Never claim
- Real Paytm / lender data, real merchants, or a live Sarvam / Telegram / Slack run (none were tested live).
- That the AI is essential (it adds a measured margin over a naive check).
- That RBI eligibility details are verified (read from public summaries).
- That it prevents defaults (the evidence says recovery is fast; the value is conduct and retention).
- Any winner / jury / date / prize facts about the Gurugram event: unverified.
