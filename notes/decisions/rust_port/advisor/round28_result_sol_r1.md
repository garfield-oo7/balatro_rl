VERDICT: AGREE

Pilot stop. End Round 28 at Stage 1, keep LH2RR78AOa4 as the baseline, and carry it into Round 29 LHF. No blocking validity issue found.

## Verified

- `sha256sum` matched the frozen plan (`03109dea…`), both raw `results.json` inputs (`082abb6d…` and `ae3c38ed…`), and the recorded readout and sizing hashes. All nine gates report PASS. Both manifests name `550cda510` and bind to the expected receipts. The pipeline records the Stage 1a identity PASS before Stage 1b starts.
- With `python3 -B -` and the standard library, I matched both arms' `ckpt/*.jsonl` streams to their merged results by training copy and deal. I rebuilt the list from the pinned Mac records and checked 388 of 388 gameplay replays against those records with timing fields removed. The list contains 240 Stage A and 113 Stage B floor stops, five illegal stops, and 30 hash-selected skip checks. Each arm reached the same Ante 8 Boss in every pair, with no truncations or dead ends. All 35 skip pairs matched through game end.
- I recomputed win differences from checkpoint rows and checked them against blind 24 outcomes. B1 gained two wins and lost one, all in Stage A. Averaging each deal across three copies and filling unplayed differences with zero gives P1 = +0.00018 wins per deal, with a 95% interval of [−0.00043, +0.00079]. All eight sign assignments across the three changed deals are at least as extreme as observed, so exact p = 1.
- Section 7 and `round28_check.py` agree. Net +1 misses the required +10. The 21 trades clear both observed minimums, 15 pooled and one per copy. The deal-level sample SD gives N* = 428.01 and the 600-deal minimum sets N_run = 600. The frozen projection multiplies each copy's 7, 6, or 8 trades by 600 / 1,850, giving 2.27, 1.95, and 2.59. Every copy misses five. The scorer passes at 0 failures in 5,200 attempts. The two missed thresholds give `go = false`.

## Disclose in the write-up

- B1 acted in all 353 trigger pairs. The event and retention streams confirm 1,028 extra rerolls costing $7,908 and 21 completed trades, five on the original shelf and 16 after rerolling. Median cash at boss entry fell from $27 to $3 on trigger pairs. The 332 firings without a trade ended at `floor0` (170) or `cap5` (162). In 159 of the 162 cap stops, cash was also below the next reroll price. B1 checks the cap before cash, so the stop counts alone cannot tell us how much the cap limited rerolling.
- Trade pairs had one gain and one loss. The net gain came from training copy 2 on deal 965163, a reroll-only pair with the same boss-entry joker board and cash falling from $30 to $0. The readout cannot attribute that gain to any single downstream change.
- Describe this as a pilot on previously used deals. The 388 played pairs cover every trigger and 35 sampled or illegal off-trigger pairs. The estimate covers 1,850 deals across three copies by assigning zero differences to unplayed off-trigger pairs. Stage B had zero flips. Fresh confirmation would be required for adoption, and the pilot stop leaves that question open.

## Nits

Write `floor0` as “cash below the price of the next reroll.” A floor stop can leave cash on hand.
