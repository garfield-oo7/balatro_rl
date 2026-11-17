# shop16 plan: the owner-fit xMult buy filter on the shop13c finals (obs v2), test time, no training

Thread "shop16 owner-fit buy filter" (mcp:85ac75cc), 14 Nov 2026. Shape from the shop15 close (Sol eval r1 note 6) and
the owner's Round 16 follow-up; details decided by recommendation in Round 17 (`notes/decisions/owner_questions.md`).
No training, no reward terms: one new test-time shop rule on the fixed shop13c_s1-s3 finals, measured against AO.

## 1. Facts (checked 14 Nov 2026)

| Fact | Evidence |
|---|---|
| shop15, Bonferroni k = 4, all NO MEASURED READING: PAO -0.023 +/- 0.134, XAO -0.076 +/- 0.103, FAO -0.056 +/- 0.107, FSAO -0.068 +/- 0.186; shop14 OH -0.169 +/- 0.169 | `shop15/results/out/readout.txt`, `shop14/results/out/readout.txt` |
| Owner's xMult picks: Flower Pot never; Baron only if deck < 52 or >= 5 Kings, Mime not required; on Pair / Two Pair games Trio, Family, Tribe do not fit, Duo does | `owner_questions.md` Round 16 follow-up |
| shop15's fit rule already gives the third point (`CONTAINS`: Pair -> Pair; Two Pair -> Pair) | `scripts/owner_habits_rule.py` |
| Engine Baron: X mult per held card with `get_id() == 13`; `get_id()` is None for a Stone card (not vampired) | `jackdaw-core/src/joker/batch_c.rs` `baron`; `card.rs` `get_id` |
| Non-panel calibration (900000-900099): no-sale xMult arms changed 11-18 of 100 games per copy, FSAO 53-63; FSAO paired sd 1.323, 95% forecast 0.150 | `shop15/build/calibration.txt` |
| AO for shop13c recorded (`~/jru/shop13_run/out/panel/results.json`, sha b3a281f4...), reproduced in shop14 and shop15; FSAO recorded in `~/jru/shop15_run/out/panel/results.json` (sha 74c7510a...) | `shop15/results/out/validity.json`, `results.sha256` |

**Selection after data.** shop14's and shop15's panel results, per key included (Obelisk too), have been seen. The filter
is the owner's words; the single-arm choice rests on non-panel calibration and on what this pass tests; nothing is
tuned on panel deals 100000-100299. This is an exploratory follow-up on a reused panel.

## 2. The arm (Round 17 Q1-Q4)

**OSAO** = OH's executor, variant "O": xMult buys of listed offers that pass the owner-fit filter, leftmost takeable,
one per exit, with shop14's sale step unchanged (filter, decaying first, else min Valuation.remove, guards J and M,
money check, no half swaps); no Planets; then AO; then NextRound (shop14's timing and executor).

**Owner-fit filter** = shop15's fit (hand-type jokers by `CONTAINS`) plus:
- `j_flower_pot`: never fits.
- `j_baron`: fits iff the run's playing cards at the shop snapshot number fewer than 52, or at least 5 of them are Kings
  (engine `get_id() == 13`: Stone cards are not Kings). Mime is not a condition.
- every other listed key fits (as shop15). Obelisk stays on the list (owner: track, fix later).
- `XMULT` itself is unchanged, so a held Flower Pot or Baron stays protected from sale (OSAO - FSAO is a pure
  buy-filter difference).
- Counter `owner_rejects` (offers examined before the buy that fit under shop15's rule but not under O), by key in the
  log, only for variant O: shop15's variants keep byte-identical configs and row fields.
- Deck count pinned in a unit test and the smoke: a fresh Red Deck game at its first shop exit has 52 cards and 4
  Kings; a Stone card is not counted as a King. If the snapshot cannot give the full count, stop and re-ask.

## 3. Cells

Panel 100000-100299, greedy, obs v2, copies shop13c_s1-s3: OSAO (new, 3 cells) and AO (rerun, 3 cells): 1,800 games,
about 20 min at W=9.

## 4. Readouts (Round 17 Q5, Q6, Q9)

- **Exposure gate:** every copy at least 30 of 300 games in which OSAO bought, sold or used anything; else
  INADEQUATE EXPOSURE.
- **Primary P = OSAO minus AO** (recorded shop13 AO after the rerun matched it), blinds beaten, deal-paired
  copies-mean over 300 deals, 95% interval (z 1.96, k = 1). HELPS: gate met, lower end above 0, loophole review clean.
  HURTS: upper end below 0. Else NO MEASURED READING. Deal uncertainty conditional on the three copies.
- **Precision expectation (before data):** 95% half-width about 0.15 (shop15's non-panel FSAO calibration), replaced
  by AM1 from shop16's own calibration before the panel. Expected outcome: near FSAO, NO MEASURED READING likely.
- **Descriptive:** OSAO - FSAO (recorded shop15), OSAO - OHAO (recorded shop14), per-copy differences, Antes 1-4,
  wins and the 18+ tail, components (buys by key, sales by how), owner-only rejections by key, Baron deck test
  counts (fit / not fit), Baseball Card holding.
- **Obelisk tracking line** (standing owner item), built into the check script's readout: games holding Obelisk per
  copy; Obelisk hands; share that are the most-played hand vs the same antes without; lead >= 6 / >= 10 by Antes 1-5 /
  6+; Obelisk board xMult. It must first reproduce `shop15/results/obelisk_tracking.txt` exactly on the recorded AO
  and FSAO data. Descriptive; holding inferred from blind boards.

## 5. Validity (minimum list plus this pass)

1. 6 cells, deals 100000-100299 once each, masked actions 0, dead ends 0, truncations 0, identities as expected
   (E16.json: OSAO identity = the recorded AO cell of the same copy plus its `oh` block).
2. **Control reproduces the record:** rerun AO equal to shop13's recorded AO on every game and blind row.
3. **Prefix identity** of OSAO against AO (shop15's rule).
4. **OSAO vs recorded FSAO:** on every game with `owner_rejects == 0` the game, blind and rule-log rows equal
   shop15's FSAO game; otherwise equal up to the first owner-only rejection (blinds_done at that firing).
5. **Accounting:** engine steps = agent steps + AO swaps + rule steps; rule steps = log rows; no rule step after a
   terminal; every step legal in the base mask.
6. Start models pinned (shop13c finals sha256), module sha a6471310, v2 digest equal to shop13's.
7. **Refactor check (smoke, 900000-900009):** OH and OHAO equal `~/jru/shop14_work/smoke_out`; PAO, XAO, FAO, FSAO
   equal `~/jru/shop15_work/smoke_out`, row for row.
Any failure: INVALID RUN, nothing recorded.

## 6. Build, smoke, calibration, panel

1. `owner_habits_rule.py`: variant "O" (parts as FS, fit "owner"), `owner_fits`, deck and King count from the
   snapshot, `owner_rejects` counter for O only; arm OSAO in `rust_scripted_shop.ARMS`.
2. `scripts/shop16_check.py` from shop15_check (verify-pins, expected, validity incl. the FSAO equality, record,
   readout with k = 1 and the Obelisk line, smoke-report, calibration-report); `tests/test_shop16.py`: Flower Pot,
   Baron deck/King cases (Stone King not counted), Pair-game cases, shop15 configs unchanged, deck count 52 / 4
   Kings on a fresh game, the Obelisk line reproducing shop15's file.
3. Minimum tests once on the Mac at the final code (`tests/test_shop15.py`, `tests/test_shop16.py`).
4. Smoke = the refactor check plus OSAO on shop13c_s1, 900000-900009.
5. Calibration: AO, FSAO, OSAO x 3 copies x 900000-900099 (900 games): changed games, OSAO-vs-FSAO trace
   differences per copy, sd, 95% forecast. Sets AM1 only.
6. Panel in `~/jru/shop16_run` (scratch clone of the branch bundle; finals and shop13 / shop15 results read-only),
   status file and completion wake; then validity, record, readout.
No `native/` or observation change: no clean-clone regression.

Reviews: Sol at this plan (one round; block only on what makes a number wrong) and at the result.

## 7. Stop rules
- A raised executor assert: stop, diagnose, no record.
- Validity fails: INVALID RUN.
- A result that looks like a loophole: to the owner before any claim.
- HELPS: exploratory; fresh deals or copies before it counts as confirmed, and the owner hears it first. HURTS:
  post-mortem. NO MEASURED READING: Round 18 with the component counts.

## 8. Sol plan r1 (AGREE) should-fixes (14 Nov 2026, before any smoke, calibration or panel data)
`advisor/shop16_plan_sol_r1.md`. None changes the arm, primary, gate or verdict rule.
- **S3 deck count** = deck + hand + discard + play areas plus `sim.pending_deck_bottom` (the engine's
  `playing_card_count` includes it); unbought offers excluded; Stone cards count toward size, not as Kings. The smoke and
  calibration report how many counted snapshots had a non-empty pending list (expected 0).
- **S5 rejection boundary:** owner-only rejections are kept as O-only metadata (seed, visit, step, key, blinds_done),
  never as engine-step log rows. Zero-rejection games: all old game fields, blind rows and old oh_log fields equal
  recorded FSAO. Otherwise: completed blinds up to the rejection's blinds_done and the oh_log prefix before it.
- **S6:** the readout states that k = 1 is a within-pass nominal exploratory interval on a reused panel; confirmation
  needs fresh deals (fresh copies alone would only show replication on this panel).
- **S1:** the reported interval uses shop16's observed sd; AM1 is a forecast, and a wider realised interval is not
  INVALID RUN.

## 9. Amendment AM1: forecast from the non-panel calibration (2026-11-14T12:22:46Z, 20:22 SGT; calibration data only, before the panel)
Calibration `shop16/build/calibration.txt` (deals 900000-900099, 3 copies, AO / FSAO / OSAO, 900 games, all checks PASS;
AO and FSAO equal shop15's calibration row for row; smoke PASS incl. the refactor check; tests 56 passed).
- **OSAO changed games 47 / 56 / 58 of 100** per copy: the gate (30 of 300) is expected to be met.
- **Forecast 95% half-width 0.144** (paired sd 1.277). Inference uses the panel's observed interval.
- **OSAO vs FSAO:** rule traces differ in 7 / 4 / 7 of 100 games (blinds 3 / 1 / 3); owner-only rejections Flower Pot
  15, Baron 12; Baron's deck test fit 0 of 12 (52 cards and 4 Kings every time; pending_deck_bottom never non-empty).
  **OSAO - FSAO is stated now as uninformative**; the rule is not changed. On these deals the owner-fit filter acts as
  "never buy Flower Pot or Baron" on Red Deck.
- Expected outcome stated before data: OSAO near FSAO; NO MEASURED READING likely. Nothing else changes.
- Build incidents (sub-agent): one `python3 --version` on the Linux box (printed a version, computed nothing; a breach of
  the no-python rule, logged); the first calibration report used sqrt(100), fixed and regenerated from the same games
  before the commit (78093510).

## 10. Result and Sol result r1 (AGREE, no should-fix) (14 Nov 2026)
`advisor/shop16_eval_sol_r1.md` (independent awk recomputation agrees with every number). P = OSAO - AO -0.046 +/- 0.140
(95%, CI -0.186 to +0.095), per copy +0.097 / -0.227 / -0.007, gate MET 149 / 158 / 154: **NO MEASURED READING**.
Validity PASS. Descriptive: OSAO - FSAO +0.022 +/- 0.052 (uninformative as stated in AM1; not evidence of equivalence);
OSAO - OHAO +0.123 +/- 0.133 (cannot rescue the primary). Wins 13 / 900 OSAO vs 8 / 900 AO (no claim). Baron's deck
test fit 0 of 46; Flower Pot declined 79 times. Obelisk line reproduces shop15 for AO and FSAO; OSAO 45 games holding,
lead >= 10 on 2% of Obelisk hands. Sol next-pass view: no help or harm established; do not promote OSAO; frame Round 18
from the component counts and failure modes; freeze before new data; confirmation needs fresh deals.
